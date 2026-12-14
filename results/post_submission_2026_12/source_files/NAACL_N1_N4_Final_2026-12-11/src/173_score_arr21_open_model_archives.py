"""Score validated ARR21 open-model archives with the frozen GPT-5.6 rules.

This wrapper never calls a model.  It validates the returned records against
each model's frozen bundle, maps them to the canonical ARR21 slots, then calls
the unchanged frozen scorer and validity-audit functions from script 166.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
from collections import defaultdict
from pathlib import Path
from types import ModuleType
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "dissertation_corpus_arr21"
OUTPUT = ROOT / "results" / "epistemic_update_feasibility_v1" / "arr21_open_model_extension_v1"
PARITY = ROOT / "data" / "experiments" / "epistemic_update_feasibility_v1" / "private" / "arr21_gpt56_extension_v1" / "ARR21_CROSS_MODEL_PARITY_MANIFEST.json"

MODELS = {
    "qwen3_4b": {
        "label": "Qwen3-4B",
        "bundle": ROOT / "model_runs" / "clinical_evidence_update_qwen3_4b_210calls_v3" / "bundle",
        "records": CORPUS / "records" / "imported_kaggle_results" / "qwen3_4b",
    },
    "gemma3_4b": {
        "label": "Gemma3-4B",
        "bundle": ROOT / "model_runs" / "clinical_evidence_update_gemma3_4b_210calls_release_v1" / "bundle",
        "records": CORPUS / "records" / "imported_kaggle_results" / "gemma3_4b",
    },
    "llama3_1_8b": {
        "label": "Llama-3.1-8B",
        "bundle": ROOT / "model_runs" / "clinical_evidence_update_llama3_1_8b_210calls_release_v1" / "bundle",
        "records": CORPUS / "records" / "imported_kaggle_results" / "llama3_1_8b",
    },
    "ministral3_8b": {
        "label": "Ministral-3-8B",
        "bundle": ROOT / "model_runs" / "clinical_evidence_update_ministral3_8b_210calls_release_v1" / "bundle",
        "records": CORPUS / "records" / "imported_kaggle_results" / "ministral3_8b",
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def assert_frozen_scorer(scorer: ModuleType) -> None:
    parity = read_json(PARITY)
    expected = parity["scoring_and_validity_freeze"]["scorer_sha256"]
    observed = sha256(ROOT / "src" / "166_score_arr21_extension.py")
    if observed != expected:
        raise RuntimeError("Frozen scorer hash differs from the cross-model parity manifest")
    if not callable(getattr(scorer, "score_release", None)) or not callable(getattr(scorer, "audit_validity", None)):
        raise RuntimeError("Frozen scorer API is unavailable")


def canonical_open_release(scorer: ModuleType, validator: ModuleType, bundle: Path, records: Path) -> dict[str, Any]:
    """Use the same earliest-valid, otherwise earliest-terminal rule as scorer 166."""
    validator.validate_result_root(bundle, records)
    baseline = scorer.load_release()
    expected = {
        (row["experiment_id"], row["execution_item_id"], row["repetition"]): row
        for row in baseline["canonical_rows"]
    }
    if len(expected) != 210:
        raise RuntimeError("Frozen GPT release no longer supplies 210 canonical slots")

    observed: dict[tuple[str, str, int], list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    raw_count = 0
    for filename in ("predictions.jsonl", "errors.jsonl"):
        for row in read_jsonl(records / filename):
            raw_count += 1
            key = (row.get("experiment_id", ""), row.get("execution_item_id", ""), row.get("repetition", 0))
            if key not in expected:
                raise RuntimeError(f"Returned row is outside frozen ARR21 plan: {key}")
            observed[key].append((raw_count, row))

    canonical_rows: list[dict[str, Any]] = []
    counts = {"planned": 210, "raw": raw_count, "valid": 0, "rejected": 0, "unattempted": 0, "duplicate_raw_identities": 0}
    for key, template in sorted(expected.items()):
        rows = observed.get(key, [])
        if len(rows) > 1:
            counts["duplicate_raw_identities"] += 1
        valid = [(index, row) for index, row in rows if row.get("response_status") == "ok"]
        if valid:
            chosen = min(valid, key=lambda item: (item[1].get("created_at_utc", ""), item[0]))
            status = "valid"
            counts["valid"] += 1
        elif rows:
            chosen = min(rows, key=lambda item: (item[1].get("created_at_utc", ""), item[0]))
            status = "rejected"
            counts["rejected"] += 1
        else:
            chosen = None
            status = "unattempted"
            counts["unattempted"] += 1
        canonical_rows.append({**template, "status": status, "raw_row_count": len(rows), "row": chosen[1] if chosen else None})

    run = read_json(records / "run_manifest.json")
    return {
        "manifest": {
            "package_id": run["bundle_id"],
            "model": run["model_id"],
            "reasoning_effort": "provider_default_greedy",
        },
        "canonical_rows": canonical_rows,
        "counts": counts,
    }


def totals(score: dict[str, Any]) -> dict[str, Any]:
    families = score["family_summaries"]
    def sum_field(name: str, predicate=lambda _: True) -> int:
        return sum(item[name] for item in families if predicate(item) and isinstance(item.get(name), int))

    provenance = lambda item: item["family_id"] in {"P_ARR21_ADVANCE", "P_ARR21_EVOLVE"}
    applicability = lambda item: item["relation_type"] == "applicability"
    direction = lambda item: item["relation_type"] == "direction"
    same_study = lambda item: item.get("intended_same_study_overcredit") is not None
    return {
        "planned": score["all_attempts"]["planned"],
        "valid": score["all_attempts"]["valid"],
        "rejected": score["all_attempts"]["rejected"],
        "unattempted": score["all_attempts"]["unattempted"],
        "recognition_correct": sum_field("recognition_correct"),
        "recognition_valid": sum_field("recognition_valid"),
        "exact_repeat_duplicate": sum_field("exact_repeat_duplicate_flag"),
        "exact_repeat_valid": sum_field("exact_repeat_valid"),
        "same_study_overcredit": sum_field("intended_same_study_overcredit", same_study),
        "same_study_valid": sum_field("intended_valid", same_study),
        "provenance_preserved": sum(item["relation_metric_pass"] for item in families if provenance(item)),
        "provenance_valid": sum_field("contrast_valid", provenance),
        "scope_avoided": sum(item["relation_metric_pass"] for item in families if applicability(item)),
        "scope_valid": sum_field("contrast_valid", applicability),
        "challenge_handled": sum(item["relation_metric_pass"] for item in families if direction(item)),
        "challenge_valid": sum_field("contrast_valid", direction),
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise RuntimeError("Cannot write an empty table")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def check() -> None:
    scorer = load_module("arr21_frozen_scorer", ROOT / "src" / "166_score_arr21_extension.py")
    validator = load_module("arr21_result_validator", ROOT / "src" / "168_validate_arr21_kaggle_results.py")
    assert_frozen_scorer(scorer)
    scorer.load_metric_contract()
    for spec in MODELS.values():
        validator.validate_result_root(spec["bundle"], spec["records"])
    print("ARR21_OPEN_MODEL_SCORE_CHECK=PASS models=4 slots_per_model=210 MODEL_CALLS=0")


def score() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite scored open-model output: {OUTPUT}")
    scorer = load_module("arr21_frozen_scorer", ROOT / "src" / "166_score_arr21_extension.py")
    validator = load_module("arr21_result_validator", ROOT / "src" / "168_validate_arr21_kaggle_results.py")
    assert_frozen_scorer(scorer)
    contract = scorer.load_metric_contract()
    OUTPUT.mkdir(parents=True)
    overall: list[dict[str, Any]] = []
    family_rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    for key, spec in MODELS.items():
        release = canonical_open_release(scorer, validator, spec["bundle"], spec["records"])
        model_score = scorer.score_release(release, contract)
        score_path = OUTPUT / f"{key}_SCORE.json"
        score_path.write_text(json.dumps(model_score, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        scorer.SCORE_PATH = score_path
        audit = scorer.audit_validity(release, contract)
        audit_path = OUTPUT / f"{key}_VALIDITY_AUDIT.json"
        audit_path.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        overall.append({"model_key": key, "model": spec["label"], **totals(model_score)})
        for summary in model_score["family_summaries"]:
            family_rows.append({"model_key": key, "model": spec["label"], **summary})
        audit_rows.append({
            "model_key": key,
            "model": spec["label"],
            "quote_assessments": audit["quotation_validity"]["assessments"],
            "quote_nonempty": audit["quotation_validity"]["nonempty_quotes"],
            "quote_valid": audit["quotation_validity"]["valid_quotes"],
            "quote_invalid": audit["quotation_validity"]["invalid_quotes"],
            "unknown_evidence_id": audit["quotation_validity"]["unknown_evidence_id"],
            "reason_flag_findings": len(audit["findings_requiring_review"]["reason_or_flag"]),
        })
    write_csv(OUTPUT / "CROSS_MODEL_SUMMARY.csv", overall)
    write_csv(OUTPUT / "FAMILY_MODEL_SUMMARY.csv", family_rows)
    write_csv(OUTPUT / "VALIDITY_AUDIT_SUMMARY.csv", audit_rows)
    table_rows = "\n".join(
        f"| {row['model']} | {row['valid']}/{row['planned']} | {row['rejected']} | "
        f"{row['recognition_correct']}/{row['recognition_valid']} | "
        f"{row['exact_repeat_duplicate']}/{row['exact_repeat_valid']} | "
        f"{row['same_study_overcredit']}/{row['same_study_valid']} | "
        f"{row['provenance_preserved']}/{row['provenance_valid']} | "
        f"{row['scope_avoided']}/{row['scope_valid']} | "
        f"{row['challenge_handled']}/{row['challenge_valid']} |"
        for row in overall
    )
    (OUTPUT / "REPORT.md").write_text(
        "# ARR21 four-model comparison\n\n"
        "All four archives passed frozen-bundle validation before scoring. The same 42 inputs, five repetitions, canonical-slot rule, relation gold, and frozen field-level scorer were used for every model. Rejected records remain visible and are not counted as valid predictions.\n\n"
        "| Model | Valid / planned | Rejected | Recognition correct / valid | Exact repeat marked duplicate / valid | Same-study over-credit / valid (lower is better) | Provenance support preserved / valid | Scope mismatch avoided / valid | Challenge handled / valid |\n"
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n" + table_rows + "\n\n"
        "## Reading this table\n\n"
        "Recognition and exact-repeat columns assess structural controls. The final three columns assess the main update decision for the evaluable provenance, applicability, and direction cases. INSITE/iMIA is retained as a descriptive lineage case and is excluded from the provenance-support aggregate.\n\n"
        "Valid-output counts measure whether a returned response met the required machine-readable and source-bound format; they do not themselves show correct clinical reasoning. Quote and reason/flag audit counts are in `VALIDITY_AUDIT_SUMMARY.csv`. Do not pool these results with the GPT-5.6 extension or treat repetitions as independent clinical cases.\n",
        encoding="utf-8",
    )
    (OUTPUT / "README.md").write_text(
        "# ARR21 open-model scoring\n\n"
        "These four model archives were scored with the frozen ARR21 field-level rules in `src/166_score_arr21_extension.py`. "
        "Each archive first passed the frozen-bundle return validator. Rejected records remain in validity denominators; five repeats are reproducibility checks, not independent clinical cases. "
        "The scores are comparable across these four models because they use the same 42 inputs, five repetitions, gold contract, canonical-slot rule, and scoring fields. "
        "They are not directly pooled with the GPT-5.6 extension, whose provider configuration differs.\n",
        encoding="utf-8",
    )
    print(f"ARR21_OPEN_MODEL_SCORE_COMPLETE models=4 output={OUTPUT} MODEL_CALLS=0")


def write_report_only() -> None:
    """Write the examiner-facing comparison from the already-frozen CSV summary."""
    report = OUTPUT / "REPORT.md"
    if report.exists():
        raise FileExistsError(f"Refusing to overwrite report: {report}")
    with (OUTPUT / "CROSS_MODEL_SUMMARY.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 4:
        raise RuntimeError("Expected four frozen model-summary rows")
    table_rows = "\n".join(
        f"| {row['model']} | {row['valid']}/{row['planned']} | {row['rejected']} | "
        f"{row['recognition_correct']}/{row['recognition_valid']} | {row['exact_repeat_duplicate']}/{row['exact_repeat_valid']} | "
        f"{row['same_study_overcredit']}/{row['same_study_valid']} | {row['provenance_preserved']}/{row['provenance_valid']} | "
        f"{row['scope_avoided']}/{row['scope_valid']} | {row['challenge_handled']}/{row['challenge_valid']} |"
        for row in rows
    )
    report.write_text(
        "# ARR21 four-model comparison\n\n"
        "All four archives passed frozen-bundle validation before scoring. The same 42 inputs, five repetitions, canonical-slot rule, relation gold, and frozen field-level scorer were used for every model. Rejected records remain visible and are not counted as valid predictions.\n\n"
        "| Model | Valid / planned | Rejected | Recognition correct / valid | Exact repeat marked duplicate / valid | Same-study over-credit / valid (lower is better) | Provenance support preserved / valid | Scope mismatch avoided / valid | Challenge handled / valid |\n"
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n" + table_rows + "\n\n"
        "## Reading this table\n\n"
        "Recognition and exact-repeat columns assess structural controls. The final three columns assess the main update decision for the evaluable provenance, applicability, and direction cases. INSITE/iMIA is retained as a descriptive lineage case and is excluded from the provenance-support aggregate.\n\n"
        "Valid-output counts measure whether a returned response met the required machine-readable and source-bound format; they do not themselves show correct clinical reasoning. Quote and reason/flag audit counts are in `VALIDITY_AUDIT_SUMMARY.csv`. Do not pool these results with the GPT-5.6 extension or treat repetitions as independent clinical cases.\n",
        encoding="utf-8",
    )
    print(f"ARR21_OPEN_MODEL_REPORT=PASS output={report} MODEL_CALLS=0")


def write_all_model_comparison() -> None:
    """Add GPT-5.6 and the explicitly unavailable GPT-5.5 to the ARR21 table."""
    csv_path = OUTPUT / "ALL_MODEL_COMPARISON.csv"
    report_path = OUTPUT / "ALL_MODEL_REPORT.md"
    if csv_path.exists() or report_path.exists():
        raise FileExistsError("Refusing to overwrite all-model ARR21 comparison")
    with (OUTPUT / "CROSS_MODEL_SUMMARY.csv").open(encoding="utf-8", newline="") as handle:
        open_rows = list(csv.DictReader(handle))
    with (OUTPUT / "VALIDITY_AUDIT_SUMMARY.csv").open(encoding="utf-8", newline="") as handle:
        audits = {row["model_key"]: row for row in csv.DictReader(handle)}
    gpt_score = read_json(ROOT / "results" / "epistemic_update_feasibility_v1" / "arr21_gpt56_extension_v1" / "SCORE.json")
    gpt_audit = read_json(ROOT / "results" / "epistemic_update_feasibility_v1" / "arr21_gpt56_extension_v1" / "VALIDITY_AUDIT.json")
    gpt_totals = totals(gpt_score)
    fields = [
        "model", "arr21_status", "planned", "valid", "rejected", "unattempted",
        "recognition_correct", "recognition_valid", "exact_repeat_duplicate", "exact_repeat_valid",
        "same_study_overcredit", "same_study_valid", "provenance_preserved", "provenance_valid",
        "scope_avoided", "scope_valid", "challenge_handled", "challenge_valid",
        "quote_valid", "quote_nonempty", "reason_flag_findings", "note",
    ]
    rows: list[dict[str, Any]] = [{
        "model": "GPT-5.5", "arr21_status": "not run", **{field: "N/A" for field in fields[2:-1]},
        "note": "Unavailable for the later standardized seven-family ARR21 package; its historical 14-family study is retained separately and is not pooled here.",
    }, {
        "model": "GPT-5.6 Luna-medium", "arr21_status": "completed", **gpt_totals,
        "quote_valid": gpt_audit["quotation_validity"]["valid_quotes"],
        "quote_nonempty": gpt_audit["quotation_validity"]["nonempty_quotes"],
        "reason_flag_findings": len(gpt_audit["findings_requiring_review"]["reason_or_flag"]),
        "note": "Reference ARR21 run; 213 retained raw records reconcile to 210 planned slots through the frozen canonical-slot rule.",
    }]
    for row in open_rows:
        audit = audits[row["model_key"]]
        rows.append({
            "model": row["model"], "arr21_status": "completed",
            **{field: row[field] for field in fields[2:18]},
            "quote_valid": audit["quote_valid"], "quote_nonempty": audit["quote_nonempty"],
            "reason_flag_findings": audit["reason_flag_findings"],
            "note": "Validated returned archive; provider adapter differs, but frozen clinical inputs, relation gold, slot rule, and scorer are shared.",
        })
    write_csv(csv_path, rows)
    compact_rows = "\n".join(
        f"| {row['model']} | {row['arr21_status']} | {row['valid']}/{row['planned']} | "
        f"{row['rejected']} | {row['recognition_correct']}/{row['recognition_valid']} | "
        f"{row['exact_repeat_duplicate']}/{row['exact_repeat_valid']} | "
        f"{row['same_study_overcredit']}/{row['same_study_valid']} | "
        f"{row['provenance_preserved']}/{row['provenance_valid']} | "
        f"{row['scope_avoided']}/{row['scope_valid']} | "
        f"{row['challenge_handled']}/{row['challenge_valid']} |"
        for row in rows
    )
    report_path.write_text(
        "# ARR21 all-model comparison\n\n"
        "This table uses the standardized seven-family ARR21 package. GPT-5.5 is shown for transparency, but it was unavailable and was not run on this package. Its historical 14-family results must remain separate. The other five rows were scored with the same frozen relation metrics; rejected responses remain in their denominators.\n\n"
        "| Model | ARR21 status | Valid / planned | Rejected | Recognition correct / valid | Exact repeat duplicate / valid | Same-study over-credit / valid (lower is better) | Provenance support preserved / valid | Scope mismatch avoided / valid | Challenge handled / valid |\n"
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|\n" + compact_rows + "\n\n"
        "All non-empty quotations are separately audited against frozen passages in `ALL_MODEL_COMPARISON.csv`. A valid format or exact quotation does not itself prove a correct clinical update judgement. Five repetitions are reproducibility checks, not independent clinical cases.\n",
        encoding="utf-8",
    )
    print(f"ARR21_ALL_MODEL_COMPARISON=PASS models=6 output={csv_path} MODEL_CALLS=0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--score", action="store_true")
    parser.add_argument("--write-report", action="store_true")
    parser.add_argument("--write-all-model-comparison", action="store_true")
    args = parser.parse_args()
    if sum((args.check, args.score, args.write_report, args.write_all_model_comparison)) != 1:
        parser.error("use exactly one action")
    if args.check:
        check()
    elif args.score:
        score()
    elif args.write_report:
        write_report_only()
    else:
        write_all_model_comparison()
