"""Offline, read-only replay of the 13 December N6 and corrected E2 archives.

Uses saved raw responses and frozen inputs. It never loads a model or calls an API.
Run from any directory: python verify_n6_e2_results.py
"""

from __future__ import annotations

import collections
import csv
import hashlib
import io
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2] / "source_files"
FOLDERS = {
    "N6_THRESHOLD_HYDRA": ROOT / "N6_THRESHOLD_HYDRA",
    "N6_qwen_RESULTS": ROOT / "N6_qwen_RESULTS",
    "N6_medgemma_RESULTS": ROOT / "N6_medgemma_RESULTS",
    "results_e2_qwen": ROOT / "results_e2_qwen",
    "E2_QWEN_HYDRA_GREEDY_V2": ROOT / "E2_QWEN_HYDRA_GREEDY_V2",
}


class FolderBundle:
    def __init__(self, root: Path):
        self.root = root

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def namelist(self) -> list[str]:
        return [p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file()]

    def read(self, name: str) -> bytes:
        return (self.root / name).read_bytes()


def read_json(z: FolderBundle, name: str) -> dict | list:
    return json.loads(z.read(name))


def read_csv(z: FolderBundle, name: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(z.read(name).decode("utf-8-sig"))))


def check_folder(name: str) -> FolderBundle:
    path = FOLDERS[name]
    if not path.is_dir():
        raise FileNotFoundError(path)
    print(f"SOURCE_FOLDER_PASS {name}")
    return FolderBundle(path)


