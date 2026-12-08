#!/usr/bin/env bash
# Run one OpenFrameCat job: build POTCAR, set NELECT for charged cells, run
# VASP, restart from CONTCAR until converged, and mark the folder DONE/FAILED.
#
#   scripts/run_one.sh jobs/<job-folder>
#
# Environment:
#   VASP_PP_PATH   folder holding potpaw_PBE/<element>/POTCAR   (required)
#   VASP_CMD       command that runs VASP          (default: mpirun vasp_std)
#   VASP_CMD_GAMMA command for Gamma-only cells    (default: $VASP_CMD)
#   MAX_RESTARTS   restarts from CONTCAR           (default: 3)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JOB="$ROOT/$1"
VASP_CMD="${VASP_CMD:-mpirun vasp_std}"
VASP_CMD_GAMMA="${VASP_CMD_GAMMA:-$VASP_CMD}"
MAX_RESTARTS="${MAX_RESTARTS:-3}"
: "${VASP_PP_PATH:?set VASP_PP_PATH to the folder that holds potpaw_PBE}"

cd "$JOB"
if [[ -f DONE ]]; then echo "skip $1 (DONE)"; exit 0; fi
rm -f FAILED

# --- POTCAR in POSCAR species order, using the PAW sets listed in job.json
if [[ ! -s POTCAR ]]; then
  read -r -a SETS < <(python3 -c "import json;print(' '.join(json.load(open('job.json'))['potcars']))")
  : > POTCAR
  for s in "${SETS[@]}"; do
    f="$VASP_PP_PATH/potpaw_PBE/$s/POTCAR"
    [[ -s "$f" ]] || { echo "missing $f" >&2; touch FAILED; exit 1; }
    cat "$f" >> POTCAR
  done
fi

# --- NELECT for charged cells: sum(ZVAL * count) - charge
CHARGE=$(python3 -c "import json;print(json.load(open('job.json'))['charge'])")
if [[ "$CHARGE" != "0" ]] && ! grep -q '^NELECT' INCAR; then
  NELECT=$(python3 - <<'PY'
import json, re
zv = [float(m) for m in re.findall(r"ZVAL\s*=\s*([\d.]+)", open("POTCAR").read())]
counts = [int(x) for x in open("POSCAR").read().splitlines()[6].split()]
q = json.load(open("job.json"))["charge"]
print(f"{sum(z * n for z, n in zip(zv, counts)) - q:g}")
PY
)
  echo "NELECT = $NELECT" >> INCAR
fi

[[ -f POSCAR.orig ]] || cp POSCAR POSCAR.orig
CMD="$VASP_CMD"
if [[ "$(sed -n 4p KPOINTS)" == "1 1 1" ]]; then CMD="$VASP_CMD_GAMMA"; fi

for ((i = 0; i <= MAX_RESTARTS; i++)); do
  START=$(date +%s)
  $CMD > vasp.out 2>&1 || true
  echo $(( $(date +%s) - START )) >> walltime.txt
  if grep -q "reached required accuracy" OUTCAR 2>/dev/null; then
    touch DONE
    echo "converged $1 after $i restart(s)"
    exit 0
  fi
  if [[ -s CONTCAR ]]; then
    mkdir -p "restart$i"
    cp OUTCAR vasprun.xml vasp.out "restart$i/" 2>/dev/null || true
    cp CONTCAR POSCAR
  else
    break
  fi
done
touch FAILED
echo "not converged: $1" >&2
exit 1
