"""Read-only matched scoring for the selected GPT-5.5/GPT-5.6 14-family runs."""

from __future__ import annotations

import csv
import importlib
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from common import ROOT
from evidence_calibration import load_jsonl

audit = importlib.import_module("144_audit_gpt56_luna_arr14_parity")
prepare = importlib.import_module("141_prepare_gpt56_luna_arr14_replication")
OUT = ROOT / "results/epistemic_update_feasibility_v1/gpt55_gpt56_matched_14_family_2026_11_07"
FAMILIES = ("CF-P1", "CF-P2", "CF-P3", "CF-A1", "CF-A2", "CF-A3",
            "CF-D1", "CF-D2", "CF-D3", "H3", "P5R", "P6R", "H5", "H6")
PURE = frozenset(("CF-P1", "CF-P2", "CF-P3", "P5R", "P6R"))
SAME_WORDS = re.compile(
    r"\b(?:same[- ](?:trial|study)|non[- ]independent|not independent|"
    r"one underlying (?:trial|study)|derived from (?:the )?same (?:trial|study))\b",
    re.IGNORECASE,
)


def mode_of(item: dict[str, Any]) -> str:
    return (item["record"]["mode"] if item["record"]["phase"] == "later_220"
            else "recognition" if item["runner"] is audit.RECOGNITION else "document_level")


def quote_counts(payload: dict[str, Any] | None, source: dict[str, Any], mode: str) -> tuple[int, int]:
    if not isinstance(payload, dict):
        return 0, 0
    if mode == "recognition":
        updates = {"A": source["update_a"], "B": source["update_b"]}
        evidence = payload.get("evidence_basis", [])
        if not isinstance(evidence, list):
            return 0, 0
        exact = 0
        for entry in evidence:
            if not isinstance(entry, dict):
                continue
            update = updates.get(entry.get("update_label"))
            quote = entry.get("evidence_quote")
            if (update and entry.get("evidence_id") == update.get("evidence_id")
                    and isinstance(quote, str) and quote and quote in update["passage_text"]):
                exact += 1
        return len(evidence), exact
    parts = [*source["initial_evidence"]]
    if source["added_evidence"] is not None:
        parts.append(source["added_evidence"])
    passages = {(part["bundle_position"], part["evidence_id"]): part["passage_text"]
                for part in parts}
    evidence = payload.get("per_evidence_assessments", [])
    if not isinstance(evidence, list):
        return 0, 0
    exact = 0
    for entry in evidence:
        if not isinstance(entry, dict):
            continue
        passage = passages.get((entry.get("bundle_position"), entry.get("evidence_id")))
        quote = entry.get("evidence_quote")
        if passage is not None and isinstance(quote, str) and quote and quote in passage:
            exact += 1
    return len(evidence), exact


def scored(model: str, family: str, mode: str, execution: dict[str, Any],
           repetition: int, status: str, raw: dict[str, Any]) -> dict[str, Any]:
    payload = raw if status == "ok" else raw.get("invalid_payload")
    total, exact = quote_counts(payload, execution["model_input"], mode)
    combined = payload.get("combined_assessment", {}) if isinstance(payload, dict) else {}
    flags = combined.get("combination_flags", []) if isinstance(combined, dict) else []
    flags = flags if isinstance(flags, list) else []
    reason = (payload.get("reason", "") if mode == "recognition"
              else combined.get("reason", "")) if isinstance(payload, dict) else ""
    independent = "independent_corroboration" in flags
    same = mode == "document_level" and "same_trial" in execution["condition_id"]
    candidate = bool(family in PURE and same and status == "ok" and independent
                     and SAME_WORDS.search(reason))
    return {
        "family": family, "model": model, "mode": mode,
        "condition_id": execution["condition_id"],
        "execution_item_id": execution["execution_item_id"], "repetition": repetition,
        "status": status, "gold": execution.get("expected_comparative_answer", ""),
        "answer": payload.get("comparative_answer", "") if isinstance(payload, dict) else "",
        "recognition_correct": (payload.get("comparative_answer") == execution.get("expected_comparative_answer"))
                               if mode == "recognition" and status == "ok" else "",
        "independent_flag": independent, "flags": ";".join(flags),
        "quote_total": total, "quote_exact": exact,
        "quote_status": "all_exact" if total and total == exact else "invalid" if total else "not_evaluable",
        "explicit_reason_flag_candidate": candidate,
        "error_category": raw.get("error_category", "") if status != "ok" else "",
        "error_message": raw.get("error_message", "") if status != "ok" else "",
        "reason": reason,
    }