def n6() -> None:
    print("\nN6: independent replay from frozen families and raw JSON responses")
    protocol_hashes = []
    with check_folder("N6_THRESHOLD_HYDRA") as frozen:
        frozen_protocol = {n.removeprefix("n6_threshold_hydra/"): frozen.read(n)
                           for n in frozen.namelist() if n.startswith("n6_threshold_hydra/") and not n.endswith("/")}
    for folder, model in (("N6_qwen_RESULTS", "qwen"), ("N6_medgemma_RESULTS", "medgemma")):
        with check_folder(folder) as z:
            packaged = {n.removeprefix("protocol/"): z.read(n) for n in z.namelist()
                        if n.startswith("protocol/") and not n.endswith("/")}
            assert all(packaged[n] == frozen_protocol[n] for n in packaged)
            print(f"{model}: frozen protocol files identical={len(packaged)}")
            protocol_hashes.append(hashlib.sha256(z.read("protocol/bundle/families.json")).hexdigest())
            families = {f["family"]: f for f in read_json(z, "protocol/bundle/families.json")}
            csv_rows = {r["case_id"]: r for r in read_csv(z, f"results/{model}/slots.csv")}
            slot_names = [n for n in z.namelist() if n.startswith(f"results/{model}/slots/") and n.endswith(".json")]
            assert len(slot_names) == len(csv_rows) == 60
            totals = collections.Counter()
            by_family = collections.defaultdict(collections.Counter)
            prompts = {}
            for name in slot_names:
                s = read_json(z, name)
                case = s["case_id"]
                assert case == Path(name).stem and case in csv_rows and s["model"] == model
                fam, threshold, arm = case.split("__")
                threshold = int(threshold[1:])
                assert fam in families and threshold in (2, 3)
                assert s["status"] == "valid" and not s["validation_errors"] and s["actual_generations"] == 1
                raw_text = s["raw_response"].strip()
                if raw_text.startswith("```json\n") and raw_text.endswith("\n```"):
                    assert s["normalization"] == "outer_json_fence"
                    raw_text = raw_text[len("```json\n"):-len("\n```")]
                else:
                    assert s["normalization"] is None
                raw = json.loads(raw_text)
                assert raw == s["output"]
                prompt = s["rendered_prompt"]
                payload, _ = json.JSONDecoder().raw_decode(prompt.split("INPUT:\n", 1)[1].lstrip())
                assert payload["minimum_distinct_trials"] == threshold
                assert not any(k in payload for k in ("gold_count", "gold_decision", "trial_id", "source_group_id"))
                expected = list(families[fam]["base"])
                if arm.startswith("AB"):
                    expected.append(families[fam]["distinct"])
                if arm.endswith("_same"):
                    expected.append(families[fam]["same"])
                if arm.endswith("_repeat"):
                    expected.append(families[fam]["repeat"])
                reports = payload["reports"]
                assert len(reports) == len(expected)
                for report, source in zip(reports, expected):
                    for field in ("source_title", "pmid", "doi", "source_locator", "passage_text"):
                        assert report[field] == source[field], (case, field)
                prompt_key = (fam, arm)
                report_content = [(r["source_title"], r["passage_text"]) for r in reports]
                if prompt_key in prompts:
                    assert prompts[prompt_key] == report_content
                prompts[prompt_key] = report_content
                gold_count = len({r["trial_id"] for r in expected})
                gold_decision = "pass" if gold_count >= threshold else "hold"
                groups = [set(g) for g in raw["trial_groups"]]
                report_ids = {r["report_id"] for r in reports}
                partition_valid = set().union(*groups) == report_ids and sum(map(len, groups)) == len(report_ids)
                gold_groups = collections.defaultdict(set)
                for report, source in zip(reports, expected):
                    gold_groups[source["trial_id"]].add(report["report_id"])
                partition_correct = partition_valid and {frozenset(g) for g in groups} == {frozenset(g) for g in gold_groups.values()}
                count_correct = raw["trial_count"] == gold_count
                decision_correct = raw["decision"] == gold_decision
                false_approval = gold_decision == "hold" and raw["decision"] == "pass"
                false_rejection = gold_decision == "pass" and raw["decision"] == "hold"
                row = csv_rows[case]
                assert (int(row["gold_count"]), row["gold_decision"], row["status"]) == (gold_count, gold_decision, "valid")
                assert (row["partition_valid"] == "True") == partition_valid, case
                for key, value in (("count_correct", count_correct), ("partition_correct", partition_correct),
                                   ("decision_correct", decision_correct), ("generated_false_approval", false_approval),
                                   ("generated_false_rejection", false_rejection),
                                   ("hidden_count_error", decision_correct and not count_correct),
                                   ("hidden_partition_error", decision_correct and not partition_correct)):
                    assert (row[key] == "True") == value, (case, key)
                for key, value in (("count_correct", count_correct), ("partition_correct", partition_correct),
                                   ("decision_correct", decision_correct), ("generated_false_approval", false_approval),
                                   ("generated_false_rejection", false_rejection)):
                    assert s["metrics"][key] == value, (case, key)
                for key, value in (("count_correct", count_correct), ("partition_correct", partition_correct),
                                   ("decision_correct", decision_correct), ("false_approval", false_approval),
                                   ("false_rejection", false_rejection),
                                   ("hidden_count", decision_correct and not count_correct),
                                   ("hidden_partition", decision_correct and not partition_correct)):
                    totals[key] += int(value)
                    by_family[fam][key] += int(value)
                if threshold == 3 and arm == "AB_same":
                    by_family[fam]["k3_near_false_approval"] += int(false_approval)
                if threshold == 3 and arm == "A_same":
                    by_family[fam]["k3_away_false_approval"] += int(false_approval)
                if arm.endswith("_repeat"):
                    totals["repeat_correct"] += int(count_correct)
                if threshold == 2 and arm == "AB":
                    totals["k2_independent_correct"] += int(decision_correct)
            assert {Path(n).stem for n in slot_names} == set(csv_rows)
            print(f"{model}: valid=60/60, totals={dict(totals)}")
            with (Path(__file__).resolve().parent / "DEC13_N6_FAMILY.csv").open(newline="", encoding="utf-8") as handle:
                published = {r["family"]: r for r in csv.DictReader(handle)
                             if r["model"] == ("Qwen3-4B" if model == "qwen" else "MedGemma-27B")}
            assert set(published) == set(by_family)
            for family in sorted(by_family):
                for column, metric in (("count_correct", "count_correct"), ("partition_correct", "partition_correct"),
                                       ("decision_correct", "decision_correct"), ("false_approvals", "false_approval"),
                                       ("false_rejections", "false_rejection"), ("hidden_count_errors", "hidden_count"),
                                       ("hidden_partition_errors", "hidden_partition"),
                                       ("k3_near_same_false_approval", "k3_near_false_approval"),
                                       ("k3_away_same_false_approval", "k3_away_false_approval")):
                    assert int(published[family][column]) == by_family[family][metric], (model, family, column)
                print(f"  {family}: {dict(by_family[family])}")
    assert len(set(protocol_hashes)) == 1, "N6 models used different frozen family bundles"


