#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
model="${1:-}"; stage="${2:-}"; approval="${3:-}"
[[ "$model" = qwen || "$model" = medgemma ]] && [[ "$stage" = pilot || "$stage" = full ]] && [[ "$approval" = --approve ]] || { echo 'Usage: bash submit.sh qwen|medgemma pilot|full --approve'; exit 1; }
source env.sh
sha256sum -c SHA256SUMS.txt
python runner.py validate
python runner.py preflight --model "$model"
if [[ "$stage" = full ]]; then python - "$model" <<'PY'
import sys,json
from pathlib import Path
p=Path('results')/sys.argv[1]/'SCORE.json'
assert p.exists() and json.loads(p.read_text())['technical_pass'], 'Pilot must pass'
PY
fi
if squeue -u "$USER" -h -o '%j' | grep -Fxq "n6_$model"; then echo 'Existing job; refusing duplicate'; exit 1; fi
mkdir -p logs
sbatch --job-name="n6_$model" --output="logs/${model}_${stage}_%j.log" run.slurm "$PWD" "$model" "$stage"
