"""Record schema for one OpenFrameCat calculation.

One record is one converged (or failed) relaxation of one structure in one
spin state under one protocol. Records are stored as rows of an ASE database:
the structure goes in the row's atoms, every field below goes in the row's
key-value pairs (scalars) or ``data`` (lists and dicts).

The schema is versioned. A release states its schema version in the data
card, and :func:`validate` checks every record before it is written.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any

SCHEMA_VERSION = "1.0"

KINDS = ("site", "gas", "framework")
"""``site``: metal site with or without adsorbate. ``gas``: gas-phase reference
molecule. ``framework``: pristine (metal-free) framework."""

STATUSES = ("converged", "unconverged", "failed")


@dataclass
class Record:
    """One calculation. Field docs double as the data dictionary in the manual."""

    job_id: str
    """Stable identifier, ``<framework>/<site>/<metal>/<state>/S<unpaired>``."""
    kind: str
    """One of :data:`KINDS`."""
    protocol: str
    """Protocol name, e.g. ``OFC-PBEU-D3-v1``."""
    protocol_hash: str
    """Hash of the full protocol definition (see :class:`~openframecat.protocol.Protocol`)."""
    status: str
    """One of :data:`STATUSES`."""
    energy: float | None = None
    """Final total energy in eV (``None`` if the job failed)."""
    fmax: float | None = None
    """Largest residual force in eV/A."""
    framework: str = ""
    """Framework identifier, e.g. ``COF-366``."""
    framework_source: str = ""
    """Where the framework structure came from, e.g. ``CURATED-COFs:05001N2``."""
    site_id: int | None = None
    site_kind: str = ""
    """Site family from reticore: ``N4``, ``N2``, ``N2O2``, ``OMS``."""
    site_multiplicity: int | None = None
    metal: str = ""
    oxidation_state: int | None = None
    adsorbate: str = ""
    """Adsorbate formula without ``*`` (empty for the clean site), or the gas molecule."""
    unpaired: int | None = None
    """Number of unpaired electrons imposed (``NUPDOWN``)."""
    charge: int = 0
    magmom_total: float | None = None
    magmom_metal: float | None = None
    """Local moment on the metal from the code's projection, in Bohr magnetons."""
    natoms: int | None = None
    formula: str = ""
    code: str = ""
    code_version: str = ""
    ionic_steps: int | None = None
    walltime_s: float | None = None
    input_hash: str = ""
    """SHA-256 of the input files the job was run from."""
    software: dict = field(default_factory=dict)
    """Versions of openframecat, reticore and ase used to build and ingest."""
    synthetic: bool = False
    """True only for the demo data shipped for tutorials; never in a release."""
    notes: str = ""

    # ------------------------------------------------------------------ helpers
    @property
    def state(self) -> str:
        return f"*{self.adsorbate}" if self.adsorbate else "*"

    def key_value_pairs(self) -> dict[str, Any]:
        """Scalar fields for ``ase.db`` (``None`` values are dropped)."""
        out = {}
        for f in fields(self):
            v = getattr(self, f.name)
            if isinstance(v, dict) or v is None:
                continue
            out[f.name] = v
        return out

    def data(self) -> dict[str, Any]:
        return {f.name: getattr(self, f.name) for f in fields(self) if isinstance(
            getattr(self, f.name), dict)}


_REQUIRED_FOR_SITE = ("framework", "site_kind", "metal", "unpaired")


def validate(rec: Record) -> list[str]:
    """Return a list of problems (empty if the record is valid)."""
    errs: list[str] = []
    if not rec.job_id:
        errs.append("job_id is empty")
    if rec.kind not in KINDS:
        errs.append(f"kind {rec.kind!r} not in {KINDS}")
    if rec.status not in STATUSES:
        errs.append(f"status {rec.status!r} not in {STATUSES}")
    if rec.status == "converged":
        if rec.energy is None:
            errs.append("converged record has no energy")
        if rec.fmax is None:
            errs.append("converged record has no fmax")
    if rec.kind == "site":
        for k in _REQUIRED_FOR_SITE:
            if getattr(rec, k) in ("", None):
                errs.append(f"site record is missing {k}")
    if rec.kind == "gas" and not rec.adsorbate:
        errs.append("gas record must name its molecule in 'adsorbate'")
    if rec.unpaired is not None and rec.unpaired < 0:
        errs.append("unpaired must be >= 0")
    if (
        rec.status == "converged"
        and rec.unpaired is not None
        and rec.magmom_total is not None
        and abs(abs(rec.magmom_total) - rec.unpaired) > 0.1
    ):
        errs.append(
            f"total moment {rec.magmom_total:.2f} does not match the imposed "
            f"{rec.unpaired} unpaired electrons"
        )
    return errs


def json_schema() -> dict:
    """A JSON Schema (draft 2020-12) for records, written into each release."""
    typemap = {"str": "string", "int": "integer", "float": "number", "bool": "boolean",
               "dict": "object"}
    props = {}
    for f in fields(Record):
        t = str(f.type).replace(" ", "")
        nullable = "None" in t
        base = t.split("|")[0]
        js = {"type": [typemap.get(base, "string"), "null"] if nullable else typemap.get(base)}
        props[f.name] = js
    props["kind"]["enum"] = list(KINDS)
    props["status"]["enum"] = list(STATUSES)
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": f"OpenFrameCat record v{SCHEMA_VERSION}",
        "type": "object",
        "required": ["job_id", "kind", "protocol", "protocol_hash", "status"],
        "properties": props,
    }
