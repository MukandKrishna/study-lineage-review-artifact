# 13 December later experiments: verified result supplement

These are **post-submission** results. They do not change the October submitted paper or the original N1-N4 denominators. Reproduce this read-only replay with `python results/post_submission_2026_12/analysis/dec13_n6_e2/verify_n6_e2_results.py` from the repository root. Source files are extracted under `results/post_submission_2026_12/source_files/`; original package hashes are listed in `SOURCE_PACKAGE_HASHES.csv`.

## N6b: prospective origin-count gate

Sources: `source_files/N6_qwen_RESULTS/`, `source_files/N6_medgemma_RESULTS/` and the frozen bundle in `source_files/N6_THRESHOLD_HYDRA/`. File hashes, 120/120 unique slots, raw JSON parsing, source-passage parity, prompt-hidden gold, gold origin grouping, score fields and both models' common frozen family bundle passed. MedGemma returned whole-object JSON fences; the validator recorded this permitted normalization. All 120 responses are valid. One greedy response per distinct prompt, not 120 independent clinical cases.

| Model | Count correct | Partition correct | Generated decision correct | False approvals | False rejections | Hidden count / partition errors |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3-4B | 50/60 | 47/60 | 55/60 | 5 | 0 | 5 / 8 |
| MedGemma-27B | 48/60 | 44/60 | 50/60 | 10 | 0 | 2 / 8 |

Family-level values are in `DEC13_N6_FAMILY.csv`. Under the primary K=3 gate, the added same-study report caused false approval in the near `AB_same` arm for Qwen CF-P1 and CF-P2 (2/5) and MedGemma CF-P1, CF-P2, P5R and P6R (4/5). The away `A_same` arm had 0/5 false approvals for each model. Exactly +1 overcount occurred in both near and away arms for four model-family pairs: Qwen CF-P1/CF-P2 and MedGemma CF-P2/P5R. MedGemma CF-P2 and P6R already falsely approved their `AB` baseline; those two near-arm events cannot be attributed solely to the addition. Exact-repeat counts were correct in 40/40 model-threshold slots. Under secondary K=2, genuine independent `AB` decisions were correct in 10/10. CF-P3 had no false approval in either model. The distinct-trial count is not a calibrated measure of clinical support. The gate is an artificial research policy, not a treatment threshold or observed patient outcome. `A` versus `AB` also differs in genuinely added evidence and context, so distance is not the only change. Frozen text and locators may reveal lineage. The five families were previously used; thresholds and models do not multiply independent clinical cases.

## E2: corrected Qwen greedy V2 predicted-versus-audited lineage

Sources: `source_files/results_e2_qwen/` and its frozen runner in `source_files/E2_QWEN_HYDRA_GREEDY_V2/`. File hashes, 120 distinct terminal slots, raw response parsing, source input parity, valid-output quotation checks and raw-to-score replay passed. The saved effective generation has `do_sample=false`, `num_beams=1`, BF16, pinned Qwen3-4B-Instruct-2507 revision and 2,048 new-token cap. This is **not** the earlier sampled pilot.

| Role | Recognition correct / valid | Baseline event / valid | Predicted event / valid | Audited event / valid |
|---|---:|---:|---:|---:|
| Same study: false independent credit | 15/15 | 10/10 | 10/10 | 10/10 |
| Distinct study: independent support retained | 5/15 | 10/10 | 10/10 | 10/10 |

Overall **90/120 valid, 30/120 invalid**. All 30 invalid outputs are CF-P2 aggregation slots: 15 same-study and 15 distinct-study, across all three arms. Each fails an exact-quotation substring check for evidence 1; five also fail for evidence 3. These are recorded responses, not absent calls or negative scores. `DEC13_E2_QWEN_FAMILY.csv` gives the family cells; 0/0 is not a zero error rate. Only CF-P1 and CF-P3 have valid matched aggregation triplets (20/30). The three arms have no change in event flags, support, warrant or verdicts in those 20 triplets; confidence changes in five. The model correctly recognized all 15 same-study slots, yet over-credited 10/10 evaluable ones in each aggregation arm. CF-P1 distinct recognition was wrong in 5/5 despite preserving independent support in each valid aggregation arm. Predicted and audited prompts are identical in 20/30 handoffs where recognition is correct; do not count those as separate interventions. The lineage information did not repair baseline errors in the evaluable same-study cases.

## N6a: retrospective threshold sweep

`ARR_TRACKER_UPDATED_2026-12-13.md` reports 175 matched N3 sets and a retrospective score/flag policy sweep. The named `NAACL_FINAL_OFFLINE_13DEC.zip` and its analysis code/tables were **not found** among the audited local ZIPs or by targeted text search. Its reported 26/84, 11/84 and 22/84 false approvals are therefore **unverified in this supplement** and must not be inserted as verified manuscript results. Keep N6a distinct from the prospective N6b run.
