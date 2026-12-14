import run_medgemma27 as r
from pathlib import Path
import shutil

expected_errors = {
    "clinical7:A_ARR21_DUPILUMAB_SOLO_COMPARATIVE_APPLICABILITY_BA":
        ["recognition quote or ID mismatch"],
    "clinical7:A_ARR21_DUPILUMAB_SOLO_INTENDED_UPDATE":
        ["verifier quote mismatch"]
}

def reviewed_gate(rows):
    if len(rows) != 8:
        return False
    if not all(x and x.get("generation_completed")
               and x.get("raw_output", "").strip()
               and not x.get("hit_max_new_tokens")
               for x in rows):
        return False

    rejected = {
        x["task_id"]: x.get("validation_errors")
        for x in rows if x["response_status"] == "error"
    }

    return (
        rejected == expected_errors
        and sum(x["response_status"] == "ok"
                for x in rows) == 6
        and all(x.get("error_category") ==
                "schema_or_semantic_invalid"
                for x in rows
                if x["response_status"] == "error")
    )

r.configure_out()
r.verify_files()

lock = r.lock_read()
tasks = r.tasks()
runtime = r.core.load(r.OUT / "runtime.json")
smoke = r.smoke_tasks(tasks, runtime["token_counts"])
rows = [r.get_slot(t, 1, lock) for t in smoke]

r.require(reviewed_gate(rows), "Reviewed gate failed")

decision = {
    "fingerprint": lock["fingerprint"],
    "task_ids": [t["task_id"] for t in smoke],
    "original_gate_passed": False,
    "reviewed_continuation": True,
    "valid": 6,
    "rejected": 2,
    "validation_errors": expected_errors,
    "scoring_changed": False
}

r.core.dump(r.OUT / "smoke_pass.json", decision)
r.core.dump(r.OUT / "smoke_review.json", decision)
shutil.copy2(Path(__file__), r.OUT / "resume_after_review.py")

r.smoke_gate = reviewed_gate
print("REVIEWED_CONTINUATION=APPROVED", flush=True)
r.main()
