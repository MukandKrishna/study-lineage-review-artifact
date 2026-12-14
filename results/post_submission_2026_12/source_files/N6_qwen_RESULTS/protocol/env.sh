#!/usr/bin/env bash
# Use the already-tested Hydra venv; override N6_VENV if MedGemma used a different one.
export N6_VENV="${N6_VENV:-$HOME/qwen_support_revision_hydra/.venv}"
[[ -f "$N6_VENV/bin/activate" ]] || { echo "Missing venv: $N6_VENV" >&2; return 1; }
source "$N6_VENV/bin/activate"
export HF_HOME="${HF_HOME:-$HOME/medgemma_research/hf_cache}"
export HF_HUB_CACHE="${HF_HUB_CACHE:-$HF_HOME/hub}"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_XET=1 TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
