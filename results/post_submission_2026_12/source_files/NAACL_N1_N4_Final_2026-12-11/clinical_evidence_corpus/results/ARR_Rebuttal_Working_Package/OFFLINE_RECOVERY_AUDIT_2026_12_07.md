# Offline recovery and reproducibility audit — 7 December 2026

## Scope and safeguards

Read-only inspection of `D:\Kent Files\MS_Thesis\my_project`, the adjacent `naacl_reproducibility_repo_staging` checkout and other folders under `D:\Kent Files\MS_Thesis`, local ZIP archives, both local Git histories, and available Codex session/state/log records. No network request, model call, scoring change, historical-file overwrite, Git push, or repository restoration was made. This report is a new index; the raw evidence remains at its original paths. The SHA search covered loose JSON/JSONL/CSV/TXT/MD files under 4 MB, JSON members of accessible ZIPs under 4 MB, and relevant Git text/ZIP blobs. It did not search every file outside these local roots or unmounted backups.

## Second-pass correction: manifest and eight inputs (7 December 2026)

This section **supersedes the recovery status in Sections 1–3 and the first two next steps below**. It is a later read-only investigation; no original file was altered and no model calls were made.

**337 paths identified and matched.** The original path-and-hash list is the published artifact's `data/experiments/epistemic_update_feasibility_v1/FILE_MANIFEST.csv` ([GitHub copy](https://github.com/MukandKrishna/study-lineage-review-artifact/blob/4ae9b30b9340c3492d4ee4722d5c22c7bab09a1a/data/experiments/epistemic_update_feasibility_v1/FILE_MANIFEST.csv)). It has 807 entries; exactly 337 paths do not exist in the local checkout at `D:\Kent Files\MS_Thesis\naacl_reproducibility_repo_staging\data\experiments\epistemic_update_feasibility_v1`. Of those, **333/337** exist under the same relative path in `my_project/data/experiments/epistemic_update_feasibility_v1/` with exact recorded SHA-256. The other **4/337** are the `PROMISE_ARISE_{INDEPENDENT,SAME}_{HIGH,LOW}.json` entries: exact SHA-256 matches exist at `my_project/data/experiments/epistemic_update_feasibility_v1/private/construction/lineage_overlap_replacement_control_v1/frozen_verifier_inputs/` (and in `model_runs/.../lineage_overlap_policy_defined_control_bundle/verifier_inputs/`). Thus **all 337 expected byte streams are locally recoverable** without guessing. They have *not* been copied into or pushed to the public checkout; many are under `private/`, so publication requires separate source-rights/scope review.

The remaining 470 manifest paths exist in the checkout, but only 92 match the manifest as currently stored. For 376 more, normalising checkout CRLF to LF yields the manifest SHA-256; this is a line-ending difference, not evidence of changed JSON/text content. Two README files (`README.md` and `records/model_outputs/README.md`) differ beyond line endings. These 470 are **not** part of the 337 missing-path count. The live GitHub repository and its manifest were also located through the read-only GitHub connector; the connector's indexed commit is `4ae9b30b9340c3492d4ee4722d5c22c7bab09a1a`, matching the local checkout's abbreviated HEAD. This does not assert that the current public branch will never change.

**Eight old H5/H6 input versions reconstructed to their exact recorded SHA-256.** No standalone original files containing those eight old byte streams were found. However, their content can be restored *in memory* from surviving later JSON: remove exactly one inserted initial-evidence item (`P5R_E1_START_PRIMARY_POPULATION` for H5; `P6R_E1_KEYNOTE189_PRIMARY_SCOPE` for H6), renumber the remaining `bundle_position` values from 1, set the added-evidence position to the next number, and serialise as UTF-8 JSON with 2-space indentation, `ensure_ascii=False`, final newline, and CRLF line endings. For `h5_qualification`, start from `my_project/model_runs/prospective_p5r_p6r_h5_h6_document_level/bundle/verifier_inputs/h5_qualification.json`; for the other seven start from `my_project/data/experiments/epistemic_update_feasibility_v1/private/run_inputs/epistemic_update_prospective_p5r_p6r_h5_h6_v1/verifier_inputs/<condition>.json`. Each resulting SHA-256 exactly equals the corresponding `old_hash` in `evidence/historical_recovery_slots.csv`:

| Reconstructed old input | SHA-256 prefix | Bytes | Historical slots |
|---|---|---:|---:|
| H5 initial | `7c4a550e67` | 1,746 | 5 |
| H5 same-trial update | `55fb0cf5a4` | 2,350 | 5 |
| H5 out-of-scope | `58e27deede` | 2,277 | 5 |
| H5 qualification | `f28aa199c6` | 2,278 | 5 |
| H5 exact repeat | `d968eb86ff` | 2,433 | 5 |
| H6 initial | `056c2c2c66` | 1,571 | 5 |
| H6 same-trial update | `d9940f7755` | 2,245 | 5 |
| H6 exact repeat | `2cc7cf7285` | 2,165 | 5 |

The two previously located old inputs (P6R independent update and H6 qualification) remain exact files, so **10/10 unique historical input byte streams are now either located (2) or reproducibly reconstructed and hash-verified (8)**. At this second-pass stage the eight had not yet been saved; the third-pass update below records their separate derived files. The old GPT-5.5 output rows also show the omitted evidence IDs are absent from the corresponding H5/H6 assessments, consistent with the reconstruction, but the exact SHA match is the decisive byte-identity check. A broader second ZIP pass hashed 12,875 members in 95 local ZIP archives and found only the same two standalone old hashes; no external/mounted backup containing the eight was identified. The original Codex event streams, backend checkpoint and tool-use uncertainty remain unchanged.

## Third-pass update: saved reconstruction and Codex-log search (7 December 2026)

At the user's request, the eight derived byte streams have now been saved in [`evidence/reconstructed_historical_inputs/`](evidence/reconstructed_historical_inputs/). [`evidence/reconstruct_historical_inputs.py`](evidence/reconstruct_historical_inputs.py) documents the exact transformation and refuses to overwrite an existing output. Running it produced eight files; all eight SHA-256 values matched the `old_hash` ledger. Together with the two located originals, **10/10 unique inputs match**, and the evidence-ID sequences in the reconstructed/located inputs match **54/54** corresponding historical GPT-5.5 output slots. These eight files are explicitly **reconstructions**, not recovered independent copies; the later source JSON, historical outputs and scoring rules were not changed.

Further read-only searches for the original inner Codex events found no matching historical thread records. All 54 response/thread IDs were checked against `C:\Users\Mukand\.codex\thread_history_1.sqlite` (`thread_items`, `thread_realtime_items`, `thread_turns`, and `thread_history_projection_state`): **0 matches in every table**. A full text search of the available 1 October Codex rollouts found one target ID in a *later discussion that pasted a saved output row*, not in an original inner-session rollout. Searching 95 ZIPs for the 54 IDs found nine matching members in five archives, all copies of the saved GPT-5.5 prediction JSONL files, not Codex `--json` event streams. No `pubmedqa-codex-*` temporary directory survives under the current Windows temp directory. The locally available VS Code log directories begin on 3 December, after the historical 1–2 October calls; `logs_2.sqlite` also starts on 29 November. These negative searches do **not** prove that no tool was invoked during the old calls.

A raw-byte search of `thread_history_1.sqlite` did find all 54 IDs, but SQL lookup showed they occur *inside later `commandExecution` item text* that pasted the prediction rows, not as 54 `thread_id` records. For example, `01a0f5cd-7dcb-7ef1-9e9e-6a8633d686bf` appears in seven later `thread_items.item_json` records while `WHERE thread_id = ...` returns zero. This prevents a false claim of original-session recovery. A read-only `git fsck` pass found 94 unreachable blobs in `my_project` (none carried the ten old input hashes); the artifact checkout had no unreachable objects. No inner Codex event stream or backend fingerprint was recovered there.

One **later same-day** Codex rollout (`C:\Users\Mukand\.codex\sessions\2026\10\01\rollout-2026-10-01T21-42-01-01a0f933-ded1-7a42-9cbd-b14b33d40249.jsonl`) contains a captured `codex --version` result of `codex-cli 0.159.3`. Of the 54 target calls, 49 have 1 October timestamps (before that captured version check) and five have 2 October timestamps. This is useful CLI-version context, **not proof that each call used that exact binary version**. The historical runner's `--model gpt-5.5` and `model_reasoning_effort="medium"` settings remain verified in code and rows, but none of the 54 rows has a `system_fingerprint` or backend checkpoint identifier. All 54 say `response_model=gpt-5.5`, which can be the requested alias because the parser defaults to that value when no reroute event is recorded. Consequently the exact backend revision, actual tool invocations, and full effective system instructions remain **unverified**; do not claim historical Codex/API equivalence.

