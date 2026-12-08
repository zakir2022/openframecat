"""Benchmark universal ML interatomic potentials against the DFT records.

Three questions, each answered on the same structures the DFT used:

1. **Energies.** How well does the potential reproduce adsorption energies
   ``E(*X) - E(*) - E(X, gas)``? Absolute energies are not compared, since ML
   potentials and DFT differ by per-element offsets.
2. **Spin states.** Universal potentials take no spin input, so for one
   geometry they give one energy whatever the spin. The benchmark measures
   how much of the DFT spin-state energy spread that hides, and how often
   the ML energies of the separately relaxed spin geometries order the spin
   states the same way as DFT.
3. **Site ranking.** Do the potential's descriptors (e.g. ``dG_H``) rank
   sites in the same order as DFT? Spearman correlation and top-k overlap.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .db import Database

# ---------------------------------------------------------------- calculators


def get_calculator(name: str, device: str = "cpu", **kwargs):
    """ASE calculator for a short model name.

    ``mace-mp`` (``mace-torch``), ``mace:<path-to-model>`` (any MACE model file,
    e.g. a fine-tuned one or a MOF-specific release), ``uma`` (``fairchem-core``;
    ``task_name`` defaults to ``omat``), ``orb`` (``orb-models``), and ``emt``
    (tests only). Install the package for the model you want; none is required.
    """
    key = name.lower()
    if key in {"mace", "mace-mp", "mace_mp"}:
        from mace.calculators import mace_mp

        return mace_mp(**({"model": "medium", "dispersion": True, "device": device} | kwargs))
    if key.startswith("mace:"):
        from mace.calculators import MACECalculator

        return MACECalculator(model_paths=name.split(":", 1)[1], device=device, **kwargs)
    if key.startswith("uma"):
        from fairchem.core import FAIRChemCalculator, pretrained_mlip

        model = kwargs.pop("model", "uma-s-1")
        unit = pretrained_mlip.get_predict_unit(model, device=device)
        return FAIRChemCalculator(unit, task_name=kwargs.pop("task_name", "omat"), **kwargs)
    if key.startswith("orb"):
        from orb_models.forcefield import pretrained
        from orb_models.forcefield.calculator import ORBCalculator

        loader = getattr(pretrained, kwargs.pop("model", "orb_v3_conservative_inf_omat"))
        return ORBCalculator(loader(device=device), device=device, **kwargs)
    if key == "emt":
        from ase.calculators.emt import EMT

        return EMT()
    raise ValueError(f"Unknown model {name!r}")


def predict(db: Database, calc, **filters) -> dict[str, float]:
    """Single-point ML energy on every converged DFT geometry matching ``filters``."""
    out = {}
    for row in db.rows(status="converged", **filters):
        if row.natoms == 0:
            continue
        a = row.toatoms()
        a.calc = calc
        try:
            out[row.job_id] = float(a.get_potential_energy())
        except Exception:  # noqa: BLE001 - unsupported element etc.: skip, report as missing
            continue
    return out


# ---------------------------------------------------------------- statistics


def _ranks(x: np.ndarray) -> np.ndarray:
    order = np.argsort(x, kind="mergesort")
    r = np.empty(len(x))
    r[order] = np.arange(len(x))
    # average ties
    for v in np.unique(x):
        m = x == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def spearman(a: Iterable[float], b: Iterable[float]) -> float:
    a, b = np.asarray(list(a), float), np.asarray(list(b), float)
    if len(a) < 3:
        return float("nan")
    ra, rb = _ranks(a), _ranks(b)
    if ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def _errors(ref: np.ndarray, pred: np.ndarray) -> dict:
    e = pred - ref
    if len(e) == 0:
        return {"n": 0}
    return {"n": int(len(e)), "mae": float(np.abs(e).mean()),
            "rmse": float(np.sqrt((e**2).mean())), "max": float(np.abs(e).max()),
            "mean_signed": float(e.mean())}


# ---------------------------------------------------------------- benchmark


@dataclass
class BenchmarkResult:
    model: str
    adsorption: dict = field(default_factory=dict)
    adsorption_by_metal: dict = field(default_factory=dict)
    spin: dict = field(default_factory=dict)
    ranking: dict = field(default_factory=dict)
    pairs: list[dict] = field(default_factory=list)
    """Per-structure DFT and ML adsorption energies, for plots."""

    def to_dict(self) -> dict:
        return asdict(self)

    def save(self, path: str | Path) -> Path:
        p = Path(path)
        p.write_text(json.dumps(self.to_dict(), indent=2))
        return p


def _gas_ref(adsorbate: str, gas: dict[str, float]) -> float | None:
    """Gas-phase reference for an adsorbate, built from H2, H2O, CO2/CO and HNO3/NH3.

    Elements are referenced as H: 0.5 H2, O: H2O - H2, C: CO - (H2O - H2),
    N: NH3 - 1.5 H2. Returns ``None`` if a needed gas is missing.
    """
    from ase.formula import Formula

    try:
        mu = {
            "H": 0.5 * gas["H2"],
            "O": gas["H2O"] - gas["H2"],
        }
        mu["C"] = gas["CO"] - mu["O"]
        mu["N"] = gas["NH3"] - 1.5 * gas["H2"]
    except KeyError:
        return None
    total = 0.0
    for el, n in Formula(adsorbate.replace("epoxide", "C2H4O")).count().items():
        if el not in mu:
            return None
        total += n * mu[el]
    return total


def adsorption_energies(
    db: Database, energies: dict[str, float], gas: dict[str, float]
) -> dict[str, float]:
    """``E(*X) - E(*) - ref(X)`` per structure, using the DFT ground spin state.

    ``energies`` maps job ids to energies (DFT or ML). The spin state used is
    the DFT ground state for both, so the comparison is on identical geometries.
    """
    ground = db.ground_states(kind="site")
    by_site: dict[tuple, dict[str, str]] = {}
    for rec in ground.values():
        by_site.setdefault((rec.framework, rec.site_id, rec.metal), {})[rec.adsorbate] = rec.job_id
    out = {}
    for _, states in by_site.items():
        clean = states.get("")
        if clean is None or clean not in energies:
            continue
        for ads, jid in states.items():
            if not ads or jid not in energies:
                continue
            ref = _gas_ref(ads, gas)
            if ref is None:
                continue
            out[jid] = energies[jid] - energies[clean] - ref
    return out


def run_benchmark(
    db: Database,
    model: str,
    calc=None,
    descriptor: str = "H",
    top_k: int = 5,
    spin_threshold: float = 0.1,
    predictor: Callable[[Database, object], dict[str, float]] | None = None,
    **filters,
) -> BenchmarkResult:
    """Run the three benchmark parts for one model.

    ``calc`` defaults to :func:`get_calculator(model) <get_calculator>`.
    ``predictor`` replaces :func:`predict` (for cached or precomputed energies).
    """
    if calc is None and predictor is None:
        calc = get_calculator(model)
    ml = (predictor or predict)(db, calc, **filters)
    dft = {r.job_id: r.energy for r in db.records(status="converged", **filters)}
    gas_dft = db.gas_energies()
    gas_ml = {r.adsorbate: ml[r.job_id] for r in db.records(kind="gas", status="converged")
              if r.job_id in ml}
    res = BenchmarkResult(model)

    # 1. adsorption energies
    ads_dft = adsorption_energies(db, dft, gas_dft)
    ads_ml = adsorption_energies(db, ml, gas_ml)
    common = sorted(set(ads_dft) & set(ads_ml))
    recs = {r.job_id: r for r in db.records(status="converged", kind="site", **filters)}
    res.pairs = [{"job_id": j, "metal": recs[j].metal, "adsorbate": recs[j].adsorbate,
                  "dft": ads_dft[j], "ml": ads_ml[j]} for j in common if j in recs]
    ref = np.array([p["dft"] for p in res.pairs])
    pred = np.array([p["ml"] for p in res.pairs])
    res.adsorption = _errors(ref, pred)
    for metal in sorted({p["metal"] for p in res.pairs}):
        m = np.array([p["metal"] == metal for p in res.pairs])
        res.adsorption_by_metal[metal] = _errors(ref[m], pred[m])

    # 2. spin states
    gaps = db.spin_gaps(**filters)
    hidden, ordered, unresolved, n_order = [], 0, 0, 0
    for g in gaps:
        jids = {u: f"{g['structure']}/S{u}" for u in g["relative"]}
        if not all(j in ml for j in jids.values()):
            continue
        dft_rel = np.array([g["relative"][u] for u in jids])
        ml_e = np.array([ml[j] for j in jids.values()])
        ml_rel = ml_e - ml_e.min()
        hidden.append(float(np.abs(dft_rel - ml_rel).max()))
        if g["gap"] >= spin_threshold:
            n_order += 1
            if np.sort(ml_e)[1] - ml_e.min() < 1e-3:
                unresolved += 1  # ML gives the same energy: it cannot pick a ground state
            else:
                ordered += int(list(jids)[int(np.argmin(ml_e))] == g["ground_unpaired"])
    res.spin = {
        "structures": len(hidden),
        "mean_hidden_spin_error": float(np.mean(hidden)) if hidden else None,
        "max_hidden_spin_error": float(np.max(hidden)) if hidden else None,
        "clear_cases": n_order,
        "ground_state_correct": ordered,
        "ground_state_unresolved": unresolved,
        "ground_state_accuracy": ordered / n_order if n_order else None,
        "threshold_eV": spin_threshold,
    }

    # 3. site ranking on one descriptor
    d = [p for p in res.pairs if p["adsorbate"] == descriptor]
    xs, ys = [p["dft"] for p in d], [p["ml"] for p in d]
    top = None
    if len(d) >= top_k:
        a = {p["job_id"] for p in sorted(d, key=lambda p: abs(p["dft"]))[:top_k]}
        b = {p["job_id"] for p in sorted(d, key=lambda p: abs(p["ml"]))[:top_k]}
        top = len(a & b) / top_k
    res.ranking = {"descriptor": f"E_ads(*{descriptor})", "n": len(d),
                   "spearman": spearman(xs, ys), f"top{top_k}_overlap": top}
    return res


def split_for_finetuning(
    db: Database, outdir: str | Path, by: str = "metal", test: Iterable[str] = ("Cu",),
    include_gas: bool = True,
) -> dict[str, int]:
    """Write ``train.extxyz`` and ``test.extxyz`` split on one record field.

    Holding out a whole metal (default) or framework tests transfer, which is
    what matters when the model is used on new sites. Energies, forces and
    magnetic moments are kept, so the files feed straight into MACE or other
    fine-tuning scripts (``energy_key=energy``, ``forces_key=forces``).
    """
    from ase.io import write

    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    test = set(test)
    train_frames, test_frames = [], []
    for row in db.rows(status="converged"):
        if row.natoms == 0:
            continue
        a = row.toatoms()
        a.info["job_id"] = row.job_id
        if row.kind == "gas":
            if include_gas:
                train_frames.append(a)
            continue
        (test_frames if str(row.get(by)) in test else train_frames).append(a)
    for name, frames in (("train", train_frames), ("test", test_frames)):
        if frames:
            write(out / f"{name}.extxyz", frames, format="extxyz")
    return {"train": len(train_frames), "test": len(test_frames)}


def parity_plot(result: BenchmarkResult, ax=None):
    """DFT vs ML adsorption energies, coloured by metal (needs matplotlib)."""
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots(figsize=(3.8, 3.6))
    metals = sorted({p["metal"] for p in result.pairs})
    for m in metals:
        pts = [p for p in result.pairs if p["metal"] == m]
        ax.scatter([p["dft"] for p in pts], [p["ml"] for p in pts], s=16, label=m)
    vals = [v for p in result.pairs for v in (p["dft"], p["ml"])]
    if vals:
        lo, hi = min(vals), max(vals)
        ax.plot([lo, hi], [lo, hi], color="0.6", lw=0.8, zorder=0)
    ax.set_xlabel("DFT adsorption energy (eV)")
    ax.set_ylabel(f"{result.model} adsorption energy (eV)")
    mae = result.adsorption.get("mae")
    if mae is not None:
        ax.set_title(f"MAE {mae:.2f} eV (n = {result.adsorption['n']})", fontsize=9)
    ax.legend(frameon=False, fontsize=7, ncol=2)
    return ax
