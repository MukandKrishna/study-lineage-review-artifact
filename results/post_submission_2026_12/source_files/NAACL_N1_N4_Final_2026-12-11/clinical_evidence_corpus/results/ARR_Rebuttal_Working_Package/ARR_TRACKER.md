# ARR rebuttal tracker

**Canonical working folder:** `ARR_Rebuttal_Working_Package`  
**Rule:** update this file when a task changes state. Do not create another rebuttal-results folder. New experiment outputs belong in `experiments/` under this folder.

## Completed offline work

- [x] Verified local corpus integrity (1,039 recorded SHA256 entries) and replayed the saved GPT-5.6 seven-family score check without model calls.
- [x] Audited P5R/P6R grouping inputs: document-level and grouped JSON inputs are identical and already expose structured study identifiers; the grouping prompt adds the study-counting rule.
- [x] Audited available historical raw records. The corrected GPT-5.5 P6R independent-control outputs were subsequently located and verified: 5/5 document-level and 5/5 grouped valid responses retained independent support. See the fourth-pass correction in `OFFLINE_RECOVERY_AUDIT_2026_12_07.md`; these are distinct from the earlier old-input rows.
- [x] Documented retained-family selection boundaries and available screening evidence. The original full candidate-screening denominator is not recoverable from this corpus.
- [x] Analysed submitted-model score fields: same-trial over-credit does not show uniform increases in warrant, support, confidence, or final label.
- [x] Prepared strict conditional recognition-to-aggregation results, a deterministic trial-ID baseline, concise reviewer drafts, and manuscript-correction notes.
- [x] Completed and audited E1 (GPT-5.6 Luna, medium): P5R/P6R, structured-ID visibility x grouping instruction, 16 logical inputs x 5 repetitions = 80 terminal records (78 valid; 2 invalid output-validation records). The raw ledger has exact slot coverage, no duplicates, and matching frozen IDs/hashes/model metadata.
- [x] Completed and audited E1 (GPT-5.6 Luna, high): the same 2 x 2 design and 80 terminal records (78 valid; 2 invalid output-validation records). Exact-slot coverage, no duplicates, and matching frozen IDs/hashes/model metadata passed.
- [x] Completed and audited E3 (GPT-5.6 Luna, high): five provenance families, six roles each, five repetitions = 150 terminal records (147 valid; 3 invalid output-validation records). Exact-slot coverage, no duplicates, and matching frozen IDs/hashes/model metadata passed. The score summary is refreshed; interpret valid-response results separately from the three invalid records.
- [x] Completed and audited E2 (GPT-5.6 Luna, medium and high): three provenance families, predicted-versus-audited lineage handoff, 240 terminal records (236 valid; 4 invalid). All 240 planned slots are present, with no duplicates or unexpected slots; model, effort, provider, and CLI metadata match the frozen run identity.
- [x] Prepared E4--E5 manifests and offline validation. They remain plans, not results.
- [x] Indexed and offline-validated the later 300-call GPT-5.6 Luna direct-API run (medium 145/150 valid; high 144/150 valid). It is separate from historical Codex results. See `OFFLINE_RECOVERY_AUDIT_2026_12_07.md` for exact hashes, raw-file checks and unresolved archival limits.
- [x] Completed N3's three-arm direct-API design: five provenance families × same/independent update × raw/mapped/grouped presentation × five repeats × two efforts. All 300/300 slots are recorded: medium 146 valid/4 invalid; high 147 valid/3 invalid. See `experiments/n3_source_mapping_grouping_api_300/`.
- [x] Prepared an offline-validated, API-prompt-matched N3 Codex medium/high comparator at `experiments/n3_codex_gpt56_luna_medium_high_300/`; 30/30 visible prompts match the API requests.
- [x] Wrote the N3 family-level table and independent-support omission audit in `experiments/n3_source_mapping_grouping_api_300/N3_FAMILY_RESULTS.md`.
- [x] Completed N3 Codex medium/high calls. Medium: 141/150 valid and 9 invalid after one separately logged transport retry. High: 140/150 valid and 10 invalid. All 300 planned slots now have model responses; the original transport attempt remains archived and is excluded from model-response counts. Results are in `experiments/n3_codex_gpt56_luna_medium_high_300/`.
- [x] Located and SHA-verified all 337 paths absent from the local public-artifact checkout: 333 at their original project paths and four at alternate frozen-input paths. Reconstructed eight old H5/H6 inputs in `evidence/reconstructed_historical_inputs/`; all eight match the historical SHA-256 values, and all 54 linked output rows have matching evidence-ID order. These are derived files, not independently found original backups.
- [ ] Original inner Codex `--json` event streams, observed tool invocations, and exact backend revision remain unverified. A later same-day `codex-cli 0.159.3` check is context, not per-call proof. See `OFFLINE_RECOVERY_AUDIT_2026_12_07.md`.