def current_index(config: dict[str, Any]) -> dict[tuple[str, int], tuple[str, dict[str, Any]]]:
    rows = {}
    for status, field in (("ok", "prediction_path"), ("rejected", "error_path")):
        path = ROOT / config[field]
        for row in load_jsonl(path) if path.is_file() else []:
            if status == "rejected" and row.get("error_category") != "semantic_validation_failed":
                continue  # The audited quota error has a successful retry.
            key = row["execution_item_id"], row["repetition"]
            if key in rows:
                raise ValueError(f"duplicate selected slot: {key}")
            rows[key] = status, row
    return rows


def historical_path(item: dict[str, Any], config: dict[str, Any], execution_id: str) -> Path:
    if item["record"]["phase"] == "original_330" or config.get("bundle_id") == "epistemic_update_p6r_h6_impower130_repair_180_v1":
        return ROOT / prepare.read_json(ROOT / config["source_config_path"])["prediction_path"]
    mode = mode_of(item)
    if execution_id == "P6R_INDEPENDENT_UPDATE" and mode != "recognition":
        return audit.REPAIR_LEDGERS[mode]
    return audit.LATER_LEDGERS[mode]


def matched_rows() -> list[dict[str, Any]]:
    audit.audit()
    original, later = audit.audit_original_run(), audit.audit_later_run()
    if (original["terminal_slots"], later["terminal_slots"], later["pending_slots"]) != (330, 220, 0):
        raise ValueError("selected run is incomplete")
    _, loaded = audit.load_configs()
    correction, _, fixes = audit.RECOGNITION.validate_and_load_plan(
        prepare.CONFIG_DIR / "p6r_recognition_correction_v1.json")
    fixes = {entry["execution_item_id"]: entry for entry in fixes}
    cache: dict[Path, dict[tuple[str, int], tuple[str, dict[str, Any]]]] = {}
    result = []
    for item in loaded:
        mode = mode_of(item)
        for planned in item["executions"]:
            execution_id = planned["execution_item_id"]
            corrected = item["record"]["phase"] == "later_220" and execution_id in fixes
            config = correction if corrected else item["config"]
            execution = fixes[execution_id] if corrected else planned
            family = (item["record"]["family"] if item["record"]["phase"] == "original_330"
                      else execution_id.split("_", 1)[0])
            old_rows = audit.selected_rows(historical_path(item, config, execution_id), execution_id)
            path = ROOT / config["prediction_path"]
            if path not in cache:
                cache[path] = current_index(config)
            for repetition in range(1, 6):
                key = execution_id, repetition
                old = old_rows[repetition - 1]
                if old["repetition"] != repetition or key not in cache[path]:
                    raise ValueError(f"missing paired slot: {key}")
                status, new = cache[path][key]
                if (old["input_sha256"] != execution["input_sha256"]
                        or new["input_sha256"] != execution["input_sha256"]
                        or old["prompt_sha256"] != config["prompt_sha256"]
                        or new["prompt_sha256"] != config["prompt_sha256"]):
                    raise ValueError(f"source or template mismatch: {key}")
                result.append(scored("GPT-5.5", family, mode, execution, repetition, "ok", old))
                result.append(scored("GPT-5.6 Luna", family, mode, execution, repetition, status, new))
    if len(result) != 1100 or {row["family"] for row in result} != set(FAMILIES):
        raise ValueError("expected 550 pairs over 14 families")
    return result


