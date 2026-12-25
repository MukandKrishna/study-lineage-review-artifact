"""Check saved E1/E2/E3 Codex slots without making model calls."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE_FILES = ROOT / "results/post_submission_2026_12/source_files"
EXPECTED = {
    "e1_gpt56_luna_2x2": (80, 78, 2),
    "e1_gpt56_luna_high_80": (80, 78, 2),
    "e2_gpt56_luna_codex": (240, 236, 4),
    "e3_gpt56_luna_high_150": (150, 147, 3),
}


def read_rows(folder: Path, suffix: str) -> list[dict]:
    members = list(folder.rglob(suffix))
    if len(members) != 1:
        raise ValueError(f"Expected one {suffix}; found {len(members)}")
    return [json.loads(line) for line in members[0].read_text(encoding="utf-8").splitlines()]


def slot(row: dict) -> str:
    if row.get("slot_id"):
        return str(row["slot_id"])
    return f"{row['logical_id']}__r{int(row['repetition']):02d}"


def main() -> None:
    for name, (expected_slots, expected_valid, expected_invalid) in EXPECTED.items():
        folder = SOURCE_FILES / name
        valid = read_rows(folder, "predictions.jsonl")
        errors = read_rows(folder, "errors.jsonl")
        valid_slots = [slot(row) for row in valid]
        error_slots = [slot(row) for row in errors]
        if len(valid) != expected_valid or len(set(valid_slots)) != len(valid):
            raise ValueError(f"Valid-row mismatch: {name}")
        if len(set(valid_slots + error_slots)) != expected_slots:
            raise ValueError(f"Planned-slot mismatch: {name}")
        retry_errors = [row for row in errors if slot(row) in valid_slots]
        terminal_errors = [row for row in errors if slot(row) not in valid_slots]
        if len(terminal_errors) != expected_invalid:
            raise ValueError(f"Invalid-row mismatch: {name}")
        if name.startswith("e3_"):
            if len(retry_errors) != 1 or retry_errors[0].get("error_category") != "request_failed":
                raise ValueError("Expected one retained E3 failed request followed by a valid slot")
        elif retry_errors:
            raise ValueError(f"Unexpected extra attempts: {name}")
        categories = dict(Counter(row.get("error_category", "") for row in terminal_errors))
        print(
            f"FOLDER_PASS {name} slots={expected_slots} valid={len(valid)} "
            f"invalid={len(terminal_errors)} retained_failed_attempts={len(retry_errors)} "
            f"invalid_categories={categories}"
        )


if __name__ == "__main__":
    main()
