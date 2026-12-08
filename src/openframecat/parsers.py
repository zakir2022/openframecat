"""Read finished jobs back into :class:`~openframecat.schema.Record` objects.

VASP runs are read with the shared core's parser: energy at sigma -> 0,
convergence, total and per-atom moments, VASP version, ionic step count, and
the final structure and forces from ``OUTCAR``.
Quantum ESPRESSO (``pw.out``) and extended XYZ (``result.extxyz``, for tests
and for results computed elsewhere) are read with ASE.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from ase import Atoms
from ase.io import read

from ._backend import read_atk, read_vasp
from .schema import Record

OUTPUT_FILES = ("OUTCAR", "atk_result.json", "pw.out", "result.extxyz")


def _first_existing(d: Path) -> Path | None:
    for name in OUTPUT_FILES:
        p = d / name
        if p.exists() and p.stat().st_size > 0:
            return p
    return None


def _read_vasp_dir(d: Path) -> tuple[Atoms | None, dict]:
    res = read_vasp(d)
    info: dict = {"code": "vasp", "energy": res.energy, "fmax": res.max_force,
                  "code_version": res.version or "", "ionic_steps": res.n_ionic_steps}
    if res.magmoms is not None:
        info["magmoms"] = np.asarray(res.magmoms, float)
    info["reached"] = bool(res.converged)
    if res.magnetization is not None:
        info["magmom_total"] = float(res.magnetization)
    if res.messages and res.energy is None:
        info["error"] = "; ".join(res.messages)
    if res.atoms is None:
        return None, info
    _walltime(d, info)
    return res.atoms, info


def _read_atk_dir(d: Path) -> tuple[Atoms | None, dict]:
    res = read_atk(d)
    info: dict = {"code": "atk", "energy": res.energy, "fmax": res.max_force,
                  "code_version": res.version or "", "reached": bool(res.converged)}
    if res.magmoms is not None:
        info["magmoms"] = np.asarray(res.magmoms, float)
    if res.magnetization is not None:
        info["magmom_total"] = float(res.magnetization)
    if res.messages and res.energy is None:
        info["error"] = "; ".join(res.messages)
    _walltime(d, info)
    return res.atoms, info


def _walltime(d: Path, info: dict) -> None:
    wt = d / "walltime.txt"
    if wt.exists():
        info["walltime_s"] = float(sum(float(x) for x in wt.read_text().split() if x.strip()))


def read_final(job_dir: str | Path) -> tuple[Atoms | None, dict]:
    """Final structure and raw results of a job folder (``None`` if nothing ran)."""
    d = Path(job_dir)
    out = _first_existing(d)
    info: dict = {}
    if out is None:
        return None, info
    if out.name == "OUTCAR":
        return _read_vasp_dir(d)
    if out.name == "atk_result.json":
        return _read_atk_dir(d)
    try:
        atoms = read(out, index=-1)
    except Exception as exc:  # noqa: BLE001
        info["error"] = f"could not read {out.name}: {exc}"
        return None, info
    if out.name == "pw.out":
        info["code"] = "qe"
        info["reached"] = "End of BFGS Geometry Optimization" in out.read_text(errors="replace")
    else:
        info["code"] = atoms.info.get("code", "")
        info["reached"] = bool(atoms.info.get("converged", False))
    calc = atoms.calc
    if calc is not None:
        r = calc.results
        if "energy" in r:
            info["energy"] = float(r["energy"])
        if "forces" in r:
            f = np.asarray(r["forces"])
            fixed = np.zeros(len(atoms), bool)
            for c in atoms.constraints:
                if hasattr(c, "index"):
                    fixed[np.asarray(c.index)] = True
            f[fixed] = 0.0
            info["fmax"] = float(np.sqrt((f**2).sum(1)).max()) if len(f) else 0.0
        if "magmom" in r and "magmom_total" not in info:
            info["magmom_total"] = float(r["magmom"])
        if "magmoms" in r and "magmoms" not in info:
            info["magmoms"] = np.asarray(r["magmoms"], float)
    _walltime(d, info)
    return atoms, info


def read_job(job_dir: str | Path, fmax_tol: float = 0.05) -> tuple[Record, Atoms | None] | None:
    """Build a record for one job folder, or ``None`` if the job has not run yet.

    Status: ``converged`` if VASP reported reaching the force criterion (or a
    ``DONE`` marker is present, or, for other codes, the residual force is
    below ``fmax_tol``); ``failed`` if there is no energy; else ``unconverged``.
    """
    d = Path(job_dir)
    meta = json.loads((d / "job.json").read_text())
    atoms, info = read_final(d)
    nothing = atoms is None and info.get("energy") is None
    if nothing and not (d / "FAILED").exists() and not (d / "DONE").exists():
        return None
    energy = info.get("energy")
    if energy is None:
        status = "failed"
    elif (d / "DONE").exists() or info.get("reached") or (
        info.get("fmax") is not None and info["fmax"] <= fmax_tol
    ):
        status = "converged"
    else:
        status = "unconverged"
    mi = meta.get("metal_index_poscar")
    magmoms = info.get("magmoms")
    m_metal = None
    if magmoms is not None and mi is not None and mi < len(magmoms):
        m_metal = float(magmoms[mi])
    rec = Record(
        job_id=meta["job_id"],
        kind=meta["kind"],
        protocol=meta["protocol"],
        protocol_hash=meta["protocol_hash"],
        status=status,
        energy=energy,
        fmax=info.get("fmax"),
        framework=meta.get("framework") or "",
        framework_source=meta.get("framework_source") or "",
        site_id=_int(meta.get("site_id")),
        site_kind=meta.get("site_kind") or "",
        site_multiplicity=_int(meta.get("site_multiplicity")),
        metal=meta.get("metal") or "",
        oxidation_state=_int(meta.get("oxidation_state")),
        adsorbate=meta.get("adsorbate") or "",
        unpaired=_int(meta.get("unpaired")),
        charge=int(meta.get("charge") or 0),
        magmom_total=info.get("magmom_total"),
        magmom_metal=m_metal,
        natoms=len(atoms) if atoms is not None else None,
        formula=atoms.get_chemical_formula() if atoms is not None else "",
        code=info.get("code", ""),
        code_version=info.get("code_version", ""),
        ionic_steps=info.get("ionic_steps"),
        walltime_s=info.get("walltime_s"),
        input_hash=meta.get("input_hash", ""),
        software=meta.get("software", {}),
        notes=info.get("error", ""),
    )
    return rec, atoms


def _int(v):
    if v in (None, ""):
        return None
    return int(v)
