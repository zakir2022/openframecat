"""Sphinx configuration for the OpenFrameCat manual."""

import re
from pathlib import Path

_init = Path(__file__).resolve().parents[1] / "src" / "openframecat" / "__init__.py"

project = "OpenFrameCat"
author = "Zakir Ullah"
copyright = "2026, Zakir Ullah"
release = re.search(r'__version__ = "([^"]+)"', _init.read_text()).group(1)

extensions = [
    "myst_nb",
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
]
myst_enable_extensions = ["colon_fence", "dollarmath"]
nb_execution_mode = "cache"
nb_execution_timeout = 300
exclude_patterns = ["_build", "jupyter_execute", "**.ipynb_checkpoints"]
autodoc_member_order = "bysource"
autodoc_typehints = "description"

html_theme = "furo"
html_title = "OpenFrameCat manual"
nb_execution_in_temp = True
