import json

from openframecat.sampling import GAS_REFERENCES, _hno3, gas_jobs, make_plan, trim, write_plan


def test_plan_covers_every_state_and_spin(porphine_fw):
    jobs = make_plan([porphine_fw], metals=["Co", "Zn"])
    ids = [j.job_id for j in jobs]
    assert len(ids) == len(set(ids))
    co = [j for j in jobs if j.metal == "Co"]
    states = {j.state for j in co}
    assert {"*", "*H", "*COOH", "*CO", "*NO3", "*NOH", "*NH3"} <= states
    clean = [j for j in co if j.state == "*"]
    assert {j.unpaired for j in clean} == {3, 1}
    assert set(clean[0].reactions) == {"HER", "CO2RR_CO", "NO3RR_NH3"}
    assert all(j.unpaired == 0 or j.unpaired == 1 for j in jobs if j.metal == "Zn")
    assert {j.adsorbate for j in jobs if j.kind == "gas"} == set(GAS_REFERENCES)


def test_trim_keeps_gas_and_whole_blocks(porphine_fw):
    jobs = make_plan([porphine_fw], metals=["Mn", "Fe", "Co"])
    kept, report = trim(jobs, budget=60, spins_per_state=2)
    assert len(kept) <= 60
    assert sum(j.kind == "gas" for j in kept) == len(GAS_REFERENCES)
    groups = {}
    for j in kept:
        groups.setdefault(j.model_id, []).append(j)
    assert all(len(g) <= 2 for g in groups.values())
    metals_kept = {j.metal for j in kept if j.metal}
    for m in metals_kept:  # every kept block is complete
        assert {j.state for j in kept if j.metal == m} == {j.state for j in jobs if j.metal == m}
    assert report["rules"][-1]["blocks"]


def test_trim_uses_ml_spin_energies(porphine_fw):
    jobs = [j for j in make_plan([porphine_fw], metals=["Fe"]) if j.state == "*"]
    energies = {j.job_id: -float(j.unpaired) for j in jobs}  # high spin lowest
    kept, _ = trim(jobs, budget=100, spin_energies=energies, spins_per_state=1)
    assert [j.unpaired for j in kept if j.kind == "site"] == [4]


def test_write_plan(tmp_path, porphine_fw):
    jobs = make_plan([porphine_fw], metals=["Co"])
    p = write_plan(jobs, tmp_path / "plan.csv", {"x": 1})
    assert p.read_text().count("\n") == len(jobs) + 1
    assert json.loads(p.with_suffix(".report.json").read_text()) == {"x": 1}


def test_gas_molecules():
    a = _hno3()
    assert a.get_chemical_formula() == "HNO3"
    assert abs(a.get_distance(1, 4) - 0.964) < 1e-6
    assert all(j.atoms.pbc.all() for j in gas_jobs())
