"""Write a self-contained job bundle to copy to the DFT server.

A bundle is a folder that needs nothing from this package on the server::

    bundle/
      README.md            how to run it
      protocol.json        the protocol, with its hash
      jobs.csv             one row per job (the plan)
      joblist.txt          job folders, one per line (array-job index)
      jobs/<job>/          POSCAR, INCAR, KPOINTS, job.json  (QuantumATK: atk.py, job.json)
      scripts/run_one.sh   POTCAR, NELECT, run VASP, restart, mark DONE
      scripts/submit_slurm.sh, scripts/submit_pbs.sh, scripts/status.sh

POTCARs are licensed and are never written by this package: ``run_one.sh``
builds each one on the server from ``$VASP_PP_PATH``.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import tarfile
from importlib import resources
from pathlib import Path

import numpy as np
from ase import Atoms

from ._backend import kpoint_grid, software_versions, write_atk, write_vasp
from .protocol import Protocol, engine_of, get_protocol
from .sampling import Job, summarize

VACUUM_GAP = 7.0
"""An axis with an empty gap wider than this (A) is treated as vacuum: 1 k-point."""


def job_dirname(job_id: str) -> str:
    return job_id.replace("/", "__")


def vacuum_axes(atoms: Atoms, gap: float = VACUUM_GAP) -> list[bool]:
    """For each cell axis, True if the atoms leave an empty slab wider than ``gap``."""
    if len(atoms) == 0:
        return [True, True, True]
    frac = atoms.get_scaled_positions(wrap=True)
    lengths = atoms.cell.lengths()
    out = []
    for ax in range(3):
        f = np.sort(frac[:, ax])
        gaps = np.diff(np.concatenate([f, [f[0] + 1.0]]))
        out.append(bool(gaps.max() * lengths[ax] > gap))
    return out


def kpoints_for(atoms: Atoms, density: float) -> tuple[int, int, int]:
    k = list(kpoint_grid(atoms, density))
    for ax, vac in enumerate(vacuum_axes(atoms)):
        if vac:
            k[ax] = 1
    return tuple(k)


def _species_order(atoms: Atoms) -> list[str]:
    seen: list[str] = []
    for s in atoms.get_chemical_symbols():
        if s not in seen:
            seen.append(s)
    return seen


def _poscar_index(atoms: Atoms, index: int | None) -> int | None:
    """Where atom ``index`` ends up after the writer sorts species for POSCAR."""
    if index is None:
        return None
    order = [i for s in _species_order(atoms) for i, a in enumerate(atoms) if a.symbol == s]
    return order.index(index)


def _hash_inputs(d: Path) -> str:
    h = hashlib.sha256()
    names = ("atk.py",) if (d / "atk.py").exists() else ("POSCAR", "INCAR", "KPOINTS")
    for name in names:
        h.update((d / name).read_bytes())
    return h.hexdigest()


def write_atk_job(job: Job, directory: Path, protocol: Protocol) -> dict:
    """QuantumATK version of :func:`write_job` (``atk.py`` instead of VASP files)."""
    directory.mkdir(parents=True, exist_ok=True)
    species = _species_order(job.atoms)
    ldau = {el: (2, u) for el, u in protocol.hubbard_u.items() if el in species}
    write_atk(
        job.atoms, directory / "atk.py", metal_index=job.metal_index, unpaired=job.unpaired,
        charge=job.charge, kpts=kpoints_for(job.atoms, protocol.kpoint_density), ldau=ldau,
        spin=job.kind != "gas" or bool(job.unpaired),
        settings={"fmax": protocol.fmax},
    )
    meta = job.row()
    meta.update({
        "protocol": protocol.name,
        "protocol_hash": protocol.hash,
        "engine": "atk",
        "potcars": [],
        "input_hash": _hash_inputs(directory),
        "metal_index_poscar": job.metal_index,
        "software": software_versions(),
    })
    (directory / "job.json").write_text(json.dumps(meta, indent=2))
    return meta


def write_job(job: Job, directory: Path, protocol: Protocol) -> dict:
    """Write one job folder; return its metadata (also saved as ``job.json``)."""
    if job.atoms is None:
        raise ValueError(f"Job {job.job_id} has no structure")
    if engine_of(protocol) == "atk":
        return write_atk_job(job, directory, protocol)
    directory.mkdir(parents=True, exist_ok=True)
    incar = protocol.vasp_incar(_species_order(job.atoms))
    write_vasp(
        job.atoms, directory, metal_index=job.metal_index, unpaired=job.unpaired,
        charge=job.charge, incar=incar, kpts=kpoints_for(job.atoms, protocol.kpoint_density),
    )
    # Header line names this package's protocol instead of the writer's default.
    lines = (directory / "INCAR").read_text().splitlines()
    lines[0] = (f"# OpenFrameCat {job.job_id} | {protocol.name} ({protocol.hash}) "
                f"| charge {job.charge}")
    (directory / "INCAR").write_text("\n".join(lines) + "\n")
    meta = job.row()
    meta.update({
        "protocol": protocol.name,
        "protocol_hash": protocol.hash,
        "potcars": [protocol.potcars.get(s, s) for s in _species_order(job.atoms)],
        "input_hash": _hash_inputs(directory),
        "metal_index_poscar": _poscar_index(job.atoms, job.metal_index),
        "software": software_versions(),
    })
    (directory / "job.json").write_text(json.dumps(meta, indent=2))
    return meta


def _script(name: str) -> str:
    return resources.files("openframecat").joinpath("data", "scripts", name).read_text()


def write_bundle(
    jobs: list[Job],
    outdir: str | Path,
    protocol: str | Protocol | None = None,
    title: str = "OpenFrameCat job bundle",
    report: dict | None = None,
    archive: bool = False,
) -> Path:
    """Write every job plus the run scripts; optionally also ``<outdir>.tar.gz``."""
    proto = get_protocol(protocol)
    out = Path(outdir)
    (out / "jobs").mkdir(parents=True, exist_ok=True)
    (out / "scripts").mkdir(exist_ok=True)
    rows = []
    for job in jobs:
        d = out / "jobs" / job_dirname(job.job_id)
        meta = write_job(job, d, proto)
        meta["dir"] = f"jobs/{d.name}"
        meta.pop("software")
        meta["potcars"] = " ".join(meta["potcars"])
        rows.append(meta)
    with (out / "jobs.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (out / "joblist.txt").write_text("\n".join(r["dir"] for r in rows) + "\n")
    (out / "protocol.json").write_text(
        json.dumps({**proto.to_dict(), "hash": proto.hash}, indent=2)
    )
    if report is not None:
        (out / "plan.report.json").write_text(json.dumps(report, indent=2))
    atk = engine_of(proto) == "atk"
    for name in ("run_one.sh", "submit_slurm.sh", "submit_pbs.sh", "status.sh"):
        p = out / "scripts" / name
        text = _script("run_one_atk.sh" if atk and name == "run_one.sh" else name)
        if atk:
            text = text.replace("# module load vasp/6.4   # <- your module here",
                                "# module load quantumatk   # <- your module here")
        p.write_text(text)
        p.chmod(0o755)
    s = summarize(jobs)
    readme = _script("BUNDLE_README_ATK.md" if atk else "BUNDLE_README.md").format(
        title=title, njobs=len(jobs), protocol=proto.name, phash=proto.hash,
        summary=json.dumps(s, indent=2),
    )
    (out / "README.md").write_text(readme)
    if archive:
        tar = out.with_suffix(".tar.gz")
        with tarfile.open(tar, "w:gz") as tf:
            tf.add(out, arcname=out.name)
    return out


def clean_bundle(outdir: str | Path) -> None:
    """Delete a bundle folder written by :func:`write_bundle`."""
    p = Path(outdir)
    if not (p / "joblist.txt").exists():
        raise ValueError(f"{p} does not look like an OpenFrameCat bundle")
    shutil.rmtree(p)
