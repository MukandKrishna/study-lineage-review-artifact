# N6b — Llama-3.1-8B Hydra extension

60 original N6 prompts; 12 pilot + 48 remaining, zero extra calls. Same five source-audited families, K=3 and K=2, one greedy response per prompt. This is an artificial origin-count gate, not clinical decision-making.

Checkpoint `meta-llama/Llama-3.1-8B-Instruct` at `0e9e39f249a16976918f6564b8830bc894c89659` verified against `e1_llama3_1_8b_results.zip`. Use BF16/eager, one A100, no quantization, seed 20261213, 512 new tokens, 8192 context budget; no extra prompt, schema repair, sampling, or tool access.

## Run on Hydra

```bash
cd ~
unzip -n N6_LLAMA_HYDRA.zip
cd ~/n6_llama_hydra
source env.sh
sha256sum -c SHA256SUMS.txt
python -m unittest -q test_offline
python runner.py validate
# No model-specific packages expected beyond original N6 venv.
python runner.py preflight
```
If the exact cached snapshot is missing, use `python cache_model.py` (authorized HF access; no model inference), then rerun preflight. Do not change checkpoint, torch, transformers or decoding settings. If imports fail, report the traceback before submitting. `N6_VENV` can point to an existing compatible environment. For Ministral the native mistral-common tokenizer is mandatory; the Transformers 4.x/5.x class name can differ. The strict original N6 runtime pins remain enforced. If the installed 4.57.3 stack cannot load this exact checkpoint, stop and report; do not silently upgrade or substitute.

```bash
bash submit.sh pilot --approve
squeue -u "$USER"
tail -F "$(ls -t logs/llama_pilot_*.log | head -1)"
```
After pilot finishes:
```bash
python runner.py summarize
```
Proceed only if pilot_terminal=12, technical_pass=true, unresolved_inflight=false, no runtime errors. Invalid JSON responses are recorded, not retried; pilot gate requires at least one valid output (same as original N6).

```bash
bash submit.sh full --approve
# after full finishes
python runner.py summarize
```
Share `N6_llama_RESULTS.zip`. Expected 60 recorded generations; validity and correctness are separate. Saved records are never regenerated, unresolved inflight or archived runtime errors stop execution. Do not delete records.

## Comparability

`bundle/` is byte-identical to the original Qwen and MedGemma-27B N6 archives. Prompt hashes and item IDs for all 60 slots match both raw archived runs. `core.py` scoring and prompt logic unchanged; only registry and printed total changed. Original runtime pins preserved; model-specific chat encoding is necessary. For Ministral rendered_prompt is the serialized native chat message input, not a literal chat-template string; exact input IDs are preserved separately. Processor/tokenizer class and exact encoded tensors are recorded. Historical E1 FP16 for Llama and Ministral differs from BF16 used here to match N6. The 60 cases are not 60 independent clinical families. Compare family-level, valid/planned, count/partition/decision, same vs repeat, independent controls, and baseline errors.

Offline tests do not establish live GPU/tokenizer compatibility. No inference run during package creation.
