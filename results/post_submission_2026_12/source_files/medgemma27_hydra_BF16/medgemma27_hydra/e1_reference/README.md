# E1 Ministral 3 8B — Kaggle bundle

Same E1 source manifest, 16 JSON inputs, four prompts, and schema as the repaired Qwen archive. Model configuration matches the historical Ministral release: BF16 checkpoint at pinned revision, loaded as unquantized FP16 across two T4 GPUs, max_new_tokens=2048, do_sample=False. The historical dependency recipe uses Transformers Git main (not pinned); actual runtime package versions are logged. The chat template and terminal-marker cleanup use the historical Ministral implementation. Schema suffix is identical to the Qwen E1 adapter. No model weights or API tokens included.

## Run
Use an authorized private Kaggle notebook with GPU T4 x2, Internet, and an authorized `HF_TOKEN` secret enabled for this notebook. Attach the ZIP as a private dataset, import `kaggle_notebook.ipynb`, and run cells in order. The notebook supports a zipped or automatically extracted dataset. The smoke call is the first planned slot, not an extra observation. If it fails, preserve the error archive and stop; do not silently rerun that slot or relax the frozen rules. After the smoke passes, the full runner skips all terminal slots (including invalid/error). A resumed session needs the existing results directory; download checkpoints if the session is ending. Do not change model or prompt configuration mid-run. Runtime download, GPU loading and live generation have not been tested here.

Output: `/kaggle/working/e1_ministral3_8b_results.zip` (predictions, errors, run manifest, summary, runtime history, smoke marker). Scores use valid outputs only; invalid/error counts remain visible. ID0 removes structured identifiers only; text and other lineage cues remain. Do not interpret this as removing all lineage information.

## Offline verification
`python ministral_e1_2x2_runner.py --validate-only` checks input/prompt hashes and the 80-slot design. `python test_offline.py` tests synthetic outputs and score generation; it makes zero model calls. These are software checks, not clinical results.
