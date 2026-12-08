"""Synthetic demonstration data for tutorials and tests.

The tutorials must run on a laptop before any DFT exists, so this module
builds a small database whose *structures* are real site models
(metal porphine sites with every intermediate and spin state) but whose
*energies* come from a made-up model with scaling relations and spin-state
penalties. Every record is flagged ``synthetic=True``, the web browser shows a
banner, and :func:`openframecat.release.export_release` refuses to package it.

Never quote numbers from this data.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from ase import Atoms
from ase.calculators.singlepoint import SinglePointCalculator
from ase.io import write

from ._backend import software_versions
from .db import Database
from .protocol import DEFAULT_PROTOCOL
from .sampling import Framework, make_plan
from .schema import Record

# Made-up numbers chosen only to give a readable volcano. NOT DFT RESULTS.
_GAS = {"H2": -6.77, "H2O": -14.22, "CO2": -22.96, "CO": -14.79, "HNO3": -28.60, "NH3": -19.54}
_DE_H = {"Mn": -0.55, "Fe": -0.35, "Co": 0.05, "Ni": 0.55, "Cu": 0.85, "Zn": 1.05}
# Target free energy of each state at U = 0, relative to the clean site and the
# reaction's reactants: (fraction of the overall reaction energy reached,
# scaling slope on dE_H, offset). A volcano-shaped toy, NOT DFT RESULTS.
_TARGET = {
    "H": (0.0, 1.0, 0.0), "COOH": (0.0, 0.9, 0.45), "CO": (0.5, 0.6, 0.25),
    "NO3": (0.0, 1.1, -0.4), "NO2": (0.25, 1.0, -0.1), "NO": (0.5, 1.2, -0.2),
    "NOH": (0.5, 1.1, 0.35), "N": (0.6, 1.6, 0.4), "NH": (0.7, 1.4, 0.1),
    "NH2": (0.85, 1.0, -0.1), "NH3": (1.0, 0.5, 0.2),
}


def porphine() -> Atoms:
    """Idealised planar free-base porphine in a 22 x 22 x 15 A periodic box."""
    quarter = {
        "N": [(2.05, 0.0)],
        "C": [(2.87, 1.10), (2.87, -1.10), (4.25, 0.68), (4.25, -0.68), (2.44, 2.44)],
        "H": [(5.13, 1.31), (5.13, -1.31), (3.20, 3.20)],
    }
    sym, pos = [], []
    for k in range(4):
        c, s = np.cos(k * np.pi / 2), np.sin(k * np.pi / 2)
        for el, pts in quarter.items():
            for x, y in pts:
                sym.append(el)
                pos.append((c * x - s * y, s * x + c * y, 0.0))
    sym += ["H", "H"]
    pos += [(1.04, 0.0, 0.0), (-1.04, 0.0, 0.0)]
    a = Atoms(sym, positions=pos, cell=[22.0, 22.0, 15.0], pbc=True)
    a.center()
    return a


def _state_offsets() -> dict[str, tuple[float, float, float]]:
    """For each adsorbate: (gas bookkeeping term, reaction energy, n_pe) from reticore."""
    from ._backend import PATHWAYS

    out = {}
    mu_pe = 0.5 * _GAS["H2"]
    for rxn in ("HER", "CO2RR_CO", "NO3RR_NH3"):
        pw = PATHWAYS[rxn]
        last = pw.states[-1]
        dg_rxn = (sum(_GAS[g] * c for g, c in last.gas_out.items())
                  - sum(_GAS[g] * c for g, c in last.gas_in.items()) - last.n_pe * mu_pe)
        for st in pw.states:
            if st.adsorbate and st.adsorbate not in out:
                gas_term = (sum(_GAS[g] * c for g, c in st.gas_in.items())
                            - sum(_GAS[g] * c for g, c in st.gas_out.items()) + st.n_pe * mu_pe)
                out[st.adsorbate] = (gas_term, dg_rxn, st.n_pe)
    return out


def write_demo_frameworks(folder: str | Path) -> list[Framework]:
    """Two demo 'frameworks' (both porphine boxes) as CIF files in ``folder``."""
    d = Path(folder)
    d.mkdir(parents=True, exist_ok=True)
    out = []
    for name in ("DEMO-A", "DEMO-B"):
        p = d / f"{name}.cif"
        write(p, porphine())
        out.append(Framework(name, str(p), source="synthetic porphine box", family="demo"))
    return out


def make_demo_db(
    path: str | Path,
    metals=("Mn", "Fe", "Co", "Ni", "Cu", "Zn"),
    seed: int = 0,
    fail_fraction: float = 0.03,
) -> Database:
    """Build the synthetic demo database at ``path`` (overwrites it)."""
    path = Path(path)
    if path.exists():
        path.unlink()
    rng = np.random.default_rng(seed)
    fws = write_demo_frameworks(path.parent / f"{path.stem}_frameworks")
    jobs = make_plan(fws, metals=metals)
    db = Database(path)
    offsets = _state_offsets()
    fw_shift = {"DEMO-A": 0.0, "DEMO-B": 0.12}
    clean_e = {m: -390.0 - 3.0 * i for i, m in enumerate(metals)}
    ground_spin: dict[tuple, int] = {}
    sw = software_versions()
    for j in jobs:
        a = j.atoms.copy()
        if j.kind == "gas":
            e = _GAS[j.adsorbate] + rng.normal(0, 0.002)
            status = "converged"
        else:
            spins = sorted({jj.unpaired for jj in jobs if jj.model_id == j.model_id})
            key = (j.framework, j.metal, j.adsorbate)
            if key not in ground_spin:
                ground_spin[key] = int(rng.choice(spins))
            dist = abs((j.unpaired or 0) - ground_spin[key]) / 2
            spin_pen = 0.0 if dist == 0 else 0.15 + 0.35 * dist + rng.normal(0, 0.05)
            e = clean_e[j.metal] + fw_shift[j.framework]
            if j.adsorbate:
                frac, slope, icpt = _TARGET[j.adsorbate]
                gas_term, dg_rxn, _ = offsets[j.adsorbate]
                target = frac * dg_rxn + slope * (_DE_H[j.metal] + fw_shift[j.framework]) + icpt
                e += gas_term + target
            e += spin_pen + rng.normal(0, 0.03)
            status = "failed" if rng.random() < fail_fraction else "converged"
        rng_f = np.abs(rng.normal(0, 0.008, size=(len(a), 3)))
        forces = rng_f if status == "converged" else rng_f * 10
        u = j.unpaired or 0
        magmoms = np.zeros(len(a))
        if j.metal_index is not None:
            magmoms[j.metal_index] = 0.85 * u
        rec = Record(
            job_id=j.job_id, kind=j.kind, protocol=DEFAULT_PROTOCOL.name,
            protocol_hash=DEFAULT_PROTOCOL.hash, status=status,
            energy=float(e) if status == "converged" else None,
            fmax=float(np.sqrt((forces**2).sum(1)).max()) if status == "converged" else None,
            framework=j.framework, framework_source=j.framework_source, site_id=j.site_id,
            site_kind=j.site_kind, site_multiplicity=j.site_multiplicity, metal=j.metal,
            oxidation_state=j.oxidation_state, adsorbate=j.adsorbate, unpaired=j.unpaired,
            charge=j.charge, magmom_total=float(u), magmom_metal=float(magmoms.max()) if
            j.metal_index is not None else None, natoms=len(a),
            formula=a.get_chemical_formula(), code="synthetic", software=sw, synthetic=True,
            notes="SYNTHETIC DEMO RECORD - not a DFT result",
        )
        if status == "converged":
            a.calc = SinglePointCalculator(a, energy=float(e), forces=forces, magmom=float(u),
                                           magmoms=magmoms)
        db.add(rec, a if status == "converged" else None)
    return db


def spin_blind_predictor(noise: float = 0.15, seed: int = 1):
    """A stand-in 'ML potential' for the worked example.

    Like a universal potential, it gives one energy per geometry whatever the
    spin, and it has a metal-dependent error. Returns a ``predictor`` for
    :func:`openframecat.benchmark.run_benchmark`.
    """
    rng = np.random.default_rng(seed)
    bias = {m: rng.normal(0, noise) for m in _DE_H}

    def predictor(db: Database, calc=None, **filters) -> dict[str, float]:
        out: dict[str, float] = {}
        ground = db.ground_states(**filters)
        shifted = {}
        for key, rec in ground.items():
            e = rec.energy + (bias.get(rec.metal, 0.0) * (1 if rec.adsorbate else 0))
            shifted[key] = e + (rng.normal(0, noise / 3) if rec.kind == "site" else 0.0)
        for r in db.records(status="converged", **filters):
            key = r.job_id.rsplit("/", 1)[0]
            if key in shifted:
                out[r.job_id] = shifted[key]
        return out

    return predictor
