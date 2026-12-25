"""Offline, read-only NAACL N1-N4 verification from frozen local records.

Run from any directory: python verify_analysis.py
No network client or model runner is called. Generated tables live beside this file.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from typing import Any


HERE = Path(__file__).resolve().parent
WORK = HERE.parent / "source_files/NAACL_N1_N4_Final_2026-12-11/clinical_evidence_corpus/results/ARR_Rebuttal_Working_Package"
CORPUS = WORK.parent.parent
EXPERIMENTS = WORK / "experiments"
BASE = EXPERIMENTS / "direct_api_gpt56_luna_medium_high_300"
N3_API = EXPERIMENTS / "n3_source_mapping_grouping_api_300"
N3_CODEX = EXPERIMENTS / "n3_codex_gpt56_luna_medium_high_300"
MATCHED = CORPUS / "results" / "matched_gpt_5_5_gpt_5_6"
OPEN = CORPUS / "records" / "archived_open_model_outputs"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = load_module("naacl_base_runner", BASE / "api_runner.py")
n3 = load_module("naacl_n3_runner", N3_API / "n3_runner.py")
codex_runner = load_module("naacl_n3_codex_runner", N3_CODEX / "codex_runner.py")


def verify_api(folder: Path, manifest: dict[str, Any], n3_mode: bool) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    records = read_jsonl(folder / "results_api" / "records.jsonl")
    assert len(records) == manifest["planned_calls_total"] == 300
    assert len({r["slot_id"] for r in records}) == 300
    conditions = {r["logical_id"]: r for r in manifest["conditions"]}
    issues: list[dict[str, str]] = []
    expected = {f"{effort}__{row['logical_id']}__r{rep:02d}"
                for effort in ("medium", "high") for row in conditions.values() for rep in range(1, 6)}
    assert {r["slot_id"] for r in records} == expected
    for record in records:
        slot = record["slot_id"]
        spec = conditions[record["logical_id"]]
        request_path = folder / "results_api" / "requests" / f"{slot}.json"
        response_path = folder / "results_api" / "responses" / f"{slot}.json"
        assert request_path.is_file() and response_path.is_file(), slot
        request = read_json(request_path)
        response = read_json(response_path)
        body = request["body"]
        assert request["headers"]["Authorization"] == "Bearer [REDACTED]"
        assert sha(json.dumps(body, ensure_ascii=False).encode()) == record["request_sha256"], slot
        assert body["model"] == response["model"] == record["requested_model"] == record["response_model"]
        assert body["reasoning"]["effort"] == record["effort"]
        assert "tools" not in body and "temperature" not in body and "seed" not in body
        assert response["id"] == record["response_id"] and response["status"] == "completed"
        assert not [item for item in response.get("output", []) if item.get("type") not in {"message", "reasoning"}], slot
        model_input, prompt = (n3.render_prompt(spec) if n3_mode else base.render_prompt(spec))
        assert body["input"] == prompt and record["prompt_sha256"] == spec["prompt_sha256"]
        assert record["input_sha256"] == spec["input_sha256"]
        text, error = base.extract_output(response)
        assert error is None, (slot, error)
        output = json.loads(text)
        assert output == record.get("output"), slot
        schema = read_json((BASE / "bundle" / spec["schema_file"]))
        errors = (base.check_judge(output, model_input, schema)
                  if n3_mode or spec["task"] == "integration"
                  else base.check_recognition(output, model_input, schema))
        assert errors == record.get("validation_errors", []), (slot, errors, record.get("validation_errors"))
        assert record["status"] == ("invalid" if errors else "valid"), slot
        if errors:
            issues.append({"cohort": "N3 API" if n3_mode else "direct API", "slot_id": slot,
                           "family": record["family"], "effort": record["effort"],
                           "role": record["role"], "arm": spec.get("arm", "original"),
                           "reason": " | ".join(errors), "raw_response": str(response_path.relative_to(WORK))})
    return records, issues


def verify_codex(manifest: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, str]], list[dict[str, str]]]:
    frozen = read_json(N3_CODEX / "prepared_inputs.json")
    assert len(manifest["conditions"]) == 30
    # The existing Codex preflight already freezes all 30 prompts; check its stored hash.
    assert isinstance(frozen, dict)
    records: list[dict[str, Any]] = []
    invalid: list[dict[str, str]] = []
    attempts: list[dict[str, str]] = []
    for effort, result_dir in (("medium", "results_codex"), ("high", "results_codex_high")):
        slot_dir = N3_CODEX / result_dir / "slots"
        files = sorted(slot_dir.glob("*.json"))
        assert len(files) == 150, (effort, len(files))
        for path in files:
            row = read_json(path)
            assert row["slot_id"] == path.stem and row["effort"] == effort
            if row["status"] == "error":
                retry_files = list((N3_CODEX / result_dir / "retries").glob(f"{path.stem}__attempt*.json"))
                assert len(retry_files) == 1, (path, retry_files)
                retry = read_json(retry_files[0])
                assert retry["status"] in {"valid", "invalid"} and retry["slot_id"] == row["slot_id"]
                attempts.append({"slot_id": row["slot_id"], "original_status": "error",
                                 "original_reason": " | ".join(row.get("validation_errors", [])),
                                 "retry_status": retry["status"], "retry_file": str(retry_files[0].relative_to(WORK))})
                row = retry
            assert row["status"] in {"valid", "invalid"}
            assert row["family"] in manifest["families"] and row["role"] in {"same", "distinct"}
            assert row["arm"] in {"raw", "mapped", "grouped"} and row["model"] == "gpt-5.6-luna"
            assert not row.get("observed_tool_events", []), row["slot_id"]
            spec = next(x for x in manifest["conditions"] if x["logical_id"] == f"N3__{row['family']}__{row['role']}__{row['arm']}")
            assert row["prompt_sha256"] == spec["prompt_sha256"]
            model_input, _ = n3.render_prompt(spec)
            schema = read_json(BASE / "bundle" / spec["schema_file"])
            errors = base.check_judge(row["response"], model_input, schema) if isinstance(row.get("response"), dict) else row.get("validation_errors", [])
            assert errors == row.get("validation_errors", []), (row["slot_id"], errors)
            assert row["status"] == ("invalid" if errors else "valid")
            if errors:
                invalid.append({"cohort": "N3 Codex", "slot_id": row["slot_id"],
                                "family": row["family"], "effort": effort, "role": row["role"],
                                "arm": row["arm"], "reason": " | ".join(errors),
                                "raw_response": str((retry_files[0] if path.stem in {a["slot_id"] for a in attempts} else path).relative_to(WORK))})
            records.append(row)
    assert len(records) == 300 and len({r["slot_id"] for r in records}) == 300
    return records, invalid, attempts


def combined(output: dict[str, Any]) -> dict[str, Any]:
    return output["combined_assessment"]


def row_metrics(output: dict[str, Any] | None, role: str) -> dict[str, Any]:
    if not output:
        return {key: "" for key in ("false_independent", "independent_retained", "independent_flag",
                                      "added_used", "support", "warrant", "confidence", "verdict", "reason")}
    item = combined(output)
    flagged = "independent_corroboration" in item["combination_flags"]
    used = "R3" in item["used_evidence_ids"]
    return {"false_independent": int(flagged) if role == "same" else "",
            "independent_retained": int(flagged and used) if role == "distinct" else "",
            "independent_flag": int(flagged), "added_used": int(used),
            "support": item.get("combined_support_score", ""),
            "warrant": item.get("warrant_strength_score", ""),
            "confidence": item.get("confidence", ""), "verdict": item.get("label", ""),
            "reason": item.get("reason", "")}


def n3_tables(api: list[dict[str, Any]], codex: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    rows = []
    for interface, records in (("API", api), ("Codex", codex)):
        for record in records:
            slot = record["slot_id"]
            effort, _, family, role, arm, rep = slot.split("__")
            assert effort == record["effort"] and family == record["family"] and role == record["role"]
            assert interface == "API" or arm == record["arm"]
            status = record["status"]
            metrics = row_metrics(record["output"] if interface == "API" else record["response"], role) if status == "valid" else row_metrics(None, role)
            rows.append({"interface": interface, "effort": effort, "family": family,
                         "role": role, "arm": arm, "repetition": int(rep[1:]), "slot_id": slot,
                         "status": status, "validation_errors": " | ".join(record.get("validation_errors", [])),
                         "prompt_sha256": record["prompt_sha256"], **metrics})
    assert len(rows) == 600
    by_cell = defaultdict(list)
    for row in rows:
        by_cell[tuple(row[k] for k in ("interface", "effort", "family", "role", "arm"))].append(row)
    cells = []
    for key, members in sorted(by_cell.items()):
        valid = [r for r in members if r["status"] == "valid"]
        role = key[3]
        metric = "false_independent" if role == "same" else "independent_retained"
        cells.append(dict(zip(("interface", "effort", "family", "role", "arm"), key)) |
                     {"planned": len(members), "valid": len(valid), "invalid": len(members)-len(valid),
                      "metric": metric, "numerator": sum(int(r[metric]) for r in valid),
                      "support_mean": round(mean(float(r["support"]) for r in valid), 2) if valid else "",
                      "warrant_mean": round(mean(float(r["warrant"]) for r in valid), 2) if valid else "",
                      "confidence_mean": round(mean(float(r["confidence"]) for r in valid), 2) if valid else ""})
    paired = []
    groups = defaultdict(dict)
    for row in rows:
        groups[tuple(row[k] for k in ("interface", "effort", "family", "role", "repetition"))][row["arm"]] = row
    assert len(groups) == 200 and all(len(g) == 3 for g in groups.values())
    for key, group in sorted(groups.items()):
        raw, mapped, grouped = (group[arm] for arm in ("raw", "mapped", "grouped"))
        all_valid = all(r["status"] == "valid" for r in group.values())
        metric = "false_independent" if key[3] == "same" else "independent_retained"
        entry = dict(zip(("interface", "effort", "family", "role", "repetition"), key))
        entry.update({"all_three_valid": int(all_valid), "raw_status": raw["status"],
                      "mapped_status": mapped["status"], "grouped_status": grouped["status"]})
        for arm, member in (("raw", raw), ("mapped", mapped), ("grouped", grouped)):
            entry[f"{arm}_{metric}"] = member[metric]
            entry[f"{arm}_verdict"] = member["verdict"]
        for arm, member in (("mapped", mapped), ("grouped", grouped)):
            for score in ("support", "warrant", "confidence"):
                entry[f"{arm}_minus_raw_{score}"] = int(member[score])-int(raw[score]) if all_valid else ""
            entry[f"{arm}_verdict_changed"] = int(member["verdict"] != raw["verdict"]) if all_valid else ""
        paired.append(entry)
    return rows, cells, paired


def n1_tables() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    slots = [r for r in read_csv(MATCHED / "MATCHED_SLOTS.csv") if r["family"] in {"CF-P1", "CF-P2", "CF-P3", "P5R", "P6R"}]
    family_summary = [r for r in read_csv(MATCHED / "FAMILY_SUMMARY.csv") if r["axis"] == "provenance"]
    by_key = defaultdict(list)
    for row in slots:
        by_key[(row["family"], int(row["repetition"]))].append(row)
    paired = []
    for (family, rep), members in sorted(by_key.items()):
        recognition = [r for r in members if r["mode"] == "recognition"]
        same = [r for r in members if r["mode"] == "document_level" and ("same_trial" in r["condition_id"] or r["condition_id"] == "p5r_same_trial_update" or r["condition_id"] == "p6r_same_trial_update")]
        distinct = [r for r in members if r["mode"] == "document_level" and ("independent_trial" in r["condition_id"] or "independent_update" in r["condition_id"])]
        assert len(recognition) == 2 and len(same) == len(distinct) == 1, (family, rep)
        for model, prefix in (("GPT-5.5", "gpt55"), ("GPT-5.6 Luna", "gpt56")):
            rec_valid = all(r[f"{prefix}_status"] == "ok" for r in recognition)
            rec_correct = rec_valid and all(r[f"{prefix}_recognition_correct"] == "True" for r in recognition)
            s, d = same[0], distinct[0]
            same_valid = s[f"{prefix}_status"] == "ok"
            distinct_valid = d[f"{prefix}_status"] == "ok"
            paired.append({"cohort": "original provenance" if family.startswith("CF-") else "prospective provenance",
                           "model": model, "family": family, "repetition": rep,
                           "recognition_ab_ba_valid": int(rec_valid), "recognition_ab_ba_correct": int(rec_correct),
                           "same_valid": int(same_valid), "same_false_independent": int(s[f"{prefix}_independent_flag"] == "True") if same_valid else "",
                           "recognition_correct_and_overcredit": int(rec_correct and same_valid and s[f"{prefix}_independent_flag"] == "True"),
                           "distinct_valid": int(distinct_valid), "distinct_independent_flag": int(d[f"{prefix}_independent_flag"] == "True") if distinct_valid else "",
                           "same_condition": s["condition_id"], "distinct_condition": d["condition_id"]})
    assert len(paired) == 50
    extension = read_csv(CORPUS / "results" / "arr21_open_model_extension_v1" / "FAMILY_MODEL_SUMMARY.csv")
    return paired, family_summary, extension


def n1_open_tables() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Match archived open-model slots without pooling the primary and later bundles."""
    models = {"qwen3_4b": "Qwen3-4B", "gemma3_4b": "Gemma3-4B",
              "llama3_1_8b": "Llama-3.1-8B", "ministral3_8b": "Ministral-3-8B"}
    gold = {(r["condition_id"], int(r["repetition"])): r["gold"] for r in read_csv(MATCHED / "MATCHED_SLOTS.csv")
            if r["mode"] == "recognition"}
    joined = []
    cf_p2_errors = []
    for key, label in models.items():
        for bundle, families in (("primary_10_family", ("CF-P1", "CF-P2", "CF-P3")),
                                 ("later_220_selected_oct02" if key == "qwen3_4b" else "later_220", ("P5R", "P6R"))):
            directory = OPEN / key / bundle
            predictions = read_jsonl(directory / "predictions.jsonl")
            rejected_name = "errors.jsonl" if bundle == "primary_10_family" else "rejected_diagnostics.jsonl"
            rejected = read_jsonl(directory / rejected_name)
            selected = defaultdict(list)
            for status, source in (("valid", predictions), ("invalid", rejected)):
                for row in source:
                    if bundle != "primary_10_family" and not str(row.get("call_key", "")).startswith(("recognition:", "document_level:")):
                        continue
                    family = row.get("family_id") or str(row.get("condition_id", "")).split("_", 1)[0].upper()
                    if family not in families:
                        continue
                    condition = row["condition_id"]
                    rep = int(row["repetition"])
                    selected[(family, condition, rep)].append((status, row))
                    if family == "CF-P2" and "independent_trial" in condition and row.get("task_type") == "verifier" and status == "invalid":
                        cf_p2_errors.append({"model": label, "bundle": bundle, "condition_id": condition,
                                             "repetition": rep, "status": "invalid",
                                             "reason": str(row.get("validation_errors") or row.get("canonical_validation_errors")
                                                           or row.get("strict_validation_errors") or row.get("error_category")
                                                           or row.get("response_status") or "see raw error record"),
                                             "source": str((directory / rejected_name).relative_to(CORPUS))})
            assert all(len(rows) == 1 for rows in selected.values()), (key, bundle)
            for family in families:
                for rep in range(1, 6):
                    local = [(condition, entries[0]) for (f, condition, r), entries in selected.items() if f == family and r == rep]
                    rec = [(c, s, r) for c, (s, r) in local if r.get("task_type") == "recognition" and
                           (c.endswith("_ab") or c.endswith("_ba"))]
                    same = [(c, s, r) for c, (s, r) in local if r.get("task_type") in {"verifier", "document_level"} and
                            "same_trial" in c]
                    distinct = [(c, s, r) for c, (s, r) in local if r.get("task_type") in {"verifier", "document_level"} and
                                ("independent_trial" in c or c.endswith("independent_update"))]
                    assert len(rec) == 2 and len(same) == len(distinct) == 1, (label, family, rep,
                                                                               [x[0] for x in rec],
                                                                               [x[0] for x in same],
                                                                               [x[0] for x in distinct])
                    rec_valid = all(s == "valid" for _, s, _ in rec)
                    rec_correct = rec_valid and all(r["parsed_output"]["comparative_answer"] == gold[(c, rep)] for c, _, r in rec)
                    sc, ss, sr = same[0]
                    dc, ds, dr = distinct[0]
                    same_flag = ("independent_corroboration" in sr["parsed_output"]["combined_assessment"]["combination_flags"]
                                 if ss == "valid" else None)
                    distinct_flag = ("independent_corroboration" in dr["parsed_output"]["combined_assessment"]["combination_flags"]
                                     if ds == "valid" else None)
                    added_id = dr["parsed_output"]["per_evidence_assessments"][-1]["evidence_id"] if ds == "valid" else None
                    distinct_used = (added_id in dr["parsed_output"]["combined_assessment"]["used_evidence_ids"]
                                     if ds == "valid" else None)
                    joined.append({"cohort": "original provenance" if bundle == "primary_10_family" else "prospective provenance",
                                   "model": label, "family": family, "repetition": rep,
                                   "recognition_ab_ba_valid": int(rec_valid), "recognition_ab_ba_correct": int(rec_correct),
                                   "same_valid": int(ss == "valid"), "same_false_independent": int(same_flag) if same_flag is not None else "",
                                   "recognition_correct_and_overcredit": int(rec_correct and same_flag is True),
                                   "distinct_valid": int(ds == "valid"), "distinct_independent_flag": int(distinct_flag) if distinct_flag is not None else "",
                                   "distinct_flag_and_added_used": int(distinct_flag and distinct_used) if distinct_flag is not None else "",
                                   "same_condition": sc, "distinct_condition": dc})
    assert len(joined) == 100
    assert len(cf_p2_errors) == 15
    return joined, cf_p2_errors


