# N6b final internal audit — 14 December 2026

## Status

Final selected N6b cohort: 300 planned, 300 schema-valid; five configurations of four named model variants. No new inference performed in this audit. Llama and both GPT efforts (180 slots) were replayed from raw archives in this session. Qwen and MedGemma-27B (120 slots) use the 13 December verified tracker; import their raw archives before a final all-300 raw replay.

| Configuration | Valid | Count correct | Exact partition | Gate decision | False pass | False hold | Hidden count | Hidden partition |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen3-4B | 60/60 | 50/60 | 47/60 | 55/60 | 5 | 0 | 5 | 8 |
| MedGemma-27B | 60/60 | 48/60 | 44/60 | 50/60 | 10 | 0 | 2 | 8 |
| Llama-3.1-8B | 60/60 | 55/60 | 43/60 | 56/60 | 4 | 0 | 2 | 13 |
| GPT-5.6 Medium | 60/60 | 58/60 | 58/60 | 59/60 | 1 | 0 | 1 | 1 |
| GPT-5.6 High | 60/60 | 60/60 | 60/60 | 60/60 | 0 | 0 | 0 | 0 |

| Configuration | Away false pass | Near false pass | Newly introduced near false pass |
|---|---:|---:|---:|
| Qwen3-4B | 0/5 | 2/5 | 2/5 |
| MedGemma-27B | 0/5 | 4/5 | 2/5 |
| Llama-3.1-8B | 1/5 | 1/5 | 1/5 |
| GPT-5.6 Medium | 0/5 | 1/5 | 1/5 |
| GPT-5.6 High | 0/5 | 0/5 | 0/5 |

## Strongest matched example

GPT medium, CF-P2, AB_same: gold groups [[R1,R2,R4],[R3]], predicted [[R1,R2],[R3],[R4]], count 3 vs gold 2 at both thresholds. K=2 pass is correct despite incorrect count and grouping; K=3 pass is incorrect. Both AB baseline decisions/counts were correct. This is a same-evidence cross-policy contrast, not a new independent clinical case. GPT high correctly groups both. Llama P5R K=3 is a separate equal +1 near/away example, with correct AB baseline. Llama CF-P1 K=3 A_same has count=1 and generated pass, which violates the gate itself.

## Controls

Exact-repeat count: 100/100 across five configurations (40 from prior tracker and 60 from current replay). K=2 independent-addition AB decisions: 25/25 (10 prior and 15 replayed). At K=3, near false passes are 8/25 and away 1/25 descriptive model-family cells; six near false passes are newly introduced relative to AB. Five matched model-family pairs show +1 overcount in both near and away (four from prior tracker plus Llama P5R); four have a correct near baseline. Do not treat these as 25 independent clinical samples or claim a significance test.

## Integrity and accounting

GPT ZIP CRC passes (164 members; 29 protocol hashes); Llama ZIP CRC passes (102 members; 31 protocol hashes). GPT protocol byte-identical to prepared package; all 60 prompt hashes match Llama and frozen index. All 120 API response IDs and request IDs distinct; requested and returned model/effort match, no tools, history, incomplete output, refusal or unresolved request in saved final records. All 180 raw responses replay to saved metrics and slots.csv. Offline unit tests: API 7/7, Llama 12/12. Original stored raw data not edited. API cap differs from open-weight cap; no dated backend snapshot provided. Local archive consistency does not prove external provider execution independently.

Earlier Gemma/MedGemma-4B/Ministral N6b work was discontinued for technical/runtime reasons and is outside the final selected cohort; preserve historical records. This selection occurred after technical pilots, not a preregistered five-configuration cohort. Do not describe the 300 slots as all attempted runs. Older model results outside N6b remain unchanged.

## File guide

comparison.csv is the five-configuration summary. *_180.csv contains the three configurations with current raw results. replayed_slots_180.csv and scientific_errors_180.csv are rederived from raw; paired/near_away/policy/family consistency CSVs reproduce the supplied archive tables, with near/away aggregates checked against raw scores. api_usage.csv is actual token usage and per-request elapsed time; no cost calculation. audit.json and source_hashes.csv record verification. reproduce_audit.py is offline: run with `source_files/origin_count_decision` as its first argument and an empty output directory as its second. The original ZIP hashes remain in source_hashes.csv; no ZIP is stored in this branch. Prior tracker values are transcribed, not raw-reconstructed. No public release or OpenReview edits.
