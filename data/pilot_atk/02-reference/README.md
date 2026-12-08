# QuantumATK pilot: M-N4 porphine reference set (HER, CO2RR)

60 QuantumATK jobs under protocol **OFC-ATK-PBEU-D3-v1** (hash `d86fd345e2b8`).

## Run on the server

```bash
module load quantumatk                         # or put atkpython on PATH
export ATK_CMD="mpiexec atkpython"             # how atkpython is launched
scripts/run_one.sh jobs/<one-folder>           # try one job first
scripts/submit_slurm.sh                        # or scripts/submit_pbs.sh on PBS clusters
scripts/status.sh                              # progress
```

Run the `00-smoke` jobs next to this bundle first: they check that your
QuantumATK version accepts every call these jobs use.

Each job folder holds `atk.py` (a self-contained atkpython script written by
reticore) and `job.json`. The script writes `atk_result.json` (energy, forces,
Mulliken moments, final structure); `run_one.sh` leaves a `DONE` or `FAILED`
marker. QuantumATK has no fixed total moment: the spin state is set only by the
initial moments, and ingestion records the moment reached. Do not edit `atk.py`
by hand: the input hash in each record must match.

## Bring results back

Copy back `job.json`, `atk_result.json`, `atk_api.log`, `atk.log`,
`walltime.txt` and `DONE`/`FAILED` from each job (not the `.hdf5` files) and run

```bash
openframecat ingest <this-folder> --db openframecat.db
```

## Contents

```json
{
  "jobs": 60,
  "by_kind": {
    "site": 54,
    "gas": 6
  },
  "by_metal": {
    "Mn": 14,
    "Fe": 12,
    "Co": 10,
    "Ni": 8,
    "Cu": 6,
    "Zn": 4
  },
  "by_state": {
    "*": 12,
    "*H": 15,
    "*COOH": 15,
    "*CO": 12
  },
  "by_framework": {
    "porphine-box": 54
  },
  "structures": 30
}
```
