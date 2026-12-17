"""
Tests for the FINELTRA planimetry backend (bundled CHENyx06 triangle mesh).
"""

import numpy as np
import pytest

from swiss_coordinate_transform.pyreframe import (
    AltimetricFrame as A,
    PlanimetricFrame as P,
    compute_reframe,
)
from swiss_coordinate_transform.pyreframe._fineltra import _load, lv03_to_lv95, lv95_to_lv03

MM = 1e-3


def _plan(points, pla_in, pla_out, **kw):
    pts = np.column_stack([np.asarray(points, float), np.zeros(len(points))])
    out, inside = compute_reframe(pts, pla_in, pla_out, A.LHN95, A.LHN95, **kw)
    return out[:, :2], inside


@pytest.fixture(scope="module")
def mesh():
    return _load()


def test_mesh_content(mesh):
    assert mesh["lv03"].shape == mesh["lv95"].shape == (5944, 2)
    assert mesh["triangles"].shape == (11882, 3)
    assert mesh["triangles"].min() == 0 and mesh["triangles"].max() == 5943


def test_vertices_exact(mesh):
    """Vertices map exactly onto their counterparts in both directions."""
    e95, n95, found = lv03_to_lv95(mesh["lv03"][:, 0], mesh["lv03"][:, 1])
    assert found.all()
    np.testing.assert_allclose(np.column_stack([e95, n95]), mesh["lv95"], rtol=0, atol=1e-6 * MM)
    e03, n03, found = lv95_to_lv03(mesh["lv95"][:, 0], mesh["lv95"][:, 1])
    assert found.all()
    np.testing.assert_allclose(np.column_stack([e03, n03]), mesh["lv03"], rtol=0, atol=1e-6 * MM)


def test_round_trip():
    rng = np.random.default_rng(0)
    p = np.column_stack([rng.uniform(2_460_000, 2_868_000, 20_000), rng.uniform(1_042_000, 1_322_000, 20_000)])
    lv03, inside = _plan(p, P.LV95, P.LV03_Military)
    assert inside.all()
    back, _ = _plan(lv03, P.LV03_Military, P.LV95)
    np.testing.assert_allclose(back, p, rtol=0, atol=1e-5 * MM)


def test_continuous_across_triangle_edges(mesh):
    """Midpoints of edges get the same result whichever triangle contains them."""
    tri = mesh["triangles"][:500]
    mid03 = 0.5 * (mesh["lv03"][tri[:, 0]] + mesh["lv03"][tri[:, 1]])
    mid95 = 0.5 * (mesh["lv95"][tri[:, 0]] + mesh["lv95"][tri[:, 1]])
    out, _ = _plan(mid03, P.LV03_Military, P.LV95)
    np.testing.assert_allclose(out, mid95, rtol=0, atol=1e-6 * MM)


def test_bern_origin():
    """Projection origin is a mesh vertex with zero distortion; a vertex 6 cm away is not."""
    out, _ = _plan([[2_600_000.0, 1_200_000.0], [2_600_000.123, 1_200_000.116]], P.LV95, P.LV03_Military)
    np.testing.assert_allclose(out[0], [600_000.0, 200_000.0], rtol=0, atol=1e-6 * MM)
    np.testing.assert_allclose(out[1], [600_000.04, 200_000.05], rtol=0, atol=1e-3 * MM)


@pytest.mark.parametrize(
    "lv03",
    [[460_000.0, 42_000.0], [868_000.0, 322_000.0], [460_000.0, 200_000.0], [700_000.0, 322_000.0]],
)
def test_perimeter_boundary(lv03):
    """Points on the boundary of the TLM box are located in the mesh."""
    e95, n95, found = lv03_to_lv95([lv03[0]], [lv03[1]])
    assert found.all() and np.isfinite(e95).all() and np.isfinite(n95).all()


def test_outside_constant_shift():
    out, inside = _plan([[2_900_000.0, 1_100_000.0], [2_400_000.0, 1_100_000.0]], P.LV95, P.LV03_Military)
    assert not inside.any()
    np.testing.assert_allclose(out, [[900_000.0, 100_000.0], [400_000.0, 100_000.0]], rtol=0, atol=1e-9)


def test_civil_frame():
    p = [[2_683_000.0, 1_248_000.0], [2_500_000.0, 1_120_000.0]]
    mil, _ = _plan(p, P.LV95, P.LV03_Military)
    civ, _ = _plan(p, P.LV95, P.LV03_Civil)
    np.testing.assert_allclose(civ, mil - [600_000.0, 200_000.0], rtol=0, atol=1e-9)
    back, _ = _plan(civ, P.LV03_Civil, P.LV95)
    np.testing.assert_allclose(back, p, rtol=0, atol=1e-5 * MM)
    m2c, _ = _plan(mil, P.LV03_Military, P.LV03_Civil)
    np.testing.assert_allclose(m2c, civ, rtol=0, atol=1e-9)


def test_single_point_and_empty():
    out, inside = compute_reframe([2_600_000.0, 1_200_000.0, 500.0], P.LV95, P.LV03_Military, A.LHN95, A.LHN95)
    assert out.shape == (3,) and inside is True
    e, n, found = lv03_to_lv95(np.array([]), np.array([]))
    assert e.size == n.size == found.size == 0


def test_nan_input():
    e, n, found = lv03_to_lv95([np.nan, 600_000.0], [200_000.0, np.nan])
    assert not found.any() and np.isnan(e).all() and np.isnan(n).all()


@pytest.mark.parametrize("pla_out", [P.LV03_Military, P.LV03_Civil])
def test_nan_rows_in_compute_reframe(pla_out):
    """Non-finite rows are flagged outside the perimeter, stay NaN where their
    input was NaN and do not affect the other rows; no warnings."""
    import warnings

    pts = np.array([
        [np.nan, 1_200_000.0, 500.0],
        [2_600_000.0, np.nan, 500.0],
        [2_600_000.0, 1_200_000.0, np.nan],
        [2_683_000.0, 1_248_000.0, 408.0],
    ])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out, inside = compute_reframe(pts, P.LV95, pla_out, A.LN02, A.LHN95)
    assert list(inside) == [False, False, True, True]
    assert np.isnan(out[0, 0]) and np.isnan(out[1, 1])
    assert np.isnan(out[:3, 2]).all()  # no height without a position or input height
    ref, _ = compute_reframe(pts[3], P.LV95, pla_out, A.LN02, A.LHN95)
    np.testing.assert_array_equal(out[3], ref)
    # a NaN height leaves the planimetry of its row intact
    plan_only, _ = compute_reframe([2_600_000.0, 1_200_000.0, 0.0], P.LV95, pla_out, A.LN02, A.LN02)
    np.testing.assert_array_equal(out[2, :2], plan_only[:2])


def test_proj_backend_close_to_fineltra():
    p = [[2_683_000.0, 1_248_000.0], [2_600_500.0, 1_199_500.0]]
    fin, _ = _plan(p, P.LV95, P.LV03_Military)
    proj, _ = _plan(p, P.LV95, P.LV03_Military, planimetry_backend="proj")
    assert np.abs(fin - proj).max() < 50 * MM


def test_invalid_planimetry_backend():
    with pytest.raises(ValueError):
        compute_reframe([2_600_000.0, 1_200_000.0, 0.0], P.LV95, P.LV03_Military, A.LHN95, A.LHN95,
                        planimetry_backend="grid")  # fmt: skip
