#!/usr/bin/env bash
#SBATCH --partition=gpu.stu
#SBATCH --gres=gpu:ampere:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --signal=B:USR1@120
set -euo pipefail
cd "$1"
source env.sh
sha256sum -c SHA256SUMS.txt
exec python -u runner.py run --model "$2" --stage "$3" --approve
