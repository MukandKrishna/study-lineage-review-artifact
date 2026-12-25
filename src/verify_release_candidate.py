"""Offline integrity and release-gate check; never calls a model or network."""

from __future__ import annotations

import csv
import hashlib
import re
import subprocess
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "data/experiments/epistemic_update_feasibility_v1"
LATER = ROOT / "results/post_submission_2026_12"
IDENTITY = re.compile(rb"Mukand|Kent Files|github\.com/MukandKrishna", re.I)
KEY = re.compile(rb"(?<![A-Za-z0-9_-])sk-proj-[A-Za-z0-9_-]{50,}")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    with (PACKAGE / "FILE_MANIFEST.csv").open(newline="", encoding="utf-8-sig") as handle:
        records = list(csv.DictReader(handle))
    bad = []
    for row in records:
        path = PACKAGE / row["path"]
        if not path.is_file():
            bad.append(f"missing:{row['path']}")
            continue
        data = path.read_bytes()
        if len(data) != int(row["bytes"]) or sha(data) != row["sha256"]:
            bad.append(f"hash:{row['path']}")
    if bad:
        raise SystemExit(f"MANIFEST_FAIL count={len(bad)} first={bad[:3]}")
    print(f"MANIFEST_PASS exact={len(records)}")

    source_path = LATER / "source_files"
    with (source_path / "SOURCE_MANIFEST.csv").open(newline="", encoding="utf-8-sig") as handle:
        source_files = list(csv.DictReader(handle))
    identity_hits = Counter()
    key_hits = Counter()
    for row in source_files:
        path = source_path / row["path"]
        if not path.is_file():
            raise SystemExit(f"SOURCE_FILE_MISSING {path}")
        data = path.read_bytes()
        if len(data) != int(row["bytes"]) or sha(data) != row["sha256"]:
            raise SystemExit(f"SOURCE_FILE_HASH_FAIL {path}")
        identity_hits[row["source_package"]] += bool(IDENTITY.search(data))
        key_hits[row["source_package"]] += bool(KEY.search(data))
    actual_source_files = {
        p.relative_to(source_path).as_posix()
        for p in source_path.rglob("*")
        if p.is_file() and p not in {source_path / "SOURCE_MANIFEST.csv", source_path / "SOURCE_PACKAGE_HASHES.csv"}
    }
    if actual_source_files != {row["path"] for row in source_files}:
        raise SystemExit("SOURCE_MANIFEST_FILE_SET_FAIL")
    print(f"SOURCE_FILES_PASS exact={len(source_files)} hash=pass")
    remaining_packages = [
        p.relative_to(ROOT).as_posix()
        for p in ROOT.rglob("*")
        if p.is_file() and p.suffix.lower() == ".zip"
    ]
    if remaining_packages:
        raise SystemExit(f"ZIP_FILES_REMAIN count={len(remaining_packages)} first={remaining_packages[:3]}")
    print("ZIP_FILES_REMAIN=0")

    plain_hits = []
    paths = subprocess.check_output(
        ["git", "-c", f"safe.directory={ROOT.as_posix()}", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
    ).split(b"\0")
    text_suffixes = {".json", ".jsonl", ".csv", ".md", ".tex", ".bib", ".txt", ".py", ".yaml", ".yml", ".toml", ".ps1", ".sh", ".html", ".xml"}
    for name in paths:
        if not name:
            continue
        path = ROOT / name.decode("utf-8")
        if not path.is_file() or path.suffix.lower() not in text_suffixes:
            continue
        data = path.read_bytes()
        if KEY.search(data):
            key_hits["plain_files"] += 1
        if path != Path(__file__).resolve() and IDENTITY.search(data):
            plain_hits.append(path.relative_to(ROOT).as_posix())
    with (ROOT / "results/release_candidate_validation/source_rights_inventory.csv").open(
        newline="", encoding="utf-8-sig"
    ) as handle:
        rights = list(csv.DictReader(handle))
    pending = sum(row["rights_status"] != "verified" for row in rights)
    print(f"CREDENTIAL_PATTERN_HITS={sum(key_hits.values())}")
    print(f"GIT_VISIBLE_PATHS_ENUMERATED={sum(bool(name) for name in paths)}")
    print(f"IDENTITY_PLAIN_FILES={len(plain_hits)} IDENTITY_SOURCE_FILES={sum(identity_hits.values())}")
    print(f"SOURCE_RIGHTS_PENDING={pending}/{len(rights)}")
    print(f"SOURCE_RIGHTS_VERIFIED={len(rights) - pending}/{len(rights)}")
    if plain_hits or sum(identity_hits.values()) or sum(key_hits.values()) or pending:
        print("RELEASE_BLOCKED: local integrity passed; release checks remain unresolved")
        for path in plain_hits[:8]:
            print(f"IDENTITY_FILE {path}")
        raise SystemExit(2)
    print("LOCAL_RELEASE_CHECK_PASS; anonymous reviewer link still needs a logged-out test")


if __name__ == "__main__":
    main()
