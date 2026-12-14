"""Build, validate, and run the reviewer-requested E1 2x2 ablation.

The source corpus is read-only for this experiment. Derived inputs, prompts,
manifest, raw responses, and summaries are all written beside this file.
Run from the corpus root, for example:
  python results/arr_reviewer_preparation_2026_11_29/e1_gpt56_luna_2x2/run_e1_gpt56_luna.py --build --validate-only
  python results/arr_reviewer_preparation_2026_11_29/e1_gpt56_luna_2x2/run_e1_gpt56_luna.py --smoke
  python results/arr_reviewer_preparation_2026_11_29/e1_gpt56_luna_2x2/run_e1_gpt56_luna.py --run
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
CORPUS = next(parent for parent in HERE.parents if (parent / "families").is_dir())
RUNNER_DIR = CORPUS / "experiments" / "gpt_model_runners"
sys.path.insert(0, str(RUNNER_DIR))

from epistemic_multi_evidence_schemas import EPISTEMIC_MULTI_EVIDENCE_JUDGE_SCHEMAS  # noqa: E402
from epistemic_update_prompt_contract import validate_update_input  # noqa: E402
from providers.codex_cli_client import CodexCLIJSONClient  # noqa: E402
from providers.base import ModelResponseError  # noqa: E402
from run_verifier import validate_judge_output_for_update  # noqa: E402


BUNDLE = HERE / "bundle"
INPUTS = BUNDLE / "inputs"
PROMPTS = BUNDLE / "prompts"
RESULTS = HERE / "results"
MANIFEST_PATH = BUNDLE / "manifest.json"
PREDICTIONS = RESULTS / "predictions.jsonl"
ERRORS = RESULTS / "errors.jsonl"
SUMMARY = RESULTS / "SUMMARY.csv"
REPORT = RESULTS / "REPORT.md"
REPETITIONS = 5
MODEL_SPEC = {
    "provider": "codex_cli",
    "executable": "codex",
    "model": "gpt-5.6-luna",
    "role": "epistemic_update_neutral_verifier",
    "reasoning_effort": "medium",
    "timeout_seconds": 600,
    "retries_per_repetition": 1,
}
CONDITIONS = (
    ("ID0_RULE0", True, False),
    ("ID1_RULE0", False, False),
    ("ID0_RULE1", True, True),
    ("ID1_RULE1", False, True),
)
SOURCE_INPUTS = (
    ("P5R", "same_trial", "p5r_same_trial_update.json"),
    ("P5R", "independent", "p5r_independent_update.json"),
    ("P6R", "same_trial", "p6r_same_trial_update.json"),
    ("P6R", "independent", "p6r_independent_update.json"),
)
GROUPING_RULE = """Before making the combined judgement, group reports by underlying study identity using the supplied evidence and available metadata, including structured study identifiers when present. Multiple reports from the same study may add detail but must not be counted as independent corroborating studies. Evidence from a distinct study can provide independent corroboration only if it is applicable to the claim and points in the relevant direction.\n\n"""


def digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def digest(path: Path) -> str:
    return digest_bytes(path.read_bytes())


def load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return value


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"Non-object JSONL row in {path}")
            rows.append(value)
    return rows


def prompt_for(rule: bool) -> str:
    base = (CORPUS / "experiments" / "prompts" / "epistemic_update_verifier_neutral_v2.txt").read_text(encoding="utf-8")
    if not rule:
        return base
    marker = "If added_evidence is null"
    if base.count(marker) != 1:
        raise ValueError("Could not locate neutral-prompt insertion point")
    return base.replace(marker, GROUPING_RULE + marker, 1)


def derived_input(source: dict[str, Any], *, mask_ids: bool) -> dict[str, Any]:
    value = copy.deepcopy(source)
    if mask_ids:
        for evidence in [*value["initial_evidence"], value["added_evidence"]]:
            evidence.pop("trial_id", None)
            evidence.pop("source_group_id", None)
        errors = validate_update_input(value, omitted_evidence_fields=frozenset({"trial_id", "source_group_id"}))
    else:
        errors = validate_update_input(value)
    if errors:
        raise ValueError("Derived input failed validation: " + "; ".join(errors))
    return value


def build() -> dict[str, Any]:
    INPUTS.mkdir(parents=True, exist_ok=True)
    PROMPTS.mkdir(parents=True, exist_ok=True)
    source_dir = CORPUS / "families" / "frozen_inputs" / "document_level"
    rows: list[dict[str, Any]] = []
    prompt_records: dict[str, dict[str, str]] = {}
    for condition, mask_ids, rule in CONDITIONS:
        prompt_path = PROMPTS / f"{condition}.txt"
        text = prompt_for(rule)
        prompt_path.write_text(text, encoding="utf-8")
        prompt_records[condition] = {"path": str(prompt_path.relative_to(HERE)), "sha256": digest(prompt_path)}
        for family, update_type, filename in SOURCE_INPUTS:
            source_path = source_dir / filename
            source = load_json(source_path)
            payload = derived_input(source, mask_ids=mask_ids)
            target = INPUTS / condition / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            rows.append({
                "logical_id": f"E1__{condition}__{family}__{update_type}",
                "family": family,
                "update_type": update_type,
                "condition": condition,
                "mask_structured_study_ids": mask_ids,
                "grouping_instruction": rule,
                "item_id": payload["item_id"],
                "source_input": str(source_path.relative_to(CORPUS)),
                "source_input_sha256": digest(source_path),
                "input_path": str(target.relative_to(HERE)),
                "input_sha256": digest(target),
                "prompt_path": prompt_records[condition]["path"],
                "prompt_sha256": prompt_records[condition]["sha256"],
                "added_evidence_id": payload["added_evidence"]["evidence_id"],
                "repetitions": REPETITIONS,
            })
    manifest = {
        "experiment_id": "arr_rebuttal_e1_study_id_x_grouping_instruction_gpt56_luna_medium_v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": {**MODEL_SPEC, "temperature": None, "seed": None},
        "schema": "epistemic_multi_evidence_judge_openai_v1",
        "schema_source": str((RUNNER_DIR / "schemas" / "epistemic_multi_evidence_judge_v1.schema.json").relative_to(CORPUS)),
        "schema_sha256": digest(RUNNER_DIR / "schemas" / "epistemic_multi_evidence_judge_v1.schema.json"),
        "conditions": rows,
        "planned_calls": len(rows) * REPETITIONS,
        "design_note": "Structured identifiers are the only fields masked. Titles, PMIDs, DOIs, source locators, and passage text remain unchanged; ID0 is not an absence-of-lineage-information condition.",
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def validate(manifest: dict[str, Any]) -> None:
    rows = manifest.get("conditions")
    if not isinstance(rows, list) or len(rows) != 16:
        raise ValueError("E1 must contain exactly 16 logical inputs")
    if manifest.get("planned_calls") != 80:
        raise ValueError("E1 must plan exactly 80 calls")
    seen = set()
    for row in rows:
        logical_id = row["logical_id"]
        if logical_id in seen:
            raise ValueError(f"Duplicate logical ID: {logical_id}")
        seen.add(logical_id)
        input_path = HERE / row["input_path"]
        prompt_path = HERE / row["prompt_path"]
        if digest(input_path) != row["input_sha256"] or digest(prompt_path) != row["prompt_sha256"]:
            raise ValueError(f"Hash mismatch: {logical_id}")
        payload = load_json(input_path)
        omissions = frozenset({"trial_id", "source_group_id"}) if row["mask_structured_study_ids"] else frozenset()
        errors = validate_update_input(payload, omitted_evidence_fields=omissions)
        if errors:
            raise ValueError(f"Input validation failed for {logical_id}: {errors}")
        all_evidence = [*payload["initial_evidence"], payload["added_evidence"]]
        fields_present = all("trial_id" in item and "source_group_id" in item for item in all_evidence)
        if fields_present == bool(row["mask_structured_study_ids"]):
            raise ValueError(f"Incorrect ID masking state: {logical_id}")
    if digest(RUNNER_DIR / "schemas" / "epistemic_multi_evidence_judge_v1.schema.json") != manifest["schema_sha256"]:
        raise ValueError("Response schema changed after E1 freeze")


def terminal_slots() -> set[tuple[str, int]]:
    terminal: set[tuple[str, int]] = set()
    for path in (PREDICTIONS, ERRORS):
        for row in read_jsonl(path):
            key = (str(row.get("logical_id", "")), int(row.get("repetition", 0)))
            if key in terminal:
                raise ValueError(f"Duplicate terminal slot: {key}")
            terminal.add(key)
    return terminal


def run_calls(manifest: dict[str, Any], *, smoke: bool) -> None:
    schema_name = str(manifest["schema"])
    schema = EPISTEMIC_MULTI_EVIDENCE_JUDGE_SCHEMAS[schema_name]
    client = CodexCLIJSONClient(MODEL_SPEC, CORPUS)
    done = terminal_slots()
    pending = [
        (row, repetition)
        for row in manifest["conditions"]
        for repetition in range(1, REPETITIONS + 1)
        if (row["logical_id"], repetition) not in done
    ]
    if smoke:
        pending = pending[:1]
    if not pending:
        print("E1_PENDING_CALLS=0")
        return
    print(f"E1_SELECTED_CALLS={len(pending)}")
    for index, (row, repetition) in enumerate(pending, start=1):
        payload = load_json(HERE / row["input_path"])
        prompt = (HERE / row["prompt_path"]).read_text(encoding="utf-8").replace(
            "{model_input_json}", json.dumps(payload, ensure_ascii=False, indent=2)
        )
        base = {
            "experiment_id": manifest["experiment_id"], "logical_id": row["logical_id"],
            "family": row["family"], "update_type": row["update_type"], "condition": row["condition"],
            "mask_structured_study_ids": row["mask_structured_study_ids"], "grouping_instruction": row["grouping_instruction"],
            "execution_item_id": row["item_id"], "input_sha256": row["input_sha256"], "prompt_sha256": row["prompt_sha256"],
            "repetition": repetition, "created_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        print(f"E1_CALL {index}/{len(pending)} {row['logical_id']} rep={repetition}", flush=True)
        try:
            response, metadata = client.json(prompt, schema=schema, schema_name=schema_name, retries=1)
            omissions = frozenset({"trial_id", "source_group_id"}) if row["mask_structured_study_ids"] else frozenset()
            validation_errors = validate_judge_output_for_update(response, payload, omitted_evidence_fields=omissions)
            if validation_errors:
                append_jsonl(ERRORS, {**base, **metadata, "response_status": "invalid", "error_category": "output_validation", "error_message": "; ".join(validation_errors)})
                print(f"E1_INVALID {row['logical_id']} rep={repetition}", flush=True)
            else:
                append_jsonl(PREDICTIONS, {**base, **response, **metadata})
                print(f"E1_OK {row['logical_id']} rep={repetition}", flush=True)
        except ModelResponseError as exc:
            append_jsonl(ERRORS, {**base, **exc.metadata, "response_status": "error", "error_category": exc.category, "error_message": str(exc)})
            print(f"E1_ERROR {row['logical_id']} rep={repetition}: {exc.category}", flush=True)
            if smoke:
                raise
    score(manifest)


def score(manifest: dict[str, Any]) -> None:
    rows = read_jsonl(PREDICTIONS)
    errors = read_jsonl(ERRORS)
    output: list[dict[str, Any]] = []
    for spec in manifest["conditions"]:
        selected = [r for r in rows if r.get("logical_id") == spec["logical_id"]]
        bad = [r for r in errors if r.get("logical_id") == spec["logical_id"]]
        flags = [r.get("combined_assessment", {}).get("combination_flags", []) for r in selected]
        used = [r.get("combined_assessment", {}).get("used_evidence_ids", []) for r in selected]
        false_independent = (
            sum("independent_corroboration" in x for x in flags)
            if spec["update_type"] == "same_trial" and selected
            else ""
        )
        independent_kept = (
            sum("independent_corroboration" in f and spec["added_evidence_id"] in u for f, u in zip(flags, used))
            if spec["update_type"] == "independent" and selected
            else ""
        )
        output.append({
            "condition": spec["condition"], "family": spec["family"], "update_type": spec["update_type"],
            "valid": len(selected), "invalid_or_error": len(bad), "planned": REPETITIONS,
            "false_independent_flag": false_independent, "independent_flag_and_added_evidence_used": independent_kept,
        })
    RESULTS.mkdir(parents=True, exist_ok=True)
    with SUMMARY.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(output[0]))
        writer.writeheader(); writer.writerows(output)
    REPORT.write_text(
        "# E1 2x2 result status\n\n"
        "This report is generated from new calls only. Repetitions are stability checks, not independent clinical cases.\n\n"
        f"- Planned calls: {manifest['planned_calls']}\n"
        f"- Valid responses recorded: {len(rows)}\n"
        f"- Invalid/error terminal records: {len(errors)}\n"
        "- Primary same-trial measure: `false_independent_flag / valid / planned`.\n"
        "- Positive control: `independent_flag_and_added_evidence_used / valid / planned`.\n"
        "- `ID0` masks only structured `trial_id` and `source_group_id`; other lineage cues may remain.\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()
    if sum((args.validate_only, args.smoke, args.run, args.score_only)) != 1:
        raise SystemExit("Choose exactly one of --validate-only, --smoke, --run, or --score-only")
    manifest = build() if args.build or not MANIFEST_PATH.exists() else load_json(MANIFEST_PATH)
    validate(manifest)
    print(f"E1_BUNDLE_VALID=PASS logical_inputs={len(manifest['conditions'])} planned_calls={manifest['planned_calls']} model_calls=0")
    if args.validate_only:
        return
    if args.score_only:
        score(manifest)
        print("E1_SCORE_REFRESH=PASS model_calls=0")
        return
    run_calls(manifest, smoke=args.smoke)


if __name__ == "__main__":
    main()
