"""Derived quantities: ground spin states, binding free energies, limiting potentials.

Every number here is computed from the database with the shared core's
computational-hydrogen-electrode code, using the lowest-energy converged spin
state of each structure and the gas references computed with the same
protocol.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Mapping
from pathlib import Path

from ._backend import PATHWAYS, free_energy_diagram, limiting_potential
from .db import Database

DEFAULT_REACTIONS = ("HER", "CO2RR_CO", "NO3RR_NH3")

#: Default ZPE - TS (+ solvation) corrections, keyed like the CHE
#: energies. Only the widely used constant for ``*H`` is set; supply computed
#: vibrational corrections for a publication (see the manual).
DEFAULT_CORRECTIONS: dict[str, float] = {"*H": 0.24}


def site_table(
    db: Database,
    reactions: Iterable[str] = DEFAULT_REACTIONS,
    corrections: Mapping[str, float] | None = None,
    gas: Mapping[str, float] | None = None,
    pH: float = 0.0,
    **filters,
) -> list[dict]:
    """One row per (framework, site, metal) with descriptors and limiting potentials.

    Columns: ``framework, site, metal, ground_unpaired`` (clean site),
    ``dG_<X>`` for every adsorbate relative to the clean site and gas
    references at U = 0 (from the first reaction that contains it),
    ``U_L_<reaction>`` and ``PDS_<reaction>`` where all states are present,
    and ``missing`` (states not yet computed).
    """
    corr = dict(DEFAULT_CORRECTIONS if corrections is None else corrections)
    gas = dict(gas or db.gas_energies())
    ground = db.ground_states(kind="site", **filters)
    sites: dict[tuple, dict[str, object]] = {}
    for rec in ground.values():
        key = (rec.framework, f"site{rec.site_id:02d}-{rec.site_kind}", rec.metal)
        sites.setdefault(key, {})[rec.state] = rec
    rows = []
    for (fw, site, metal), states in sorted(sites.items()):
        energies = {k: r.energy for k, r in states.items()}
        row: dict = {"framework": fw, "site": site, "metal": metal}
        clean = states.get("*")
        row["ground_unpaired"] = clean.unpaired if clean is not None else None
        missing: set[str] = set()
        for rxn in reactions:
            pw = PATHWAYS[rxn]
            need = {s.label for s in pw.states}
            gas_need = {g for s in pw.states for g in (*s.gas_in, *s.gas_out)}
            lacking = (need - set(energies)) | {f"gas:{g}" for g in gas_need - set(gas)}
            if lacking:
                missing |= lacking
                continue
            diag = free_energy_diagram(pw, energies, gas, U=0.0, pH=pH, corrections=corr)
            for label, g in diag:
                if label != "*" and f"dG_{label[1:]}" not in row:
                    row[f"dG_{label[1:]}"] = round(g, 4)
            if pw.electrochemical:
                lp = limiting_potential(pw, energies, gas, pH=pH, corrections=corr)
                row[f"U_L_{rxn}"] = round(lp["U_L"], 4)
                row[f"PDS_{rxn}"] = lp["potential_determining_step"]
        row["missing"] = ";".join(sorted(missing))
        rows.append(row)
    return rows


def write_table(rows: list[dict], path: str | Path) -> Path:
    p = Path(path)
    cols: list[str] = []
    for r in rows:
        cols += [k for k in r if k not in cols]
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    return p


def volcano(rows: list[dict], x: str = "dG_H", y: str = "U_L_HER", ax=None, label_by="metal"):
    """Scatter ``y`` against ``x`` across sites, labelled by metal (needs matplotlib)."""
    import matplotlib.pyplot as plt

    if ax is None:
        _, ax = plt.subplots(figsize=(4.5, 3.6))
    pts = [r for r in rows if r.get(x) is not None and r.get(y) is not None]
    groups: dict[str, list[dict]] = {}
    for r in pts:
        groups.setdefault(str(r[label_by]), []).append(r)
    for name, g in groups.items():
        ax.scatter([r[x] for r in g], [r[y] for r in g], label=name, s=28)
    ax.set_xlabel(x.replace("dG_", "ΔG(*") + ")  (eV)" if x.startswith("dG_") else x)
    ax.set_ylabel(y.replace("U_L_", "U$_L$ ") + "  (V vs RHE)" if y.startswith("U_L_") else y)
    ax.legend(frameon=False, fontsize=8, ncol=2)
    return ax
