# Data: every input and output behind the dataset

This folder holds the exact files sent to the DFT cluster, and after each run
the outputs that came back, so anyone can check or rerun any record.

```text
data/
  pilot/                       first jobs (written by `openframecat pilot data/pilot`)
    structures/                the porphine model the pilot is built from
    01-cutoff/ENCUT{400,450,520,600}/   cutoff convergence (Co, clean and *H)
    02-reference/              Mn to Zn porphine, every intermediate and spin state
    03-u-sensitivity/          Fe, Co, Ni without Hubbard U
    pilot-summary.json         job counts
  pilot_atk/                   the same pilot for QuantumATK, trimmed (`openframecat pilot data/pilot_atk --engine atk`)
    00-smoke/                  three few-minute jobs that check the QuantumATK installation
    02-reference/              Mn to Zn porphine, HER and CO2RR intermediates, every spin state (60 jobs)
```

The QuantumATK pilot runs under `OFC-ATK-PBEU-D3-v1` (LCAO, PBE+U with the same
Materials Project U values, D3). Its job folders hold `atk.py` and `job.json`;
after the run they get `atk_result.json`, `atk_api.log`, `atk.log` and
`DONE`/`FAILED`. Its records are kept apart from VASP ones by the protocol
hash. The cutoff and U tests and NO3RR are left out to fit a small allocation.

Each bundle has a `README.md`, `protocol.json` (with its hash), `jobs.csv`,
`joblist.txt`, the run scripts, and one folder per job:

| File | Status | Content |
|---|---|---|
| `POSCAR`, `INCAR`, `KPOINTS` | committed | VASP inputs, exactly as run |
| `job.json` | committed | job metadata, protocol hash, input hash, PAW sets |
| `POTCAR` | **never committed** | licensed by VASP; `scripts/run_one.sh` builds it from your own `$VASP_PP_PATH` using the PAW sets in `job.json` |
| `OUTCAR.gz`, `CONTCAR`, `OSZICAR`, `walltime.txt`, `DONE`/`FAILED` | added after the run | outputs that ingestion reads |

`vasprun.xml`, `WAVECAR` and `CHGCAR` are not committed (size). The full
raw outputs go to the Zenodo / Materials Cloud deposit with each release.

## Check the inputs

The inputs are generated, not hand-written. `tests/test_data.py` regenerates
the pilot and checks that every `POSCAR`, `INCAR` and `KPOINTS` here is
byte-for-byte what the code writes, and that every `input_hash` in
`job.json` matches its files.

## Rerun a job

```bash
export VASP_PP_PATH=/path/to/potentials VASP_CMD="mpirun vasp_std"
data/pilot/02-reference/scripts/run_one.sh jobs/porphine-box__site00-N4__Co__clean__S1
```

## Rebuild the database from the outputs

```bash
openframecat ingest data/pilot/02-reference --db pilot.db
```

Ingestion reads `OUTCAR` directly; gunzip `OUTCAR.gz` first
(`find data -name OUTCAR.gz -exec gunzip -k {} +`).
