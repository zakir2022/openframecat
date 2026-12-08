#!/usr/bin/env bash
# Run one job of this bundle: ./run_one.sh <line number in jobs.txt, 1-based>
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LINE=$(sed -n "${1}p" "$ROOT/jobs.txt")
DIR=$(echo "$LINE" | cut -f1)
CODE=$(echo "$LINE" | cut -f2)
cd "$ROOT/$DIR" || exit 1
if [ -f DONE ]; then echo "skip $DIR (DONE)"; exit 0; fi

case "$CODE" in
  atk) mpiexec -n "${SLURM_NTASKS:-${NCPUS:-1}}" atkpython atk.py > atk.log 2>&1 ;;
  *) echo "unknown code $CODE"; exit 2 ;;
esac
status=$?
if [ $status -eq 0 ]; then touch DONE; else echo $status > FAILED; fi
exit $status
