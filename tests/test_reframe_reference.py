"""
Regression test against stored swisstopo REFRAME reference values.

The reference data (``validation/data/reframe_reference_n600_seed42.csv``) were
collected from the REFRAME REST service with
``validation/reframe_validation.py --collect`` for 600 random points on Swiss
territory at terrain height. The test runs offline: it recomputes every
transformation with the package and checks the residuals against the accuracy
bounds stated in the documentation (``docs/validation.rst``).

The bounds are deliberately expressed as both a typical value (RMS or a
percentile) and a maximum, so that a systematic degradation is caught even if
the maximum stays within bounds.
"""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "validation" / "data" / "reframe_reference_n600_seed42.csv"

pytestmark = pytest.mark.skipif(not DATA.exists(), reason="REFRAME reference data not available")

MM = 1e-3


@pytest.fixture(scope="module")
def residuals():
    sys.path.insert(0, str(ROOT / "validation"))
    try:
        import reframe_validation as rv
    finally:
        sys.path.pop(0)
    ref = rv.load_reference(DATA)
    return rv.compute_residuals(ref, height_backend="grid")


def _rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


@pytest.mark.parametrize("key", ["plan", "plan_inv"])
def test_planimetry_fineltra(residuals, key):
    """Default backend: FINELTRA on the bundled CHENyx06 mesh reproduces REFRAME."""
    assert residuals[key].max() < 0.001 * MM


@pytest.mark.parametrize("key", ["plan_proj", "plan_proj_inv"])
def test_planimetry_proj_grid(residuals, key):
    """Optional PROJ backend: CHENyx06 NTv2 grid (bilinear) vs. FINELTRA triangulation."""
    d = residuals[key]
    assert np.median(d) < 1 * MM
    assert np.percentile(d, 95) < 15 * MM
    assert d.max() < 60 * MM


def test_planimetry_fineltra_cities():
    """FINELTRA at the 30 largest Swiss cities (separate REFRAME reference set)."""
    path = ROOT / "validation" / "data" / "reframe_reference_cities30.csv"
    if not path.exists():
        pytest.skip("city reference data not available")
    from swiss_coordinate_transform.pyreframe import AltimetricFrame as A, PlanimetricFrame as P, compute_reframe

    sys.path.insert(0, str(ROOT / "validation"))
    try:
        import reframe_validation as rv
    finally:
        sys.path.pop(0)
    ref = rv.load_reference(path)
    pts = np.column_stack([ref["E"], ref["N"], ref["H"]])
    lv03, _ = compute_reframe(pts, P.LV95, P.LV03_Military, A.LHN95, A.LHN95)
    assert np.abs(lv03[:, 0] - ref["lv03_E"]).max() < 0.001 * MM
    assert np.abs(lv03[:, 1] - ref["lv03_N"]).max() < 0.001 * MM


@pytest.mark.parametrize("key", ["ln02", "ln02_inv", "ln02_bessel"])
def test_ln02_at_terrain_height(residuals, key):
    """2D CHGeo2004+HTRANS grid vs. height-dependent HTRANS (terrain height)."""
    d = np.abs(residuals[key])
    assert _rms(d) < 15 * MM
    assert d.max() < 70 * MM


@pytest.mark.parametrize("key", ["lhn95_bessel", "bessel_lhn95"])
def test_geoid_lhn95_bessel(residuals, key):
    """Pure CHGeo2004 geoid grid, biquadratic interpolation as in REFRAME.

    Residuals stem from REFRAME's grid lookup at LV03 instead of LV95
    coordinates (see docs/validation.rst); isolated ~1 mm jumps occur where
    the two lookups straddle a cell midline.
    """
    d = np.abs(residuals[key])
    assert np.percentile(d, 99) < 0.3 * MM
    assert d.max() < 2 * MM


def test_gpsref_forward(residuals):
    """LV95 + Bessel height -> ETRS89: exact Helmert translation."""
    for key in ("gpsref_E", "gpsref_N", "gpsref_h"):
        assert np.abs(residuals[key]).max() < 0.05 * MM


def test_gpsref_inverse(residuals):
    assert residuals["gpsref_inv"].max() < 0.05 * MM