## Fourth-pass correction: GPT-5.5 P6R corrected independent-support outputs (7 December 2026)

**The corrected raw outputs are present locally.** The earlier statement in Section 1 that they were not recovered is superseded. The first search concentrated on `clinical_evidence_corpus/records/gpt_5_5/`, which contains the old OS-only P6R rows but not these later repair-verifier rows. The corrected rows are in the original project's `data/experiments/epistemic_update_feasibility_v1/predictions/`:

| Condition | Raw JSONL file (under `predictions/`) | File SHA-256 | Verified result |
|---|---|---|---|
| Document-level | `gpt_5_5_medium_p6r_h6_impower130_repair_document_level_v1.jsonl` | `760190331db7715d3c423ca81f78c38b869c7fc5e57bf44c5f785b8ed57dd3d2` | 5/5 valid; independent support retained 5/5 |
| Grouped | `gpt_5_5_medium_p6r_h6_impower130_repair_grouped_v1.jsonl` | `12be1cc7c2705e35ae342d737aa7908820e8066be481be8ecd84c4b510d70806` | 5/5 valid; independent support retained 5/5 |

Both files contain 25 repair-verifier rows (five conditions times five repetitions); exactly five rows in each have `condition_id=p6r_independent_update` and repetitions 1--5. The ten P6R rows have ten distinct response IDs, `response_status=ok`, requested model `gpt-5.5`, medium reasoning, one successful attempt and zero retries. Their `input_sha256` is `8f5ae8131420e310469d90231369cc7c95e12d47d6810a0a6d67e92d7f744c4f`, matching both repaired configs and the actual `p6r_independent_update.json` bytes in `model_runs/prospective_p5r_p6r_h5_h6_document_level/p6r_impower130_repair_bundle/verifier_inputs/`. This is **different from** the old OS-only input hash `8e5c08176d38399f772b2bf3be309b848401f2e5ed03180dbe5b3b85e7d7358b` in the 54-slot ledger.

In all ten corrected responses, the combined judgement is `supported`, `independent_corroboration` is present, and `P6R_E3_IMPOWER130_PRIMARY_OS_PFS` is among used evidence IDs. The saved `raw_response` JSON agrees with the parsed label and flags. The document-level and grouped configs have distinct prompt hashes but the same corrected input hash. The existing `results/epistemic_update_feasibility_v1/p6r_h6_impower130_repair_three_model_v1/REPORT.md` and `condition_summary.csv` independently report 5/5 in each condition; the scoring code is `src/90_analyze_p6r_impower130_repair.py`. A search of 95 local ZIPs found no additional copies under these two raw-output filenames. These files are currently untracked by local Git and absent from the submitted corpus manifest, so preserve the originals and include them explicitly in any future reproducibility package. No historical file, score, or model call was changed in this correction. This recovery does **not** supply the original inner Codex event streams or establish actual tool use or an exact backend revision.

## 1. GPT-5.5 historical records: output rows versus original inputs

The [recovery slot ledger](evidence/historical_recovery_slots.csv) has **54 distinct slots**: H5 25, H6 19, and P6R independent-support 10. All **54 matching old-hash output rows** are present, once each, in the original GPT-5.5 JSONL records. They report `response_status=ok`, requested and returned model `gpt-5.5`, medium reasoning, one successful attempt, no retry, and dates from 1–2 October 2026. This recovers the historical *output rows*, not the later corrected-input comparison or an original Codex event stream.

| Slots | Original raw output location | Matching lines |
|---|---|---:|
| 49 document-level H5/H6/P6R | `clinical_evidence_corpus/records/gpt_5_5/gpt_5_5_medium_prospective_p5r_p6r_h5_h6_document_level_neutral_verifier_v1.jsonl` | Within 31–84; 49 exact slot/hash matches |
| 5 grouped P6R independent-support | `clinical_evidence_corpus/records/gpt_5_5/gpt_5_5_medium_prospective_p5r_p6r_h5_h6_study_grouped_neutral_verifier_v1.jsonl` | 31–35 |

