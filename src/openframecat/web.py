"""Build a static, dependency-free web browser for a database.

The output folder can be opened from disk, served by any web server, or
published with GitHub Pages or Materials Cloud alongside the data release::

    openframecat web openframecat.db site/
"""

from __future__ import annotations

import json
from datetime import date
from importlib import resources
from pathlib import Path

from ase.io import write

from .analysis import site_table
from .bundle import job_dirname
from .db import Database, _record_from_row


def build_site(db: Database, outdir: str | Path, structures: bool = True, **filters) -> Path:
    """Write ``index.html``, ``records.json``, ``sites.json`` and per-record structures."""
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    records = []
    if structures:
        (out / "structures").mkdir(exist_ok=True)
    for row in db.rows(**filters):
        rec = _record_from_row(row)
        d = rec.key_value_pairs()
        if structures and row.natoms:
            name = f"structures/{job_dirname(rec.job_id)}.extxyz"
            write(out / name, row.toatoms(), format="extxyz")
            d["structure_file"] = name
        records.append(d)
    sites = site_table(db, **filters)
    stats = db.stats()
    meta = {
        "schema_version": stats["schema_version"],
        "protocols": stats["protocols"] or ["-"],
        "synthetic": stats["synthetic"] > 0,
        "built": date.today().isoformat(),
    }
    payload = json.dumps({"meta": meta, "records": records, "sites": sites})
    html = resources.files("openframecat").joinpath("data", "web", "index.html").read_text()
    # Escape "</" so record text can never close the script element.
    (out / "index.html").write_text(html.replace("/*__DATA__*/", payload.replace("</", "<\\/")))
    (out / "records.json").write_text(json.dumps(records, indent=1))
    (out / "sites.json").write_text(json.dumps(sites, indent=1))
    return out
