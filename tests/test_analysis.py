import json

import pytest

from openframecat.analysis import site_table, write_table
from openframecat.benchmark import (
    _gas_ref,
    run_benchmark,
    spearman,
    split_for_finetuning,
)
from openframecat.demo import spin_blind_predictor


def test_site_table(demo_db, tmp_path):
    rows = site_table(demo_db)
    assert len(rows) == 12  # 2 frameworks x 6 metals
    co = next(r for r in rows if r["metal"] == "Co" and r["framework"] == "DEMO-A")
    for k in ("dG_H", "U_L_HER", "U_L_CO2RR_CO", "U_L_NO3RR_NH3", "PDS_NO3RR_NH3"):
        assert k in co or k.split("_", 2)[-1] in co["missing"]
    # HER limiting potential is -|dG_H|
    assert co["U_L_HER"] == pytest.approx(-abs(co["dG_H"]), abs=1e-3)
    p = write_table(rows, tmp_path / "sites.csv")
    assert p.read_text().startswith("framework,site,metal")


def test_site_table_reports_missing_gas(demo_db):
    rows = site_table(demo_db, gas={"H2": -6.77})
    assert all("gas:CO2" in r["missing"] for r in rows)
    assert all("U_L_HER" in r for r in rows if "*;" not in r["missing"] + ";")


def test_gas_reference():
    gas = {"H2": -6.0, "H2O": -14.0, "CO": -15.0, "NH3": -19.0}
    assert _gas_ref("H", gas) == -3.0
    assert _gas_ref("COOH", gas) == pytest.approx(-15.0 + (-8.0) + -3.0)
    assert _gas_ref("NO3", {"H2": -6.0}) is None


def test_spearman():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)


def test_benchmark_flags_spin_blindness(demo_db, tmp_path):
    res = run_benchmark(demo_db, "toy", predictor=spin_blind_predictor())
    assert res.adsorption["n"] > 50 and res.adsorption["mae"] > 0
    assert res.spin["ground_state_unresolved"] == res.spin["clear_cases"] > 0
    assert res.spin["mean_hidden_spin_error"] > 0.1
    assert -1 <= res.ranking["spearman"] <= 1
    out = json.loads(res.save(tmp_path / "b.json").read_text())
    assert out["model"] == "toy"


def test_benchmark_with_exact_predictor_is_perfect(demo_db):
    exact = {r.job_id: r.energy for r in demo_db.records(status="converged")}
    res = run_benchmark(demo_db, "exact", predictor=lambda db, calc, **kw: exact)
    assert res.adsorption["mae"] == pytest.approx(0.0, abs=1e-9)
    assert res.spin["ground_state_accuracy"] == 1.0
    assert res.ranking["spearman"] == pytest.approx(1.0)


def test_split_for_finetuning(demo_db, tmp_path):
    n = split_for_finetuning(demo_db, tmp_path, by="metal", test=["Cu"])
    assert n["test"] > 0 and n["train"] > n["test"]
    assert (tmp_path / "train.extxyz").exists()
