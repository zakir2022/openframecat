"""Sphinx configuration for the OpenFrameCat manual."""

project = "OpenFrameCat"
author = "Zakir Ullah"
copyright = "2026, Zakir Ullah"
release = "0.1.0.dev0"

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
