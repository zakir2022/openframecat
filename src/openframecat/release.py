"""Package a database as a versioned data release (Zenodo or Materials Cloud).

A release folder holds::

    openframecat.db         ASE SQLite database, every record (all statuses)
    openframecat.extxyz     converged structures with energies, forces, moments
    records.json            every record without structures
    sites.json              per-site descriptors and limiting potentials
    schema.json             JSON Schema of a record
    protocols.json          the protocols used, with hashes
    DATA_CARD.md            what the data is, how it was made, how to use it
    .zenodo.json            deposit metadata
    SHA256SUMS              checksums of every file above
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import date
from pathlib import Path

from .analysis import site_table
from .db import Database
from .protocol import all_protocols
from .schema import SCHEMA_VERSION, json_schema

AUTHOR = {
    "name": "Ullah, Zakir",
    "affiliation": "Department of Materials Science and Engineering, Chungnam National University",
    "orcid": "0000-0001-8647-1986",
}


def data_card(db: Database, version: str, sites: list[dict]) -> str:
    s = db.stats()
    known = all_protocols()
    protos = "\n".join(
        f"- **{p}** (`{known[p].hash}`): {known[p].description}"
        for p in s["protocols"] if p in known
    )
    by_metal = ", ".join(f"{k}: {v}" for k, v in sorted(s["by_metal"].items()))
    by_status = ", ".join(f"{k}: {v}" for k, v in sorted(s["by_status"].items()))
    return f"""# OpenFrameCat data card (v{version})

## Summary

OpenFrameCat is an open, consistently computed dataset of single metal sites
in covalent and metal-organic frameworks, with every hydrogen evolution
(HER), CO2-to-CO reduction (CO2RR) and nitrate-to-ammonia reduction (NO3RR)
intermediate computed in each plausible spin state under one DFT protocol.

| | |
|---|---|
| Release | v{version} ({date.today().isoformat()}) |
| Schema | v{SCHEMA_VERSION} (`schema.json`) |
| Calculations | {s['records']} ({by_status}) |
| Frameworks | {len(s['frameworks'])}: {', '.join(s['frameworks'])} |
| Metal sites | {len(sites)} |
| By metal | {by_metal} |
| Licence | CC BY 4.0 (data), MIT (code) |

## How it was made

Structures were built from published framework CIFs with OpenFrameCat and reticore (site
detection, metalation, adsorbate placement and spin-state enumeration) and
relaxed with VASP under:

{protos}

Each spin state is a separate calculation with the total moment fixed
(`NUPDOWN`). Every record stores the protocol hash and a hash of its input
files, so any record can be traced to the exact inputs that produced it.

## Files

- `openframecat.db`: ASE database. `ase db openframecat.db metal=Co,status=converged`.
- `openframecat.extxyz`: converged structures with `energy`, `forces`, `magmoms`.
- `records.json`, `sites.json`: tables without structures.
- `schema.json`: field definitions.

## Intended use and limits

- Ground spin states are the lowest of the computed states; a state that was
  not enumerated cannot be the ground state.
- Free energies in `sites.json` include only the corrections listed in the
  release notes; recompute them for your own conditions.
- PBE+U energetics depend on U. Use the r2SCAN subset to judge sensitivity.
- Failed and unconverged jobs are kept and labelled, so the dataset records
  where the protocol struggles.

## Citation

Cite the data descriptor and this deposit (see `CITATION.cff` in the code
repository).
"""


def zenodo_metadata(version: str) -> dict:
    return {
        "title": f"OpenFrameCat: metal sites in framework catalysts (v{version})",
        "upload_type": "dataset",
        "version": version,
        "creators": [AUTHOR],
        "license": "cc-by-4.0",
        "keywords": ["covalent organic frameworks", "metal-organic frameworks",
                     "single-atom catalysis", "DFT", "spin states",
                     "machine-learned interatomic potentials", "electrocatalysis"],
        "description": (
            "Consistently computed DFT dataset of single metal sites in COFs and MOFs "
            "with HER, CO2RR and NO3RR intermediates in every plausible spin state."
        ),
    }


def export_release(
    db: Database, outdir: str | Path, version: str, allow_synthetic: bool = False
) -> Path:
    """Write a release folder. Refuses synthetic records unless ``allow_synthetic``."""
    s = db.stats()
    if s["synthetic"] and not allow_synthetic:
        raise ValueError(
            f"{s['synthetic']} synthetic demo records in the database; refusing to release"
        )
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(db.path, out / "openframecat.db")
    db.to_extxyz(out / "openframecat.extxyz", status="converged")
    db.to_json(out / "records.json")
    sites = site_table(db)
    (out / "sites.json").write_text(json.dumps(sites, indent=1))
    (out / "schema.json").write_text(json.dumps(json_schema(), indent=2))
    (out / "protocols.json").write_text(json.dumps(
        {n: {**p.to_dict(), "hash": p.hash} for n, p in all_protocols().items()
         if n in s["protocols"]}, indent=2))
    (out / "DATA_CARD.md").write_text(data_card(db, version, sites))
    (out / ".zenodo.json").write_text(json.dumps(zenodo_metadata(version), indent=2))
    lines = []
    for p in sorted(out.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS":
            lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}")
    (out / "SHA256SUMS").write_text("\n".join(lines) + "\n")
    return out
