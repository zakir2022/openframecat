#!/usr/bin/env bash
# Submit the whole bundle as one Slurm array job (one task per line of joblist.txt).
#
#   scripts/submit_slurm.sh [extra sbatch options]
#
# Edit the #SBATCH lines in the heredoc below, or pass options, to match your
# cluster (partition, nodes, cores, time, modules).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
N=$(grep -c . "$ROOT/joblist.txt")
MAXPAR="${MAXPAR:-20}"
mkdir -p "$ROOT/logs"
sbatch --array=1-"$N"%"$MAXPAR" "$@" <<SB
#!/usr/bin/env bash
#SBATCH --job-name=ofc
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=32
#SBATCH --time=48:00:00
#SBATCH --output=$ROOT/logs/%A_%a.out
# module load quantumatk   # <- your module here
JOB=\$(sed -n "\${SLURM_ARRAY_TASK_ID}p" "$ROOT/joblist.txt")
"$ROOT/scripts/run_one.sh" "\$JOB"
SB
