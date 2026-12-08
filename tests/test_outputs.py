import json

import pytest

from openframecat import cli
from openframecat.pilot import write_pilot
from openframecat.release import export_release
from openframecat.web import build_site


def test_web(demo_db, tmp_path):
    out = build_site(demo_db, tmp_path / "site")
    html = (out / "index.html").read_text()
    assert "/*__DATA__*/" not in html and "synthetic" in html
    recs = json.loads((out / "records.json").read_text())
    assert len(recs) == len(demo_db)
    assert sum("structure_file" in r for r in recs) == len(demo_db.records(status="converged"))
    assert (out / recs[0]["structure_file"]).exists()


def test_release_refuses_synthetic(demo_db, tmp_path):
    with pytest.raises(ValueError, match="synthetic"):
        export_release(demo_db, tmp_path / "rel", "0.0.1")


def test_release_contents(demo_db, tmp_path):
    out = export_release(demo_db, tmp_path / "rel", "0.0.1", allow_synthetic=True)
    names = {p.name for p in out.iterdir()}
    assert {"openframecat.db", "openframecat.extxyz", "records.json", "sites.json",
            "schema.json", "protocols.json", "DATA_CARD.md", ".zenodo.json",
            "SHA256SUMS"} <= names
    assert "OFC-PBEU-D3-v1" in (out / "DATA_CARD.md").read_text()
    assert len((out / "SHA256SUMS").read_text().splitlines()) == len(names) - 1


def test_pilot(tmp_path):
    s = write_pilot(tmp_path / "pilot")
    assert s["02-reference"] > 100
    assert (tmp_path / "pilot/03-u-sensitivity/protocol.json").exists()
    incar = next((tmp_path / "pilot/03-u-sensitivity/jobs").glob("*Co__clean*/INCAR")).read_text()
    assert "LDAU" not in incar
    incar = next((tmp_path / "pilot/01-cutoff/ENCUT400/jobs").glob("*clean*/INCAR")).read_text()
    assert "ENCUT = 400.0" in incar


def test_cli_end_to_end(tmp_path, capsys, porphine_fw):
    db = str(tmp_path / "demo.db")
    assert cli.main(["demo", "--db", db]) == 0
    assert cli.main(["stats", "--db", db]) == 0
    assert '"synthetic"' in capsys.readouterr().out
    assert cli.main(["query", "--db", db, "--metal", "Co", "--adsorbate", "clean",
                     "--ground"]) == 0
    assert "Co/clean" in capsys.readouterr().out
    assert cli.main(["analyze", "--db", db, "--out", str(tmp_path / "s.csv")]) == 0
    assert cli.main(["web", "--db", db, "--out", str(tmp_path / "site"),
                     "--no-structures"]) == 0
    assert cli.main(["release", "--db", db, "--out", str(tmp_path / "r"),
                     "--version", "0.1"]) == 2
    fw = tmp_path / "fw.json"
    fw.write_text(json.dumps([{"name": "P", "path": porphine_fw.path}]))
    assert cli.main(["plan", str(fw), "--metals", "Co,Fe", "--budget", "40",
                     "--out", str(tmp_path / "plan.csv")]) == 0
    assert cli.main(["bundle", str(fw), "--metals", "Co", "--reactions", "HER",
                     "--out", str(tmp_path / "bundle")]) == 0
    assert (tmp_path / "bundle" / "joblist.txt").exists()
