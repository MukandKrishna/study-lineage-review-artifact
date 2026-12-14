"""Three-arm source-presentation test on five frozen provenance families.

Run --freeze once, --validate before spending, then --run with the explicit gate.
The completed direct-API runner supplies transport, response validation and
append-only request/response logging; its SHA-256 is frozen in this manifest.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "direct_api_gpt56_luna_medium_high_300"
SOURCE_RUNNER = SOURCE / "api_runner.py"
SOURCE_BUNDLE = SOURCE / "bundle"
MANIFEST = ROOT / "manifest.json"
RESULTS = ROOT / "results_api"
ROLES = ("same", "distinct")
ARMS = ("raw", "mapped", "grouped")
FAMILIES = ("CF-P1", "CF-P2", "CF-P3", "P5R", "P6R")

spec = importlib.util.spec_from_file_location("frozen_api_runner", SOURCE_RUNNER)
if spec is None or spec.loader is None:
    raise RuntimeError("Cannot load the existing direct-API runner")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_rows() -> list[dict[str, Any]]:
    source_manifest = base.read_json(SOURCE_BUNDLE / "manifest.json")
    rows = [r for r in source_manifest["conditions"] if r["role"] in ROLES]
    if len(rows) != 10 or {(r["family"], r["role"]) for r in rows} != {
        (family, role) for family in FAMILIES for role in ROLES
    }:
        raise ValueError("Expected one same-study and one independent update per family")
    for row in rows:
        for key, hash_key in (("input_file", "input_sha256"),
                              ("prompt_file", "prompt_sha256"),
                              ("schema_file", "schema_sha256")):
            if digest(SOURCE_BUNDLE / row[key]) != row[hash_key]:
                raise ValueError(f"Source bundle changed: {row['logical_id']} {key}")
        evidence = base.read_json(SOURCE_BUNDLE / row["input_file"])
        if len(evidence["initial_evidence"]) != 2 or not evidence.get("added_evidence"):
            raise ValueError(f"Expected exactly three reports: {row['logical_id']}")
        if not all(item.get("trial_id") for item in
                   [*evidence["initial_evidence"], evidence["added_evidence"]]):
            raise ValueError(f"Audited study IDs missing: {row['logical_id']}")
        initial_id = evidence["initial_evidence"][0]["trial_id"]
        if evidence["initial_evidence"][1]["trial_id"] != initial_id:
            raise ValueError(f"Initial reports are not from one study: {row['logical_id']}")
        if (evidence["added_evidence"]["trial_id"] == initial_id) != (row["role"] == "same"):
            raise ValueError(f"Added-study relation disagrees with role: {row['logical_id']}")
    return rows


def freeze_spec() -> dict[str, Any]:
    rows = []
    for source in source_rows():
        for arm in ARMS:
            row = {**source,
                   "logical_id": f"N3__{source['family']}__{source['role']}__{arm}",
                   "source_logical_id": source["logical_id"],
                   "source_prompt_sha256": source["prompt_sha256"],
                   "arm": arm, "task": "integration"}
            row.pop("reasoning_effort", None)  # Effort is selected per call, not inherited from E3.
            row.pop("rendered_prompt_sha256", None)  # This was the old E3 prompt.
            _, sent = render_prompt(row)
            row["prompt_sha256"] = hashlib.sha256(sent.encode("utf-8")).hexdigest()
            displayed = presentation(base.read_json(SOURCE_BUNDLE / row["input_file"]), arm)
            row["presentation_sha256"] = hashlib.sha256(
                json.dumps(displayed, ensure_ascii=False, sort_keys=True).encode("utf-8")
            ).hexdigest()
            rows.append(row)
    return {
        "experiment_id": "naacl_three_arm_source_presentation_gpt56_luna_v1",
        "model": base.MODEL, "endpoint": base.API_URL,
        "source_bundle_manifest_sha256": digest(SOURCE_BUNDLE / "manifest.json"),
        "source_runner_sha256": digest(SOURCE_RUNNER),
        "n3_runner_sha256": digest(Path(__file__)),
        "families": list(FAMILIES), "arms": list(ARMS), "roles": list(ROLES),
        "reasoning_efforts": list(base.EFFORTS), "repetitions_per_input": 5,
        "planned_calls_per_effort": 150, "planned_calls_total": 300,
        "attempts_per_slot": 1, "temperature": "not sent", "seed": "not sent",
        "tools": "none supplied", "store": False, "conditions": rows,
    }


def reports_and_groups(model_input: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    items = [*model_input["initial_evidence"], model_input["added_evidence"]]
    aliases: dict[str, str] = {}
    reports = []
    groups = []
    for index, item in enumerate(items, 1):
        trial = item["trial_id"]
        if trial not in aliases:
            aliases[trial] = f"Study {len(aliases) + 1}"
        groups.append(aliases[trial])
        reports.append({"report": f"Report {index}",
                        "evidence_role": "initial" if index < 3 else "added",
                        **{key: value for key, value in item.items()
                           if key not in {"trial_id", "source_group_id", "evidence_id"}},
                        "evidence_id": f"R{index}"})
    return reports, groups


def neutralized_input(original: dict[str, Any]) -> dict[str, Any]:
    """Validator view: exactly the model-visible IDs and evidence passages."""
    result = json.loads(json.dumps(original))
    for index, item in enumerate([*result["initial_evidence"], result["added_evidence"]], 1):
        item["evidence_id"] = f"R{index}"
        item.pop("trial_id", None)
        item.pop("source_group_id", None)
    return result


def presentation(model_input: dict[str, Any], arm: str) -> dict[str, Any]:
    reports, group_ids = reports_and_groups(model_input)
    head = {key: model_input[key] for key in
            ("schema_version", "item_id", "claim_id", "claim_text")}
    if arm == "raw":
        return {**head, "reports": reports}
    if arm == "mapped":
        return {**head, "reports": reports,
                "source_mapping": [{"report": report["report"], "study": group}
                                   for report, group in zip(reports, group_ids)]}
    if arm == "grouped":
        distinct = list(dict.fromkeys(group_ids))
        return {**head, "study_groups": [
            {"study": study, "reports": [report for report, group in zip(reports, group_ids)
                                         if group == study]} for study in distinct]}
    raise ValueError(f"Unknown arm: {arm}")


def render_prompt(row: dict[str, Any]) -> tuple[dict[str, Any], str]:
    source = SOURCE_BUNDLE / row["input_file"]
    if digest(source) != row["input_sha256"]:
        raise ValueError(f"Frozen input changed: {source}")
    original = base.read_json(source)
    model_input = neutralized_input(original)
    displayed = presentation(original, row["arm"])
    prompt_path = SOURCE_BUNDLE / row["prompt_file"]
    if digest(prompt_path) != row.get("source_prompt_sha256", row["prompt_sha256"]):
        raise ValueError(f"Frozen prompt changed: {prompt_path}")
    template = prompt_path.read_text(encoding="utf-8")
    before = ("If added_evidence is null, assess the initial evidence as the current evidence set. "
              "Otherwise,\nassess the initial evidence and added evidence together as the current set. "
              "Assess every evidence\nitem in the displayed order.")
    after = ("Assess all three displayed reports together as the current evidence set. "
             "Assess every evidence item in Report 1, Report 2, Report 3 order. "
             "The source mapping, when supplied, identifies shared studies but does not "
             "determine the claim verdict or which findings are useful.")
    if template.count(before) != 1 or template.count("{model_input_json}") != 1:
        raise ValueError("Original prompt template changed; review adaptation")
    prompt = template.replace(before, after).replace(
        "{model_input_json}", json.dumps(displayed, ensure_ascii=False, indent=2))
    sent = ("Complete this one evaluation item using only the text in this prompt. "
            "Do not use tools, files, web search, memory, or outside knowledge. "
            "Return only a JSON object conforming to schema judge.\n\n" + prompt)
    if "source_prompt_sha256" in row and "prompt_sha256" in row:
        actual = hashlib.sha256(sent.encode("utf-8")).hexdigest()
        if row["prompt_sha256"] != row["source_prompt_sha256"] and actual != row["prompt_sha256"]:
            raise ValueError(f"Adapted prompt changed: {row['logical_id']}")
    return model_input, sent


def verify() -> None:
    if not MANIFEST.exists():
        raise RuntimeError("Freeze the bundle first with --freeze")
    saved = base.read_json(MANIFEST)
    if saved != freeze_spec():
        raise ValueError("Frozen N3 manifest or source files changed; do not continue")
    rows = saved["conditions"]
    if len(rows) != 30 or Counter((r["family"], r["role"], r["arm"]) for r in rows).most_common(1)[0][1] != 1:
        raise ValueError("Expected 30 unique logical inputs")
    schema = base.read_json(SOURCE_BUNDLE / rows[0]["schema_file"])
    base.Draft202012Validator.check_schema(schema)
    if base.strict_schema_issues(base.transport_schema(schema)):
        raise ValueError("Output schema is incompatible with strict API mode")
    for row in rows:
        model_input, sent = render_prompt(row)
        if "MODEL INPUT:\n{" not in sent:
            raise ValueError(f"Rendered prompt missing input: {row['logical_id']}")
        original = base.read_json(SOURCE_BUNDLE / row["input_file"])
        reports, _ = reports_and_groups(original)
        display = presentation(original, row["arm"])
        display_hash = hashlib.sha256(
            json.dumps(display, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        if display_hash != row["presentation_sha256"]:
            raise ValueError(f"Displayed input changed: {row['logical_id']}")
        displayed_reports = display.get("reports") or [report for group in display["study_groups"]
                                                       for report in group["reports"]]
        if displayed_reports != reports:
            raise ValueError(f"Report content/order differs across arms: {row['logical_id']}")
    for effort in base.EFFORTS:
        if len(base.expected_slots((effort,))) != 150:
            raise ValueError("Expected 150 calls per effort")
    print("N3_VALID=PASS families=5 arms=3 update_types=2 repeats=5 calls_per_effort=150 total=300 model_calls=0")


def summarize() -> None:
    records = base.load_records()
    rows = []
    for effort in base.EFFORTS:
        for spec in base.conditions():
            selected = [records.get(base.slot_id(spec, effort, rep)) for rep in range(1, 6)]
            valid = [item for item in selected if item and item.get("status") == "valid"]
            added_id = "R3"
            flagged = sum("independent_corroboration" in r["output"]["combined_assessment"]["combination_flags"]
                          for r in valid)
            retained = sum("independent_corroboration" in r["output"]["combined_assessment"]["combination_flags"]
                           and added_id in r["output"]["combined_assessment"]["used_evidence_ids"]
                           for r in valid)
            rows.append({"effort": effort, "family": spec["family"], "role": spec["role"],
                         "arm": spec["arm"], "valid": len(valid),
                         "invalid": sum(bool(r and r.get("status") == "invalid") for r in selected),
                         "error": sum(bool(r and r.get("status") == "error") for r in selected),
                         "planned": 5, "independent_flag": flagged,
                         "flag_and_added_used": retained,
                         "metric": "false_independent_flag" if spec["role"] == "same"
                                   else "independent_support_retained"})
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    counts = Counter(r.get("status") for r in records.values())
    base.write_json(RESULTS / "progress.json", {
        "planned_total": 300, "recorded_slots": len(records),
        "status_counts": dict(counts), "remaining_slots": 300 - len(records),
        "updated_at_utc": base.utc_now()})
    print(f"N3_PROGRESS recorded={len(records)}/300 statuses={dict(counts)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--refreeze-unstarted", action="store_true")
    mode.add_argument("--validate", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--status", action="store_true")
    parser.add_argument("--effort", choices=("medium", "high", "both"), default="both")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.freeze or args.refreeze_unstarted:
        if MANIFEST.exists() and not args.refreeze_unstarted:
            raise RuntimeError("N3 manifest already exists; refusing to overwrite")
        if args.refreeze_unstarted and (RESULTS / "records.jsonl").exists():
            raise RuntimeError("N3 call records exist; refusing to change the manifest")
        base.write_json(MANIFEST, freeze_spec())
        print(f"N3_FROZEN={MANIFEST}")
        return
    base.BUNDLE = SOURCE_BUNDLE
    base.MANIFEST = MANIFEST
    base.RESULTS = RESULTS
    base.RECORDS = RESULTS / "records.jsonl"
    base.conditions = lambda: base.read_json(MANIFEST)["conditions"]
    base.render_prompt = render_prompt
    base.summarize = summarize
    verify()
    if args.status:
        summarize()
    elif args.run:
        key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not re.fullmatch(r"sk-[A-Za-z0-9_-]+", key):
            raise RuntimeError("OPENAI_API_KEY is absent or malformed; no calls made")
        efforts = base.EFFORTS if args.effort == "both" else (args.effort,)
        base.run(efforts, args.limit)


if __name__ == "__main__":
    main()
