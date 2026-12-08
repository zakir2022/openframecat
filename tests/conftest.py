from pathlib import Path

import pytest

from openframecat.demo import make_demo_db, porphine
from openframecat.sampling import Framework


@pytest.fixture
def porphine_fw(tmp_path) -> Framework:
    from ase.io import write

    p = tmp_path / "porphine.cif"
    write(p, porphine())
    return Framework("porphine-box", str(p), source="test")


@pytest.fixture(scope="session")
def demo_db(tmp_path_factory):
    return make_demo_db(Path(tmp_path_factory.mktemp("demo")) / "demo.db")
