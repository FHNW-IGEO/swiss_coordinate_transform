"""Sphinx configuration for the swiss_coordinate_transform documentation."""

from __future__ import annotations

import os
import sys

# -- Path setup --------------------------------------------------------------
# Make the package importable for autodoc when building from a source checkout
# (Read the Docs installs the package via pip, but this keeps local builds
# working without an editable install).
sys.path.insert(0, os.path.abspath("../src"))

# -- Project information -----------------------------------------------------
project = "swiss_coordinate_transform"
author = "Jonas Meyer, FHNW"
# Same holder as in LICENSE; the authors are named in pyproject.toml.
copyright = (
    "2026, FHNW University of Applied Sciences and Arts Northwestern "
    "Switzerland, Institute of Geomatics"
)

# Pull the version from the installed/importable package when possible.
try:
    from swiss_coordinate_transform import __version__ as _version

    release = _version
except Exception:  # pragma: no cover - fallback for partial environments
    release = "1.0.0"

version = ".".join(release.split(".")[:2])

# -- General configuration ---------------------------------------------------
extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "sphinx.ext.todo",
    "sphinx.ext.mathjax",
    "myst_parser",
    "sphinxcontrib.bibtex",
]

# -- Bibliography (sphinxcontrib-bibtex) -------------------------------------
bibtex_bibfiles = ["references.bib"]
bibtex_default_style = "plain"
bibtex_reference_style = "author_year"

# -- Figures -----------------------------------------------------------------
numfig = True
numfig_format = {"figure": "Fig. %s", "table": "Table %s"}

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

# Allow both reStructuredText and Markdown source files.
source_suffix = {
    ".rst": "restructuredtext",
    ".md": "markdown",
}

# -- Autodoc / autosummary ---------------------------------------------------
autosummary_generate = True
autodoc_member_order = "bysource"
autodoc_typehints = "description"
# Members are requested explicitly per directive in the api/*.rst files so that
# the enum classes (whose members are already described in their ``Attributes``
# docstring section) are not documented twice.
autodoc_default_options = {
    "show-inheritance": True,
}

# Mock heavy/optional imports so the docs can build even if the runtime
# dependencies are not installed in the build environment.
autodoc_mock_imports = []

# -- Napoleon (NumPy-style docstrings) ---------------------------------------
napoleon_google_docstring = False
napoleon_numpy_docstring = True
napoleon_include_init_with_doc = False
napoleon_use_param = True
napoleon_use_rtype = True
napoleon_preprocess_types = True
# Resolve short type names in NumPy-style "Parameters"/"Returns" sections.
_PYREFRAME = "swiss_coordinate_transform.pyreframe"
napoleon_type_aliases = {
    "pyproj.Transformer": "~pyproj.transformer.Transformer",
    "PlanimetricFrame": f"~{_PYREFRAME}.PlanimetricFrame",
    "AltimetricFrame": f"~{_PYREFRAME}.AltimetricFrame",
    "ProjectionChange": f"~{_PYREFRAME}.ProjectionChange",
    "ReframeError": f"~{_PYREFRAME}.ReframeError",
}

# -- Intersphinx -------------------------------------------------------------
intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "numpy": ("https://numpy.org/doc/stable/", None),
    "pyproj": ("https://pyproj4.github.io/pyproj/stable/", None),
}

# -- todo extension ----------------------------------------------------------
todo_include_todos = False

# -- HTML output -------------------------------------------------------------
html_theme = "sphinx_book_theme"
html_static_path = ["_static"]
html_css_files = ["custom.css"]
html_title = f"{project} {release}"
html_theme_options = {
    "repository_url": "https://github.com/FHNW-IGEO/swiss_coordinate_transform",
    "use_repository_button": True,
    "use_issues_button": True,
    "use_download_button": True,
    "show_toc_level": 2,
    "navigation_with_keys": False,
    "home_page_in_toc": True,
}

# -- LaTeX / PDF output (Read the Docs "formats: pdf") ------------------------
# XeLaTeX handles the Unicode used throughout the docs (↔, ≈, ′, ″, box drawing
# in code blocks), which pdflatex cannot typeset.
latex_engine = "xelatex"

# -- MyST --------------------------------------------------------------------
myst_enable_extensions = [
    "colon_fence",
    "deflist",
]
myst_heading_anchors = 3
