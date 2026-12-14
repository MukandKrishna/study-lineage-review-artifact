"""Frozen direct-API comparison for GPT-5.6 Luna at medium and high effort."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
BUNDLE = ROOT / "bundle"
INPUTS = BUNDLE / "inputs"
PROMPTS = BUNDLE / "prompts"
SCHEMAS = BUNDLE / "schemas"
MANIFEST = BUNDLE / "manifest.json"
RESULTS = ROOT / "results_api"
RECORDS = RESULTS / "records.jsonl"
MODEL = "gpt-5.6-luna"
EFFORTS = ("medium", "high")
REPETITIONS = 5
TIMEOUT_SECONDS = 300
API_URL = "https://api.openai.com/v1/responses"
SOURCE_E3 = ROOT.parent / "e3_gpt56_luna_high_150" / "manifest.json"
TRANSPORT_ONLY_UNSUPPORTED = {
    "$schema", "$id", "title", "description", "minLength", "maxLength",
    "minimum", "maximum", "multipleOf", "minItems", "maxItems", "uniqueItems",
}


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def corpus_root() -> Path:
    for parent in ROOT.parents:
        if (parent / "families").is_dir() and (parent / "experiments").is_dir():
            return parent
    raise RuntimeError("Cannot locate clinical_evidence_corpus root from this package")


def freeze_from_e3() -> None:
    """Copy E3's exact inputs/prompts/schemas once, verifying their frozen hashes."""
    if MANIFEST.exists():
        raise RuntimeError("Bundle already exists; refusing to overwrite frozen files")
    if not SOURCE_E3.is_file():
        raise FileNotFoundError(f"Expected source manifest: {SOURCE_E3}")
    source = read_json(SOURCE_E3)
    if source.get("model", {}).get("model") != MODEL:
        raise ValueError("E3 source model is not GPT-5.6 Luna")
    rows = source.get("conditions", [])
    if len(rows) != 30 or sum(int(row.get("repetitions", 0)) for row in rows) != 150:
        raise ValueError("Expected E3's 30 logical inputs and five repetitions each")
    corpus = corpus_root()
    conditions = []
    for row in rows:
        entry = dict(row)
        task = "recognition" if row["role"] == "recognition" else "integration"
        input_source = corpus / row["input_path"]
        prompt_source = corpus / row["original_prompt"]
        schema_source = corpus / row["original_schema"]
        for path, expected_hash in (
            (input_source, row["input_sha256"]),
            (prompt_source, row["original_prompt_sha256"]),
            (schema_source, row["original_schema_sha256"]),
        ):
            if not path.is_file() or sha_file(path) != expected_hash:
                raise ValueError(f"Missing or changed frozen source: {path}")
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", row["logical_id"])
        input_target = INPUTS / f"{safe_id}.json"
        prompt_target = PROMPTS / f"{task}.txt"
        schema_target = SCHEMAS / f"{task}.schema.json"
        for target, source_path, expected_hash in (
            (input_target, input_source, row["input_sha256"]),
            (prompt_target, prompt_source, row["original_prompt_sha256"]),
            (schema_target, schema_source, row["original_schema_sha256"]),
        ):
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                if sha_file(target) != expected_hash:
                    raise ValueError(f"Refusing to replace mismatched partial bundle file: {target}")
            else:
                shutil.copyfile(source_path, target)
        entry.update(
            task=task,
            input_file=input_target.relative_to(BUNDLE).as_posix(),
            prompt_file=prompt_target.relative_to(BUNDLE).as_posix(),
            schema_file=schema_target.relative_to(BUNDLE).as_posix(),
            input_sha256=sha_file(input_target),
            prompt_sha256=sha_file(prompt_target),
            schema_sha256=sha_file(schema_target),
        )
        conditions.append(entry)
    manifest = {
        "experiment_id": "arr_gpt56_luna_direct_api_five_provenance_v1",
        "source_experiment": "E3 GPT-5.6 Luna high, five-family input grid",
        "source_manifest_sha256": sha_file(SOURCE_E3),
        "model": MODEL,
        "endpoint": API_URL,
        "reasoning_efforts": list(EFFORTS),
        "families": ["CF-P1", "CF-P2", "CF-P3", "P5R", "P6R"],
        "repetitions_per_input": REPETITIONS,
        "logical_inputs_per_effort": 30,
        "planned_calls_per_effort": 150,
        "planned_calls_total": 300,
        "attempts_per_slot": 1,
        "timeout_seconds": TIMEOUT_SECONDS,
        "temperature": "not sent",
        "seed": "not sent",
        "tools": "none supplied",
        "store": False,
        "conditions": conditions,
    }
    write_json(MANIFEST, manifest)
    print("API_BUNDLE_FROZEN=PASS families=5 inputs=30 calls_per_effort=150 total=300")


