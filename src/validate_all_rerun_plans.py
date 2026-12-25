"""Validate every frozen rerun plan offline using its original task validator."""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
VERIFIER = importlib.import_module("44_run_epistemic_update_verifier")
RECOGNITION = importlib.import_module("46_run_epistemic_update_comparative_recognition")


def main() -> None:
    failed: list[tuple[str, str]] = []
    plans = sorted((ROOT / "configs/rerun").glob("*.json"))
    for path in plans:
        config = json.loads(path.read_text(encoding="utf-8"))
        task = (
            RECOGNITION
            if "comparative_recognition" in config.get("response_schema", "")
            else VERIFIER
        )
        try:
            task.validate_and_load_plan(path)
        except Exception as exc:
            failed.append((path.name, str(exc).splitlines()[-1]))
    print(f"RERUN_PLANS total={len(plans)} passed={len(plans)-len(failed)} failed={len(failed)} MODEL_CALLS=0")
    for name, reason in failed:
        print(f"FAIL {name}: {reason}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