## Verified new-call results

| Experiment | Same-trial false independent credit | Independent support retained | Plain-language result |
|---|---:|---:|---|
| E1, medium effort | no IDs/no rule: 5/10; IDs/no rule: 5/9; no IDs/rule: 1/10; IDs/rule: 0/10 | 10/10; 10/10; 9/9; 10/10 | The explicit study-counting rule was the main change associated with removing over-credit in these two families. |
| E1, high effort | no IDs/no rule: 3/10; IDs/no rule: 1/10; no IDs/rule: 0/10; IDs/rule: 0/9 | 10/10; 9/10; 10/10; 9/10 | Higher effort reduced over-credit without the rule; the rule again reduced it to zero among valid same-trial outputs. |
| E3, high effort | 1/24 across five provenance families | 25/25 | Recognition was correct in 50/50 valid A/B tests, but one same-trial over-credit remained (CF-P2). |
| E2, medium effort | 0/43 across no-lineage, predicted-lineage, and audited-lineage same-trial arms | 43/44 across distinct-trial arms | The first-stage lineage judgement was correct in 30/30 valid tests; predicted and audited lineage both produced zero same-trial over-credit. |
| E2, high effort | 0/45 across no-lineage, predicted-lineage, and audited-lineage same-trial arms | 43/44 across distinct-trial arms | The first-stage lineage judgement was correct in 30/30 valid tests; predicted and audited lineage again produced zero same-trial over-credit. |

`IDs` means visible `trial_id` and `source_group_id`; `rule` means the explicit study-level counting instruction. E1 has 78 valid and 2 invalid records at each effort; E2 has 117 valid/3 invalid at medium and 119 valid/1 invalid at high; E3 has 147 valid and 3 invalid records. These are repeated-call stability observations, not independent clinical cases.

## NAACL N1/N2: direct-API results and controls (11 December check)

The existing direct-API run has **300/300 recorded slots**: medium 145 valid/5 invalid; high 144 valid/6 invalid. The table below is from its saved per-slot records and `summary.csv`, not N3. Recognition is correct/valid; same-study is false independent credit/valid (lower is better); independent is retained support/valid (higher is better).

| Family | Effort | Recognition | Same-study error | Independent retained |
|---|---|---:|---:|---:|
| CF-P1 | medium / high | 10/10 / 10/10 | 1/5 / 0/5 | 5/5 / 4/4 |
| CF-P2 | medium / high | 10/10 / 10/10 | 0/4 / 0/5 | **2/4 / 4/5** |
| CF-P3 | medium / high | 9/9 / 10/10 | 0/5 / 0/5 | 4/5 / 5/5 |
| P5R | medium / high | 10/10 / 10/10 | 0/5 / 1/3 | 4/5 / 2/3 |
| P6R | medium / high | 10/10 / 10/10 | 1/5 / 0/5 | 5/5 / 5/5 |
| **Total** | **medium / high** | **49/49 / 50/50** | **2/24 / 1/23** | **20/24 / 20/22** |

Eleven direct-API outputs were rejected: five medium, six high. Reasons: six inconsistent used-evidence IDs/position order, four contradictory or duplicate combination flags, and one quotation not an exact source substring. Invalids remain saved and are excluded from the valid-response rates. CF-P2's medium independent-support omissions are a substantive negative result, not missing data. The historical corrected GPT-5.5 P6R independent-control records are already recovered; no extra five-call repair is warranted from that archival concern alone. E1/E2/E3 use different tasks/presentations, so their figures above are not pooled with the direct-API denominators.

N3 is **complete (300/300 slots; 293 valid, 7 invalid)**. The raw ledger has 300 unique slots, 300 request files and 300 response files. Invalid outputs remain archived, not replaced. Valid-response outcomes are:

| N3 effort and arm | Same-study false independent credit (lower is better) | Independent support retained (higher is better) |
|---|---:|---:|
| Medium: raw reports | 4/23 | 23/24 |
| Medium: explicit source map | 0/25 | 24/24 |
| Medium: grouped by source | 4/25 | 23/25 |
| High: raw reports | 0/25 | 21/24 |
| High: explicit source map | 0/25 | 23/24 |
| High: grouped by source | 0/25 | 23/24 |

At medium effort, the explicit map removed observed over-credit, while grouped presentation still had four errors. At high effort, no over-credit appeared in any arm, so these high results cannot show a repair benefit from mapping/grouping. Independent-support omissions remain at high effort. These arms have the same report content and neutral model-visible evidence IDs; five repetitions test stability, not five new families. The seven invalid responses are excluded from these denominators.

## NAACL N1–N4 offline completion checkpoint (11 December 2026)

- [x] **N1 — Cross-model consolidation.** Joined original CF-P1–3 and later P5R/P6R recognition and aggregation by model, family, condition and repetition. Kept the two tasks as separate calls and the original/later families distinct. Full 30-row family table, 150 joined model/repetition rows, grouping controls, and exclusions are in `analysis/naacl_n1_n4_final/`. GPT-5.5 original three-family contrast is 15/15; strict five-family matched gap is 23/25. Qwen and Ministral have eligible gap cells; Gemma and Llama do not. See the report for the conditional denominators.
- [x] **N2 — Direct-API and CF-P2 accounting.** Replayed all 300 baseline API responses from saved raw requests/responses: 289 valid, 11 invalid. The historical CF-P2 independent-control gap is 15 recorded **invalid**, not absent, open-model outputs (five each Qwen, Gemma, Ministral). The later direct API CF-P2 result is separate: medium 2/4 retained among four valid; high 4/5 among five valid. No replacement calls.
- [x] **N3 — Three-arm saved-response analysis.** Verified all 600 API/Codex model-response slots, 293 API valid/7 invalid and 281 Codex valid/19 invalid. One archived Codex 429 transport attempt has a separately logged valid retry and is not an extra slot. Family, interface, effort, arm and role tables; 200 matched triplets; scores and verdict changes are in the final analysis folder. API-medium mapped same-study error is 0/25, but grouped remains 4/25; API-high raw is already 0/25. Codex effects vary by effort and family. No new calls.
- [x] **N4 — Publication-ready tables and correction points prepared.** `analysis/naacl_n1_n4_final/RESULT_TABLES.md` and `MANUSCRIPT_CORRECTIONS.md` distinguish supported claims, corrections and unsupported generalisations. The main manuscript was not edited, as requested. The local NAACL LaTeX snapshot is dated 13 October; the current live Overleaf wording still needs a coauthor check before insertion.
- [x] **Handoff ZIP.** `NAACL_N1_N4_Final_2026-12-11.zip` contains this tracker, final report, tables, offline verification code, source records and an internal SHA-256 manifest. The builder checked every ZIP member after writing. No prior historical file was removed.

## Remaining work, in priority order

1. **Check the current live NAACL manuscript with coauthors and insert verified tables.** The local LaTeX snapshot is from 13 October. Use the N1–N4 final analysis; keep historical, ARR21, direct-API and N3 denominators separate.
2. **Review clinical explanations and attribution-to-verdict consequences.** Programmatic quotation checks passed for the later API/Codex outputs. Human review is still needed where claim scope or the explanation itself is disputed; do not imply that every false independence flag changed the verdict.
3. **Plan revision-only coverage separately.** A larger open model and the supervisor's multi-document report-count versus study-count experiment are not completed. Freeze inputs, settings, scoring and compute before any calls.
4. **Resolve archival/public-release details before publication.** Original GPT-5.5 inner Codex events and exact backend revision remain unavailable. Check any public artifact URL and source-sharing rights before claiming anonymous reviewer access or releasing this private ZIP.

## Folder map

| Folder | Use |
|---|---|
| `responses/` | Current general and reviewer-specific rebuttal drafts. |
| `evidence/` | Key audit tables and source-recovery outputs. |
| `experiments/` | E1 runnable package plus validated future-experiment manifests/tools. |
| `notes/` | Proposed manuscript corrections; not automatically applied. |

## Interpretation rules

- A repeated call is a stability observation, not an independent clinical case.
- Keep original submitted results, later GPT-5.6 work, and planned new experiments separate.
- `ID0` masks only `trial_id` and `source_group_id`; titles, passages, and other cues can still reveal lineage.
- Never report planned calls, missing records, or synthetic validation fixtures as experimental results.
