"""Sampling plan: which (framework, site, metal, intermediate, spin) jobs to run.

The full combinatorial space is large (frameworks x sites x metals x
intermediates x spin states). :func:`make_plan` enumerates it with reticore;
:func:`trim` cuts it to a core-hour budget with explicit, reported rules so
the paper can state exactly what was and was not computed.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ase import Atoms
from ase.build import molecule

from ._backend import build_models, read_framework

# The 3d metal family used by the first release (one metal family, see the
# reduced-scope plan). Zn(II) is d10 and acts as a closed-shell control.
DEFAULT_METALS = ("Mn", "Fe", "Co", "Ni", "Cu", "Zn")
DEFAULT_REACTIONS = ("HER", "CO2RR_CO", "NO3RR_NH3")

# Priority of each state when the budget is tight (lower = kept first). The
# clean site and the descriptor intermediates come first; the NO3RR tail last.
STATE_PRIORITY: dict[str, int] = {
    "*": 0, "*H": 0, "*COOH": 1, "*CO": 1, "*NO3": 1, "*NOH": 2, "*NO": 2, "*NO2": 2,
    "*N": 3, "*NH": 3, "*NH2": 3, "*NH3": 3, "*epoxide": 4, "*CO2": 4,
}

# Gas-phase references needed by the CHE analysis of the default reactions.
GAS_REFERENCES = ("H2", "H2O", "CO2", "CO", "HNO3", "NH3")


@dataclass
class Framework:
    """A framework in the sampling plan."""

    name: str
    path: str
    source: str = ""
    family: str = ""
    notes: str = ""

    @classmethod
    def from_dict(cls, d: Mapping) -> Framework:
        return cls(**{k: d[k] for k in ("name", "path", "source", "family", "notes") if k in d})


@dataclass
class Job:
    """One calculation to run."""

    job_id: str
    kind: str
    framework: str = ""
    framework_source: str = ""
    site_id: int | None = None
    site_kind: str = ""
    site_multiplicity: int | None = None
    metal: str = ""
    oxidation_state: int | None = None
    adsorbate: str = ""
    unpaired: int | None = None
    charge: int = 0
    metal_index: int | None = None
    priority: int = 0
    reactions: list[str] = field(default_factory=list)
    atoms: Atoms | None = field(default=None, repr=False, compare=False)

    @property
    def state(self) -> str:
        return f"*{self.adsorbate}" if self.adsorbate else "*"

    @property
    def model_id(self) -> str:
        """Everything except the spin: the job's structure."""
        return self.job_id.rsplit("/", 1)[0]

    def row(self) -> dict:
        d = asdict(self)
        d.pop("atoms")
        d["reactions"] = ";".join(self.reactions)
        return d


def _job_id(*parts) -> str:
    return "/".join(str(p) for p in parts)


def _hno3() -> Atoms:
    """Planar gas-phase HNO3 from the experimental structure (not in ASE's G2 set).

    N-OH 1.406, N=O 1.199 (cis to H) and 1.211 A, O-H 0.964 A,
    angles O-N-OH 115.9 and 113.9, N-O-H 102.2 degrees.
    """
    import numpy as np

    def at(r, deg):
        t = np.radians(deg)
        return (r * np.cos(t), r * np.sin(t), 0.0)

    n = (0.0, 0.0, 0.0)
    oh = at(1.406, 180.0)
    o1 = at(1.199, 180.0 - 115.9)
    o2 = at(1.211, 180.0 + 113.9)
    # H on OH, on the same side as o1 (cis), N-O-H 102.2
    oh_v = np.array(oh)
    h = oh_v + np.array(at(0.964, 180.0 - 102.2)) * np.array([-1, 1, 1])
    return Atoms("NOOOH", positions=[n, oh, o1, o2, tuple(h)])


def gas_jobs(names: Iterable[str] = GAS_REFERENCES, box: float = 15.0) -> list[Job]:
    """Gas-phase reference molecules in a cubic box (closed shell, Gamma point)."""
    jobs = []
    for name in names:
        a = _hno3() if name == "HNO3" else molecule(name)
        a.set_cell([box, box, box])
        a.center()
        a.pbc = True
        jobs.append(Job(_job_id("gas", name, "S0"), "gas", adsorbate=name, unpaired=0, atoms=a))
    return jobs


def make_plan(
    frameworks: Iterable[Framework],
    metals: Iterable[str] = DEFAULT_METALS,
    reactions: Iterable[str] = DEFAULT_REACTIONS,
    oxidation_state: int = 2,
    include_gas: bool = True,
    site_kinds: Iterable[str] | None = ("N4",),
) -> list[Job]:
    """Enumerate every job for the given frameworks.

    States shared by several reactions (the clean site) are generated once and
    tagged with every reaction that needs them. ``site_kinds`` keeps only the
    listed site families (default: N4 pockets, the first release's scope).
    """
    metals = list(metals)
    reactions = list(reactions)
    jobs: dict[str, Job] = {}
    for fw in frameworks:
        atoms = read_framework(fw.path)
        for rxn in reactions:
            for m in build_models(atoms, metals, rxn, oxidation_state=oxidation_state):
                if site_kinds is not None and m.site.kind not in site_kinds:
                    continue
                ads = "" if m.state == "*" else m.state[1:]
                site = f"site{m.site_id:02d}-{m.site.kind}"
                for u in m.spin_options or [None]:
                    jid = _job_id(fw.name, site, m.metal, ads or "clean", f"S{u}")
                    if jid in jobs:
                        if rxn not in jobs[jid].reactions:
                            jobs[jid].reactions.append(rxn)
                        continue
                    jobs[jid] = Job(
                        jid, "site", fw.name, fw.source, m.site_id, m.site.kind,
                        m.site.multiplicity, m.metal, oxidation_state, ads, u, m.charge,
                        m.metal_index, STATE_PRIORITY.get(m.state, 5), [rxn], m.atoms,
                    )
    out = list(jobs.values())
    if include_gas:
        out += gas_jobs()
    return out


