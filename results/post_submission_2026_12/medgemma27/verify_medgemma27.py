"""Offline replay of the original MedGemma-27B validators and scorers.

Requires the extracted Hydra runner/results folders and jsonschema. Never loads model weights.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import importlib
import json
import statistics
import sys
import tempfile
import shutil
from pathlib import Path


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"empty table: {path.name}")
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def count(rows: list[dict], field: str) -> tuple[int, int]:
    eligible = [r for r in rows if r.get(field, "") not in ("", None)]
    return sum(str(r[field]).lower() == "true" for r in eligible), len(eligible)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mg27_audit_") as temp:
        root = Path(temp)
        if not args.runner.is_dir() or not args.results.is_dir():
            raise ValueError("--runner and --results must be extracted folders")
        runner_dir = root / "runner" / args.runner.name
        results_dir = root / "results" / args.results.name
        shutil.copytree(args.runner, runner_dir)
        shutil.copytree(args.results, results_dir)
        sys.path[:0] = [str(runner_dir), str(runner_dir / "core_reference"), str(runner_dir / "e1_reference")]
        run = importlib.import_module("run_medgemma27")
        core = run.core
        run.OUT = results_dir
        run.ARCHIVE = root / "replayed.zip"
        run.configure_out()
        run.verify_files()
        tasks = run.tasks()
        lock = run.lock_read()
        assert len(tasks) == 168 and len({t["family"] for t in tasks}) == 21
        expected = ["SCORE.json", "all_slots.csv", "core/slot_scores.csv", "core/condition_summary.csv", "e1/slot_scores.csv", "e1/SUMMARY.csv"]
        original = {name: sha((results_dir / name).read_bytes()) for name in expected}
        original_score = json.loads((results_dir / "SCORE.json").read_text(encoding="utf-8"))
        invalid: list[dict] = []
        replayed = 0
        for task in tasks:
            for rep in range(1, 6):
                record = run.get_slot(task, rep, lock)
                assert record is not None, (task["task_id"], rep)
                replayed += 1
                raw = record["raw_output"]
                try:
                    parsed, rules = core.parse(raw)
                    errors = run.validate_output(parsed, task)
                    assert parsed == record.get("parsed"), (task["task_id"], rep, "parsed")
                    assert rules == record.get("canonicalization_applied"), (task["task_id"], rep, "canonicalization")
                except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
                    errors = record.get("validation_errors") or [type(exc).__name__]
                    assert record["response_status"] == "error", (task["task_id"], rep, "parse status")
                if record.get("parsed") is not None:
                    assert sorted(set(errors)) == sorted(set(record["validation_errors"])), (task["task_id"], rep, "validation")
                assert record["response_status"] == ("error" if errors else "ok"), (task["task_id"], rep, "status")
                if errors:
                    invalid.append(dict(block=task["block"], family=task["family"], variant=task["variant"], condition_id=task["condition_id"], task_id=task["task_id"], repetition=rep, error_category=record.get("error_category"), validation_errors=" | ".join(errors), generated=record.get("generation_completed"), hit_max_new_tokens=record.get("hit_max_new_tokens")))
        assert replayed == 840 and len(invalid) == 75
        run.export(tasks, lock)
        replay_hashes = {name: sha((results_dir / name).read_bytes()) for name in expected}
        assert original_score == json.loads((results_dir / "SCORE.json").read_text(encoding="utf-8")), "SCORE content changed"
        assert all(original[k] == replay_hashes[k] for k in expected if k != "SCORE.json"), {k: (original[k], replay_hashes[k]) for k in expected if k != "SCORE.json" and original[k] != replay_hashes[k]}

        core_rows = read_csv(results_dir / "core" / "slot_scores.csv")
        e1_rows = read_csv(results_dir / "e1" / "slot_scores.csv")
        assert len(core_rows) == 760 and len(e1_rows) == 80
        core_tasks = {t["task_id"]: t for t in tasks if t["block"] != "e1"}

        def same_task(t: dict) -> bool:
            return ((t["family"] in ("CF-P1", "CF-P2", "CF-P3", "P5R", "P6R") and "same_trial" in t["condition_id"])
                    or (t["block"] == "clinical7" and t.get("role") == "intended_update" and t["family"] != "A_ARR21_SEMAGLUTIDE"))

        def independent_task(t: dict) -> bool:
            return ((t["block"] == "clinical7" and t.get("role") == "contrast_update" and t["family"] in ("P_ARR21_ADVANCE", "P_ARR21_EVOLVE"))
                    or (t["block"] == "report14" and t["family"] in ("CF-P1", "CF-P2", "CF-P3", "P5R", "P6R") and ("independent_trial" in t["condition_id"] or "independent_update" in t["condition_id"])))
        write_csv(args.out / "medgemma27_invalid_responses.csv", invalid)

        families = []
        for (block, family, variant), rows in sorted(_groups(core_rows, ("block", "family", "variant")).items()):
            rec = [r for r in rows if r["mode"] == "recognition"]
            same = [r for r in rows if same_task(core_tasks[r["task_id"]])]
            independent = [r for r in rows if independent_task(core_tasks[r["task_id"]])]
            rc, rn = count(rec, "recognition_correct")
            oc, on = count(same, "overcredit")
            ic, inn = count(independent, "independent_control_pass")
            families.append(dict(block=block, family=family, variant=variant, planned=len(rows), valid=sum(r["status"] == "ok" for r in rows), invalid=sum(r["status"] == "error" for r in rows), recognition_correct=rc, recognition_valid=rn, recognition_planned=len(rec), false_independent_credit=oc, same_study_valid=on, same_study_planned=len(same), independent_preserved=ic, independent_valid=inn, independent_planned=len(independent)))
        write_csv(args.out / "medgemma27_family_metrics.csv", families)

        matched = []
        for family in ("CF-P1", "CF-P2", "CF-P3", "P5R", "P6R"):
            for rep in range(1, 6):
                rows = [r for r in core_rows if r["family"] == family and int(r["repetition"]) == rep]
                recognition = [r for r in rows if r["mode"] == "recognition"]
                same = _one(rows, lambda r: r["variant"] == "document_level" and "same_trial" in r["condition_id"])
                distinct = _one(rows, lambda r: r["variant"] == "document_level" and ("independent_trial" in r["condition_id"] or "independent_update" in r["condition_id"]))
                assert len(recognition) == 2
                both_valid = all(r["status"] == "ok" for r in recognition)
                both_correct = both_valid and all(r["recognition_correct"] == "True" for r in recognition)
                matched.append(dict(family=family, repetition=rep, recognition_valid=sum(r["status"] == "ok" for r in recognition), recognition_correct=sum(r["recognition_correct"] == "True" for r in recognition), both_orders_correct=both_correct, same_status=same["status"], same_false_independent_credit=same["overcredit"], independent_status=distinct["status"], independent_preserved=distinct["independent_control_pass"], gap=both_correct and same["overcredit"] == "True"))
        write_csv(args.out / "medgemma27_matched_slots.csv", matched)
        matched_family = []
        for family, rows in _groups(matched, ("family",)).items():
            matched_family.append(dict(family=family[0], repetitions=5, both_orders_correct=sum(r["both_orders_correct"] for r in rows), same_false_credit=sum(r["same_false_independent_credit"] == "True" for r in rows), same_valid=sum(r["same_status"] == "ok" for r in rows), matched_gap=sum(r["gap"] for r in rows), independent_preserved=sum(r["independent_preserved"] == "True" for r in rows), independent_valid=sum(r["independent_status"] == "ok" for r in rows)))
        write_csv(args.out / "medgemma27_matched_family.csv", matched_family)

        grouping = []
        for family in ("P5R", "P6R"):
            for variant in ("document_level", "grouped"):
                rows = [r for r in core_rows if r["family"] == family and r["variant"] == variant]
                same = [r for r in rows if "same_trial" in r["condition_id"]]
                distinct = [r for r in rows if "independent_update" in r["condition_id"]]
                sc, sn = count(same, "overcredit")
                ic, inn = count(distinct, "independent_control_pass")
                grouping.append(dict(experiment="original_grouping", family=family, condition=variant, same_false_credit=sc, same_valid=sn, same_planned=len(same), independent_preserved=ic, independent_valid=inn, independent_planned=len(distinct)))
        for (family, variant), rows in sorted(_groups(e1_rows, ("family", "variant")).items()):
            same = [r for r in rows if r["condition_id"] == "same_trial"]
            distinct = [r for r in rows if r["condition_id"] == "independent"]
            sc, sn = count(same, "false_independent_flag")
            ic, inn = count(distinct, "independent_flag_and_added_evidence_used")
            grouping.append(dict(experiment="E1_2x2", family=family, condition=variant, same_false_credit=sc, same_valid=sn, same_planned=len(same), independent_preserved=ic, independent_valid=inn, independent_planned=len(distinct)))
        write_csv(args.out / "medgemma27_grouping.csv", grouping)

        independent_rows = [dict(block=r["block"], family=r["family"], variant=r["variant"], condition_id=r["condition_id"], repetition=r["repetition"], status=r["status"], preserved=r["independent_control_pass"], verdict=r["verdict"]) for r in core_rows if independent_task(core_tasks[r["task_id"]])]
        write_csv(args.out / "medgemma27_independent_support.csv", independent_rows)
        error_counts = [dict(block=b, family=f, variant=v, reason=reason, count=len(rows)) for (b, f, v, reason), rows in sorted(_groups(invalid, ("block", "family", "variant", "validation_errors")).items())]
        write_csv(args.out / "medgemma27_invalid_by_reason.csv", error_counts)
        source_root = next(parent for parent in args.runner.parents if parent.name == "source_files")
        package_hashes = {r["package"]: r["sha256"] for r in read_csv(source_root / "SOURCE_PACKAGE_HASHES.csv")}
        runner_package = f"{args.runner.parent.name}.zip"
        results_package = f"{args.results.name}.zip"
        summary = dict(planned=840, valid=765, invalid=75, core_valid=685, core_invalid=75, e1_valid=80, e1_invalid=0, original_csv_byte_identical=True, original_score_semantically_identical=True, raw_validator_replay_slots=replayed, runner_zip_sha256=package_hashes[runner_package], results_zip_sha256=package_hashes[results_package], config=lock["config"], matched_full_recognition_families=[r["family"] for r in matched_family if r["both_orders_correct"] == 5], false_credit_total=sum(r["same_false_credit"] for r in matched_family), independent_control_valid=sum(r["independent_valid"] for r in matched_family))
        (args.out / "medgemma27_verification.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print("MEDGEMMA27_REPLAY=PASS slots=840 valid=765 invalid=75 original_csv_byte_identical=YES score_semantically_identical=YES")


def _groups(rows: list[dict], fields: tuple[str, ...]) -> dict[tuple, list[dict]]:
    out: dict[tuple, list[dict]] = collections.defaultdict(list)
    for row in rows:
        out[tuple(row[field] for field in fields)].append(row)
    return out


def _one(rows: list[dict], predicate) -> dict:
    selected = [row for row in rows if predicate(row)]
    assert len(selected) == 1, len(selected)
    return selected[0]


if __name__ == "__main__":
    main()