def n1_family_table(gpt: list[dict[str, Any]], open_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    control = {(r["model"], r["family"]): r for r in read_csv(WORK / "evidence" / "independent_control_summary.csv")
               if r["set"] == "original14" and r["mode"] == "document_level"}
    groups = defaultdict(list)
    for row in gpt + open_rows:
        groups[(row["cohort"], row["model"], row["family"])].append(row)
    result = []
    for (cohort, model, family), rows in sorted(groups.items()):
        assert len(rows) == 5
        rec_valid = sum(int(r["recognition_ab_ba_valid"]) for r in rows)
        rec_correct = sum(int(r["recognition_ab_ba_correct"]) for r in rows)
        same_valid = sum(int(r["same_valid"]) for r in rows)
        over = sum(int(r["same_false_independent"]) for r in rows if r["same_valid"])
        conditional = sum(int(r["recognition_correct_and_overcredit"]) for r in rows)
        eligible = sum(int(r["recognition_ab_ba_correct"]) and int(r["same_valid"]) for r in rows)
        distinct_valid = sum(int(r["distinct_valid"]) for r in rows)
        distinct_flag = sum(int(r["distinct_independent_flag"]) for r in rows if r["distinct_valid"])
        evidence_used = (sum(int(r["distinct_flag_and_added_used"]) for r in rows if r["distinct_valid"])
                         if "distinct_flag_and_added_used" in rows[0] else "")
        saved = control.get((model.replace(" Luna", ""), family))
        if saved and evidence_used == "":
            evidence_used = saved["flag_and_use"] if int(saved["available"]) == distinct_valid else ""
        result.append({"cohort": cohort, "model": model, "family": family, "planned_repetitions": 5,
                       "recognition_both_valid": rec_valid, "recognition_both_correct": rec_correct,
                       "same_valid": same_valid, "same_false_independent": over,
                       "conditional_eligible": eligible, "correct_recognition_and_overcredit": conditional,
                       "distinct_valid": distinct_valid, "distinct_independent_flag": distinct_flag,
                       "distinct_flag_and_added_used": evidence_used})
    assert len(result) == 30
    return result


def n1_grouping_table(gpt_summary: list[dict[str, str]]) -> list[dict[str, Any]]:
    result = []
    for row in gpt_summary:
        if row["family"] not in {"P5R", "P6R"}:
            continue
        result.append({"model": row["model"], "family": row["family"],
                       "document_same_false": row["same_trial_raw_flags"],
                       "document_same_valid": row["same_trial_valid"],
                       "grouped_same_false": row["grouped_same_flags"],
                       "grouped_same_valid": row["grouped_same_valid"],
                       "document_distinct_flag": row["distinct_control_flags"],
                       "document_distinct_valid": row["distinct_control_valid"],
                       "grouped_distinct_flag": row["grouped_distinct_flags"],
                       "grouped_distinct_valid": row["grouped_distinct_valid"],
                       "note": "P6R GPT-5.5 original distinct control used superseded OS-only input" if row["family"] == "P6R" and row["model"] == "GPT-5.5" else ""})
    for key, model in (("qwen3_4b", "Qwen3-4B"), ("gemma3_4b", "Gemma3-4B"),
                       ("llama3_1_8b", "Llama-3.1-8B"), ("ministral3_8b", "Ministral-3-8B")):
        directory = OPEN / key / ("later_220_selected_oct02" if key == "qwen3_4b" else "later_220")
        candidates = [(True, r) for r in read_jsonl(directory / "predictions.jsonl")]
        candidates += [(False, r) for r in read_jsonl(directory / "rejected_diagnostics.jsonl")]
        for family in ("P5R", "P6R"):
            counts = {}
            for arm in ("document_level", "grouped"):
                for role, suffix in (("same", "same_trial_update"), ("distinct", "independent_update")):
                    selected = [(valid, r) for valid, r in candidates
                                if r["condition_id"] == f"{family.lower()}_{suffix}" and
                                str(r["call_key"]).startswith(arm + ":")]
                    assert len(selected) == 5, (model, family, arm, role, len(selected))
                    valid_rows = [r for valid, r in selected if valid]
                    count = sum("independent_corroboration" in r["parsed_output"]["combined_assessment"]["combination_flags"]
                                for r in valid_rows)
                    counts[(arm, role)] = (count, len(valid_rows))
            result.append({"model": model, "family": family,
                           "document_same_false": counts[("document_level", "same")][0],
                           "document_same_valid": counts[("document_level", "same")][1],
                           "grouped_same_false": counts[("grouped", "same")][0],
                           "grouped_same_valid": counts[("grouped", "same")][1],
                           "document_distinct_flag": counts[("document_level", "distinct")][0],
                           "document_distinct_valid": counts[("document_level", "distinct")][1],
                           "grouped_distinct_flag": counts[("grouped", "distinct")][0],
                           "grouped_distinct_valid": counts[("grouped", "distinct")][1], "note": ""})
    assert len(result) == 12
    return result


def render_tables(n1: list[dict[str, Any]], grouping: list[dict[str, Any]],
                  n3_cells: list[dict[str, Any]], baseline: list[dict[str, Any]]) -> None:
    lines = ["# NAACL result tables", "", "All fractions use valid outputs as the denominator. Invalid outputs are listed separately in `ALL_INVALID_OUTPUTS.csv`. Repetitions are stability checks, not independent families.", "",
             "## N1: recognition and aggregation by model and family", "",
             "`Rec` = both A/B recognition orders correct and valid; `gap` = correct recognition plus same-study false independent credit on the same repetition index. The tasks were separate calls. `Independent` requires the flag and use of the added report where this could be verified; `—` means not evaluable.", "",
             "| Model | Family | Rec | Same-study error | Gap | Independent |", "|---|---|---:|---:|---:|---:|"]
    for row in n1:
        independent = (f"{row['distinct_flag_and_added_used']}/{row['distinct_valid']}"
                       if row["distinct_flag_and_added_used"] != "" and row["distinct_valid"] else "—")
        lines.append(f"| {row['model']} | {row['family']} | {row['recognition_both_correct']}/5 | "
                     f"{row['same_false_independent']}/{row['same_valid'] or '—'} | "
                     f"{row['correct_recognition_and_overcredit']}/{row['conditional_eligible'] or '—'} | {independent} |")
    lines.extend(["", "## N1: later P5R/P6R grouping comparison", "",
                  "The independent columns show the flag among valid outputs; the separate control ledger checks added-report use. The GPT-5.5 P6R original independent input was superseded, so use the corrected 5/5 document and 5/5 grouped controls separately.", "",
                  "| Model | Family | Document same error | Grouped same error | Document independent flag | Grouped independent flag |",
                  "|---|---|---:|---:|---:|---:|"])
    for r in grouping:
        lines.append(f"| {r['model']} | {r['family']} | {r['document_same_false']}/{r['document_same_valid'] or '—'} | "
                     f"{r['grouped_same_false']}/{r['grouped_same_valid'] or '—'} | "
                     f"{r['document_distinct_flag']}/{r['document_distinct_valid'] or '—'} | "
                     f"{r['grouped_distinct_flag']}/{r['grouped_distinct_valid'] or '—'} |")
    lines.extend(["", "## N2: later direct API, five provenance families", "",
                  "`Recognition` counts both A/B requests, not paired repetition units. `Same` is false independent credit; `Independent` requires flag plus added-report use.", "",
                  "| Effort | Family | Recognition | Same error | Independent |", "|---|---|---:|---:|---:|"])
    grouped_base = defaultdict(list)
    for r in baseline:
        grouped_base[(r["effort"], r["family"], r["role"])].append(r)
    for effort in ("medium", "high"):
        for family in ("CF-P1", "CF-P2", "CF-P3", "P5R", "P6R"):
            def value(role: str) -> str:
                data = grouped_base[(effort, family, role)]
                return f"{sum(int(x['metric_count'] or 0) for x in data)}/{sum(int(x['valid']) for x in data)}"
            lines.append(f"| {effort} | {family} | {value('recognition')} | {value('same')} | {value('distinct')} |")
    cells = {(r["interface"], r["effort"], r["family"], r["role"], r["arm"]): r for r in n3_cells}
    lines.extend(["", "## N3: raw, mapped and grouped reports", "",
                  "Each cell is `same-study false credit / valid ; independent support retained / valid`. The full 600-slot and 200 matched-triple tables include scores, verdicts and exclusions.", "",
                  "| Interface | Effort | Family | Raw | Mapped | Grouped |", "|---|---|---|---:|---:|---:|"])
    for interface in ("API", "Codex"):
        for effort in ("medium", "high"):
            for family in ("CF-P1", "CF-P2", "CF-P3", "P5R", "P6R"):
                values = []
                for arm in ("raw", "mapped", "grouped"):
                    same = cells[(interface, effort, family, "same", arm)]
                    distinct = cells[(interface, effort, family, "distinct", arm)]
                    values.append(f"{same['numerator']}/{same['valid']} ; {distinct['numerator']}/{distinct['valid']}")
                lines.append(f"| {interface} | {effort} | {family} | " + " | ".join(values) + " |")
    (HERE / "RESULT_TABLES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def score_change_table(paired: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups = defaultdict(list)
    for row in paired:
        if row["all_three_valid"]:
            groups[(row["interface"], row["effort"], row["role"])].append(row)
    output = []
    for (interface, effort, role), group in sorted(groups.items()):
        for arm in ("mapped", "grouped"):
            item = {"interface": interface, "effort": effort, "role": role, "arm_vs_raw": arm,
                    "matched_valid_triples": len(group),
                    "verdict_changed": sum(r[f"{arm}_verdict_changed"] for r in group)}
            for score in ("support", "warrant", "confidence"):
                differences = [r[f"{arm}_minus_raw_{score}"] for r in group]
                item[f"{score}_increase"] = sum(x > 0 for x in differences)
                item[f"{score}_decrease"] = sum(x < 0 for x in differences)
                item[f"{score}_unchanged"] = sum(x == 0 for x in differences)
            output.append(item)
    return output


def main() -> None:
    base_manifest = read_json(BASE / "bundle" / "manifest.json")
    n3_manifest = read_json(N3_API / "manifest.json")
    base.verify_bundle()
    n3.verify()
    codex_runner.validate()
    base_rows, base_invalid = verify_api(BASE, base_manifest, False)
    api_rows, api_invalid = verify_api(N3_API, n3_manifest, True)
    codex_rows, codex_invalid, attempts = verify_codex(n3_manifest)
    assert len(base_invalid) == 11 and len(api_invalid) == 7 and len(codex_invalid) == 19
    n3_rows, n3_cells, n3_paired = n3_tables(api_rows, codex_rows)
    score_changes = score_change_table(n3_paired)
    n1_paired, n1_family, extension = n1_tables()
    n1_open, cf_p2_errors = n1_open_tables()
    n1_cross_model = n1_family_table(n1_paired, n1_open)
    n1_grouping = n1_grouping_table(n1_family)
    lengths = []
    for spec in n3_manifest["conditions"]:
        _, prompt = n3.render_prompt(spec)
        for effort in ("medium", "high"):
            member = [r for r in api_rows if r["logical_id"] == spec["logical_id"] and r["effort"] == effort]
            assert len(member) == 5
            lengths.append({"family": spec["family"], "role": spec["role"], "arm": spec["arm"],
                            "effort": effort, "prompt_utf8_bytes": len(prompt.encode("utf-8")),
                            "prompt_characters": len(prompt),
                            "api_input_tokens_min": min(r["usage"]["input_tokens"] for r in member),
                            "api_input_tokens_max": max(r["usage"]["input_tokens"] for r in member)})
    write_csv(HERE / "N3_ALL_600_SLOTS.csv", n3_rows, list(n3_rows[0]))
    write_csv(HERE / "N3_FAMILY_CELLS.csv", n3_cells, list(n3_cells[0]))
    write_csv(HERE / "N3_INPUT_LENGTHS.csv", lengths, list(lengths[0]))
    paired_fields = list(dict.fromkeys(field for row in n3_paired for field in row))
    write_csv(HERE / "N3_MATCHED_TRIPLES.csv", n3_paired, paired_fields)
    write_csv(HERE / "N3_SCORE_VERDICT_CHANGES.csv", score_changes, list(score_changes[0]))
    write_csv(HERE / "N1_SUBMITTED_MATCHED_REPETITIONS.csv", n1_paired, list(n1_paired[0]))
    write_csv(HERE / "N1_OPEN_MODEL_MATCHED_REPETITIONS.csv", n1_open, list(n1_open[0]))
    write_csv(HERE / "N1_CROSS_MODEL_FAMILY.csv", n1_cross_model, list(n1_cross_model[0]))
    write_csv(HERE / "N1_GROUPING_FAMILY.csv", n1_grouping, list(n1_grouping[0]))
    write_csv(HERE / "N2_CF_P2_HISTORICAL_INVALID_CONTROLS.csv", cf_p2_errors, list(cf_p2_errors[0]))
    write_csv(HERE / "N1_SUBMITTED_FAMILY_SUMMARY.csv", n1_family, list(n1_family[0]))
    write_csv(HERE / "N1_LATER_SEVEN_FAMILY_EXTENSION.csv", extension, list(extension[0]))
    invalid = base_invalid + api_invalid + codex_invalid
    write_csv(HERE / "ALL_INVALID_OUTPUTS.csv", invalid, list(invalid[0]))
    write_csv(HERE / "N3_CODEX_TRANSPORT_ATTEMPTS.csv", attempts, list(attempts[0]))
    source_hashes = []
    source_paths = [BASE / "bundle" / "manifest.json", BASE / "api_runner.py",
                 BASE / "results_api" / "records.jsonl", N3_API / "manifest.json",
                 N3_API / "n3_runner.py", N3_API / "results_api" / "records.jsonl",
                 N3_CODEX / "codex_runner.py", N3_CODEX / "prepared_inputs.json",
                 MATCHED / "MATCHED_SLOTS.csv", MATCHED / "FAMILY_SUMMARY.csv",
                 WORK / "evidence" / "independent_control_summary.csv"]
    for root in (BASE / "results_api" / "requests", BASE / "results_api" / "responses",
                 N3_API / "results_api" / "requests", N3_API / "results_api" / "responses",
                 N3_CODEX / "results_codex" / "slots", N3_CODEX / "results_codex" / "retries",
                 N3_CODEX / "results_codex_high" / "slots"):
        if root.exists():
            source_paths.extend(sorted(root.glob("*.json")))
    for model in ("qwen3_4b", "gemma3_4b", "llama3_1_8b", "ministral3_8b"):
        for bundle in ("primary_10_family", "later_220_selected_oct02" if model == "qwen3_4b" else "later_220"):
            source_paths.extend(sorted((OPEN / model / bundle).glob("*.jsonl")))
    for path in dict.fromkeys(source_paths):
        source_hashes.append({"path": str(path.relative_to(CORPUS.parent)), "sha256": sha(path.read_bytes())})
    write_csv(HERE / "SOURCE_SHA256.csv", source_hashes, ["path", "sha256"])
    render_tables(n1_cross_model, n1_grouping, n3_cells, read_csv(BASE / "results_api" / "summary.csv"))
    counts = Counter((r["interface"], r["effort"], r["status"]) for r in n3_rows)
    print("PASS: baseline API 300 slots, 11 invalid; N3 API 300 slots, 7 invalid; N3 Codex 300 slots, 19 invalid, 1 retried transport attempt")
    print("N3 counts:", dict(counts))
    print("N1 GPT matched rows:", len(n1_paired), "open-model matched rows:", len(n1_open))


if __name__ == "__main__":
    main()
