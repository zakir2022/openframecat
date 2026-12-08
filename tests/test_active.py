import json

import pytest

pytest.importorskip("reticore.ml", reason="active learning needs reticore>=0.4")

from openframecat.active import featurize, metal_descriptors, propose_next, structures  # noqa: E402
from openframecat.db import Database  # noqa: E402
from openframecat.demo import write_demo_frameworks  # noqa: E402
from openframecat.sampling import make_plan  # noqa: E402


@pytest.fixture(scope="module")
def plan(tmp_path_factory):
    return make_plan(write_demo_frameworks(tmp_path_factory.mktemp("fw")))


def _subset(full, jobs, path):
    db = Database(path)
    for j in jobs:
        try:
            rec, atoms = full.get(j.job_id)
        except KeyError:
            continue
        db.add(rec, atoms, strict=False)
    return db


def test_metal_descriptors():
    assert metal_descriptors("Mn", 2) == {"Z": 25.0, "period": 4.0, "group": 7.0,
                                          "d_electrons": 5.0, "oxidation_state": 2.0}
    assert metal_descriptors("Zn", 2)["d_electrons"] == 10
    assert metal_descriptors("Pd", 2)["group"] == 10


def test_featurize_one_row_per_structure(plan):
    groups = structures(plan)
    X, names, vocab = featurize(groups)
    assert X.shape == (len(groups), len(names))
    assert "ads=*" in names and any(n.startswith("fw=") for n in names)
    X2, names2, _ = featurize(dict(list(groups.items())[:3]), vocab)
    assert names2 == names and (X2 == X[:3]).all()


def test_cold_start_then_model_rounds(plan, demo_db, tmp_path):
    r0 = propose_next(plan, None, budget=60)
    assert r0.report["mode"].startswith("cold start")
    assert len(r0.jobs) <= 60
    ids = {j.job_id for j in r0.jobs}
    assert any(j.kind == "gas" for j in r0.jobs)
    # every chosen adsorbate structure comes with its clean site
    for j in r0.jobs:
        if j.kind == "site" and j.adsorbate:
            prefix = j.model_id.rsplit("/", 1)[0]
            assert any(x.model_id.startswith(prefix) and not x.adsorbate for x in r0.jobs)

    db = _subset(demo_db, r0.jobs, tmp_path / "r1.db")
    jobs = list(r0.jobs)
    for _ in range(2):
        r = propose_next(plan, db, budget=60)
        assert not ids & {j.job_id for j in r.jobs}, "never proposes a job that was run"
        ids |= {j.job_id for j in r.jobs}
        jobs += r.jobs
        db = _subset(demo_db, jobs, tmp_path / f"r{len(jobs)}.db")
    last = propose_next(plan, db, budget=60)
    assert last.report["mode"] == "model"
    assert last.report["cv"]["r2"] > 0.5
    assert all(s["std"] >= 0 for s in last.report["chosen_structures"])


def test_ei_strategy_runs(plan, demo_db, tmp_path):
    first = propose_next(plan, None, budget=120)
    db = _subset(demo_db, first.jobs, tmp_path / "a.db")
    r = propose_next(plan, db, budget=40, strategy="ei", goal="min", min_labels=3)
    assert r.report["strategy"] == "ei" and r.report["jobs"] <= 40


def test_cli_next_writes_bundle(plan, tmp_path, capsys):
    from openframecat.cli import main

    fws = write_demo_frameworks(tmp_path / "fw")
    lst = tmp_path / "fw.json"
    lst.write_text(json.dumps([{"name": f.name, "path": f.path} for f in fws]))
    assert main(["next", str(lst), "--db", str(tmp_path / "none.db"), "--jobs", "30",
                 "--out", str(tmp_path / "round1")]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["jobs"] <= 30 and (tmp_path / "round1").exists()


def test_finetune_export_and_bundle(demo_db, tmp_path):
    from openframecat.finetune import export_dataset, write_finetune

    man = export_dataset(demo_db, tmp_path / "ds", hold_out={"metal": ["Cu"]})
    test = man["sets"]["test"]
    assert test["metals"] == ["Cu"]
    assert "Cu" not in man["sets"]["train"]["metals"]
    root = write_finetune(demo_db, tmp_path / "ft", hold_out={"metal": ["Cu"]}, seeds=(0,),
                          device="cpu", max_num_epochs=3)
    sh = (root / "ofc_ft_s0" / "train.sh").read_text()
    assert "--device=cpu" in sh and "--max_num_epochs=3" in sh