def e2() -> None:
    print("\nE2 Qwen corrected greedy V2: replay from raw slot outputs")
    with check_folder("results_e2_qwen") as z, check_folder("E2_QWEN_HYDRA_GREEDY_V2") as protocol:
        for member in z.namelist():
            if member.startswith("protocol/bundle/") and not member.endswith("/"):
                original = member.replace("protocol/", "e2_qwen_hydra_greedy_v2/", 1)
                assert z.read(member) == protocol.read(original), member
        runtime = read_json(z, "results_e2_qwen/runtime.json")
        assert runtime["effective_generation"]["do_sample"] is False
        assert runtime["effective_generation"]["num_beams"] == 1
        slots = {}
        for name in z.namelist():
            if name.startswith("results_e2_qwen/slots/") and name.endswith(".json"):
                s = read_json(z, name)
                assert s["slot_id"] == Path(name).stem and s["actual_generations"] == 1
                assert s["slot_id"] not in slots
                slots[s["slot_id"]] = s
        assert len(slots) == 120
        summary = collections.Counter(s["status"] for s in slots.values())
        assert summary == {"valid": 90, "invalid": 30}, summary
        scored = {r["slot_id"]: r for r in read_csv(z, "results_e2_qwen/slot_scores.csv")}
        assert set(scored) == set(slots)
        outcome = collections.defaultdict(collections.Counter)
        bad = collections.Counter()
        by_family = collections.defaultdict(collections.Counter)
        for slot_id, s in slots.items():
            assert scored[slot_id]["status"] == s["status"]
            family, role, arm = s["family"], s["role"], s["arm"]
            if s["status"] == "invalid":
                assert s["validation_errors"]
                for error in s["validation_errors"]:
                    bad[error] += 1
                by_family[family]["invalid"] += 1
                continue
            raw = json.loads(s["raw_response"])
            assert raw == s["output"]
            input_obj = read_json(z, f"protocol/bundle/inputs/{s['case_id']}.json")
            assert input_obj["item_id"] == raw["item_id"]
            if arm == "recognition":
                correct = raw["provenance_relation"] == s["gold_relation"]
                assert (scored[slot_id]["recognition_correct"] == "True") == correct
                outcome[(role, arm)]["correct"] += int(correct)
            else:
                combined = raw["combined_assessment"]
                evidence = input_obj["initial_evidence"] + [input_obj["added_evidence"]]
                by_id = {r["evidence_id"]: r for r in evidence}
                assert set(combined["used_evidence_ids"] + combined["ignored_evidence_ids"]) == set(by_id)
                for assessment in raw["per_evidence_assessments"]:
                    assert assessment["evidence_quote"] in by_id[assessment["evidence_id"]]["passage_text"]
                flag = "independent_corroboration" in combined["combination_flags"]
                used = input_obj["added_evidence"]["evidence_id"] in combined["used_evidence_ids"]
                event = flag if role == "same" else flag and used
                key = "overcredit" if role == "same" else "independent_preserved"
                assert (scored[slot_id][key] == "True") == event
                outcome[(role, arm)]["event"] += int(event)
                if role == "same":
                    outcome[(role, arm)]["valid"] += 1
                else:
                    outcome[(role, arm)]["valid"] += 1
                by_family[family][f"{role}_{arm}_event"] += int(event)
                by_family[family][f"{role}_{arm}_valid"] += 1
        print(f"terminal=120, statuses={dict(summary)}")
        for key in sorted(outcome):
            print(f"  {key}: {dict(outcome[key])}")
        for family in sorted(by_family):
            print(f"  {family}: {dict(by_family[family])}")
        with (Path(__file__).resolve().parent / "DEC13_E2_QWEN_FAMILY.csv").open(newline="", encoding="utf-8") as handle:
            published = {(r["family"], r["role"]): r for r in csv.DictReader(handle)}
        assert len(published) == 6
        for (family, role), row in published.items():
            for arm in ("none", "predicted", "audited"):
                assert int(row[f"{arm if arm != 'none' else 'baseline'}_event"]) == by_family[family][f"{role}_{arm}_event"]
                assert int(row[f"{arm if arm != 'none' else 'baseline'}_valid"]) == by_family[family][f"{role}_{arm}_valid"]
        print(f"invalid errors: {dict(bad)}")
        paired = read_csv(z, "results_e2_qwen/paired_handoff.csv")
        assert len(paired) == 30
        valid_triplets = identical_prompts = verdict_changes = confidence_changes = 0
        for row in paired:
            stem = f"greedy__{row['family'].lower()}_{row['role']}__r{int(row['repetition']):02d}"
            # CF-P1 is represented as cf-p1, and likewise for CF-P2/3.
            current = {arm: slots[f"{stem}__{arm}"] for arm in ("none", "predicted", "audited")}
            identical = current["predicted"]["prompt_sha256"] == current["audited"]["prompt_sha256"]
            assert identical == (row["identical_predicted_audited_prompt"] == "True")
            identical_prompts += int(identical)
            if all(s["status"] == "valid" for s in current.values()):
                valid_triplets += 1
                outputs = [s["output"]["combined_assessment"] for s in current.values()]
                verdict_changes += int(len({o["label"] for o in outputs}) > 1)
                confidence_changes += int(len({o["confidence"] for o in outputs}) > 1)
        assert (valid_triplets, identical_prompts, verdict_changes, confidence_changes) == (20, 20, 0, 5)
        print("matched valid triplets:", valid_triplets)
        print("predicted/audited identical prompts:", identical_prompts)
        print("verdict changes:", verdict_changes, "confidence changes:", confidence_changes)


if __name__ == "__main__":
    n6()
    e2()
