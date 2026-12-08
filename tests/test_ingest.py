import json

import numpy as np
from ase.calculators.singlepoint import SinglePointCalculator
from ase.io import read, write

from openframecat.bundle import write_bundle
from openframecat.db import Database
from openframecat.sampling import make_plan


def _finish(job_dir, energy, unpaired, fmax=0.01, done=True):
    """Write a result.extxyz as if the job had run."""
    a = read(job_dir / "POSCAR")
    meta = json.loads((job_dir / "job.json").read_text())
    f = np.zeros((len(a), 3))
    f[0, 0] = fmax
    mm = np.zeros(len(a))
    if meta.get("metal_index_poscar") is not None:
        mm[meta["metal_index_poscar"]] = 0.9 * unpaired
    a.calc = SinglePointCalculator(a, energy=energy, forces=f, magmom=float(unpaired),
                                   magmoms=mm)
    write(job_dir / "result.extxyz", a, format="extxyz")
    if done:
        (job_dir / "DONE").touch()


def test_ingest_query_and_ground_states(tmp_path, porphine_fw):
    jobs = make_plan([porphine_fw], metals=["Co"], reactions=["HER"])
    b = write_bundle(jobs, tmp_path / "b")
    dirs = {j.job_id: b / "jobs" / j.job_id.replace("/", "__") for j in jobs}
    e = {"porphine-box/site00-N4/Co/clean/S3": -300.0,
         "porphine-box/site00-N4/Co/clean/S1": -300.4,
         "porphine-box/site00-N4/Co/H/S2": -303.5,
         "porphine-box/site00-N4/Co/H/S0": -303.9,
         "gas/H2/S0": -6.77}
    for jid, en in e.items():
        _finish(dirs[jid], en, int(jid[-1]))
    # one job failed, one has a tampered protocol hash, the rest are pending
    (dirs["porphine-box/site00-N4/Co/H/S4"] / "FAILED").touch()
    bad = dirs["gas/H2O/S0"]
    meta = json.loads((bad / "job.json").read_text())
    meta["protocol_hash"] = "000000000000"
    (bad / "job.json").write_text(json.dumps(meta))
    _finish(bad, -14.2, 0)

    db = Database(tmp_path / "t.db")
    rep = db.ingest_bundle(b)
    assert len(rep.added) == 6  # five results + one failed
    assert list(rep.rejected) == ["gas/H2O/S0"]
    assert "protocol hash" in rep.rejected["gas/H2O/S0"][0]
    assert len(rep.pending) == len(jobs) - 7

    co = db.records(metal="Co", status="converged")
    assert len(co) == 4
    rec, atoms = db.get("porphine-box/site00-N4/Co/clean/S1")
    assert rec.energy == -300.4 and rec.magmom_metal == 0.9 and rec.code == ""
    assert atoms.get_potential_energy() == -300.4
    ground = db.ground_states(kind="site")
    assert ground["porphine-box/site00-N4/Co/clean"].unpaired == 1
    assert ground["porphine-box/site00-N4/Co/H"].unpaired == 0
    gaps = db.spin_gaps()
    assert {round(g["gap"], 3) for g in gaps} == {0.4}
    assert db.records(status="failed")[0].job_id == "porphine-box/site00-N4/Co/H/S4"

    # re-ingesting replaces rather than duplicates
    rep2 = db.ingest_bundle(b)
    assert len(rep2.updated) == 6 and len(db) == 6

    n = db.to_extxyz(tmp_path / "all.extxyz", status="converged")
    frames = read(tmp_path / "all.extxyz", ":")
    assert n == len(frames) == 5
    assert "forces" in frames[0].calc.results


def test_vasp_outcar_without_structure_is_still_recorded(tmp_path, porphine_fw):
    from openframecat.parsers import read_job

    jobs = make_plan([porphine_fw], metals=["Co"], reactions=["HER"])
    b = write_bundle(jobs[:1], tmp_path / "b")
    d = next((b / "jobs").iterdir())
    (d / "OUTCAR").write_text(
        " vasp.6.4.2 20Jul23\n"
        "  free  energy   TOTEN  =      -301.23456789 eV\n"
        "  energy  without entropy=     -301.20000000  energy(sigma->0) =     -301.21000000\n"
        " reached required accuracy - stopping structural energy minimisation\n"
        " General timing and accounting informations for this job:\n"
    )
    rec, atoms = read_job(d)
    assert rec.energy == -301.21 and rec.status == "converged" and rec.code == "vasp"
    assert atoms is None and rec.code_version == "vasp.6.4.2"
