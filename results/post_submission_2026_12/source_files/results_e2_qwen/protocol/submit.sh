#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $# -lt 2 || $# -gt 3 || ( "$1" != pilot && "$1" != full ) || "$2" != --approve ]]; then echo 'Usage: bash submit.sh pilot|full --approve [--allow-zero-baseline]' >&2; exit 2; fi
stage="$1"; shift 2
if [[ $# -gt 0 && ( "$stage" != full || "$1" != --allow-zero-baseline ) ]]; then echo 'Invalid override' >&2; exit 2; fi
source env.sh
sha256sum -c SHA256SUMS.txt
python runner.py validate
# Local preflight only, does not use GPU or inference.
python runner.py preflight
# Refuse duplicate queued jobs for the named experiment.
if squeue -h -u "$USER" -n e2_qwen | grep -q .; then echo 'An e2_qwen job is already queued/running. Check squeue first.' >&2; exit 3; fi
python - "$stage" "$@" <<'PY'
import sys
import runner as r
out=r.ROOT/'results_e2_qwen';stage=sys.argv[1]
if (out/'inflight.json').exists():raise SystemExit('Unresolved inflight marker; review first.')
if stage=='full':
    gate=r.summarize(out)['pilot']
    if not gate['technical_pass']:raise SystemExit('Pilot technical gate failed; review before proceeding.')
    if gate['baseline_same_overcredit']==0 and '--allow-zero-baseline' not in sys.argv[2:]:raise SystemExit('No pilot baseline errors; review, do not expand automatically.')
pending=[s for s in r.select(stage) if r.c.read_record(out,s) is None]
if not pending:raise SystemExit('All selected slots terminal; no duplicate job submitted.')
print('Remaining planned slots:',len(pending))
PY
mkdir -p logs
sbatch --output="$PWD/logs/${stage}_%j.log" run.slurm "$PWD" "$stage" "$@"