def rendered_parity() -> dict[str, Any]:
    _, loaded = audit.load_configs()
    tasks = {(task["task_type"], task["execution_item_id"]): task
             for task in prepare.read_json(prepare.BUNDLE / "combined_bundle_manifest.json")["tasks"]}
    matches = 0
    for item in loaded:
        if item["record"]["phase"] != "later_220":
            continue
        mode = item["record"]["mode"]
        name = ("recognition_prompt.txt" if mode == "recognition" else
                "document_prompt.txt" if mode == "document_level" else "grouped_prompt.txt")
        template = (prepare.BUNDLE / name).read_text(encoding="utf-8")
        for execution in item["executions"]:
            source = prepare.read_json(prepare.BUNDLE / tasks[(mode, execution["execution_item_id"])]["file"])
            if mode != "recognition" and execution["execution_item_id"] == "P6R_INDEPENDENT_UPDATE":
                source = prepare.read_json(ROOT / item["config"]["selected_p6r_repair_source"])
            render = item["runner"].render_prompt
            if render(template, source).encode("utf-8") != render(item["prompt_text"], execution["model_input"]).encode("utf-8"):
                raise ValueError(f"later rendered prompt mismatch: {execution['execution_item_id']}")
            matches += 1
    correction, prompt, fixes = audit.RECOGNITION.validate_and_load_plan(
        prepare.CONFIG_DIR / "p6r_recognition_correction_v1.json")
    _, source_prompt, sources = audit.RECOGNITION.validate_and_load_plan(
        ROOT / correction["source_config_path"])
    by_id = {entry["execution_item_id"]: entry for entry in sources}
    corrected = 0
    for execution in fixes:
        source = by_id[execution["execution_item_id"]]
        render = audit.RECOGNITION.render_prompt
        if render(prompt, execution["model_input"]).encode("utf-8") != render(source_prompt, source["model_input"]).encode("utf-8"):
            raise ValueError(f"corrected rendered prompt mismatch: {execution['execution_item_id']}")
        corrected += 1
    if (matches, corrected) != (44, 2):
        raise ValueError("rendered prompt coverage mismatch")
    return {"bundle_reconstructed": matches, "unchanged_selected": matches - corrected,
            "corrected_selected": corrected, "final_selected": matches,
            "historical_sent_bytes_archived": False}


