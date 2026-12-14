"""Build and verify one private NAACL N1-N4 review ZIP from existing files."""
from __future__ import annotations

import csv
import hashlib
import io
import re
import zipfile
from pathlib import Path


HERE = Path(__file__).resolve().parent
WORK = HERE.parent.parent
CORPUS = WORK.parent.parent
PROJECT = CORPUS.parent
OUT = WORK / "NAACL_N1_N4_Final_2026-12-11.zip"
TEMP_OUT = WORK / "NAACL_N1_N4_Final_2026-12-11.zip.tmp"
OPEN = CORPUS / "records" / "archived_open_model_outputs"
EXP = WORK / "experiments"
files: set[Path] = set()


def add(path: Path) -> None:
    if not path.is_file():
        raise FileNotFoundError(path)
    files.add(path)


def add_tree(folder: Path, pattern: str = "*") -> None:
    for path in folder.rglob(pattern):
        if path.is_file():
            add(path)


def main() -> None:
    if TEMP_OUT.exists():
        raise FileExistsError(f"Temporary ZIP already exists; inspect before rebuilding: {TEMP_OUT}")
    for path in (WORK / "ARR_TRACKER.md", WORK / "RESEARCH_MASTER_STANDARD.md",
                 WORK / "OFFLINE_RECOVERY_AUDIT_2026_12_07.md",
                 CORPUS / "results" / "matched_gpt_5_5_gpt_5_6" / "MATCHED_SLOTS.csv",
                 CORPUS / "results" / "matched_gpt_5_5_gpt_5_6" / "FAMILY_SUMMARY.csv",
                 CORPUS / "results" / "matched_gpt_5_5_gpt_5_6" / "REJECTIONS.csv",
                 CORPUS / "results" / "matched_gpt_5_5_gpt_5_6" / "REASON_FLAG_REVIEW.csv",
                 WORK / "evidence" / "independent_control_summary.csv",
                 WORK / "evidence" / "conditional_family_results.csv",
                 WORK / "evidence" / "score_impact.csv",
                 WORK / "evidence" / "grouping_input_audit.csv",
                 CORPUS / "results" / "arr21_open_model_extension_v1" / "FAMILY_MODEL_SUMMARY.csv",
                 CORPUS / "results" / "arr21_open_model_extension_v1" / "ALL_MODEL_COMPARISON.csv",
                 PROJECT / "Recovered_ppt_slides_and_paper_update" / "naacl_conference_overleaf" / "restructured_v3.tex",
                 PROJECT / "src" / "145_build_gpt55_gpt56_matched_scoring.py",
                 PROJECT / "src" / "173_score_arr21_open_model_archives.py",
                 PROJECT / "src" / "90_analyze_p6r_impower130_repair.py"):
        add(path)
    for path in HERE.glob("*"):
        if path.is_file() and path.suffix in {".py", ".md", ".csv"}:
            add(path)
    base = EXP / "direct_api_gpt56_luna_medium_high_300"
    n3_api = EXP / "n3_source_mapping_grouping_api_300"
    n3_codex = EXP / "n3_codex_gpt56_luna_medium_high_300"
    add(base / "api_runner.py")
    add_tree(base / "bundle")
    add(base / "results_api" / "records.jsonl")
    add(base / "results_api" / "summary.csv")
    add_tree(base / "results_api" / "requests", "*.json")
    add_tree(base / "results_api" / "responses", "*.json")
    for path in (n3_api / "n3_runner.py", n3_api / "manifest.json",
                 n3_api / "results_api" / "records.jsonl",
                 n3_api / "results_api" / "summary.csv",
                 n3_codex / "codex_runner.py", n3_codex / "prepared_inputs.json"):
        add(path)
    add_tree(n3_api / "results_api" / "requests", "*.json")
    add_tree(n3_api / "results_api" / "responses", "*.json")
    for folder in (n3_codex / "results_codex" / "slots",
                   n3_codex / "results_codex" / "retries",
                   n3_codex / "results_codex_high" / "slots"):
        add_tree(folder, "*.json")
    for model in ("qwen3_4b", "gemma3_4b", "llama3_1_8b", "ministral3_8b"):
        for bundle in ("primary_10_family", "later_220_selected_oct02" if model == "qwen3_4b" else "later_220"):
            for path in (OPEN / model / bundle).glob("*.jsonl"):
                add(path)
            add(OPEN / model / bundle / "run_manifest.json")
    predictions = PROJECT / "data" / "experiments" / "epistemic_update_feasibility_v1" / "predictions"
    for mode in ("document_level", "grouped"):
        add(predictions / f"gpt_5_5_medium_p6r_h6_impower130_repair_{mode}_v1.jsonl")
    forbidden = re.compile(rb"sk-(?:proj|svcacct)-[A-Za-z0-9_-]{20,}")
    manifest = []
    with zipfile.ZipFile(TEMP_OUT, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
        for path in sorted(files, key=lambda p: str(p).lower()):
            data = path.read_bytes()
            if forbidden.search(data):
                raise RuntimeError(f"Potential API secret in selected file; remove incomplete ZIP and investigate: {path}")
            name = path.relative_to(PROJECT).as_posix()
            archive.writestr(name, data)
            manifest.append((name, hashlib.sha256(data).hexdigest(), len(data)))
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(("path", "sha256", "bytes"))
        writer.writerows(manifest)
        archive.writestr("PACKAGE_SHA256.csv", buffer.getvalue().encode("utf-8"))
    with zipfile.ZipFile(TEMP_OUT) as archive:
        assert archive.testzip() is None
        members = archive.namelist()
        assert len(members) == len(set(members)) == len(manifest) + 1
        for name, expected, size in manifest:
            data = archive.read(name)
            assert len(data) == size and hashlib.sha256(data).hexdigest() == expected, name
    TEMP_OUT.replace(OUT)
    print(f"PASS: {OUT.name}; {len(manifest)} source files + manifest; {OUT.stat().st_size} bytes; sha256={hashlib.sha256(OUT.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
