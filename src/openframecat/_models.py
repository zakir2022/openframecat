"""Framework -> metalated site models -> reaction intermediates, on reticore.

A thin loop over reticore's site finding, metalation, adsorbate placement and
spin-state rules. :func:`build_models` enumerates every (site, metal,
intermediate) model that a reaction pathway needs.
"""

from __future__ import annotations

import warnings
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from ase import Atoms
from ase.io import read
from reticore.adsorbates import add_adsorbate
from reticore.metalate import place_metal
from reticore.reactions import get_pathway
from reticore.sites import Site, find_sites, unique_sites
from reticore.spin import state_unpaired_options

__all__ = ["Model", "build_models", "read_framework"]


@dataclass
class Model:
    """One metalated site in one state (clean site or an adsorbed intermediate)."""

    name: str
    atoms: Atoms
    metal: str
    metal_index: int
    site_id: int
    site: Site
    state: str
    charge: int
    spin_options: list[int] = field(default_factory=list)
    reaction: str | None = None


def read_framework(path: str | Path) -> Atoms:
    """Read a CIF/POSCAR/XYZ/... framework with ASE and run basic sanity checks."""
    atoms = read(path)
    if not atoms.pbc.any():
        warnings.warn("Structure is not periodic; treating it as a cluster model", stacklevel=2)
    if len(atoms) > 1:
        d = atoms.get_all_distances(mic=atoms.pbc.any())
        d[d == 0] = 99
        if d.min() < 0.6:
            warnings.warn(f"Overlapping atoms found (min distance {d.min():.2f} A)", stacklevel=2)
    return atoms


def build_models(
    atoms: Atoms,
    metals: Iterable[str],
    reaction: str,
    oxidation_state: int = 2,
    unique: bool = True,
    sites: list[Site] | None = None,
) -> list[Model]:
    """Enumerate every (site, metal, intermediate) model for ``reaction``."""
    pathway = get_pathway(reaction)
    if sites is None:
        sites = find_sites(atoms)
    if unique:
        sites = unique_sites(atoms, sites)
    models: list[Model] = []
    for sid, site in enumerate(sites):
        for metal in metals:
            mm = place_metal(atoms, site, metal, oxidation_state=oxidation_state)
            base = f"site{sid:02d}_{site.kind}_{metal}"
            states = [("clean", "*", mm.atoms)]
            for ads in pathway.adsorbates:
                a = add_adsorbate(mm.atoms, mm.metal_index, ads, site.normal)
                states.append((ads, f"*{ads}", a))
            for suffix, label, a in states:
                try:
                    spins = state_unpaired_options(
                        metal, oxidation_state, a.numbers, mm.formal_charge
                    )
                except ValueError:
                    spins = []
                models.append(Model(f"{base}_{suffix}", a, metal, mm.metal_index, sid, site,
                                    label, mm.formal_charge, spins, pathway.name))
    return models
