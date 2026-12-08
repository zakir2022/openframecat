# Running on the server

## Make a bundle

```bash
openframecat pilot pilot/ --archive                     # first: the three pilot bundles
openframecat bundle frameworks.json --budget 1000 --out release1/ --archive
```

A bundle needs nothing from this package on the server: `bash`, `python3`
(standard library only) and VASP.

```text
bundle/
  README.md          how to run it
  protocol.json      the protocol and its hash
  jobs.csv           one row per job
  joblist.txt        job folders, one per line
  jobs/<job>/        POSCAR, INCAR, KPOINTS, job.json
  scripts/           run_one.sh, submit_slurm.sh, submit_pbs.sh, status.sh
```

## Run it

```bash
export VASP_PP_PATH=/opt/vasp/potentials      # holds potpaw_PBE/<element>/POTCAR
export VASP_CMD="mpirun -np 32 vasp_std"
export VASP_CMD_GAMMA="mpirun -np 32 vasp_gam"   # used when KPOINTS is 1 1 1
scripts/run_one.sh jobs/<one-folder>             # one job first, by hand
MAXPAR=20 scripts/submit_slurm.sh                # Slurm array, 20 at a time
scripts/submit_pbs.sh                            # PBS Pro array (e.g. KISTI Nurion)
scripts/status.sh                                # done | failed | pending
```

Edit the `#SBATCH` / `#PBS` lines in the submit scripts (cores, walltime,
modules) once for your machine.

`run_one.sh` for each job:

1. builds `POTCAR` from the PAW sets in `job.json`;
2. for a charged cell, adds `NELECT` = sum of ZVAL - charge;
3. runs VASP, and if the force criterion is not reached restarts from
   `CONTCAR` up to `MAX_RESTARTS` times (default 3), keeping each attempt in
   `restartN/`;
4. writes `DONE` or `FAILED` and the walltime.

Jobs with `DONE` are skipped, so resubmitting the array only runs the rest.

## Bring results back

Copy the bundle back (each job's `job.json`, `OUTCAR`, `CONTCAR`,
`walltime.txt` and markers are enough) and ingest it:

```bash
rsync -av --include='*/' --include='job.json' --include='OUTCAR' --include='CONTCAR' \
      --include='walltime.txt' --include='DONE' --include='FAILED' --exclude='*' \
      server:release1/ release1/
openframecat ingest release1 --db openframecat.db
```

## QuantumATK instead of VASP

Every bundle can also be written for QuantumATK (`atkpython`), through
reticore's QuantumATK back end:

```bash
openframecat pilot pilot_atk/ --engine atk          # trimmed pilot: smoke tests + 60 jobs
openframecat bundle plan.csv -o run_atk --protocol OFC-ATK-PBEU-D3-v1
```

`OFC-ATK-PBEU-D3-v1` uses the LCAO calculator (PseudoDojo Medium basis), PBE + U
with the same Materials Project U values on the metal d shell, D3, and the same
k-point density and force threshold. Each job folder holds a self-contained
`atk.py`; `scripts/run_one.sh` runs it with `$ATK_CMD` (default
`mpiexec atkpython`) and ingestion reads `atk_result.json`. QuantumATK has no
fixed total moment, so the spin state of each job is set by its initial moments
only and the moment reached is stored in the record. ATK records carry their
own protocol hash and are never mixed with VASP records. Run the three
`00-smoke` jobs first on a new installation.
