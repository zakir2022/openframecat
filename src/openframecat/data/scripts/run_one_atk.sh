#!/usr/bin/env bash
# Run one OpenFrameCat QuantumATK job and mark the folder DONE/FAILED.
#
#   scripts/run_one.sh jobs/<job-folder>
#
# Environment:
#   ATK_CMD   command that runs atkpython   (default: mpiexec atkpython)
# Each job folder holds atk.py (written by reticore); it saves atk_result.json.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JOB="$ROOT/$1"
ATK_CMD="${ATK_CMD:-mpiexec atkpython}"

cd "$JOB"
if [[ -f DONE ]]; then echo "skip $1 (DONE)"; exit 0; fi
rm -f FAILED
START=$(date +%s)
$ATK_CMD atk.py > atk.log 2>&1 || true
echo $(( $(date +%s) - START )) >> walltime.txt
if grep -q '"converged": true' atk_result.json 2>/dev/null; then
  touch DONE
  echo "converged $1"
  exit 0
fi
touch FAILED
echo "not converged: $1 (see atk.log, atk_result.json)" >&2
exit 1
