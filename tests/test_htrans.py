"""
Tests for the height-dependent HTRANS model (``ln02_method="htrans"``, default).
"""

import numpy as np
import pytest

from swiss_coordinate_transform.pyreframe import (
    AltimetricFrame as A,
    PlanimetricFrame as P,
    compute_reframe,
)
from swiss_coordinate_transform.pyreframe._geoid import _load_htrans, htrans_coefficients

MM = 1e-3

# LV95 points with heights; REFRAME ln02tolhn95 result from the REST service (2026-12)
REFRAME_LN02_TO_LHN95 = [
    # Grisons, 1300 m below the terrain: the combined 2D grid is 25 cm off here
    (2_790_000.0, 1_190_000.0, 1200.0, 1200.1398950629082),
]

POINTS = np.array(
    [
        [2_600_000.0, 1_200_000.0, 555.0],
        [2_683_000.0, 1_248_000.0, 408.0],
        [2_500_000.0, 1_118_000.0, 375.0],
        [2_721_000.0, 1_078_000.0, 300.0],
        [2_790_000.0, 1_190_000.0, 3200.0],
    ]
)


def _h(points, alt_in, alt_out, pla=P.LV95, **kw):
    return compute_reframe(points, pla, pla, alt_in, alt_out, **kw)[0][:, 2]


def test_grids():
    a, b = _load_htrans()
    assert a.data.shape == b.data.shape == (279, 407)
    assert np.isfinite(a.data).all() and np.isfinite(b.data).all()
    assert (a.x0, a.y0, a.cellsize) == (2_461_000.0, 1_043_000.0, 1_000.0)
    # plausible magnitudes: |a| < 0.3 m, b between -0.2 and +0.3 mm/m
    assert np.abs(a.data).max() < 0.3
    assert -0.2e-3 < b.data.min() and b.data.max() < 0.3e-3


@pytest.mark.parametrize("e,n,h,ref", REFRAME_LN02_TO_LHN95)
def test_reframe_value(e, n, h, ref):
    out = _h([[e, n, h]], A.LN02, A.LHN95)[0]
    assert abs(out - ref) < 0.001 * MM


def test_linear_in_height():
    """D(H) = a + b * H exactly."""
    d = [_h(np.column_stack([POINTS[:, :2], np.full(len(POINTS), z)]), A.LN02, A.LHN95) - z
         for z in (0.0, 1000.0, 2000.0)]  # fmt: skip
    np.testing.assert_allclose(d[2] - d[1], d[1] - d[0], rtol=0, atol=1e-12)


def test_round_trip_reframe_vs_exact():
    lhn95 = _h(POINTS, A.LN02, A.LHN95)
    back_reframe = _h(np.column_stack([POINTS[:, :2], lhn95]), A.LHN95, A.LN02)
    back_exact = _h(np.column_stack([POINTS[:, :2], lhn95]), A.LHN95, A.LN02, ln02_inverse="exact")
    np.testing.assert_allclose(back_exact, POINTS[:, 2], rtol=0, atol=1e-9)
    # REFRAME's formula: round-trip error b * D, sub-millimetre but not zero
    err = np.abs(back_reframe - POINTS[:, 2])
    assert err.max() < 0.5 * MM and err.max() > 1e-6 * MM


def test_round_trip_via_ellipsoid_exact():
    bessel = _h(POINTS, A.LN02, A.Ellipsoid)
    back = _h(np.column_stack([POINTS[:, :2], bessel]), A.Ellipsoid, A.LN02, ln02_inverse="exact")
    np.testing.assert_allclose(back, POINTS[:, 2], rtol=0, atol=1e-9)


def test_reframe_inverse_formula():
    """LHN95 -> LN02 evaluates the correction at the LHN95 height (REFRAME)."""
    lhn95 = POINTS[:, 2]
    ln02 = _h(POINTS, A.LHN95, A.LN02)
    fwd = _h(POINTS, A.LN02, A.LHN95)  # D evaluated at the same height value
    np.testing.assert_allclose(lhn95 - ln02, fwd - lhn95, rtol=0, atol=1e-12)


def test_lv03_input_same_lookup():
    lv03, _ = compute_reframe(POINTS, P.LV95, P.LV03_Military, A.LN02, A.LN02)
    from_lv95 = _h(POINTS, A.LN02, A.LHN95)
    from_lv03 = _h(lv03, A.LN02, A.LHN95, pla=P.LV03_Military)
    np.testing.assert_allclose(from_lv03, from_lv95, rtol=0, atol=1e-6 * MM)


def test_extent():
    """HTRANS is defined in the open TLM perimeter, beyond the geoid grids."""
    beyond_geoid = [[2_470_300.0, 1_115_400.0, 500.0]]
    assert np.isfinite(_h(beyond_geoid, A.LN02, A.LHN95)).all()
    assert np.isnan(_h(beyond_geoid, A.LN02, A.Ellipsoid)).all()  # geoid grid ends at 2 480 000
    outside = [[2_459_000.0, 1_115_400.0, 500.0]]
    assert np.isnan(_h(outside, A.LN02, A.LHN95)).all()
    a, b = htrans_coefficients(np.array([2_460_000.0]), np.array([1_200_000.0]))
    assert np.isnan(a).all() and np.isnan(b).all()  # boundary excluded, as in REFRAME


def test_combined_option_differs_away_from_terrain():
    point = [[2_790_000.0, 1_190_000.0, 1200.0]]
    htrans = _h(point, A.LN02, A.LHN95)[0]
    combined = _h(point, A.LN02, A.LHN95, ln02_method="combined")[0]
    assert 0.2 < combined - htrans < 0.3


@pytest.mark.parametrize("kw", [{"ln02_method": "grid"}, {"ln02_inverse": "approx"}])
def test_invalid_options(kw):
    with pytest.raises(ValueError):
        compute_reframe(POINTS[0], P.LV95, P.LV95, A.LN02, A.LHN95, **kw)
