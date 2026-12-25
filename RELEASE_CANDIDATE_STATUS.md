# Version_2 release status — 25 December 2026

## Progress (update this section)

- Frozen inputs: 337 restored; manifest check 807/807 passed.
- December results: N1-N4, MedGemma-27B, N6/E2 and N6b material kept separate from submitted results.
- Experiment inputs/results: extracted under `results/post_submission_2026_12/source_files/`; no ZIP files remain in this branch. Original compressed copies are preserved outside the submission folder.
- `Version_2` is pushed at commit `b1ae679` (local branch matches `origin/Version_2`). The anonymous reviewer link has not yet been switched or tested against this branch.

**Extracted-file integrity: passed. Anonymous access: not yet tested.** This branch began at
submitted commit `4ae9b30b9340c3492d4ee4722d5c22c7bab09a1a`; that commit,
its scientific inputs, historical model outputs and scoring rules were not
changed. No model calls were made during this extraction.

## Restored and verified

- The 337 missing manifest-listed frozen inputs were copied from exact-SHA-256
  local originals and explicitly staged under `private/` for this branch.
- The other 376 checkout mismatches were Git CRLF conversion only. Their
  worktree bytes now match the original Git blobs and manifest. `.gitattributes`
  prevents future checkout conversion of frozen records, prompts and schemas.
- The two README files had content changed after the original manifest was
  made. Only their size/hash rows were updated in `FILE_MANIFEST.csv`; the
  README content was not rewritten. **807/807 manifest files now match exact
  size and SHA-256.**
- Both advertised guarded `--validate-only` commands pass with their original
  prompt, schema, input and pilot-design hashes. All **55/55** `configs/rerun/`
  plans pass the original task validators. The four open-weight model keys pass
  the concrete GPU-runner `--validate-only` example.
- `src/validate_result_artifacts.py` passes five paper-artifact checks;
  `pytest -q tests` passes **25/25** using the project virtual environment.
- The separate December data are under `results/post_submission_2026_12/`,
  not mixed into `results/final_naacl/`. All **3,838 extracted source files**
  match their SHA-256 manifest; original package hashes are retained separately.
  MedGemma-27B replay from the raw files passes **840/840 slots: 765 valid, 75 invalid**; the original
  scorer's five CSV outputs match byte-for-byte.
- The N1–N4 source package is extracted under `source_files/`; its
  original offline verifier passed: baseline direct API **300** slots (11
  invalid), N3 direct API **300** (7 invalid), and N3 Codex **300** (19 invalid).
  One separately recorded transport retry is not an extra model-response slot.
- E1/E2/E3 saved Codex folders pass a unique-slot check: **80/80**, **80/80**,
  **240/240**, and **150/150** slots. E3 retains 151 event rows because one
  initial failed request was followed by a valid response for the same slot;
  its terminal counts remain 147 valid and 3 invalid.
- The 13 December N6 and corrected E2 Qwen analysis is in
  `results/post_submission_2026_12/analysis/dec13_n6_e2/`; its read-only
  verifier passes against the extracted, hash-matched source folders.
- The N6b summary covers 300 selected slots across five configurations.
  The later Llama and GPT raw responses (180 slots) and frozen API protocol
  are extracted under `source_files/origin_count_decision/`; the other 120
  Qwen and MedGemma-27B results were verified separately on 13 December.
  The 180-slot offline replay reproduces nine CSV tables byte-for-byte and
  `audit.json` semantically.

Repeat the local integrity check with `python src/verify_release_candidate.py`.
It checks the 807-file manifest, 3,838 extracted files, absence of ZIPs,
source-rights inventory and identity scan. Source identity matches remain.

## Source status

`results/release_candidate_validation/source_rights_inventory.csv` lists
**90 publication-source metadata rows, marked verified by the project owner
on 13 December 2026**. Frozen JSON includes selected clinical passages.

The release-candidate copy of
`data/experiments/epistemic_update_feasibility_v1/errors/gpt_5_5_medium_heldout_semaglutide_obesity_scope_transfer_initial_v1_errors.jsonl`
replaces 50 local username occurrences in five recorded error rows with
`USER`. Its original SHA-256 was
`fec9eab47575b1121497c5f3da67004e7c54a3f66d46b21110c636d8f2ea749b`;
the submitted commit and its historical content are unchanged. The manifest
now records the redacted release-candidate bytes.

## Remaining release checks

1. The extracted source files contain **558 identity/path matches**;
   **546 Git-visible text files** are also flagged by the same check (these
   counts overlap). Most sampled matches are local Windows user paths
   inside saved Codex logs. Do not rewrite those raw logs just to clear the
   scan; their original hashes and records are preserved. The two figure PDFs
   have no matches for the checked personal-name/path terms in text or PDF
   metadata.
2. The named GitHub URL exposes the repository owner. Before switching the
   existing anonymous mirror to `Version_2`, review its custom anonymization
   terms for the repository owner, local Windows username, and drive label.
   After switching and refreshing it, inspect representative raw logs and the artifact README
   while logged out. The mirror has not yet been tested against this branch.
3. Live GPU reruns and paid API/Codex calls were intentionally not tested.

The original submitted results and later December results must remain separate
in any paper table or reviewer explanation. The local integrity checks pass;
the release checker still reports `RELEASE_BLOCKED` for identity/path text
until the anonymous mirror has been reviewed from a logged-out browser.