The 54 rows contain old `input_sha256` values. For **14 slots**, exact original input bytes were located (P6R 10; H6 qualification 4). For the other **40 slots**, the output row exists but its exact old input bytes were not located as standalone originals; eight H5/H6 versions were later reconstructed to exact hashes, as described above. The selected/current input versions have different hashes and cannot substitute for the old inputs. The ten **separate corrected-input** GPT-5.5 P6R output rows were subsequently located and verified in the fourth-pass correction above; do not conflate them with the ten old-hash rows in this ledger.

## 2. Exact search for ten original input versions

Search basis: the ten distinct `old_hash` values in [historical_recovery_slots.csv](evidence/historical_recovery_slots.csv). The project scan hashed 11,833 loose small text/data files and 12,417 eligible members in 93 ZIPs. The adjacent-root scan hashed 881 loose files and inspected two ZIPs. The `my_project` Git history was checked across 2,336 eligible text blobs and 43 historical ZIP blobs; the adjacent artifact Git history across 239 JSON/ZIP blobs. The repeated ZIP/Git matches below are copies of **two unique versions**, not nine recovered versions.

| Old input | Slots | Exact SHA-256 | Result |
|---|---:|---|---|
| P6R independent update | 10 | `8e5c08176d38399f772b2bf3be309b848401f2e5ed03180dbe5b3b85e7d7358b` | **Found**: `model_runs/prospective_p5r_p6r_h5_h6_document_level/bundle/verifier_inputs/p6r_independent_update.json` (2,302 bytes); also in other local run bundles and three historical Git ZIP blobs. |
| H6 qualification | 4 | `04cd00286916249cf376958ba5a57a8a04bdb6657a9dfb1f9482705c9ddba6e9` | **Found**: `data/experiments/epistemic_update_feasibility_v1/records/prospective_p5r_p6r_h5_h6_document_level_pre_h6_scope_repair_2026_10_01/h6_qualification.json` (2,022 bytes); also in `records.zip`, the adjacent checkout, and a historical Git ZIP blob. |
| H5 initial | 5 | `7c4a550e672d7c2d45bb9f48fbd8509b0f68708ba5446a053a4b47256e6fb52e` | Not found. |
| H5 same-trial | 5 | `55fb0cf5a466d0e14907b41b254e312ef62b6f63322ba292e68c44d33b28dc83` | Not found. |
| H5 out-of-scope | 5 | `58e27deede6d4da5c99934d5e779397642450333f44d8389adae53314a42c37f` | Not found. |
| H5 qualification | 5 | `f28aa199c624c906d8b3f257c0da1c18cc48f2093f25fffd4c387ea2935b4666` | Not found. |
| H5 exact repeat | 5 | `d968eb86fff347e1162236abd3c5a5ecaf336f25ee76e4a861e58221e044eeaa` | Not found. |
| H6 initial | 5 | `056c2c2c663d924a90ac8e698aa8c428d8fe65f9a878820689d862cfb1d6dba8` | Not found. |
| H6 same-trial | 5 | `d9940f77556943c312e2000316b4ab1efbeb4e67228a6c84f243855c7c87afa3` | Not found. |
| H6 exact repeat | 5 | `2cc7cf728557e9cda663e5e607612ff65d88dab7d74b6ac9ad34f34a9c71c2b4` | Not found. |

No eight missing versions were synthesized from later JSON. A hash match proves byte identity of the located file, not that the historical runner read that particular *copy*; the output ledger supplies the corresponding historical input hash.

## 3. Reported 337 missing GitHub paths

The **337** figure occurs in `ARR_Repository_Complete_Package.zip` → `ARR_Repository_Package/01_LOCAL_RESEARCH/documentation/packaging_notes.md`, which explicitly says the original GitHub checkout was unavailable to its builder and that those 337 paths were **not claimed recovered**. Its `tools/restore_original_inputs.py` requires a separate original-checkout manifest containing path + SHA-256; that path-level 337-item manifest was not found in either available checkout or the inspected local packages. Therefore I cannot identify, verify, or restore an exact set of 337 without inventing a mapping.

What **is** verifiable locally is different:

