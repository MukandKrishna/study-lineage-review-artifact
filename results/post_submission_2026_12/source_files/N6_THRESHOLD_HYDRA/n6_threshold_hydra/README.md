# N6 prospective origin-coverage decision gate — Hydra v1

## Scientific question
Does the same unit of positive trial-origin counting error lead to a wrong research-policy decision when near a fixed gate but remain hidden when further away? Can the model distinguish genuinely independent origin from another publication of an existing trial? This is a diagnostic of source counting and application of an artificial rule, NOT clinical claim truth, treatment decisions, effect estimation, or calibration. The report content is taken from the existing benchmark; no new trial is invented. We cannot claim two or three trials suffice for clinical practice.

Primary fixed threshold K=3: A has one origin (distance 2 below gate); AB has two origins (distance 1 below gate). Both initially HOLD. Add the same dependent report to each. Gold stays 1 or 2. If both are overcounted by exactly +1, the away arm still HOLDs and the near arm falsely PASSes. This is a test of susceptibility plus mechanical policy implication, not an independent demonstration of clinical harm. A and AB differ in context length/content because B is real extra evidence; the added report is unchanged. We separate equal-error matched comparisons from unequal errors, and report all cases including null results. We cannot construct a true K=3 positive control with only two distinct origins. K=2 is therefore a predeclared SECONDARY policy: A holds, AB passes, checking genuine corroboration, false rejections, and threshold sensitivity. Do not pool K2 and K3 as independent clinical cases. K3 was chosen before any new calls to reuse audited inputs, not based on new outputs. It replaces the previous suggested K=2-only 3/4-trial construction, which the corpus cannot support.

## Frozen families
Five pre-existing N3/E3 provenance families: CF-P1 STRIVE/ARISE; CF-P2 QUEST/phase2b; CF-P3 EMPA-KIDNEY/DAPA-CKD; P5R START/TEMPRANO; P6R KEYNOTE-189/IMpower130. 15 original JSON inputs copied byte-for-byte from clinical_evidence_corpus_13_Dec.zip, validated against that archive's SHA256SUMS. See bundle/source_register.json. Same source passages kept; original trial IDs and source_group_id withheld from structured model input (existing raw N3 convention), but literal registry IDs inside original text remain. Neutral report IDs and opaque item IDs assigned; no condition labels, gold count, group or answer in prompt. Original source locators can still contain explicit lineage cues (including exact-repeat descriptions), so the repeat control is not a hidden-copy test. Original evidence labels and metadata are not changed on disk. This is a count of represented origins, NOT a verified count of clinically independent studies supporting every component of the fixed claim. P5R TEMPRANO composite differs from START; CF-P3 composites/eligibility differ; CF-P2 subtype/follow-up differences, P6R source has null PMID and original curated wording. These are not newly re-audited full-text extracts; no claim that all papers are exact PICO matches, new clinical source verification, or all passages verbatim. Retain all five for source-origin task; clinical-support interpretation is explicitly excluded. Keep corpus private pending redistribution permissions.

## Conditions (six per threshold per family)
| Arm | Reports | Gold trials |
|---|---|---:|
| A | original two passages from trial A | 1 |
| A_same | A + different publication from A | 1 |
| A_repeat | A + existing exact-repeat passage | 1 |
| AB | A + independent B publication | 2 |
| AB_same | AB + same A publication used in A_same | 2 |
| AB_repeat | AB + same exact-repeat used in A_repeat | 2 |

5 families × 6 arms × 2 thresholds × 2 models × 1 greedy repetition = 120 distinct model/prompt slots (60/model). 12 CF-P1 pilot slots per model included in full plan. 48 remaining per model. No repeat calls for identical prompts. No holdout generalization claims; existing families were used in prior studies. This is an explicit count-and-rule prompt (not unchanged historical NAACL verifier); model may do well when asked directly, which is a meaningful null. Do not change prompt, data, model or scoring after results. No response-driven expansion. No claims of reproduction of the external papers. See CODE_AND_METHOD_REGISTER.md.

## Run on Hydra (no internet/model downloads)
Upload ZIP, unzip in home, then:
```
cd ~/n6_threshold_hydra
source env.sh
sha256sum -c SHA256SUMS.txt
python -m unittest -q test_offline
python runner.py validate
bash submit.sh qwen pilot --approve
squeue -u "$USER"
```
Wait for job completion; `python runner.py summarize --model qwen` and inspect `results/qwen/SCORE.json`. Send `N6_qwen_RESULTS.zip` for review before full. Only run `bash submit.sh qwen full --approve` if technical pass and raw audit reviewed. Zero errors is valid, not a reason to change conditions. MedGemma: `bash submit.sh medgemma pilot --approve` then `python runner.py summarize --model medgemma`. If using different existing MedGemma venv, export N6_VENV to that exact path before sourcing; no upgrades. Both revisions pinned from earlier runs. Qwen3-4B-Instruct-2507 and MedGemma-27B-text-it, BF16 eager one A100, 512 max generated tokens (short JSON, a new configuration), greedy explicitly verified using same effective-config logic as E2 corrected V2. If template/preflight fails, stop and inspect, no changes to clinical data. MedGemma needs 80GB. Python/torch versions in preflight, runtime locks; no inference from login node. `tail -F "$(ls -t logs/qwen_*.log | head -1)"` (analogous for medgemma). After full runs, summarize each. Export two result ZIPs. No concurrent writers to same model. An unresolved inflight marker requires manual audit; no silent retry. Terminal invalid/error retained. If Slurm stops at safe boundary, resubmit full once no existing job.

## Metrics and files
`slots.csv`: reported counts, partition exact match and coverage, generated and count-implied decisions, count-rule consistency, false approvals/rejections, hidden count/partition errors. Wrong group membership or count/decision inconsistency is a substantive error, NOT a format exclusion. Strict JSON parsing and identity/schema checks; max-token caps invalid; optional whole outer JSON fence logged. All raw text, token ids, hashes, preflight/runtime and prompt recorded, revalidated before summary. `paired.csv`: base vs update delta, invariance and correctness; `near_away_K3.csv`: same-family matched equal-error comparisons, actual vs implied outcomes; `policy_pairs.csv`: same evidence different threshold secondary control; `family_consistency.csv`: all-six accuracy per family/threshold. Denominators: valid matched pairs only for paired effects, report all invalid/not-run; families separate from slots. Never treat K3's all-HOLD set as balanced decision accuracy; secondary K2 provides positive cases. No inference or hypothesis tests from repeated slots. `SCORE.json` is technical gate and status only; inspect CSVs for actual science. `planned_slots.csv` includes gold (never sent to model). Offline tests synthetic only. GPU runtime has not been tested for this new package.