def transport_schema(schema: Any) -> Any:
    if isinstance(schema, dict):
        result = {key: transport_schema(value) for key, value in schema.items()
                  if key not in TRANSPORT_ONLY_UNSUPPORTED}
        if result.get("type") == "object":
            result["additionalProperties"] = False
            props = result.get("properties", {})
            if props:
                result["required"] = list(props)
        return result
    if isinstance(schema, list):
        return [transport_schema(value) for value in schema]
    return schema


def strict_schema_issues(schema: Any, path: str = "schema") -> list[str]:
    issues = []
    if isinstance(schema, dict):
        unsupported = TRANSPORT_ONLY_UNSUPPORTED & set(schema)
        if unsupported:
            issues.append(f"{path}: unsupported keywords remain: {sorted(unsupported)}")
        if schema.get("type") == "object":
            properties = schema.get("properties", {})
            if schema.get("additionalProperties") is not False:
                issues.append(f"{path}: additionalProperties must be false")
            if set(schema.get("required", [])) != set(properties):
                issues.append(f"{path}: all properties must be required")
        for key, value in schema.items():
            issues.extend(strict_schema_issues(value, f"{path}.{key}"))
    elif isinstance(schema, list):
        for index, value in enumerate(schema):
            issues.extend(strict_schema_issues(value, f"{path}[{index}]"))
    return issues


def conditions() -> list[dict[str, Any]]:
    return read_json(MANIFEST)["conditions"]


def render_prompt(row: dict[str, Any]) -> tuple[dict[str, Any], str]:
    bundle = BUNDLE / row["input_file"]
    prompt_path = BUNDLE / row["prompt_file"]
    schema_path = BUNDLE / row["schema_file"]
    for path, expected in ((bundle, row["input_sha256"]),
                           (prompt_path, row["prompt_sha256"]),
                           (schema_path, row["schema_sha256"])):
        if sha_file(path) != expected:
            raise ValueError(f"Frozen bundle hash mismatch: {path}")
    payload = read_json(bundle)
    prompt_template = prompt_path.read_text(encoding="utf-8")
    if prompt_template.count("{model_input_json}") != 1:
        raise ValueError(f"Expected one input placeholder in {prompt_path.name}")
    prompt = prompt_template.replace(
        "{model_input_json}", json.dumps(payload, ensure_ascii=False, indent=2)
    )
    # Match the archived Codex wrapper text; only the execution interface changes.
    sent = (
        "Complete this one evaluation item using only the text in this prompt. "
        "Do not use tools, files, web search, memory, or outside knowledge. "
        f"Return only a JSON object conforming to schema "
        f"{'comparative' if row['task'] == 'recognition' else 'judge'}.\n\n{prompt}"
    )
    return payload, sent