def trim(
    jobs: list[Job],
    budget: int,
    spin_energies: Mapping[str, float] | None = None,
    spins_per_state: int | None = 2,
    max_priority: int | None = None,
) -> tuple[list[Job], dict]:
    """Cut a plan to at most ``budget`` jobs and report what was dropped.

    Rules, applied in order:

    1. Gas references are always kept.
    2. ``max_priority`` drops states with a lower priority (see
       :data:`STATE_PRIORITY`).
    3. ``spins_per_state`` keeps that many spin states per structure. With
       ``spin_energies`` (job_id -> ML or cheap-DFT energy, e.g. from an ML
       prescreen) the lowest-energy ones are kept; otherwise the highest- and
       lowest-spin options, which bracket the ground state.
    4. If still over budget, whole (framework, metal) blocks are dropped from
       the end of the plan, so every kept metal site stays complete.
    """
    report: dict = {"input_jobs": len(jobs), "budget": budget, "rules": []}
    gas = [j for j in jobs if j.kind == "gas"]
    site = [j for j in jobs if j.kind != "gas"]

    if max_priority is not None:
        n = len(site)
        site = [j for j in site if j.priority <= max_priority]
        report["rules"].append({"rule": f"priority <= {max_priority}", "dropped": n - len(site)})

    if spins_per_state is not None:
        groups: dict[str, list[Job]] = {}
        for j in site:
            groups.setdefault(j.model_id, []).append(j)
        kept: list[Job] = []
        for g in groups.values():
            if len(g) <= spins_per_state:
                kept += g
                continue
            if spin_energies and all(j.job_id in spin_energies for j in g):
                g = sorted(g, key=lambda j: spin_energies[j.job_id])[:spins_per_state]
            else:
                g = sorted(g, key=lambda j: -(j.unpaired or 0))
                g = ([g[0], g[-1]] + g[1:-1])[:spins_per_state]
            kept += g
        report["rules"].append({"rule": f"{spins_per_state} spin states per structure"
                                + (" (lowest ML energy)" if spin_energies else " (high + low)"),
                                "dropped": len(site) - len(kept)})
        order = {j.job_id: i for i, j in enumerate(site)}
        site = sorted(kept, key=lambda j: order[j.job_id])

    room = budget - len(gas)
    if len(site) > room:
        blocks: dict[tuple, list[Job]] = {}
        for j in site:
            blocks.setdefault((j.framework, j.site_id, j.metal), []).append(j)
        kept, dropped_blocks = [], []
        for key, b in blocks.items():
            if len(kept) + len(b) <= room:
                kept += b
            else:
                dropped_blocks.append("/".join(str(k) for k in key))
        report["rules"].append({"rule": "budget: drop whole (framework, site, metal) blocks",
                                "dropped": len(site) - len(kept), "blocks": dropped_blocks})
        site = kept

    out = site + gas
    report["output_jobs"] = len(out)
    report["summary"] = summarize(out)
    return out, report


def summarize(jobs: list[Job]) -> dict:
    c = Counter
    return {
        "jobs": len(jobs),
        "by_kind": dict(c(j.kind for j in jobs)),
        "by_metal": dict(c(j.metal for j in jobs if j.metal)),
        "by_state": dict(c(j.state for j in jobs if j.kind == "site")),
        "by_framework": dict(c(j.framework for j in jobs if j.framework)),
        "structures": len({j.model_id for j in jobs}),
    }


def write_plan(jobs: list[Job], path: str | Path, report: dict | None = None) -> Path:
    """Write the plan as CSV (one row per job) plus an optional JSON report."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = [j.row() for j in jobs]
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    if report is not None:
        p.with_suffix(".report.json").write_text(json.dumps(report, indent=2))
    return p


def load_frameworks(path: str | Path) -> list[Framework]:
    """Read a framework list from JSON (list of objects) or CSV with a header.

    Relative ``path`` entries are resolved against the list file's folder.
    """
    p = Path(path)
    if p.suffix == ".json":
        items = json.loads(p.read_text())
    else:
        with p.open() as fh:
            items = list(csv.DictReader(fh))
    out = []
    for d in items:
        fw = Framework.from_dict(d)
        if not Path(fw.path).is_absolute():
            fw.path = str((p.parent / fw.path).resolve())
        out.append(fw)
    return out