- `clinical_evidence_corpus/MANIFEST.csv`: **1,039/1,039 files present, correct sizes and SHA-256 hashes**. This is the submission corpus manifest, not the missing-GitHub-path list.
- `ARR_Repository_Complete_Package.zip`: **2,609/2,609** files match its package manifest and ZIP CRC check passes. This package is a private assembled archive, not the original public GitHub snapshot.
- `D:\Kent Files\MS_Thesis\naacl_reproducibility_repo_staging`: Git checkout at `4ae9b30`, **694 tracked paths, zero tracked paths deleted locally**. The `my_project` checkout has 313 HEAD-tracked paths and zero deleted tracked paths. Different layouts and histories make subtraction from 1,039 or 2,609 invalid as a reconstruction of 337.
- All 14 `archive.zip::member` source references in the corpus source manifest resolve to existing ZIP members; they are not 14 missing files.

**Required to complete this item:** provide the original 337-path manifest (paths **and expected hashes**) and identify its checkout/revision. Then use a dry-run exact-hash comparison against the verified local corpus/package. No historical or public files should be overwritten merely because a filename matches.

## 4. Historical Codex access and observed tools

The historical runner at Git commit `6e58bca` (`src/providers/codex_cli_client.py`, 1 October checkpoint) is the relevant code snapshot; the current working-tree file is **not byte-identical**. The historical code invoked `codex exec` once per attempt from a `TemporaryDirectory`, with `--ephemeral`, `--skip-git-repo-check`, `--ignore-user-config`, `--ignore-rules`, `--sandbox read-only`, explicit `--model`, `model_reasoning_effort`, `approval_policy=never`, `--json`, and `--output-schema`. It removed `OPENAI_API_KEY` from the subprocess environment. Its wrapper *instructed* the model not to use tools, files, web search, memory, or outside knowledge. The historical runtime config pointed `CODEX_HOME` to `C:/Users/Mukand/.codex` and called for writable/unsandboxed CLI **state access** to read ChatGPT authentication; that is distinct from the inference subprocess's `read-only` workspace sandbox. The P6R source config names GPT-5.5, medium effort, five repetitions, and the prompt/schema; H5/H6 old hashes do not all match the later selected config values.

Historical code anchors in `git show 6e58bca:src/providers/codex_cli_client.py`: event parser **182–222** (only thread ID, reroute and usage); temporary directory and CLI flags **277–301**; key removal, prompt restriction and subprocess invocation **305–324**; final-response metadata **337–367**. These are Git-commit line numbers, not current working-tree line numbers.

| Question | Verified answer | Boundary |
|---|---|---|
| Fresh isolated working directory | Historical runner code creates one temporary directory per attempt. | Original stdout/session logs are unavailable for per-call confirmation. |
| Explicit model / effort | 54 raw rows record `gpt-5.5` / `medium`; runner and source config specify both. | Exact backend checkpoint/revision is not recorded. |
| Read-only sandbox | `--sandbox read-only` in the historical runner. | This is not proof that file reads or network access were disabled. |
| Web, MCP, external tools disabled | **Not verified.** `--ignore-user-config` and `--ignore-rules` suppress those user-side sources; the prompt asks for no tools. | No inspected historical flag explicitly disables every built-in tool or network route. Prompt restrictions are not access controls. |
| Actual tool invocations | **Unavailable**, not zero. The original runner parsed its JSON event stdout for thread ID/reroute/usage and retained final response metadata, not the full event stream. | No original inner `codex exec --json` event stream was found for the 54 calls. |
| Temperature / seed | Both recorded as unavailable/`None` in all 54 rows; no CLI values supplied. | Neither parameter can be retroactively inferred. |
| Inherited instructions | User config/rules were ignored by flags. | Built-in Codex/system instructions and exact CLI version are not fully captured. |

The 54 response/thread IDs were absent from the 420 available session-rollout **filenames**, the read-only `state_5.sqlite` thread table (0/54), and the `logs_2.sqlite` thread-ID log rows (0/54). Their appearance inside five other conversation rollouts is a *later mention of IDs/records*, not the original ephemeral session. Background logs in later E1/E2/E3 folders are runner progress logs, not complete inner Codex JSON event streams. Thus neither “tools were disabled” nor “no tool was invoked” can be asserted for the original GPT-5.5 calls. The historical runner code is stronger evidence for intended isolation than the current Codex configuration, but it does not close xCDH's interface concern.

## 5. Clinical-family screening and exclusion records

Recovered source-level and later screening artifacts include:

