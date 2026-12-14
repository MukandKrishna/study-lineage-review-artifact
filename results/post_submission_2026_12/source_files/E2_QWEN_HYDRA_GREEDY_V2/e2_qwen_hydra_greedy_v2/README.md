# E2 — Qwen3-4B on Hydra (greedy correction v2)

**Correction, 13 December 2026:** the first 12-generation pilot emitted a Transformers warning that the model-specific sampling default overrode the intended greedy setting. Preserve that pilot separately; never merge its results with this package. This revision explicitly disables model defaults and sampling in `generate`, checks effective greedy mode before any generation, and records the resolved generation configuration. Start with a fresh 12-slot pilot; only expand after review. No scientific inputs, prompts, validators or plan have changed.

Purpose: test whether the verifier benefits from its own predicted study lineage or from an audited lineage relation, compared with the same independence instruction without a supplied relation. This addresses reviewer r498's remaining E2 concern. Same frozen six inputs and original E2 validator. No new clinical families or gold labels. Not clinical decision support.

## Plan

Three families (CF-P1, CF-P2, CF-P3) × two roles (same-trial addition and distinct-trial addition) × five repetitions × four stages = 120 planned slots. 30 recognition, 30 baseline (relation `not supplied`), 30 predicted and 30 audited. The original E2 baseline includes the independence definition; it is not the historical neutral prompt. The actual predicted value comes from the matching recognition record, not from the audited label. Invalid recognition blocks only its predicted slot; all other arms remain. `unclear` is valid but incorrect. No resampling incorrect or invalid results.

Pilot: first repetition of recognition and baseline on all six inputs = 12 slots, included in 120. Full stage fills up to 108 remaining slots. If the recognition response is invalid, the corresponding predicted slot is blocked, so actual generations may be fewer than 120. Five greedy repetitions of a fixed input measure stability, not independent examples. Correct predicted and audited relations yield identical prompts and token sequences; the paired tables report this explicitly, rather than counting them as two distinct interventions. All conditions remain in the record. This is a targeted follow-up, not a population estimate.

Model: pinned Qwen3-4B-Instruct-2507 (same revision as Kaggle E1), single A100, BF16 unquantized, eager attention, greedy, seed 20261213, max 2048 output tokens, max input+output 8192, no tools or chat history, one user message. No sharding or job arrays. Local model format contract appends the full schema equally to all aggregation arms, and the recognition schema to recognition. The original Codex scientific prompts and wrapper match all 240 archived records before this adapter. Different provider, dtype and decoding prohibit claims of an exact historical rerun. No semantic or scoring changes: original independent preservation = flag and added evidence used; a separate stricter metric additionally requires supported verdict. Whole JSON fence stripping is allowed and recorded as in Qwen E1; duplicate keys, nonfinite values, arbitrary prose and cap hits are invalid. All exact quote/ID/order checks use the original E2 validator.

## Hydra commands

Upload `E2_QWEN_HYDRA_GREEDY_V2.zip` to your home directory. The package uses your existing GPU Python environment `~/qwen_support_revision_hydra/.venv` and cached model `~/medgemma_research/hf_cache`. If your paths differ, set `ACL_VENV`, `HF_HOME`, `HF_HUB_CACHE` before sourcing env.sh. No model downloads or dependency upgrades are automatic. The existing environment must contain jsonschema and accelerate (see requirements.txt); if absent, install the missing dependency in an appropriate environment after reviewing the versions, rather than upgrading torch/transformers. The previously recorded pinned model/runtime is required. No GPU needed for validate, offline tests or tokenizer preflight.

```bash
cd ~
unzip -n E2_QWEN_HYDRA_GREEDY_V2.zip
cd ~/e2_qwen_hydra_greedy_v2
source env.sh
sha256sum -c SHA256SUMS.txt
python -m unittest -q test_offline
python runner.py validate
python runner.py preflight
```

After applicable research/data-use review and approval:

```bash
bash submit.sh pilot --approve
squeue -u "$USER"
```

To follow the log after Slurm has created it:

```bash
tail -F "$(ls -t ~/e2_qwen_hydra_greedy_v2/logs/pilot_*.log | head -1)"
```

After completion:

```bash
cd ~/e2_qwen_hydra_greedy_v2
source env.sh
python runner.py summarize
cp results_e2_qwen.zip ~/E2_QWEN_PILOT_RESULTS.zip
```

Review pilot outputs before expansion. Technical gate requires all 12 slots terminal without runtime errors, at least one valid recognition, one valid same baseline and one valid distinct baseline. This is a technical gate only, not a scientific competence threshold. If no same-study baseline error occurs, do not silently change the prompt or select a different case. Review the negative result. A documented explicit decision to continue despite zero pilot errors can use `bash submit.sh full --approve --allow-zero-baseline`; the approval is recorded. Otherwise, after reviewing the pilot and obtaining applicable approval:

```bash
bash submit.sh full --approve
```

After completion:

```bash
python runner.py summarize
cp results_e2_qwen.zip ~/E2_QWEN_RESULTS.zip
```

Share the ZIP privately for verification. Full run is never automatically launched. No GPT-5.5 API calls in this package.

## Integrity and resume

`SHA256SUMS.txt` covers immutable code, inputs, schemas, plan and documentation. Preflight pins environment, model config/tokenizer metadata, and rendered prompt/token hashes for all 36 possible case/arm/relation variants, including incorrect and unclear predicted values. A real GPU run pins recorded runtime metadata (including GPU type). Resume skips terminal records, even invalid ones. Single-writer flock and Slurm queue check prevent ordinary duplicate work. If a job ends unexpectedly during a generation, `inflight.json` blocks resubmission. Inspect the marker, corresponding slot and logs; never silently delete an uncertain attempt. If the terminal record exists and validates, archive the marker after ensuring no job is active; if no record exists, document the uncertainty and seek review before any retry. Do not edit recorded outputs. Signal handling checkpoints after a generation, but cannot guarantee recovery if GPU generation is killed mid-call. No retry-until-correct.

`results_e2_qwen/` contains raw text, input/output token IDs, rendered prompt hashes, slot hashes, original output validations, actual runtime, preflight and approvals. `SCORE.json` reports planned, terminal, blocked, valid and invalid counts plus pilot gate. `condition_summary.csv`, `slot_scores.csv`, `stage1_stratified.csv`, `paired_handoff.csv`, `paired_effects.csv` and `REPORT.md` give family-level and paired comparisons, both improvements and harms, support/warrant/confidence/verdict and original/stricter independent-control metrics. No automatic causal conclusion: an improvement after supplying the audited relation does not establish a particular hidden mechanism. Repeated identical predictions do not establish clinical prevalence.

CPU tests are synthetic and are not research results. The local build cannot load the real model or tokenizer here; Hydra preflight and GPU pilot are mandatory. Data/validator parity is verified, but human clinical review and permissions are not independently certified. Private clinical passages and outputs are included only because the researcher supplied them for this task; do not redistribute without checking rights.
