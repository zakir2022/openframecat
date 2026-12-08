"""The OpenFrameCat database: an ASE SQLite database with a fixed schema.

>>> db = Database("openframecat.db")
>>> report = db.ingest_bundle("runs/pilot")
>>> cos = db.records(metal="Co", adsorbate="H", status="converged")
>>> ground = db.ground_states(framework="COF-366")
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field, fields
from pathlib import Path

from ase import Atoms
from ase.calculators.singlepoint import SinglePointCalculator
from ase.db import connect
from ase.io import write

from .parsers import read_job
from .protocol import all_protocols
from .schema import SCHEMA_VERSION, Record, validate

# Record fields whose names are reserved by ase.db are stored under other keys.
_TO_DB = {"energy": "e_dft", "fmax": "fmax_dft", "natoms": "n_atoms",
          "formula": "formula_final", "charge": "cell_charge"}
_FROM_DB = {v: k for k, v in _TO_DB.items()}


@dataclass
class IngestReport:
    added: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)
    rejected: dict[str, list[str]] = field(default_factory=dict)

    def summary(self) -> str:
        return (f"added {len(self.added)}, updated {len(self.updated)}, "
                f"pending {len(self.pending)}, rejected {len(self.rejected)}")

    def to_dict(self) -> dict:
        return {"added": self.added, "updated": self.updated, "pending": self.pending,
                "rejected": self.rejected}


def _kvp(rec: Record) -> dict:
    return {_TO_DB.get(k, k): v for k, v in rec.key_value_pairs().items()}


def _record_from_row(row) -> Record:
    names = {f.name for f in fields(Record)}
    kw = {}
    for k, v in row.key_value_pairs.items():
        k = _FROM_DB.get(k, k)
        if k in names:
            kw[k] = v
    for k, v in (row.get("data") or {}).items():
        if k in names:
            kw[k] = v
    if "synthetic" in kw:
        kw["synthetic"] = bool(kw["synthetic"])
    return Record(**kw)


class Database:
    """Thin, schema-aware wrapper around an ASE database file."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._db = connect(str(self.path), type="db")
        if self._db.metadata.get("schema_version") is None:
            self._db.metadata = {"schema_version": SCHEMA_VERSION, "title": "OpenFrameCat"}

    # ------------------------------------------------------------------ writing
    def add(self, rec: Record, atoms: Atoms | None = None, strict: bool = True) -> int:
        """Insert or replace (by ``job_id``) one record; return its row id."""
        errs = validate(rec)
        if errs and strict:
            raise ValueError(f"{rec.job_id}: " + "; ".join(errs))
        a = atoms.copy() if atoms is not None else Atoms()
        if atoms is not None and atoms.calc is not None:
            a.calc = SinglePointCalculator(a, **{
                k: v for k, v in atoms.calc.results.items()
                if k in ("energy", "free_energy", "forces", "stress", "magmom", "magmoms")
            })
        elif rec.energy is not None and len(a):
            a.calc = SinglePointCalculator(a, energy=rec.energy)
        old = self._db.select(job_id=rec.job_id)
        for row in list(old):
            del self._db[row.id]
        return self._db.write(a, key_value_pairs=_kvp(rec), data=rec.data())

    def ingest_bundle(
        self,
        bundle: str | Path,
        strict: bool = True,
        accept_protocols: Iterable[str] | None = None,
    ) -> IngestReport:
        """Read every finished job of a bundle into the database.

        Records are rejected if they fail :func:`~openframecat.schema.validate`
        or if their protocol hash does not match the named protocol (an INCAR
        was edited, or a different package version wrote it).
        """
        root = Path(bundle)
        rep = IngestReport()
        known = all_protocols()
        accept = set(accept_protocols) if accept_protocols else set(known)
        existing = {r.job_id for r in self.records()}
        for d in sorted(p.parent for p in (root / "jobs").glob("*/job.json")):
            res = read_job(d)
            if res is None:
                rep.pending.append(d.name)
                continue
            rec, atoms = res
            problems = validate(rec)
            if rec.protocol not in accept:
                problems.append(f"protocol {rec.protocol} not accepted")
            elif rec.protocol in known and known[rec.protocol].hash != rec.protocol_hash:
                problems.append(
                    f"protocol hash {rec.protocol_hash} != {known[rec.protocol].hash}"
                )
            if problems and strict:
                rep.rejected[rec.job_id] = problems
                continue
            self.add(rec, atoms, strict=False)
            (rep.updated if rec.job_id in existing else rep.added).append(rec.job_id)
        return rep

    # ------------------------------------------------------------------ reading
    def rows(self, **filters):
        return self._db.select(**{_TO_DB.get(k, k): v for k, v in filters.items()})

    def records(self, **filters) -> list[Record]:
        """Records matching ``key=value`` filters (any record field)."""
        return [_record_from_row(r) for r in self.rows(**filters)]

    def get(self, job_id: str) -> tuple[Record, Atoms]:
        row = self._db.get(job_id=job_id)
        return _record_from_row(row), row.toatoms()

    def __len__(self) -> int:
        return self._db.count()

    def ground_states(self, **filters) -> dict[str, Record]:
        """Lowest-energy converged spin state of each structure.

        Keys are job ids without the spin part (``<framework>/<site>/<metal>/<state>``).
        """
        best: dict[str, Record] = {}
        for r in self.records(status="converged", **filters):
            key = r.job_id.rsplit("/", 1)[0]
            if key not in best or r.energy < best[key].energy:
                best[key] = r
        return best

    def spin_gaps(self, **filters) -> list[dict]:
        """For each structure with 2+ converged spin states: energies relative to the lowest."""
        groups: dict[str, list[Record]] = {}
        for r in self.records(status="converged", kind="site", **filters):
            groups.setdefault(r.job_id.rsplit("/", 1)[0], []).append(r)
        out = []
        for key, g in groups.items():
            if len(g) < 2:
                continue
            g.sort(key=lambda r: r.energy)
            out.append({
                "structure": key,
                "metal": g[0].metal,
                "state": g[0].state,
                "ground_unpaired": g[0].unpaired,
                "relative": {int(r.unpaired): r.energy - g[0].energy for r in g},
                "gap": g[1].energy - g[0].energy,
            })
        return out

    def gas_energies(self) -> dict[str, float]:
        return {r.adsorbate: r.energy for r in self.records(kind="gas", status="converged")}

    def stats(self) -> dict:
        recs = self.records()
        return {
            "records": len(recs),
            "schema_version": self._db.metadata.get("schema_version"),
            "by_status": dict(Counter(r.status for r in recs)),
            "by_kind": dict(Counter(r.kind for r in recs)),
            "by_metal": dict(Counter(r.metal for r in recs if r.metal)),
            "frameworks": sorted({r.framework for r in recs if r.framework}),
            "protocols": sorted({r.protocol for r in recs}),
            "synthetic": sum(r.synthetic for r in recs),
        }

    # ------------------------------------------------------------------ export
    def to_extxyz(self, path: str | Path, **filters) -> int:
        """Write matching structures with energies, forces and record fields as info."""
        frames = []
        for row in self.rows(**filters):
            if row.natoms == 0:
                continue
            a = row.toatoms()
            rec = _record_from_row(row)
            a.info.update({k: v for k, v in rec.key_value_pairs().items()
                           if k not in ("energy", "fmax", "natoms", "formula")})
            frames.append(a)
        if frames:
            write(str(path), frames, format="extxyz")
        return len(frames)

    def to_json(self, path: str | Path | None = None, **filters) -> list[dict]:
        """Records as a list of dicts (no structures); optionally written to ``path``."""
        out = [r.key_value_pairs() | r.data() for r in self.records(**filters)]
        if path is not None:
            Path(path).write_text(json.dumps(out, indent=1))
        return out
