#!/usr/bin/env bash
# Source this after cd into package. No dependency installation or model downloads.
export ACL_VENV="${ACL_VENV:-$HOME/qwen_support_revision_hydra/.venv}"
if [[ ! -f "$ACL_VENV/bin/activate" ]]; then echo "Missing existing environment: $ACL_VENV" >&2; return 1 2>/dev/null || exit 1; fi
source "$ACL_VENV/bin/activate"
export HF_HOME="${HF_HOME:-$HOME/medgemma_research/hf_cache}"
export HF_HUB_CACHE="${HF_HUB_CACHE:-$HF_HOME/hub}"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_XET=1 TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
