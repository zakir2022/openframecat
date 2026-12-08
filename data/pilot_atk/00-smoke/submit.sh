#!/usr/bin/env bash
#SBATCH -J atk_smoke
#SBATCH --array=1-3
#SBATCH -o logs/%x_%A_%a.out
#SBATCH --ntasks=8
#SBATCH -t 01:00:00

cd "$SLURM_SUBMIT_DIR"
./run_one.sh "$SLURM_ARRAY_TASK_ID"