- `clinical_evidence_corpus/families/family_catalogue.csv`: 21 retained catalogue entries, **not** an original candidate funnel.
- `evidence/candidate_screening.csv`: 21 retained/evaluated-family rows, with source boundaries; its 14 historical rows explicitly say the original candidate-screening ledger was not included.
- `data/experiments/epistemic_update_feasibility_v1/private/construction/epistemic_update_prospective_p5_p6_h5_h6_offline_design_v1/source_screening_record.json`: dated 1 October; source decisions and restrictions for P5R/P6R/H5/H6.
- `data/experiments/epistemic_update_feasibility_v1/private/confirmatory/final_test_v1/candidate_inventory.csv`: 13 candidates, including one rejection, for a **specific confirmatory test**; not the 21-family selection denominator.
- `evidence/nov14_screening_log.csv`: 25 leads dated 14 November, including 12 already-project sources, with reasons. This is a **later** search/audit, not the original screening history.
- `docs/FIRST_CLINICAL_FAMILY_SOURCE_SCREEN_V1.md`: records a rejected early controlled-family candidate; `docs/SELECTED_35_FAMILY_ROSTER_2026_11_13.md` is a later planned 35-slot roster, explicitly not a valid accepted-family denominator.

The original complete candidate list, exact number screened, and exhaustive original exclusion reasons remain **unrecovered**. Do not convert the later 25 leads or planned 35 slots into an original “35 screened, 21 retained” flowchart. Family-level restrictions can be reported with their dates and provenance.

## 6. Direct-API GPT-5.6 Luna archive integration

The completed run remains, unchanged, at [`experiments/direct_api_gpt56_luna_medium_high_300/`](experiments/direct_api_gpt56_luna_medium_high_300/). This report indexes it as a **later direct-API condition**, separate from historical Codex and the 30 November packaged snapshot; no ZIP or frozen corpus manifest was silently altered.

| Archive file | Size | SHA-256 |
|---|---:|---|
| `bundle/manifest.json` | 58,505 bytes | `91d7d3e91da54ed3ac308482df7fd21a1d84c7a1350f872edf5e35ab29fe5e94` |
| `api_runner.py` | 32,591 bytes | `64459e3daeee946b905713b1af706bb1575dda5d7de133b73b479429c7e86fb7` |
| `results_api/records.jsonl` | 1,040,843 bytes | `f64b7aff992044a8b1f180fd4311392399a91ce3df595a6a15b00ca050f41f02` |
| `results_api/summary.csv` | 6,451 bytes | `f338c300d799d60b0a2975cf36235e5aa0b8546b4430ac631daa742dde5d974e` |

`python api_runner.py --validate-only` passed (five families, 30 logical inputs, 150 planned calls per effort; **zero model calls**). Independent inspection found **300 distinct slots, 300 raw request files, 300 raw response files, 300 distinct request IDs and 300 distinct response IDs**. All 300 saved request-body SHA-256 values, request model/effort fields, and response ID/model fields matched their ledger rows. Requested and returned model strings were `gpt-5.6-luna` in all 300; 150 were medium and 150 high. Status: medium **145 valid / 5 invalid**, high **144 valid / 6 invalid**, zero errors, zero remaining. Invalid outputs remain in the archive; they are not silently repaired. Request bodies had no `tools`, `temperature`, or `seed` field; no tool-call item appeared in the 300 saved responses. `system_fingerprint` was absent in all 300, so an exact backend revision or equivalence to historical Codex is still unverified. The 300 request/response JSON files contain research-sensitive source passages and raw model text; keep this index local/private until release and source-rights review.

Direct-API code anchors: `api_runner.py` **415–428** constructs the tool-free Responses body; **489–524** writes redacted request envelopes, request hashes, raw responses and call metadata. These checks concern the later API run only; they do not establish what the old Codex agent could access.

## Next steps, in order

1. Preserve the 337-path dry-run mapping and decide which, if any, private files are permitted in a public artifact before copying anything. All 337 expected hashes are now matched locally; no public checkout was changed.
2. Keep the eight reconstructed JSON versions labelled as derived files and retain their hash-verifying script. Do not replace the later selected inputs or describe reconstruction as a discovered original backup.
3. Search any separately retained inner `codex exec --json` streams or CLI telemetry for the 54 thread IDs. If unavailable, state that actual historical tool use and checkpoint equivalence cannot be verified.
4. Keep the direct-API run as a separate model-interface condition. For a manuscript comparison, use its valid/invalid denominators and independent-support controls; do not pool it with submitted Codex counts or claim model-revision identity.
5. Describe screening with the dated records actually available; explicitly say the original complete screening denominator was not retained.
