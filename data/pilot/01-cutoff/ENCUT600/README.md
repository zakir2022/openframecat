# Pilot 1: cutoff test (OFC-test-ENCUT600)

6 VASP jobs under protocol **OFC-test-ENCUT600** (hash `c6811d759c7a`).

## Run on the server

```bash
export VASP_PP_PATH=/path/to/vasp/potentials   # holds potpaw_PBE/<element>/POTCAR
export VASP_CMD="mpirun vasp_std"              # and VASP_CMD_GAMMA="mpirun vasp_gam"
scripts/run_one.sh jobs/<one-folder>           # try one job first
scripts/submit_slurm.sh                        # or scripts/submit_pbs.sh on PBS clusters
scripts/status.sh                              # progress
```

Each job folder holds `POSCAR`, `INCAR`, `KPOINTS` and `job.json`. `run_one.sh`
builds the POTCAR from the PAW sets listed in `job.json`, sets `NELECT` for
charged cells, restarts from `CONTCAR` up to `MAX_RESTARTS` times and leaves
a `DONE` or `FAILED` marker. Do not edit `INCAR` by hand: the protocol hash in
each record must match the release protocol.

## Bring results back

Copy the whole folder back (or only `job.json`, `vasprun.xml`, `OUTCAR`,
`walltime.txt`, `DONE`/`FAILED` from each job) and run

```bash
openframecat ingest <this-folder> --db openframecat.db
```

## Contents

```json
{
  "jobs": 6,
  "by_kind": {
    "site": 5,
    "gas": 1
  },
  "by_metal": {
    "Co": 5
  },
  "by_state": {
    "*": 2,
    "*H": 3
  },
  "by_framework": {
    "porphine-box": 5
  },
  "structures": 3
}
```
