from ase.db.core import reserved_keys

from openframecat.db import _TO_DB
from openframecat.schema import Record, json_schema, validate


def _site(**kw):
    d = dict(job_id="fw/site00-N4/Co/clean/S1", kind="site", protocol="p", protocol_hash="h",
             status="converged", energy=-1.0, fmax=0.01, framework="fw", site_kind="N4",
             metal="Co", unpaired=1, magmom_total=1.0)
    d.update(kw)
    return Record(**d)


def test_valid_record():
    assert validate(_site()) == []


def test_problems_are_reported():
    assert any("energy" in e for e in validate(_site(energy=None)))
    assert any("missing metal" in e for e in validate(_site(metal="")))
    assert any("total moment" in e for e in validate(_site(magmom_total=3.0)))
    assert any("kind" in e for e in validate(_site(kind="bogus")))


def test_db_keys_avoid_ase_reserved_names():
    for k in _site().key_value_pairs():
        assert _TO_DB.get(k, k) not in reserved_keys, k


def test_json_schema():
    s = json_schema()
    assert s["properties"]["status"]["enum"] == ["converged", "unconverged", "failed"]
    assert "job_id" in s["required"]