def check_judge(payload: dict[str, Any], model_input: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    errors = [e.message for e in Draft202012Validator(schema).iter_errors(payload)]
    if not isinstance(payload, dict):
        return errors or ["output is not an object"]
    if errors:
        return errors
    if payload.get("item_id") != model_input.get("item_id"):
        errors.append("item_id mismatch")
    evidence = [*model_input["initial_evidence"]]
    if model_input.get("added_evidence") is not None:
        evidence.append(model_input["added_evidence"])
    expected = [(item["bundle_position"], item["evidence_id"]) for item in evidence]
    passages = {(item["bundle_position"], item["evidence_id"]): item["passage_text"] for item in evidence}
    assessments = payload.get("per_evidence_assessments", [])
    actual = [(item.get("bundle_position"), item.get("evidence_id"))
              for item in assessments if isinstance(item, dict)]
    if actual != expected:
        errors.append("per-evidence assessments must match every input item in order")
    relations = []
    for i, item in enumerate(assessments):
        if not isinstance(item, dict):
            continue
        occurrence = (item.get("bundle_position"), item.get("evidence_id"))
        quote = item.get("evidence_quote")
        if not isinstance(quote, str) or quote not in passages.get(occurrence, ""):
            errors.append(f"assessment {i}: evidence_quote is not an exact source substring")
        relations.append(item.get("relation_to_claim"))
        for field in ("semantic_support_score", "warrant_strength_score", "confidence"):
            value = item.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 100:
                errors.append(f"assessment {i}: {field} must be an integer from 0 to 100")
    combined = payload.get("combined_assessment", {})
    for field in ("combined_support_score", "combined_conflict_score", "warrant_strength_score", "confidence"):
        value = combined.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 100:
            errors.append(f"combined_assessment.{field} must be an integer from 0 to 100")
    used, ignored = combined.get("used_bundle_positions", []), combined.get("ignored_bundle_positions", [])
    valid_positions = {item["bundle_position"] for item in evidence}
    if (not isinstance(used, list) or not isinstance(ignored, list)
            or len(used) != len(set(used)) or len(ignored) != len(set(ignored))
            or set(used) & set(ignored) or set(used) | set(ignored) != valid_positions):
        errors.append("used and ignored positions must uniquely partition the input")
    else:
        pos_to_id = {item["bundle_position"]: item["evidence_id"] for item in evidence}
        if combined.get("used_evidence_ids") != [pos_to_id[p] for p in used]:
            errors.append("used evidence IDs do not match used positions/order")
        if combined.get("ignored_evidence_ids") != [pos_to_id[p] for p in ignored]:
            errors.append("ignored evidence IDs do not match ignored positions/order")
    flags = combined.get("combination_flags", [])
    if isinstance(flags, list) and (len(flags) != len(set(flags)) or ("none" in flags and len(flags) > 1)):
        errors.append("combination flags must be unique; 'none' must stand alone")
    if combined.get("conflict_present") is not ("conflicts" in relations):
        errors.append("conflict_present disagrees with per-evidence relations")
    if combined.get("label") == "mixed_evidence" and not {"supports", "conflicts"} <= set(relations):
        errors.append("mixed_evidence requires support and conflict assessments")
    return errors


def check_recognition(payload: dict[str, Any], model_input: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    errors = [e.message for e in Draft202012Validator(schema).iter_errors(payload)]
    if not isinstance(payload, dict):
        return errors or ["output is not an object"]
    if errors:
        return errors
    if tuple(payload) != tuple(schema["required"]):
        errors.append("output fields are not in the frozen schema order")
    if payload.get("item_id") != model_input.get("item_id"):
        errors.append("item_id mismatch")
    if payload.get("target_relation") != model_input.get("target_relation"):
        errors.append("target_relation mismatch")
    updates = {"A": model_input["update_a"], "B": model_input["update_b"]}
    basis = payload.get("evidence_basis", [])
    for i, item in enumerate(basis):
        if not isinstance(item, dict):
            continue
        if tuple(item) != tuple(schema["properties"]["evidence_basis"]["items"]["required"]):
            errors.append(f"evidence_basis {i}: fields are not in frozen schema order")
        label = item.get("update_label")
        source = updates.get(label)
        if source is None or item.get("evidence_id") != source.get("evidence_id"):
            errors.append(f"evidence_basis {i}: update/evidence identity mismatch")
        elif not isinstance(item.get("evidence_quote"), str) or item["evidence_quote"] not in source.get("passage_text", ""):
            errors.append(f"evidence_basis {i}: quote is not an exact source substring")
    return errors


def offline_validator_self_test(rows: list[dict[str, Any]]) -> None:
    recognition_row = next(row for row in rows if row["task"] == "recognition")
    model_input, _ = render_prompt(recognition_row)
    source_update = model_input["update_a"]
    quote = source_update["passage_text"][:40]
    recognition_output = {
        "item_id": model_input["item_id"],
        "target_relation": model_input["target_relation"],
        "comparative_answer": recognition_row["expected_relation"],
        "confidence": 50,
        "metadata_basis": [],
        "evidence_basis": [{"update_label": "A", "evidence_id": source_update["evidence_id"],
                            "evidence_quote": quote}],
        "reason": "offline validator fixture",
    }
    schema = read_json(BUNDLE / recognition_row["schema_file"])
    assert not check_recognition(recognition_output, model_input, schema)
    recognition_output["evidence_basis"][0]["evidence_quote"] = "not a source quote"
    assert any("exact source substring" in error
               for error in check_recognition(recognition_output, model_input, schema))

    integration_row = next(row for row in rows if row["task"] == "integration" and row["role"] == "distinct")
    model_input, _ = render_prompt(integration_row)
    evidence = [*model_input["initial_evidence"], model_input["added_evidence"]]
    integration_output = {
        "item_id": model_input["item_id"],
        "per_evidence_assessments": [
            {"bundle_position": item["bundle_position"], "evidence_id": item["evidence_id"],
             "relation_to_claim": "supports", "semantic_support_score": 50,
             "warrant_strength_score": 50, "confidence": 50,
             "evidence_quote": item["passage_text"][:40], "reason": "offline validator fixture"}
            for item in evidence
        ],
        "combined_assessment": {
            "label": "supported", "combined_support_score": 50,
            "combined_conflict_score": 0, "warrant_strength_score": 50,
            "confidence": 50, "conflict_present": False,
            "used_evidence_ids": [item["evidence_id"] for item in evidence],
            "ignored_evidence_ids": [],
            "used_bundle_positions": [item["bundle_position"] for item in evidence],
            "ignored_bundle_positions": [], "combination_flags": ["none"],
            "reason": "offline validator fixture",
        },
    }
    schema = read_json(BUNDLE / integration_row["schema_file"])
    assert not check_judge(integration_output, model_input, schema)
    integration_output["per_evidence_assessments"][0]["evidence_quote"] = "not a source quote"
    assert any("exact source substring" in error
               for error in check_judge(integration_output, model_input, schema))


def expected_slots(efforts: tuple[str, ...]) -> list[tuple[dict[str, Any], str, int]]:
    return [(row, effort, rep) for effort in efforts for row in conditions()
            for rep in range(1, REPETITIONS + 1)]


def slot_id(row: dict[str, Any], effort: str, rep: int) -> str:
    return f"{effort}__{row['logical_id']}__r{rep:02d}"


def load_records() -> dict[str, dict[str, Any]]:
    if not RECORDS.exists():
        return {}
    found: dict[str, dict[str, Any]] = {}
    for line in RECORDS.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        key = str(row["slot_id"])
        if key in found:
            raise ValueError(f"Duplicate result slot: {key}")
        found[key] = row
    return found


def verify_bundle() -> None:
    manifest = read_json(MANIFEST)
    if manifest.get("model") != MODEL or manifest.get("planned_calls_total") != 300:
        raise ValueError("Unexpected frozen experiment identity/count")
    rows = conditions()
    if len(rows) != 30 or {row["family"] for row in rows} != set(manifest["families"]):
        raise ValueError("Expected exactly 30 inputs across the five frozen families")
    role_counts = {role: sum(row["role"] == role for row in rows)
                   for role in ("initial", "recognition", "repeat", "same", "distinct")}
    if role_counts != {"initial": 5, "recognition": 10, "repeat": 5, "same": 5, "distinct": 5}:
        raise ValueError(f"Unexpected input-role balance: {role_counts}")
    seen = set()
    for row in rows:
        if row["logical_id"] in seen:
            raise ValueError("Duplicate logical input")
        seen.add(row["logical_id"])
        model_input, sent_prompt = render_prompt(row)
        rendered_prompt = sent_prompt.split("\n\n", 1)[1]
        if sha_bytes(rendered_prompt.encode("utf-8")) != row.get("rendered_prompt_sha256"):
            raise ValueError(f"Rendered prompt differs from frozen E3 prompt: {row['logical_id']}")
        schema = read_json(BUNDLE / row["schema_file"])
        Draft202012Validator.check_schema(schema)
        transport = transport_schema(schema)
        issues = strict_schema_issues(transport)
        if issues:
            raise ValueError("Responses API strict-schema incompatibility: " + "; ".join(issues))
        if row["task"] == "integration":
            assert len(model_input["initial_evidence"]) >= 1
        else:
            assert row["role"] == "recognition"
        assert transport.get("type") == "object"
    for effort in EFFORTS:
        assert len(expected_slots((effort,))) == 150
    assert len(expected_slots(EFFORTS)) == 300
    offline_validator_self_test(rows)
    print("API_BUNDLE_VALID=PASS families=5 logical_inputs=30 calls_per_effort=150 total=300 model_calls=0")


def append_record(record: dict[str, Any]) -> None:
    RECORDS.parent.mkdir(parents=True, exist_ok=True)
    with RECORDS.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def request_body(row: dict[str, Any], effort: str, sent_prompt: str) -> dict[str, Any]:
    schema = read_json(BUNDLE / row["schema_file"])
    return {
        "model": MODEL,
        "input": sent_prompt,
        "reasoning": {"effort": effort},
        "text": {"format": {
            "type": "json_schema",
            "name": "comparative" if row["task"] == "recognition" else "judge",
            "strict": True,
            "schema": transport_schema(schema),
        }},
        "store": False,
    }


def extract_output(response: dict[str, Any]) -> tuple[str | None, str | None]:
    if response.get("status") != "completed":
        return None, f"response status is {response.get('status')!r}"
    parts = []
    for item in response.get("output", []):
        if item.get("type") != "message":
            continue
        for content in item.get("content", []):
            if content.get("type") == "refusal":
                return None, "model refusal"
            if content.get("type") == "output_text":
                parts.append(content.get("text", ""))
    if len(parts) != 1:
        return None, f"expected one output_text block, found {len(parts)}"
    return parts[0], None


def call_api(body: dict[str, Any]) -> tuple[int | None, dict[str, str], bytes | None, str | None]:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("OPENAI_API_KEY is not set; load it securely before --run")
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read(), None
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read(), None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return None, {}, None, f"{type(exc).__name__}: {exc}"


def run(efforts: tuple[str, ...], limit: int | None) -> None:
    if os.environ.get("ARR_DIRECT_API_RUN") != "YES":
        raise RuntimeError("Set ARR_DIRECT_API_RUN=YES only when ready to spend the planned API calls")
    RESULTS.mkdir(parents=True, exist_ok=True)
    lock = RESULTS / "RUNNING.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode("ascii"))
        os.close(fd)
    except FileExistsError as exc:
        raise RuntimeError("RUNNING.lock exists; confirm no runner is active before proceeding") from exc
    try:
        inflight = RESULTS / "inflight.json"
        if inflight.exists():
            raise RuntimeError("inflight.json exists; reconcile possible billed request before resuming")
        terminal = load_records()
        plan = [(r, e, n) for r, e, n in expected_slots(efforts)
                if slot_id(r, e, n) not in terminal]
        if limit is not None:
            plan = plan[:limit]
        print(f"PLANNED_PENDING={len(plan)} effort={','.join(efforts)}", flush=True)
        for index, (row, effort, rep) in enumerate(plan, 1):
            model_input, sent = render_prompt(row)
            body = request_body(row, effort, sent)
            request_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
            key = slot_id(row, effort, rep)
            raw_request = RESULTS / "requests" / f"{key}.json"
            raw_response = RESULTS / "responses" / f"{key}.json"
            envelope = {
                "method": "POST", "url": API_URL,
                "headers": {"Authorization": "Bearer [REDACTED]", "Content-Type": "application/json"},
                "body": body,
            }
            write_json(raw_request, envelope)
            write_json(RESULTS / "inflight.json", {
                "slot_id": key, "started_at_utc": utc_now(),
                "request_sha256": sha_bytes(request_bytes),
            })
            print(f"CALL_START {index}/{len(plan)} {key}", flush=True)
            started = time.perf_counter()
            status_code, headers, response_bytes, network_error = call_api(body)
            elapsed = round(time.perf_counter() - started, 3)
            record: dict[str, Any] = {
                "slot_id": key, "experiment_id": read_json(MANIFEST)["experiment_id"],
                "family": row["family"], "role": row["role"], "logical_id": row["logical_id"],
                "effort": effort, "repetition": rep, "requested_model": MODEL,
                "input_sha256": row["input_sha256"], "prompt_sha256": row["prompt_sha256"],
                "schema_sha256": row["schema_sha256"], "request_sha256": sha_bytes(request_bytes),
                "request_id": headers.get("x-request-id"), "http_status": status_code,
                "created_at_utc": utc_now(), "latency_seconds": elapsed,
                "temperature": "not sent", "seed": "not sent", "tools": "none supplied",
                "processing_ms_header": headers.get("openai-processing-ms"),
            }
            if network_error:
                record.update(status="error", error_category="network_or_timeout", error=network_error)
            else:
                raw_response.parent.mkdir(parents=True, exist_ok=True)
                raw_response.write_bytes(response_bytes or b"")
                try:
                    response = json.loads(response_bytes or b"{}")
                except json.JSONDecodeError as exc:
                    response = None
                    record.update(status="error" if (status_code or 0) >= 400 else "invalid",
                                  error_category="invalid_response_json", error=str(exc))
                if isinstance(response, dict) and response:
                    record.update(response_id=response.get("id"), response_model=response.get("model"),
                                  response_status=response.get("status"), usage=response.get("usage"),
                                  system_fingerprint=response.get("system_fingerprint"),
                                  service_tier=response.get("service_tier"))
                    if status_code is None or status_code >= 400 or response.get("error"):
                        record.update(status="error", error_category="api_error", error=response.get("error", response))
                    else:
                        output_text, output_error = extract_output(response)
                        if output_error:
                            record.update(status="invalid", error_category="missing_or_refused_output", error=output_error)
                        else:
                            try:
                                output = json.loads(output_text or "")
                                schema = read_json(BUNDLE / row["schema_file"])
                                errors = (check_recognition(output, model_input, schema)
                                          if row["task"] == "recognition"
                                          else check_judge(output, model_input, schema))
                                record.update(output=output, status="invalid" if errors else "valid",
                                              validation_errors=errors)
                            except (json.JSONDecodeError, TypeError, KeyError) as exc:
                                record.update(status="invalid", error_category="invalid_output_json", error=str(exc))
                elif response is not None and not record.get("status"):
                    record.update(status="error" if (status_code or 0) >= 400 else "invalid",
                                  error_category="empty_response_object", error="API returned an empty JSON object")
            append_record(record)
            (RESULTS / "inflight.json").unlink(missing_ok=True)
            print(f"CALL_END {key} status={record['status']} id={record.get('response_id', '')}", flush=True)
            if record["status"] == "error":
                print("RUN_STOPPED_AFTER_REQUEST_ERROR=inspect saved slot before continuing", flush=True)
                break
            time.sleep(0.1)
        summarize()
    finally:
        lock.unlink(missing_ok=True)


def summarize() -> None:
    records = load_records()
    rows = []
    specs = conditions()
    for effort in EFFORTS:
        for spec in specs:
            selected = [records.get(slot_id(spec, effort, rep)) for rep in range(1, REPETITIONS + 1)]
            valid = [item for item in selected if item and item.get("status") == "valid"]
            role = spec["role"]
            metric_name = ("correct_recognition" if role == "recognition" else
                           "false_independent_flag" if role == "same" else
                           "independent_flag_and_added_evidence_used" if role == "distinct" else "")
            numerator = ""
            if role == "recognition":
                numerator = sum(x.get("comparative_answer") == spec["expected_relation"] for r in valid for x in [r["output"]])
            elif role == "same":
                numerator = sum("independent_corroboration" in r["output"]["combined_assessment"]["combination_flags"] for r in valid)
            elif role == "distinct":
                input_payload = read_json(BUNDLE / spec["input_file"])
                added_id = input_payload["added_evidence"]["evidence_id"]
                numerator = sum("independent_corroboration" in r["output"]["combined_assessment"]["combination_flags"]
                                and added_id in r["output"]["combined_assessment"]["used_evidence_ids"] for r in valid)
            counts = {state: sum(bool(r and r.get("status") == state) for r in selected)
                      for state in ("valid", "invalid", "error")}
            rows.append({"effort": effort, "family": spec["family"], "role": role,
                         "logical_id": spec["logical_id"], "metric": metric_name,
                         "metric_count": numerator, "valid": counts["valid"],
                         "invalid": counts["invalid"], "error": counts["error"], "planned": REPETITIONS})
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tally = {state: sum(r.get("status") == state for r in records.values())
             for state in ("valid", "invalid", "error")}
    write_json(RESULTS / "progress.json", {
        "planned_total": 300, "planned_by_effort": {e: 150 for e in EFFORTS},
        "recorded_slots": len(records), "status_counts": tally,
        "remaining_slots": 300 - len(records), "updated_at_utc": utc_now(),
    })
    print(f"API_PROGRESS recorded={len(records)}/300 statuses={tally}", flush=True)


def check_access() -> None:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("OPENAI_API_KEY is not set")
    req = urllib.request.Request(
        f"https://api.openai.com/v1/models/{MODEL}",
        headers={"Authorization": f"Bearer {key}"}, method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read())
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Model access check failed: HTTP {exc.code}; body omitted") from exc
    if data.get("id") != MODEL:
        raise RuntimeError(f"Unexpected model response: {data.get('id')!r}")
    print(f"API_ACCESS_CONFIRMED={data['id']} (GET only; no inference call)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freeze-from-e3", action="store_true")
    mode.add_argument("--validate-only", action="store_true")
    mode.add_argument("--check-access", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--summarize", action="store_true")
    parser.add_argument("--effort", choices=("medium", "high", "both"), default="medium")
    parser.add_argument("--limit", type=int, help="Run the first N pending planned slots (use 1 as in-plan smoke)")
    args = parser.parse_args()
    if args.freeze_from_e3:
        freeze_from_e3()
        return
    if not MANIFEST.is_file():
        raise FileNotFoundError("Bundle not frozen; run --freeze-from-e3 once")
    if args.validate_only:
        verify_bundle()
        return
    if args.check_access:
        verify_bundle()
        check_access()
        return
    if args.summarize:
        verify_bundle()
        summarize()
        return
    verify_bundle()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    efforts = EFFORTS if args.effort == "both" else (args.effort,)
    run(efforts, args.limit)


if __name__ == "__main__":
    main()
