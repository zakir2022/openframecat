# Pilot 2: M-N4 porphine reference set

171 VASP jobs under protocol **OFC-PBEU-D3-v1** (hash `878f460572d6`).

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
  "jobs": 171,
  "by_kind": {
    "site": 165,
    "gas": 6
  },
  "by_metal": {
    "Mn": 43,
    "Fe": 36,
    "Co": 31,
    "Ni": 24,
    "Cu": 19,
    "Zn": 12
  },
  "by_state": {
    "*": 12,
    "*H": 15,
    "*COOH": 15,
    "*CO": 12,
    "*NO3": 15,
    "*NO2": 15,
    "*NO": 15,
    "*NOH": 12,
    "*N": 15,
    "*NH": 12,
    "*NH2": 15,
    "*NH3": 12
  },
  "by_framework": {
    "porphine-box": 165
  },
  "structures": 78
}
```