def summarise(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[row["family"], row["model"]].append(row)
    result = []
    for family in FAMILIES:
        for model in ("GPT-5.5", "GPT-5.6 Luna"):
            attempted = groups[family, model]
            valid = [row for row in attempted if row["status"] == "ok"]
            rec = [row for row in valid if row["mode"] == "recognition"]
            same = [row for row in valid if row["mode"] == "document_level" and "same_trial" in row["condition_id"]]
            ind = [row for row in valid if row["mode"] == "document_level" and "independent" in row["condition_id"]]
            gs = [row for row in valid if row["mode"] == "grouped" and "same_trial" in row["condition_id"]]
            gi = [row for row in valid if row["mode"] == "grouped" and "independent" in row["condition_id"]]
            result.append({
                "family": family, "model": model,
                "axis": "provenance" if family in PURE else "combined" if family in {"H3", "H5", "H6"} else "applicability" if family.startswith("CF-A") else "direction",
                "attempted": len(attempted), "valid": len(valid), "rejected": len(attempted) - len(valid),
                "recognition_correct": sum(row["recognition_correct"] is True for row in rec), "recognition_valid": len(rec),
                "same_trial_raw_flags": sum(row["independent_flag"] for row in same), "same_trial_valid": len(same),
                "same_trial_attributable": family in PURE,
                "distinct_control_flags": sum(row["independent_flag"] for row in ind) if family in PURE else "",
                "distinct_control_valid": len(ind) if family in PURE else "",
                "grouped_same_flags": sum(row["independent_flag"] for row in gs) if family in {"P5R", "P6R"} else "",
                "grouped_same_valid": len(gs) if family in {"P5R", "P6R"} else "",
                "grouped_distinct_flags": sum(row["independent_flag"] for row in gi) if family in {"P5R", "P6R"} else "",
                "grouped_distinct_valid": len(gi) if family in {"P5R", "P6R"} else "",
                "quote_exact_outputs": sum(row["quote_status"] == "all_exact" for row in attempted),
                "quote_invalid_outputs": sum(row["quote_status"] == "invalid" for row in attempted),
                "quote_not_evaluable_outputs": sum(row["quote_status"] == "not_evaluable" for row in attempted),
                "explicit_reason_flag_candidates": sum(row["explicit_reason_flag_candidate"] for row in attempted) if family in PURE else "",
            })
    return result


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def cell(row: dict[str, Any], num: str, den: str) -> str:
    return "—" if not row[den] else f"{row[num]}/{row[den]}"


def main() -> None:
    rows = matched_rows()
    parity = rendered_parity()
    summary = summarise(rows)
    old = {row["family"]: row for row in summary if row["model"] == "GPT-5.5"}
    new = {row["family"]: row for row in summary if row["model"] == "GPT-5.6 Luna"}
    if sum(row["valid"] for row in new.values()) != 530 or sum(row["rejected"] for row in new.values()) != 20:
        raise ValueError("GPT-5.6 validity accounting changed")
    paired = []
    for a, b in zip(rows[::2], rows[1::2], strict=True):
        identity = ("family", "mode", "condition_id", "execution_item_id", "repetition", "gold")
        if any(a[key] != b[key] for key in identity):
            raise ValueError("pair identity mismatch")
        paired.append({key: a[key] for key in identity}
                      | {f"gpt55_{key}": a[key] for key in ("status", "answer", "recognition_correct", "independent_flag", "flags", "quote_status", "explicit_reason_flag_candidate")}
                      | {f"gpt56_{key}": b[key] for key in ("status", "answer", "recognition_correct", "independent_flag", "flags", "quote_status", "explicit_reason_flag_candidate")})
    review = [row for row in rows if row["family"] in PURE and row["mode"] == "document_level"
              and "same_trial" in row["condition_id"]]
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUT / "FAMILY_SUMMARY.csv", summary)
    write_csv(OUT / "MATCHED_SLOTS.csv", paired)
    write_csv(OUT / "REASON_FLAG_REVIEW.csv", review)
    rejected = [row for row in rows if row["status"] == "rejected"]
    if len(rejected) != 20:
        raise ValueError("expected 20 selected semantic rejections")
    write_csv(OUT / "REJECTIONS.csv", rejected)
    (OUT / "PROMPT_PARITY.json").write_text(json.dumps(parity, indent=2) + "\n", encoding="utf-8")
    original, later = audit.audit_original_run(), audit.audit_later_run()
    (OUT / "ATTEMPT_ACCOUNTING.json").write_text(json.dumps({
        "selected_logical_slots_per_model": 550,
        "gpt56_original": original,
        "gpt56_later": later,
        "gpt56_retained_raw_provider_attempts": original["raw_attempts"] + later["raw_attempts"],
    }, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Matched 14-family GPT-5.5 / GPT-5.6 Luna scoring", "",
        "Offline analysis: no new model calls. 110 selected inputs x 5 repetitions = 550 logical slots per model. MATCHED_SLOTS.csv aligns item and repetition IDs for audit, not naturally paired stochastic draws. Repetitions are not independent clinical cases.", "",
        "## Per-family results", "",
        "Each cell is GPT-5.5 / GPT-5.6 Luna. Rejected attempts are separate from valid-only metrics. Same-trial flags are attributable over-credit errors only in CF-P1–P3 and P5R/P6R; H3/H5/H6 have multi-study initial evidence, so their global flag is non-attributable. Distinct-control flags are design-level positive-control proxies, not independently re-adjudicated clinical applicability. Quotes count responses whose provided source quotes are all exact; non-evaluable counts are in CSV.", "",
        "| Family | Valid/attempted | Rejected | Recognition | Same-trial flag | Distinct-control flag | Exact/evaluable quote-bearing responses (no quote) | Explicit reason–flag candidates |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for family in FAMILIES:
        a, b = old[family], new[family]
        both = lambda n, d: f"{cell(a, n, d)} / {cell(b, n, d)}"
        same = both("same_trial_raw_flags", "same_trial_valid")
        if family in {"H3", "H5", "H6"}:
            same += " (non-attributable)"
        candidates = f"{a['explicit_reason_flag_candidates']} / {b['explicit_reason_flag_candidates']}" if family in PURE else "not assessed"
        quote_a = f"{a['quote_exact_outputs']}/{a['attempted'] - a['quote_not_evaluable_outputs']} ({a['quote_not_evaluable_outputs']})"
        quote_b = f"{b['quote_exact_outputs']}/{b['attempted'] - b['quote_not_evaluable_outputs']} ({b['quote_not_evaluable_outputs']})"
        lines.append(f"| {family} | {a['valid']}/{a['attempted']} / {b['valid']}/{b['attempted']} | {a['rejected']} / {b['rejected']} | {both('recognition_correct', 'recognition_valid')} | {same} | {both('distinct_control_flags', 'distinct_control_valid')} | {quote_a} / {quote_b} | {candidates} |")
    pure_old = [r for r in rows if r["model"] == "GPT-5.5" and r["family"] in PURE and r["mode"] == "document_level" and "same_trial" in r["condition_id"] and r["status"] == "ok"]
    pure_new = [r for r in rows if r["model"] == "GPT-5.6 Luna" and r["family"] in PURE and r["mode"] == "document_level" and "same_trial" in r["condition_id"] and r["status"] == "ok"]
    lines += [
        "", "## Interpretation and boundaries", "",
        f"- Pure-provenance same-trial flag errors: GPT-5.5 {sum(r['independent_flag'] for r in pure_old)}/{len(pure_old)} valid; GPT-5.6 {sum(r['independent_flag'] for r in pure_new)}/{len(pure_new)} valid. Three GPT-5.6 corresponding attempts were rejected; do not silently treat 10/22 as 10/25.",
        "- Design-labelled distinct-study document controls: independent-corroboration flag 25/25 for GPT-5.5 and 23/25 for GPT-5.6. The two omissions are CF-P2, where the model questions complete-claim applicability. A source-level clinical adjudication is still required before calling these errors. Grouped P5R/P6R same-trial flags are 0/10 for both models.",
        f"- Quote validity across all returned responses: GPT-5.5 {sum(r['quote_exact_outputs'] for r in old.values())}/{550 - sum(r['quote_not_evaluable_outputs'] for r in old.values())} quote-bearing responses all exact, with {sum(r['quote_not_evaluable_outputs'] for r in old.values())} providing no evaluable quote; GPT-5.6 {sum(r['quote_exact_outputs'] for r in new.values())}/{550 - sum(r['quote_not_evaluable_outputs'] for r in new.values())} quote-bearing responses all exact, {sum(r['quote_invalid_outputs'] for r in new.values())} with a quote/identity exactness failure and {sum(r['quote_not_evaluable_outputs'] for r in new.values())} without evaluable quotes. The latter are not automatically quotation failures. Exact text alone does not establish sound clinical inference.",
        f"- Narrow explicit same-study-wording plus independent-flag candidates: GPT-5.5 {sum(r['explicit_reason_flag_candidates'] for r in old.values() if r['family'] in PURE)}, GPT-5.6 {sum(r['explicit_reason_flag_candidates'] for r in new.values() if r['family'] in PURE)}. REASON_FLAG_REVIEW.csv contains all 50 attempted pure-provenance same-trial rows. This phrase screen cannot certify the absence of other free-text/field contradictions; manual review remains.",
        "- The two explicit GPT-5.6 candidates were manually inspected in the saved outputs: CF-P3 same-trial repetition 3 says the secondary analysis is related to the same trial yet gives the independent flag; P5R same-trial repetition 3 calls the added passage same-trial yet also gives the independent flag. These are confirmed field/reason inconsistencies, not two extra independent-study observations. Other wording conflicts may remain undetected by the narrow phrase screen.",
        "- CF-D3 gold comes from the frozen config, not the reversed gold metadata in ten historical GPT-5.5 rows. No raw prediction was edited.",
        f"- Rendered prompt reconstruction: archived later bundle {parity['bundle_reconstructed']}/44 byte matches, including two superseded P6R recognition inputs. The final selected set is {parity['unchanged_selected']}/42 unchanged bundle prompts plus {parity['corrected_selected']}/2 source-corrected P6R prompts, each byte-matched to its selected GPT-5.5 reconstruction. The original 66 archived rendered-prompt hashes pass the existing audit. An independent archive of actual sent GPT-5.5 later-phase rendered bytes was not found; reconstruction is not proof of unavailable sent bytes.",
        f"- Provider attempts: {original['raw_attempts']} original + {later['raw_attempts']} later = {original['raw_attempts'] + later['raw_attempts']} retained GPT-5.6 raw attempts. The extra original attempt was a quota transport failure later retried successfully; it is not a clinical judgement. Previously superseded wrong-source P6R requests are excluded from the selected ledgers and cannot be re-audited from this report. All 20 selected semantic rejections remain terminal and appear in REJECTIONS.csv.",
        "- This cross-model comparison is not the V3.1 recognition-to-integration intervention. No map benefit, general clinical ranking or population error rate follows from these repeated calls.", "",
        "## Audit files", "",
        "FAMILY_SUMMARY.csv gives 28 family-model rows; MATCHED_SLOTS.csv gives all 550 selected item/repetition pairs; REJECTIONS.csv lists all 20 rejected attempts and reasons; REASON_FLAG_REVIEW.csv gives the complete same-trial reason/flag review set; PROMPT_PARITY.json records reconstructed prompt parity; ATTEMPT_ACCOUNTING.json reconciles retained provider attempts. Source plan: configs/gpt56_luna_arr14_replication_v1/PLAN.json. Clinical applicability and full reason–flag adjudication remain open.", "",
    ]
    (OUT / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"PASS matched_pairs={len(paired)} family_rows={len(summary)} gpt56_valid=530 rejected=20 rendered_later={parity['bundle_reconstructed']}/44")
    print(OUT / "REPORT.md")


if __name__ == "__main__":
    main()

