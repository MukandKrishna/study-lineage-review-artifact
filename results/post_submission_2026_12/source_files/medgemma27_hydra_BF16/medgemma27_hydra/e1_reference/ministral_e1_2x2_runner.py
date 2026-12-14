"""Kaggle runner for the frozen E1 Ministral-3-8B 2x2 study-lineage ablation.

Run --validate-only first, then one --smoke call, then --run for the remaining
79 slots. The frozen E1 inputs are read only; all outputs go to /kaggle/working.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import time
import importlib.metadata
import platform
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parent
BUNDLE = ROOT / "bundle"
SOURCE_MANIFEST = BUNDLE / "e1_source_manifest.json"
MINISTRAL_MANIFEST = BUNDLE / "ministral_e1_manifest.json"
SCHEMA_PATH = BUNDLE / "schemas" / "epistemic_multi_evidence_judge_v1.schema.json"
RESULTS = Path("/kaggle/working/e1_ministral3_8b_results")
RESULT_ZIP = RESULTS.with_suffix(".zip")
SMOKE_RECORD = RESULTS / "smoke_record.json"
PREDICTIONS = RESULTS / "predictions.jsonl"
ERRORS = RESULTS / "errors.jsonl"
SUMMARY = RESULTS / "SUMMARY.csv"
RUN_MANIFEST = RESULTS / "run_manifest.json"
MODEL = {'model_id': 'mistralai/Ministral-3-8B-Instruct-2512-BF16', 'model_revision': 'f6fae9795746f63c9be8344932f01275f3c63734', 'dtype': 'float16', 'quantisation': 'none', 'do_sample': False, 'max_new_tokens': 2048, 'device_map': 'balanced', 'max_memory': {'0': '12GiB', '1': '12GiB'}}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def relative_path(value: str) -> Path:
    return ROOT / Path(value.replace("\\", "/"))


def evidence_items(payload: dict[str, Any]) -> list[dict[str, Any]]:
    added = payload.get("added_evidence")
    return [*payload["initial_evidence"], *([] if added is None else [added])]


def validate_bundle() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    source = load(SOURCE_MANIFEST)
    ministral = load(MINISTRAL_MANIFEST)
    schema = load(SCHEMA_PATH)
    if ministral.get("experiment_id") != "arr_rebuttal_e1_study_id_x_grouping_instruction_ministral3_8b_v1":
        raise ValueError("Wrong Ministral E1 experiment identity")
    if ministral.get("planned_calls") != 80 or ministral.get("repetitions_per_input") != 5:
        raise ValueError("Ministral E1 must contain exactly 80 calls with five repetitions")
    if ministral.get("source_manifest_sha256") != sha256(SOURCE_MANIFEST):
        raise ValueError("Frozen source E1 manifest hash mismatch")
    if ministral.get("response_schema_sha256") != sha256(SCHEMA_PATH):
        raise ValueError("Response schema hash mismatch")
    if ministral.get("model") != MODEL:
        raise ValueError("Pinned Ministral configuration mismatch")
    conditions = source.get("conditions")
    if not isinstance(conditions, list) or len(conditions) != 16 or source.get("planned_calls") != 80:
        raise ValueError("Source E1 must contain 16 logical inputs and 80 planned calls")
    seen: set[str] = set()
    for row in conditions:
        logical_id = row.get("logical_id")
        if not isinstance(logical_id, str) or logical_id in seen:
            raise ValueError(f"Duplicate or invalid logical ID: {logical_id}")
        seen.add(logical_id)
        input_path = relative_path(str(row["input_path"]))
        prompt_path = relative_path(str(row["prompt_path"]))
        if sha256(input_path) != row["input_sha256"] or sha256(prompt_path) != row["prompt_sha256"]:
            raise ValueError(f"Frozen input or prompt hash mismatch: {logical_id}")
        payload = load(input_path)
        if payload.get("item_id") != row["item_id"] or prompt_path.read_text(encoding="utf-8").count("{model_input_json}") != 1:
            raise ValueError(f"Invalid payload or prompt placeholder: {logical_id}")
        expected_present = not bool(row["mask_structured_study_ids"])
        if any((field in item) != expected_present for item in evidence_items(payload) for field in ("trial_id", "source_group_id")):
            raise ValueError(f"Incorrect structured-ID visibility: {logical_id}")
    return source, ministral, schema


def format_prompt(prompt: str, payload: dict[str, Any], schema: dict[str, Any]) -> str:
    rendered = prompt.replace("{model_input_json}", json.dumps(payload, indent=2, ensure_ascii=False))
    return rendered.rstrip() + "\n\nFORMAT CONTRACT (provider adapter; scientific content unchanged):\nReturn one JSON object only. It must validate against this JSON Schema:\n" + json.dumps(schema, separators=(",", ":"))


def text_sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def strip_outer_fence(text: str) -> tuple[str, str | None]:
    # Remove Ministral's terminal marker and one outer JSON fence.
    value = text.strip()
    had_end_token = value.endswith("</s>")
    if had_end_token:
        value = value[:-len("</s>")].rstrip()
    match = re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```", value, flags=re.IGNORECASE)
    if match:
        return (
            match.group(1),
            "ministral_end_of_sequence_suffix+outer_json_fence"
            if had_end_token else "outer_json_fence",
        )
    return (value, "ministral_end_of_sequence_suffix" if had_end_token else None)

def validate_output(value: Any, payload: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    errors = [f"schema: {item.message}" for item in Draft202012Validator(schema).iter_errors(value)]
    if errors: return errors
    if not isinstance(value, dict):
        return errors + ["output is not an object"]
    if value.get("item_id") != payload.get("item_id"):
        errors.append("item_id mismatch")
    expected = [(item["bundle_position"], item["evidence_id"]) for item in evidence_items(payload)]
    passages = {(item["bundle_position"], item["evidence_id"]): item["passage_text"] for item in evidence_items(payload)}
    assessments = value.get("per_evidence_assessments")
    actual = [] if not isinstance(assessments, list) else [(item.get("bundle_position"), item.get("evidence_id")) for item in assessments if isinstance(item, dict)]
    if actual != expected:
        errors.append("per_evidence_assessments order or coverage mismatch")
    for assessment in assessments if isinstance(assessments, list) else []:
        if not isinstance(assessment, dict):
            continue
        key = (assessment.get("bundle_position"), assessment.get("evidence_id"))
        quote = assessment.get("evidence_quote")
        if key not in passages or not isinstance(quote, str) or quote not in passages[key]:
            errors.append("per_evidence_assessments evidence_quote is not an exact passage substring")
    combined = value.get("combined_assessment")
    if not isinstance(combined, dict):
        return errors + ["combined_assessment is not an object"]
    positions = [item["bundle_position"] for item in evidence_items(payload)]
    ids = [item["evidence_id"] for item in evidence_items(payload)]
    used_positions = combined.get("used_bundle_positions")
    ignored_positions = combined.get("ignored_bundle_positions")
    if not isinstance(used_positions, list) or not isinstance(ignored_positions, list) or set(used_positions) & set(ignored_positions) or set(used_positions) | set(ignored_positions) != set(positions):
        errors.append("used and ignored bundle positions must partition the input bundle")
    else:
        position_to_id = dict(zip(positions, ids))
        if combined.get("used_evidence_ids") != [position_to_id[item] for item in used_positions] or combined.get("ignored_evidence_ids") != [position_to_id[item] for item in ignored_positions]:
            errors.append("evidence IDs must match bundle positions in the same order")
    return errors


def load_ministral():
    model = MODEL
    import torch
    from transformers import Mistral3ForConditionalGeneration, MistralCommonBackend
    if not torch.cuda.is_available() or torch.cuda.device_count() < 2:
        raise RuntimeError("Kaggle GPU T4 x2 is required for this Ministral run.")
    # Keep the unquantized model inside the 12 GiB allocation on each T4 GPU.
    token = hf_token()
    tokenizer = MistralCommonBackend.from_pretrained(
        model["model_id"], revision=model["model_revision"], token=token,
    )
    llm = Mistral3ForConditionalGeneration.from_pretrained(
        model["model_id"], revision=model["model_revision"], token=token,
        dtype=torch.float16, device_map="balanced", max_memory={0: "12GiB", 1: "12GiB"},
        low_cpu_mem_usage=True,
    )
    llm.eval()
    require_dual_t4_sharding(llm)
    return tokenizer, llm


## Generate one response with the saved decoding settings.
def generate(tokenizer: Any, llm: Any, prompt: str) -> str:
    model = MODEL
    # Use Ministral's text chat template before generation.
    import torch
    encoded = tokenizer.apply_chat_template(
        [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
        add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors="pt",
    )
    if "attention_mask" not in encoded:
        # Add an explicit mask when the runtime did not return one.
        encoded["attention_mask"] = torch.ones_like(encoded["input_ids"])
    input_device = llm.get_input_embeddings().weight.device
    encoded = {key: value.to(input_device) if hasattr(value, "to") else value for key, value in encoded.items()}
    input_length = encoded["input_ids"].shape[-1]
    for device in (0, 1):
        # Finish earlier GPU work before timing this generation.
        torch.cuda.synchronize(device)
    with torch.inference_mode():
        generated = llm.generate(
            **encoded, max_new_tokens=model["max_new_tokens"], do_sample=False,
            use_cache=True,
        )
    for device in (0, 1):
        # Wait for both model shards before decoding the output.
        torch.cuda.synchronize(device)
    return tokenizer.decode(generated[0, input_length:])


## Stop before a prompt exceeds the model context limit.
def assert_context_fits(tokenizer: Any, llm: Any, prompts: list[str], model: dict[str, Any]) -> None:
    # Measure the tokenized chat prompt, not only the plain prompt text.
    def input_length(prompt: str) -> int:
        encoded = tokenizer.apply_chat_template(
            [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
            add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors="pt",
        )
        return int(encoded["input_ids"].shape[-1])

    longest = max(input_length(prompt) for prompt in prompts)
    limit = int(
        getattr(llm.config, "max_position_embeddings", 0)
        or getattr(getattr(llm.config, "text_config", None), "max_position_embeddings", 0)
        or 0
    )
    if not limit:
        raise RuntimeError("Could not determine Ministral context limit.")
    if longest + model["max_new_tokens"] > limit:
        raise RuntimeError(f"provider-format prompt exceeds context: input={longest} output={model['max_new_tokens']} limit={limit}")
    print(f"FORMAT_ADAPTER_CONTEXT=PASS longest_input_tokens={longest} context_limit={limit}")

def hf_token() -> str:
    # Read the private model token from Kaggle Secrets when it is not an environment variable.
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN")
    if token:
        return token
    try:
        from kaggle_secrets import UserSecretsClient
        token = UserSecretsClient().get_secret("HF_TOKEN")
    except Exception:
        token = None
    if not token or not token.strip():
        raise RuntimeError("HF_TOKEN is required. Add it in Kaggle Secrets and enable it for this notebook.")
    return token


def require_dual_t4_sharding(llm: Any) -> None:
    # Reject CPU spill, quantization, or one-GPU loading before any clinical call.
    device_map = getattr(llm, "hf_device_map", None)
    if not device_map:
        raise RuntimeError("Expected a two-GPU hf_device_map.")
    values = list(device_map.values())
    if any(str(value) in {"cpu", "disk"} for value in values):
        raise RuntimeError(f"Model spilled to CPU/disk: {device_map}")
    gpu0 = any(value in {0, "0", "cuda:0"} for value in values)
    gpu1 = any(value in {1, "1", "cuda:1"} for value in values)
    if not (gpu0 and gpu1):
        raise RuntimeError(f"Model did not shard across both T4 GPUs: {device_map}")
    if getattr(llm, "is_quantized", False):
        raise RuntimeError("Model unexpectedly reports is_quantized=True.")
    print("DUAL_T4_UNQUANTIZED_LOAD=PASS")



def terminal_slots() -> set[tuple[str, int]]:
    slots: set[tuple[str, int]] = set()
    for row in [*read_jsonl(PREDICTIONS), *read_jsonl(ERRORS)]:
        key = (str(row.get("logical_id")), int(row.get("repetition", 0)))
        if key in slots:
            raise ValueError(f"Duplicate terminal slot: {key}")
        slots.add(key)
    return slots


def score(source: dict[str, Any]) -> None:
    predictions, errors = read_jsonl(PREDICTIONS), read_jsonl(ERRORS)
    rows = []
    for spec in source["conditions"]:
        selected = [row for row in predictions if row.get("logical_id") == spec["logical_id"]]
        failed = [row for row in errors if row.get("logical_id") == spec["logical_id"]]
        flags = [row["combined_assessment"]["combination_flags"] for row in selected]
        used = [row["combined_assessment"]["used_evidence_ids"] for row in selected]
        rows.append({"condition": spec["condition"], "family": spec["family"], "update_type": spec["update_type"], "valid": len(selected), "invalid_or_error": len(failed), "planned": 5, "false_independent_flag": sum("independent_corroboration" in flag for flag in flags) if spec["update_type"] == "same_trial" else "", "independent_flag_and_added_evidence_used": sum("independent_corroboration" in flag and spec["added_evidence_id"] in evidence for flag, evidence in zip(flags, used)) if spec["update_type"] == "independent" else ""})
    with SUMMARY.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)


def checkpoint(source: dict[str, Any], ministral: dict[str, Any]) -> None:
    predictions, errors, terminal = read_jsonl(PREDICTIONS), read_jsonl(ERRORS), terminal_slots()
    RUN_MANIFEST.write_text(json.dumps({"experiment_id": ministral["experiment_id"], "model": MODEL, "source_manifest_sha256": ministral["source_manifest_sha256"], "response_schema_sha256": ministral["response_schema_sha256"], "provider_adapter": ministral["provider_adapter"], "planned_calls": 80, "completed_calls": len(terminal), "valid_predictions": len(predictions), "invalid_or_error_records": len(errors), "run_status": "complete" if len(terminal) == 80 else "partial"}, indent=2) + "\n", encoding="utf-8")
    score(source)
    with zipfile.ZipFile(RESULT_ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in RESULTS.iterdir():
            if path.is_file() and path != RESULT_ZIP:
                archive.write(path, path.name)


def run(source: dict[str, Any], ministral: dict[str, Any], schema: dict[str, Any], *, smoke: bool) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True); PREDICTIONS.touch(exist_ok=True); ERRORS.touch(exist_ok=True)
    done = terminal_slots()
    by_id = {x["logical_id"]: x for x in source["conditions"]}
    for row in [*read_jsonl(PREDICTIONS), *read_jsonl(ERRORS)]:
        spec = by_id.get(row.get("logical_id"))
        if spec is None or row.get("repetition") not in range(1,6) or row.get("experiment_id") != ministral["experiment_id"] or row.get("model_id") != MODEL["model_id"] or row.get("model_revision") != MODEL["model_revision"] or row.get("input_sha256") != spec["input_sha256"] or row.get("prompt_sha256") != spec["prompt_sha256"]:
            raise RuntimeError("Existing terminal record does not match the frozen run; preserve it and investigate before resuming.")
    if smoke and done:
        if SMOKE_RECORD.exists() and load(SMOKE_RECORD).get("status") == "pass":
            print("E1_MINISTRAL_SMOKE_ALREADY_PASSED"); return
        raise RuntimeError("A smoke slot is already recorded. Do not silently retry a failed or interrupted clinical smoke; inspect saved records first.")
    pending = [(row, rep) for row in source["conditions"] for rep in range(1, 6) if (row["logical_id"], rep) not in done]
    if smoke: pending = pending[:1]
    if not pending:
        checkpoint(source, ministral)
        print("E1_MINISTRAL_PENDING_CALLS=0"); return
    tokenizer, llm = load_ministral()
    assert_context_fits(tokenizer, llm, [format_prompt(relative_path(x["prompt_path"]).read_text(encoding="utf-8"), load(relative_path(x["input_path"])), schema) for x in source["conditions"]], MODEL)
    import torch
    runtime = {"python": platform.python_version(), "packages": {name: importlib.metadata.version(name) for name in ("torch", "transformers", "accelerate", "mistral-common", "jsonschema", "safetensors")}, "gpu_names": [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())], "device_map": {str(k): str(v) for k,v in llm.hf_device_map.items()}, "cuda": torch.version.cuda, "model_dtype": str(llm.dtype)}
    with (RESULTS / "runtime_history.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(runtime) + "\n")
    for index, (spec, repetition) in enumerate(pending, 1):
        payload = load(relative_path(spec["input_path"]))
        prompt = format_prompt(relative_path(spec["prompt_path"]).read_text(encoding="utf-8"), payload, schema)
        base = {"experiment_id": ministral["experiment_id"], "source_e1_manifest_sha256": ministral["source_manifest_sha256"], "logical_id": spec["logical_id"], "family": spec["family"], "update_type": spec["update_type"], "condition": spec["condition"], "execution_item_id": spec["item_id"], "input_sha256": spec["input_sha256"], "prompt_sha256": spec["prompt_sha256"], "adapted_request_sha256": text_sha256(prompt), "provider_format_adapter": ministral["provider_adapter"], "model_id": MODEL["model_id"], "model_revision": MODEL["model_revision"], "repetition": repetition, "created_at_utc": datetime.now(timezone.utc).isoformat()}
        started = time.time()
        raw = None
        try:
            raw = generate(tokenizer, llm, prompt); text, cleanup = strip_outer_fence(raw); parsed = json.loads(text)
            errors = validate_output(parsed, payload, schema)
            if errors:
                append_jsonl(ERRORS, {**base, "response_status": "invalid", "error_category": "output_validation", "error_message": "; ".join(errors), "raw_output": raw, "invalid_payload": parsed, "canonicalization_applied": cleanup, "elapsed_seconds": round(time.time()-started, 3)}); status = "invalid"
            else:
                append_jsonl(PREDICTIONS, {**base, "response_status": "ok", **parsed, "raw_output": raw, "canonicalization_applied": cleanup, "elapsed_seconds": round(time.time()-started, 3)}); status = "ok"
        except Exception as exc:
            append_jsonl(ERRORS, {**base, "response_status": "error", "error_category": type(exc).__name__, "error_message": str(exc), "raw_output": raw, "elapsed_seconds": round(time.time()-started, 3)}); status = "error"
        print(f"E1_MINISTRAL_CALL {index}/{len(pending)} {spec['logical_id']} rep={repetition} status={status}", flush=True)
        checkpoint(source, ministral)
    checkpoint(source, ministral)
    if smoke:
        smoke_key = (pending[0][0]["logical_id"], pending[0][1])
        valid_keys = {(row.get("logical_id"), row.get("repetition")) for row in read_jsonl(PREDICTIONS)}
        if smoke_key not in valid_keys:
            raise RuntimeError("E1_MINISTRAL_SMOKE=FAIL: the smoke output did not pass validation")
        SMOKE_RECORD.write_text(json.dumps({"status": "pass", "model": MODEL, "source_manifest_sha256": ministral["source_manifest_sha256"], "logical_id": smoke_key[0], "repetition": smoke_key[1]}, indent=2) + "\n", encoding="utf-8")
        checkpoint(source, ministral)
        print("E1_MINISTRAL_SMOKE=PASS model_calls=1")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--validate-only", action="store_true"); parser.add_argument("--smoke", action="store_true"); parser.add_argument("--run", action="store_true"); parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()
    if sum((args.validate_only, args.smoke, args.run, args.score_only)) != 1: parser.error("Choose one mode")
    source, ministral, schema = validate_bundle()
    print("E1_MINISTRAL_BUNDLE_VALID=PASS logical_inputs=16 planned_calls=80 model_calls=0")
    if args.validate_only: return
    if args.score_only: RESULTS.mkdir(parents=True, exist_ok=True); checkpoint(source, ministral); print("E1_MINISTRAL_SCORE_REFRESH=PASS model_calls=0"); return
    if args.smoke:
        if os.environ.get("ARR_E1_MINISTRAL_SMOKE") != "YES": raise RuntimeError("Set ARR_E1_MINISTRAL_SMOKE=YES to make the one-call smoke")
        run(source, ministral, schema, smoke=True); return
    if os.environ.get("ARR_E1_MINISTRAL_RUN") != "YES": raise RuntimeError("Set ARR_E1_MINISTRAL_RUN=YES to make the remaining calls")
    if not SMOKE_RECORD.exists(): raise RuntimeError("Run and validate --smoke first")
    marker = load(SMOKE_RECORD)
    if marker.get("status") != "pass" or marker.get("model") != MODEL or marker.get("source_manifest_sha256") != ministral["source_manifest_sha256"] or (marker.get("logical_id"), marker.get("repetition")) not in {(x.get("logical_id"), x.get("repetition")) for x in read_jsonl(PREDICTIONS)}:
        raise RuntimeError("Smoke record does not match a valid frozen prediction")
    run(source, ministral, schema, smoke=False)


if __name__ == "__main__":
    main()
