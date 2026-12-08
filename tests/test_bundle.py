import json
import os
import subprocess

from ase.io import read

from openframecat.bundle import vacuum_axes, write_bundle
from openframecat.protocol import DEFAULT_PROTOCOL
from openframecat.sampling import make_plan


def _bundle(tmp_path, porphine_fw, metals=("Co",)):
    jobs = make_plan([porphine_fw], metals=list(metals), reactions=["HER"])
    return jobs, write_bundle(jobs, tmp_path / "bundle", report={"summary": {}})


def test_bundle_layout(tmp_path, porphine_fw):
    jobs, b = _bundle(tmp_path, porphine_fw)
    lines = (b / "joblist.txt").read_text().split()
    assert len(lines) == len(jobs)
    for d in lines:
        for f in ("POSCAR", "INCAR", "KPOINTS", "job.json"):
            assert (b / d / f).exists()
        assert not (b / d / "POTCAR").exists()
    assert json.loads((b / "protocol.json").read_text())["hash"] == DEFAULT_PROTOCOL.hash
    for s in ("run_one.sh", "submit_slurm.sh", "submit_pbs.sh", "status.sh"):
        assert os.access(b / "scripts" / s, os.X_OK)
        subprocess.run(["bash", "-n", str(b / "scripts" / s)], check=True)
    assert "OFC-PBEU-D3-v1" in (b / "README.md").read_text()


def test_site_job_inputs(tmp_path, porphine_fw):
    _, b = _bundle(tmp_path, porphine_fw)
    d = b / "jobs" / "porphine-box__site00-N4__Co__clean__S3"
    incar = (d / "INCAR").read_text()
    assert "NUPDOWN = 3" in incar and "LDAU = .TRUE." in incar and "ENCUT = 520.0" in incar
    assert (d / "KPOINTS").read_text().splitlines()[3] == "1 1 1"  # molecule in a box
    meta = json.loads((d / "job.json").read_text())
    poscar = read(d / "POSCAR")
    assert poscar[meta["metal_index_poscar"]].symbol == "Co"
    species = list(dict.fromkeys(poscar.get_chemical_symbols()))
    assert meta["potcars"] == species  # default PAW names equal the symbols here
    ldaul = [x for x in incar.splitlines() if x.startswith("LDAUL")][0].split("=")[1].split()
    assert ldaul[species.index("Co")] == "2"


def test_vacuum_detection():
    from ase.build import bulk, molecule

    m = molecule("H2O", vacuum=6.0)
    assert vacuum_axes(m) == [True, True, True]
    assert vacuum_axes(bulk("Cu", cubic=True).repeat(2)) == [False, False, False]


def _fake_env(tmp_path, reached=True):
    pp = tmp_path / "pp" / "potpaw_PBE"
    zval = {"C": 4, "N": 5, "H": 1, "Co": 9, "O": 6}
    for el, z in zval.items():
        (pp / el).mkdir(parents=True)
        (pp / el / "POTCAR").write_text(f"PAW_PBE {el}\n   POMASS = 1; ZVAL   =   {z}.000\nEND\n")
    vasp = tmp_path / "fake_vasp.sh"
    msg = " reached required accuracy - stopping structural energy minimisation" if reached else ""
    vasp.write_text(f"#!/bin/bash\necho ' vasp.6.4.2 fake' > OUTCAR\necho '{msg}' >> OUTCAR\n")
    vasp.chmod(0o755)
    env = dict(os.environ, VASP_PP_PATH=str(tmp_path / "pp"), VASP_CMD=str(vasp),
               MAX_RESTARTS="1")
    return env


def test_run_one_script(tmp_path, porphine_fw):
    _, b = _bundle(tmp_path, porphine_fw)
    job = "jobs/porphine-box__site00-N4__Co__clean__S3"
    r = subprocess.run([str(b / "scripts" / "run_one.sh"), job], env=_fake_env(tmp_path),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (b / job / "DONE").exists()
    assert (b / job / "POTCAR").read_text().count("PAW_PBE") == 4
    st = subprocess.run([str(b / "scripts" / "status.sh")], capture_output=True, text=True)
    assert "done 1 |" in st.stdout


def test_run_one_sets_nelect_for_charged_cells(tmp_path, porphine_fw):
    _, b = _bundle(tmp_path, porphine_fw)
    job = b / "jobs" / "porphine-box__site00-N4__Co__clean__S3"
    meta = json.loads((job / "job.json").read_text())
    meta["charge"] = 1
    (job / "job.json").write_text(json.dumps(meta))
    env = _fake_env(tmp_path, reached=False)
    r = subprocess.run([str(b / "scripts" / "run_one.sh"), "jobs/" + job.name], env=env,
                       capture_output=True, text=True)
    assert r.returncode == 1 and (job / "FAILED").exists()
    a = read(job / "POSCAR.orig")
    z = {"C": 4, "N": 5, "H": 1, "Co": 9}
    expected = sum(z[s] for s in a.get_chemical_symbols()) - 1
    assert f"NELECT = {expected}" in (job / "INCAR").read_text()


def test_atk_bundle_and_ingest(tmp_path):
    import json

    from openframecat.bundle import write_bundle
    from openframecat.parsers import read_job
    from openframecat.pilot import _porphine_framework
    from openframecat.protocol import ATK_PROTOCOL, engine_of
    from openframecat.sampling import make_plan

    assert engine_of(ATK_PROTOCOL) == "atk"
    fw = _porphine_framework(tmp_path / "s")
    jobs = [j for j in make_plan([fw], metals=["Co"], reactions=["HER"]) if j.kind == "site"][:1]
    out = write_bundle(jobs, tmp_path / "b", ATK_PROTOCOL)
    d = next((out / "jobs").iterdir())
    text = (d / "atk.py").read_text()
    assert "'hubbard': {'Co': 3.32}" in text
    assert "atkpython" in (out / "scripts" / "run_one.sh").read_text()
    assert "QuantumATK" in (out / "README.md").read_text()
    (d / "atk_result.json").write_text(json.dumps({
        "energy_ev": -500.0, "converged": True, "magnetization": 1.0,
        "magmoms": [0.0] * 36 + [1.0], "version": "X-2025.06"}))
    rec, _ = read_job(d)
    assert rec.code == "atk" and rec.status == "converged" and rec.energy == -500.0
    assert rec.protocol == "OFC-ATK-PBEU-D3-v1" and rec.magmom_metal == 1.0
