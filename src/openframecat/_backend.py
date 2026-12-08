"""Every import from the shared core (reticore) goes through here.

reticore holds the generic parts (site finding, metalation, DFT input writers
and parsers, reaction pathways, computational hydrogen electrode);
:mod:`openframecat._models` builds the site models on top of it. If reticore
moves things around, only this file changes.
"""

from __future__ import annotations

from reticore.calc import kpoint_grid, read_atk, read_vasp, write_atk, write_vasp  # noqa: F401
from reticore.che import (  # noqa: F401
    free_energy_diagram,
    hydrogen_binding_free_energy,
    limiting_potential,
)
from reticore.reactions import PATHWAYS, get_pathway  # noqa: F401

from ._models import build_models, read_framework  # noqa: F401


def software_versions() -> dict[str, str]:
    import ase
    import reticore

    from . import __version__

    return {"openframecat": __version__,
            "reticore": reticore.__version__, "ase": ase.__version__}
