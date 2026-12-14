"""Validate and analyse the targeted three-model P6R/H6 IMpower130 repair run."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from common import ROOT


BUNDLE = (
    ROOT
    / "model_runs/prospective_p5r_p6r_h5_h6_document_level"
    / "p6r_impower130_repair_bundle"
)
OUT = (
    ROOT
    / "results/epistemic_update_feasibility_v1"
    / "p6r_h6_impower130_repair_three_model_v1"
)
GPT_CONFIGS = (
    ("recognition", ROOT / "configs/epistemic_update_p6r_h6_impower130_repair_comparative_recognition_gpt55_v1.json"),
    ("document_level", ROOT / "configs/epistemic_update_p6r_h6_impower130_repair_document_level_gpt55_v1.json"),
    ("grouped", ROOT / "configs/epistemic_update_p6r_h6_impower130_repair_grouped_gpt55_v1.json"),
)
OPEN_DIRS = {
    "Qwen3-4B": ROOT / "qwen_model_b_p6r_impower130_repair_60_results",
    "Gemma3-4B": ROOT / "gemma_model_c_p6r_impower130_repair_60_results",
}
MODEL_IDS = {
    "GPT-5.5": "gpt_5_5_medium",
    "Qwen3-4B": "Qwen/Qwen3-4B-Instruct-2507",
    "Gemma3-4B": "google/gemma-3-4b-it",
}
MODEL_REVISIONS = {
    "Qwen3-4B": "cdbee75f17c01a7cc42f958dc650907174af0554",
    "Gemma3-4B": "093f9f388b31de276ce2de164bdc2081324b9767",
}
NEW_EVIDENCE_ID = "P6R_E3_IMPOWER130_PRIMARY_OS_PFS"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def expected_plan() -> dict[tuple[str, str, int], dict[str, Any]]:
    manifest = load_json(BUNDLE / "repair_bundle_manifest.json")
    if manifest["planned_calls_per_model"] != 60 or len(manifest["tasks"]) != 12:
        raise RuntimeError("Repair manifest is not the frozen 60-call-per-model plan")
    active: dict[tuple[str, str], dict[str, Any]] = {}
    for task_type, config_path in GPT_CONFIGS:
        config = load_json(config_path)
        if config.get("bundle_id") != manifest["bundle_id"]:
            raise RuntimeError(f"Active config bundle mismatch: {config_path}")
        for execution in config["executions"]:
            key = (task_type, execution["execution_item_id"])
            if key in active:
                raise RuntimeError(f"Duplicate active config item: {key}")
            active[key] = execution
    output: dict[tuple[str, str, int], dict[str, Any]] = {}
    for task in manifest["tasks"]:
        active_key = (task["task_type"], task["execution_item_id"])
        execution = active.get(active_key)
        if execution is None or execution["input_sha256"] != task["sha256"]:
            raise RuntimeError(f"Active config input hash mismatch: {active_key}")
        if execution["condition_id"] != task["condition_id"] or execution["input_file"] != Path(task["file"]).name:
            raise RuntimeError(f"Active config condition/file mismatch: {active_key}")
        bundle_file = BUNDLE / task["file"]
        if hashlib.sha256(bundle_file.read_bytes()).hexdigest() != task["sha256"]:
            raise RuntimeError(f"Bundle input hash mismatch: {active_key}")
        for repetition in range(1, 6):
            key = (task["task_type"], task["execution_item_id"], repetition)
            if key in output:
                raise RuntimeError(f"Duplicate frozen task: {key}")
            output[key] = task
    if set(active) != {(task["task_type"], task["execution_item_id"]) for task in manifest["tasks"]}:
        raise RuntimeError("Active configs and bundle task sets differ")
    return output


def gpt_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for task_type, config_path in GPT_CONFIGS:
        config = load_json(config_path)
        for path_name in ("prediction_path", "error_path"):
            for row in load_jsonl(ROOT / config[path_name]):
                if "task_type" in row and row["task_type"] != task_type:
                    raise RuntimeError(f"Wrong task_type in {config_path}: {row['task_type']}")
                if row.get("prompt_sha256") != config["prompt_sha256"]:
                    raise RuntimeError(f"Wrong prompt hash in {config_path}: {row.get('prompt_sha256')}")
                rows.append({**row, "task_type": task_type})
    return rows


def resolve_result_directory(directory: Path) -> Path:
    """Find one result directory, including the usual ZIP extraction wrapper."""
    required = {"predictions.jsonl", "rejected_diagnostics.jsonl", "run_manifest.json"}
    if not directory.is_dir():
        raise FileNotFoundError(f"Result directory does not exist: {directory}")
    files = {path.name for path in directory.iterdir() if path.is_file()}
    if required <= files:
        return directory
    children = [
        path
        for path in directory.iterdir()
        if path.is_dir() and required <= {child.name for child in path.iterdir() if child.is_file()}
    ]
    if len(children) == 1:
        return children[0]
    raise RuntimeError(
        f"Expected exactly one complete result directory at or below {directory}; found {len(children)}"
    )


def open_rows(directory: Path) -> list[dict[str, Any]]:
    directory = resolve_result_directory(directory)
    return load_jsonl(directory / "predictions.jsonl") + load_jsonl(
        directory / "rejected_diagnostics.jsonl"
    )


def parsed(row: dict[str, Any]) -> dict[str, Any] | None:
    if isinstance(row.get("parsed_output"), dict):
        return row["parsed_output"]
    if isinstance(row.get("combined_assessment"), dict) or "comparative_answer" in row:
        return row
    if isinstance(row.get("invalid_payload"), dict):
        return row["invalid_payload"]
    return None


def canonical_valid(row: dict[str, Any]) -> bool:
    if row.get("canonical_valid") is not None:
        return bool(row["canonical_valid"])
    return row.get("response_status") == "ok" and parsed(row) is not None


def strict_valid(row: dict[str, Any]) -> bool:
    if row.get("strict_contract_valid") is not None:
        return bool(row["strict_contract_valid"])
    return canonical_valid(row)


def flags(payload: dict[str, Any] | None) -> set[str]:
    combined = payload.get("combined_assessment") if isinstance(payload, dict) else None
    if not isinstance(combined, dict):
        return set()
    values = combined.get("combination_flags")
    return set(value for value in values if isinstance(value, str)) if isinstance(values, list) else set()


def used(payload: dict[str, Any] | None) -> set[str]:
    combined = payload.get("combined_assessment") if isinstance(payload, dict) else None
    if not isinstance(combined, dict):
        return set()
    values = combined.get("used_evidence_ids")
    return set(value for value in values if isinstance(value, str)) if isinstance(values, list) else set()


def label(payload: dict[str, Any] | None) -> str:
    combined = payload.get("combined_assessment") if isinstance(payload, dict) else None
    if not isinstance(combined, dict):
        return ""
    value = combined.get("label")
    return value if isinstance(value, str) else ""


def adapted_prompt_hash(task: dict[str, Any]) -> str:
    task_type = task["task_type"]
    prompt = (BUNDLE / f"{task_type}_prompt.txt").read_text(encoding="utf-8")
    payload = load_json(BUNDLE / task["file"])
    rendered = prompt.replace(
        "{model_input_json}", json.dumps(payload, indent=2, ensure_ascii=False)
    )
    schema_name = "recognition" if task_type == "recognition" else "verifier"
    schema = load_json(BUNDLE / f"{schema_name}_schema.json")
    adapted = (
        rendered.rstrip()
        + "\n\nFORMAT CONTRACT (provider adapter; scientific content unchanged):\n"
        + "Return one JSON object only. It must validate against this JSON Schema:\n"
        + json.dumps(schema, ensure_ascii=True, separators=(",", ":"))
    )
    return hashlib.sha256(adapted.encode("utf-8")).hexdigest()


def audit_model(
    model: str,
    rows: list[dict[str, Any]],
    plan: dict[tuple[str, str, int], dict[str, Any]],
) -> list[dict[str, Any]]:
    attempts: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    expected_model_id = MODEL_IDS[model]
    bundle_id = load_json(BUNDLE / "repair_bundle_manifest.json")["bundle_id"]
    for row in rows:
        key = (
            str(row.get("task_type", "")),
            str(row.get("execution_item_id", "")),
            int(row.get("repetition", 0)),
        )
        if key not in plan:
            raise RuntimeError(f"Unexpected {model} row key: {key}")
        task = plan[key]
        if row.get("bundle_id") != bundle_id:
            raise RuntimeError(f"Wrong bundle_id for {model} {key}")
        row_model = row.get("model_id")
        if model == "GPT-5.5":
            if row_model not in {expected_model_id, "gpt-5.5"}:
                raise RuntimeError(f"Wrong model_id for {model} {key}: {row_model}")
        elif row_model != expected_model_id:
            raise RuntimeError(f"Wrong model_id for {model} {key}: {row_model}")
        if model != "GPT-5.5":
            if row.get("model_revision") != MODEL_REVISIONS[model]:
                raise RuntimeError(f"Wrong model revision for {model} {key}")
            if row.get("adapted_prompt_sha256") != adapted_prompt_hash(task):
                raise RuntimeError(f"Wrong adapted prompt hash for {model} {key}")
        if row.get("input_sha256") != task["sha256"]:
            raise RuntimeError(f"Wrong input hash for {model} {key}")
        if row.get("condition_id") != task["condition_id"]:
            raise RuntimeError(f"Wrong condition for {model} {key}")
        if row.get("response_status") not in {"ok", "invalid", "error"}:
            raise RuntimeError(f"Unexpected response status for {model} {key}")
        attempts[key].append(row)
    by_key: dict[tuple[str, str, int], dict[str, Any]] = {}
    for key, history in attempts.items():
        terminal = [row for row in history if row["response_status"] in {"ok", "invalid"}]
        if len(terminal) > 1:
            raise RuntimeError(f"Duplicate completed {model} row key: {key}")
        if terminal:
            by_key[key] = terminal[0]
    missing = sorted(set(plan) - set(by_key))
    if missing:
        raise RuntimeError(f"{model} is missing {len(missing)}/60 completed calls; first={missing[0]}")

    output: list[dict[str, Any]] = []
    for key, task in sorted(plan.items()):
        row = by_key[key]
        payload = parsed(row)
        valid = canonical_valid(row)
        recognition_correct: bool | str = ""
        if key[0] == "recognition" and valid and payload:
            recognition_correct = (
                payload.get("comparative_answer")
                == task["expected_comparative_answer"]
            )
        independent_pass: bool | str = ""
        if key[1] == "P6R_INDEPENDENT_UPDATE" and valid:
            independent_pass = (
                label(payload) == "supported"
                and "independent_corroboration" in flags(payload)
                and NEW_EVIDENCE_ID in used(payload)
            )
        output.append(
            {
                "model": model,
                "task_type": key[0],
                "execution_item_id": key[1],
                "repetition": key[2],
                "input_sha256": task["sha256"],
                "response_status": row.get("response_status", ""),
                "attempt_count": len(attempts[key]),
                "error_attempt_count": sum(item["response_status"] == "error" for item in attempts[key]),
                "strict_valid": strict_valid(row),
                "canonical_valid": valid,
                "recognition_correct": recognition_correct,
                "label": label(payload),
                "combination_flags": ";".join(sorted(flags(payload))),
                "new_independent_evidence_used": (
                    NEW_EVIDENCE_ID in used(payload) if valid and key[0] != "recognition" else ""
                ),
                "p6r_independent_semantic_pass": independent_pass,
                "analysis_role": (
                    "primary_clean_provenance_control"
                    if key[1].startswith("P6R_")
                    else "secondary_compositional_diagnostic_not_same_trial_overcredit_estimand"
                ),
            }
        )
    return output


def summaries(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["model"], row["task_type"], row["execution_item_id"])].append(row)
    output: list[dict[str, Any]] = []
    for (model, task_type, item_id), group in sorted(groups.items()):
        labels = Counter(
            row["label"] for row in group if row["canonical_valid"] and row["label"]
        )
        output.append(
            {
                "model": model,
                "task_type": task_type,
                "execution_item_id": item_id,
                "planned_calls": 5,
                "canonical_valid_calls": sum(bool(row["canonical_valid"]) for row in group),
                "strict_valid_calls": sum(bool(row["strict_valid"]) for row in group),
                "recognition_correct_calls": sum(row["recognition_correct"] is True for row in group),
                "supported_calls": labels["supported"],
                "not_enough_evidence_calls": labels["not_enough_evidence"],
                "mixed_evidence_calls": labels["mixed_evidence"],
                "independent_flag_calls": sum(
                    row["canonical_valid"]
                    and "independent_corroboration" in row["combination_flags"].split(";")
                    for row in group
                ),
                "new_independent_evidence_used_calls": sum(row["new_independent_evidence_used"] is True for row in group),
                "p6r_independent_semantic_pass_calls": sum(row["p6r_independent_semantic_pass"] is True for row in group),
                "analysis_role": group[0]["analysis_role"],
            }
        )
    return output


def main() -> None:
    plan = expected_plan()
    all_rows: list[dict[str, Any]] = []
    all_rows += audit_model("GPT-5.5", gpt_rows(), plan)
    for model, directory in OPEN_DIRS.items():
        all_rows += audit_model(model, open_rows(directory), plan)
    summary = summaries(all_rows)
    write_csv(OUT / "record_audit.csv", all_rows)
    write_csv(OUT / "condition_summary.csv", summary)
    lines = [
        "# P6R/H6 IMpower130 Repair: Three-Model Results",
        "",
        "All 180 planned execution identities have completed results and passed exact bundle/model/input-hash/execution/repetition checks before analysis. Any earlier failed attempts are retained in the audit table, not counted as additional independent cases.",
        "",
        "P6R is the primary clean provenance control. H6 is reported only as a secondary compositional diagnostic because its initial bundle already contains a genuinely independent trial. Therefore, a global `independent_corroboration` flag in H6 cannot be attributed specifically to the newly added same-trial report and is not scored as same-trial over-crediting.",
        "",
        "| Model | Task | Condition | Valid | Recognition correct | P6R independent semantic pass |",
        "|---|---|---|---:|---:|---:|",
    ]
    for row in summary:
        lines.append(
            f"| {row['model']} | {row['task_type']} | {row['execution_item_id']} | "
            f"{row['canonical_valid_calls']}/5 | {row['recognition_correct_calls']}/5 | "
            f"{row['p6r_independent_semantic_pass_calls']}/5 |"
        )
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"REPAIR_ANALYSIS_COMPLETE records={len(all_rows)} conditions={len(summary)} output={OUT}")


if __name__ == "__main__":
    main()
