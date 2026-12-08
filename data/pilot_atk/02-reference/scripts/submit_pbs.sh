#!/usr/bin/env bash
# Submit the whole bundle as one PBS Pro array job (e.g. KISTI Nurion).
#
#   scripts/submit_pbs.sh [extra qsub options]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
N=$(grep -c . "$ROOT/joblist.txt")
mkdir -p "$ROOT/logs"
cat > "$ROOT/logs/array.pbs" <<PBS
#!/usr/bin/env bash
#PBS -N ofc
#PBS -J 1-$N
#PBS -l select=1:ncpus=64:mpiprocs=64
#PBS -l walltime=48:00:00
#PBS -o $ROOT/logs/
#PBS -j oe
# module load quantumatk   # <- your module here
JOB=\$(sed -n "\${PBS_ARRAY_INDEX}p" "$ROOT/joblist.txt")
"$ROOT/scripts/run_one.sh" "\$JOB"
PBS
qsub "$@" "$ROOT/logs/array.pbs"
