"""Frozen 150-call, five-family GPT-5.6 Luna high-effort replication."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CORPUS = next(parent for parent in HERE.parents if (parent / "families").is_dir())
RUNNERS = CORPUS / "experiments" / "gpt_model_runners"
sys.path.insert(0, str(RUNNERS))
from epistemic_multi_evidence_schemas import EPISTEMIC_MULTI_EVIDENCE_JUDGE_SCHEMAS  # noqa: E402
from providers.base import ModelResponseError  # noqa: E402
from providers.codex_cli_client import CodexCLIJSONClient  # noqa: E402
from run_comparative_recognition import render_prompt as render_recognition, validate_comparative_output  # noqa: E402
from run_verifier import render_prompt as render_verifier, validate_judge_output_for_update  # noqa: E402

SOURCE_CSV = HERE.parent / "prepared_experiment_manifest.csv"
MANIFEST = HERE / "manifest.json"; RESULTS = HERE / "results"
PREDICTIONS = RESULTS / "predictions.jsonl"; ERRORS = RESULTS / "errors.jsonl"; SUMMARY = RESULTS / "SUMMARY.csv"
MODEL = {"provider": "codex_cli", "executable": "codex", "model": "gpt-5.6-luna", "reasoning_effort": "high", "timeout_seconds": 600, "retries_per_repetition": 1}


def digest(path: Path) -> str: return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict): raise ValueError(f"Expected JSON object: {path}")
    return value
def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [] if not path.exists() else [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
def append(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle: handle.write(json.dumps(row, ensure_ascii=False) + "\n")
def resolve(value: str) -> Path: return CORPUS / Path(value.replace("\\", "/"))


def omitted_evidence_fields(spec: dict[str, Any]) -> frozenset[str]:
    """Read the original frozen config rather than guessing its input ablation."""
    config = load(resolve(spec["config_path"]))
    ablation = config.get("input_ablation") or {}
    values = ablation.get("omitted_evidence_fields", [])
    if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
        raise ValueError(f"Invalid input_ablation in {spec['config_path']}")
    return frozenset(values)


def build() -> dict[str, Any]:
    with SOURCE_CSV.open(encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["experiment"] == "E3_high"]
    if len(rows) != 30 or sum(int(row["repetitions"]) for row in rows) != 150: raise ValueError("Expected exactly 30 E3 logical inputs / 150 calls")
    manifest = {"experiment_id": "arr_rebuttal_e3_gpt56_luna_high_five_provenance_v1", "source_csv": str(SOURCE_CSV.relative_to(CORPUS)), "source_csv_sha256": digest(SOURCE_CSV), "model": MODEL, "planned_calls": 150, "repetitions_per_input": 5, "conditions": rows, "scope": "Five pure-provenance families only: CF-P1, CF-P2, CF-P3, P5R, P6R."}
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8"); return manifest


def validate(manifest: dict[str, Any]) -> None:
    rows = manifest.get("conditions", [])
    if manifest.get("model") != MODEL or manifest.get("planned_calls") != 150 or len(rows) != 30: raise ValueError("Wrong frozen E3 run identity or counts")
    if manifest.get("source_csv_sha256") != digest(SOURCE_CSV): raise ValueError("Prepared manifest changed after E3 freeze")
    ids: set[str] = set()
    for row in rows:
        key = row["logical_id"]
        if key in ids: raise ValueError(f"Duplicate logical ID: {key}")
        ids.add(key)
        input_path, prompt_path, schema_path = resolve(row["input_path"]), resolve(row["original_prompt"]), resolve(row["original_schema"])
        if digest(input_path) != row["input_sha256"] or digest(prompt_path) != row["original_prompt_sha256"] or digest(schema_path) != row["original_schema_sha256"]: raise ValueError(f"Frozen hash mismatch: {key}")
        payload = load(input_path)
        if payload.get("item_id") != row["item_id"] or prompt_path.read_text(encoding="utf-8").count("{model_input_json}") != 1: raise ValueError(f"Invalid frozen task: {key}")


def terminal() -> set[tuple[str, int]]:
    found: set[tuple[str, int]] = set()
    for row in [*read_jsonl(PREDICTIONS), *read_jsonl(ERRORS)]:
        # Retain, but do not count, the one rejected pre-response schema setup
        # record. It contains no generated model output and predates the fix.
        if "Invalid schema for response_format" in str(row.get("error_message", "")):
            continue
        key = (str(row.get("logical_id")), int(row.get("repetition", 0)))
        if key in found: raise ValueError(f"Duplicate terminal slot: {key}")
        found.add(key)
    return found


def score(manifest: dict[str, Any]) -> None:
    predictions = read_jsonl(PREDICTIONS)
    errors = [row for row in read_jsonl(ERRORS) if "Invalid schema for response_format" not in str(row.get("error_message", ""))]
    output = []
    for spec in manifest["conditions"]:
        selected = [row for row in predictions if row.get("logical_id") == spec["logical_id"]]; failed = [row for row in errors if row.get("logical_id") == spec["logical_id"]]
        if spec["role"] == "recognition": metric = sum(row.get("comparative_answer") == spec["expected_relation"] for row in selected); name = "correct_recognition"
        elif spec["role"] == "same": metric = sum("independent_corroboration" in row.get("combined_assessment", {}).get("combination_flags", []) for row in selected); name = "false_independent_flag"
        elif spec["role"] == "distinct":
            payload = load(resolve(spec["input_path"])); added = payload["added_evidence"]["evidence_id"]
            metric = sum("independent_corroboration" in row.get("combined_assessment", {}).get("combination_flags", []) and added in row.get("combined_assessment", {}).get("used_evidence_ids", []) for row in selected); name = "independent_flag_and_added_evidence_used"
        else: metric = ""; name = ""
        output.append({"family": spec["family"], "role": spec["role"], "logical_id": spec["logical_id"], "valid": len(selected), "invalid_or_error": len(failed), "planned": 5, "metric_name": name, "metric_count": metric})
    RESULTS.mkdir(parents=True, exist_ok=True)
    with SUMMARY.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(output[0])); writer.writeheader(); writer.writerows(output)


def execute(manifest: dict[str, Any], smoke: bool) -> None:
    pending = [(spec, rep) for spec in manifest["conditions"] for rep in range(1, 6) if (spec["logical_id"], rep) not in terminal()]
    if smoke: pending = pending[:1]
    if not pending: print("E3_HIGH_PENDING_CALLS=0"); return
    client = CodexCLIJSONClient(MODEL, CORPUS)
    for index, (spec, repetition) in enumerate(pending, 1):
        payload = load(resolve(spec["input_path"])); prompt_text = resolve(spec["original_prompt"]).read_text(encoding="utf-8")
        recognition = spec["role"] == "recognition"; omissions = omitted_evidence_fields(spec)
        rendered = render_recognition(prompt_text, payload, omitted_evidence_fields=omissions) if recognition else render_verifier(prompt_text, payload)
        schema_path = resolve(spec["original_schema"])
        # Codex strict JSON mode rejects uniqueItems; use the established sanitized
        # judge schema while retaining the original schema hash in every record.
        schema = load(schema_path) if recognition else EPISTEMIC_MULTI_EVIDENCE_JUDGE_SCHEMAS["epistemic_multi_evidence_judge_openai_v1"]
        base = {"experiment_id": manifest["experiment_id"], "logical_id": spec["logical_id"], "family": spec["family"], "role": spec["role"], "execution_item_id": spec["item_id"], "input_sha256": spec["input_sha256"], "prompt_sha256": spec["original_prompt_sha256"], "schema_sha256": spec["original_schema_sha256"], "repetition": repetition, "created_at_utc": datetime.now(timezone.utc).isoformat()}
        print(f"E3_HIGH_CALL {index}/{len(pending)} {spec['logical_id']} rep={repetition}", flush=True)
        try:
            response, metadata = client.json(rendered, schema=schema, schema_name="comparative" if recognition else "judge", retries=1)
            problems = validate_comparative_output(response, payload) if recognition else validate_judge_output_for_update(response, payload, omitted_evidence_fields=omitted_evidence_fields(spec))
            if problems: append(ERRORS, {**base, **metadata, "response_status": "invalid", "error_category": "output_validation", "error_message": "; ".join(problems)}); status = "INVALID"
            else: append(PREDICTIONS, {**base, **response, **metadata, "response_status": "ok"}); status = "OK"
        except ModelResponseError as exc:
            append(ERRORS, {**base, **exc.metadata, "response_status": "error", "error_category": exc.category, "error_message": str(exc)}); status = "ERROR"
            if smoke: raise
        print(f"E3_HIGH_{status} {spec['logical_id']} rep={repetition}", flush=True)
    score(manifest)


def main() -> None:
    parser = argparse.ArgumentParser(); parser.add_argument("--build", action="store_true"); parser.add_argument("--validate-only", action="store_true"); parser.add_argument("--smoke", action="store_true"); parser.add_argument("--run", action="store_true"); parser.add_argument("--score-only", action="store_true"); args = parser.parse_args()
    if sum((args.validate_only, args.smoke, args.run, args.score_only)) != 1: parser.error("Choose exactly one run mode")
    manifest = build() if args.build or not MANIFEST.exists() else load(MANIFEST); validate(manifest)
    print("E3_HIGH_BUNDLE_VALID=PASS logical_inputs=30 planned_calls=150 model_calls=0")
    if args.validate_only: return
    if args.score_only: score(manifest); print("E3_HIGH_SCORE_REFRESH=PASS model_calls=0"); return
    execute(manifest, args.smoke)


if __name__ == "__main__": main()
