"""The pilot: the first DFT jobs to run, before any framework is chosen.

The pilot uses a metal porphine in a periodic box (the M-N4 motif shared by
porphyrin COFs and MOFs) and answers three questions the full dataset depends
on:

1. ``01-cutoff``: is 520 eV converged for adsorption energies? Co porphine,
   clean and ``*H``, every spin state, at 400, 450, 520 and 600 eV.
2. ``02-reference``: the M-N4 reference set. Mn to Zn porphine with every
   HER, CO2RR and NO3RR intermediate in every spin state, plus the gas
   references. This is also the first block of the dataset itself.
3. ``03-u-sensitivity``: how much do spin ordering and adsorption energies
   move without U? Fe, Co and Ni, clean, ``*H`` and ``*COOH``, every spin, U = 0.
"""

from __future__ import annotations

import json
from pathlib import Path

from .bundle import write_bundle
from .demo import porphine
from .protocol import ATK_PROTOCOL, DEFAULT_PROTOCOL, TEST_PROTOCOLS
from .sampling import DEFAULT_METALS, Framework, make_plan, summarize


def _porphine_framework(folder: Path) -> Framework:
    from ase.io import write

    folder.mkdir(parents=True, exist_ok=True)
    p = folder / "porphine-box.cif"
    write(p, porphine())
    return Framework("porphine-box", str(p), source="idealised D4h porphine, 22x22x15 A box",
                     family="M-N4 reference")


def write_atk_pilot(outdir: str | Path, archive: bool = False) -> dict:
    """QuantumATK pilot, trimmed for a small allocation; return a summary.

    * ``00-smoke``: three few-minute jobs that check this QuantumATK version
      accepts every call the jobs use (run these first).
    * ``02-reference``: Mn to Zn porphine, HER and CO2RR intermediates in
      every spin state, plus gas references, under ``OFC-ATK-PBEU-D3-v1``.

    The cutoff test (a plane-wave question) and the U test are left out;
    NO3RR follows once the reference set is in.
    """
    from reticore.jobs import SchedulerConfig, atk_smoke_jobs, bundle

    out = Path(outdir)
    fw = _porphine_framework(out / "structures")
    summary: dict = {}
    smoke = out / "00-smoke"
    cfg = SchedulerConfig(kind="slurm", header=["#SBATCH --ntasks=8", "#SBATCH -t 01:00:00"])
    jobs = atk_smoke_jobs(smoke)
    bundle(jobs, smoke, scheduler=cfg, name="atk_smoke")
    summary["00-smoke"] = len(jobs)
    ref = make_plan([fw], metals=DEFAULT_METALS, reactions=["HER", "CO2RR_CO"])
    write_bundle(ref, out / "02-reference", ATK_PROTOCOL,
                 title="QuantumATK pilot: M-N4 porphine reference set (HER, CO2RR)",
                 archive=archive, report={"summary": summarize(ref)})
    summary["02-reference"] = len(ref)
    summary["total_jobs"] = sum(v for k, v in summary.items() if k != "total_jobs")
    (out / "pilot-summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def write_pilot(outdir: str | Path, archive: bool = False, engine: str = "vasp") -> dict:
    """Write the three pilot bundles under ``outdir``; return a summary.

    ``engine="atk"`` writes the trimmed QuantumATK pilot instead
    (:func:`write_atk_pilot`).
    """
    if engine == "atk":
        return write_atk_pilot(outdir, archive=archive)
    out = Path(outdir)
    fw = _porphine_framework(out / "structures")
    summary: dict = {}

    # 1. cutoff convergence: Co, clean and *H, every spin, at every cutoff
    co = [j for j in make_plan([fw], metals=["Co"], reactions=["HER"], include_gas=True)
          if j.kind == "gas" or j.adsorbate in ("", "H")]
    co = [j for j in co if j.kind == "site" or j.adsorbate == "H2"]
    for name, proto in [("ENCUT520", DEFAULT_PROTOCOL)] + [
        (n.split("-")[-1], p) for n, p in TEST_PROTOCOLS.items() if "ENCUT" in n
    ]:
        d = out / "01-cutoff" / name
        write_bundle(co, d, proto, title=f"Pilot 1: cutoff test ({proto.name})", archive=archive)
        summary[f"01-cutoff/{name}"] = len(co)

    # 2. reference set under the release protocol
    ref = make_plan([fw], metals=DEFAULT_METALS)
    write_bundle(ref, out / "02-reference", DEFAULT_PROTOCOL,
                 title="Pilot 2: M-N4 porphine reference set", archive=archive,
                 report={"summary": summarize(ref)})
    summary["02-reference"] = len(ref)

    # 3. U sensitivity
    u = [j for j in make_plan([fw], metals=["Fe", "Co", "Ni"], reactions=["HER", "CO2RR_CO"])
         if j.kind == "gas" or j.adsorbate in ("", "H", "COOH")]
    write_bundle(u, out / "03-u-sensitivity", TEST_PROTOCOLS["OFC-test-U0"],
                 title="Pilot 3: U sensitivity (U = 0)", archive=archive)
    summary["03-u-sensitivity"] = len(u)

    summary["total_jobs"] = sum(v for k, v in summary.items() if k != "total_jobs")
    (out / "pilot-summary.json").write_text(json.dumps(summary, indent=2))
    return summary
