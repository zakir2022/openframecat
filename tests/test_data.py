"""The committed job inputs in data/ are exactly what the code generates."""

import hashlib
import json
from pathlib import Path

import pytest

from openframecat.pilot import write_pilot

DATA = Path(__file__).parents[1] / "data" / "pilot"
pytestmark = pytest.mark.skipif(not DATA.exists(), reason="data/pilot not present")


def test_committed_pilot_inputs_match_regenerated(tmp_path):
    write_pilot(tmp_path / "pilot")
    committed = sorted(p.relative_to(DATA) for p in DATA.rglob("*")
                       if p.name in ("POSCAR", "INCAR", "KPOINTS"))
    regenerated = sorted(p.relative_to(tmp_path / "pilot") for p in (tmp_path / "pilot").rglob("*")
                         if p.name in ("POSCAR", "INCAR", "KPOINTS"))
    assert committed == regenerated
    for rel in committed:
        assert (DATA / rel).read_bytes() == (tmp_path / "pilot" / rel).read_bytes(), rel


def test_input_hashes_and_no_potcars():
    assert not list(DATA.rglob("POTCAR"))
    for meta_path in DATA.rglob("job.json"):
        meta = json.loads(meta_path.read_text())
        h = hashlib.sha256()
        for name in ("POSCAR", "INCAR", "KPOINTS"):
            h.update((meta_path.parent / name).read_bytes())
        assert h.hexdigest() == meta["input_hash"], meta_path


ATK = Path(__file__).parents[1] / "data" / "pilot_atk"


@pytest.mark.skipif(not ATK.exists(), reason="data/pilot_atk not present")
def test_committed_atk_pilot_matches_regenerated(tmp_path):
    from openframecat.pilot import write_pilot

    write_pilot(tmp_path / "p", engine="atk")
    got = sorted(p.relative_to(tmp_path / "p") for p in (tmp_path / "p").rglob("atk.py"))
    com = sorted(p.relative_to(ATK) for p in ATK.rglob("atk.py"))
    assert got == com and len(com) == 63
    for rel in com:
        assert (ATK / rel).read_bytes() == (tmp_path / "p" / rel).read_bytes(), rel
