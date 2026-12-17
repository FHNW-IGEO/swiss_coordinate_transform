"""
Tests for the bundled-grid height backend (``height_backend="grid"``).

The grid backend reads the official swisstopo CHGeo2004 ESRI ASCII grids
shipped in ``pyreframe/data/geoid/`` and must agree with the PROJ route
(CDN-downloaded TIFF grids) to within ~1 cm; observed differences are
sub-mm for LHN95 and a few mm for LN02 (PROJ's TIFF grids are resampled
from the same swisstopo data).
"""

import numpy as np
import pytest

from swiss_coordinate_transform.pyreframe import (
    AltimetricFrame,
    PlanimetricFrame,
    ReframeError,
    compute_reframe,
    geoid_undulation,
)
from swiss_coordinate_transform.pyreframe._geoid import (
    INTERPOLATION_METHODS,
    _load_grid,
    transform_height_grid,
)

PLA = PlanimetricFrame
ALT = AltimetricFrame

# Grid vs PROJ backend tolerance in metres
BACKEND_TOL = 0.01

# Test points spread over Switzerland (LV95 easting, northing, height)
POINTS = np.array(
    [
        [2_600_000.0, 1_200_000.0, 555.0],  # Bern
        [2_683_000.0, 1_248_000.0, 408.0],  # Zurich
        [2_500_000.0, 1_118_000.0, 375.0],  # Geneva
        [2_721_000.0, 1_078_000.0, 300.0],  # Lugano
        [2_790_000.0, 1_190_000.0, 1200.0],  # Grisons
    ]
)

HEIGHT_CASES = [
    (ALT.LN02, ALT.LHN95),
    (ALT.LHN95, ALT.LN02),
    (ALT.LN02, ALT.Ellipsoid),
    (ALT.LHN95, ALT.Ellipsoid),
    (ALT.Ellipsoid, ALT.LN02),
    (ALT.Ellipsoid, ALT.LHN95),
]


class TestGridLoading:
    def test_all_four_grids_load(self):
        """Every bundled grid parses with plausible extents."""
        for horizontal, alt in [
            ("LV95", ALT.LHN95),
            ("LV95", ALT.LN02),
            ("ETRS89", ALT.LHN95),
            ("ETRS89", ALT.LN02),
        ]:
            grid = _load_grid(horizontal, alt)
            assert grid.data.ndim == 2
            assert np.isfinite(grid.data).any()

    def test_lv95_grid_registration(self):
        """LV95 grid cell centres sit on round kilometre coordinates."""
        grid = _load_grid("LV95", ALT.LHN95)
        assert grid.x0 == pytest.approx(2_480_000.0, abs=1e-9)
        assert grid.y0 == pytest.approx(1_060_000.0, abs=1e-9)
        assert grid.cellsize == pytest.approx(1000.0, abs=1e-9)


class TestGeoidUndulation:
    def test_lv95_undulation_range(self):
        """CHGeo2004 undulation vs Bessel 1841 is within about ±5 m over CH."""
        n = geoid_undulation(POINTS[:, 0], POINTS[:, 1], ALT.LHN95)
        assert np.all(np.isfinite(n))
        assert np.all((n > -5.0) & (n < 5.0))

    def test_etrs_undulation_range(self):
        """CHGeo2004 undulation vs GRS80 is roughly +46…+55 m over CH."""
        n = geoid_undulation([7.44, 8.54], [46.95, 47.38], ALT.LHN95, "ETRS89")
        assert np.all((n > 45.0) & (n < 56.0))

    def test_outside_grid_is_nan(self):
        n = geoid_undulation(2_000_000.0, 900_000.0, ALT.LN02)
        assert np.isnan(n)

    def test_unsupported_frame_raises(self):
        with pytest.raises(ReframeError):
            geoid_undulation(2_600_000.0, 1_200_000.0, ALT.Ellipsoid)


class TestInterpolationMethods:
    def test_all_methods_identical_at_nodes(self):
        """Every interpolation method reproduces grid node values exactly."""
        grid = _load_grid("LV95", ALT.LHN95)
        # cell centres at round kilometres
        e = np.array([2_600_000.0, 2_683_000.0, 2_721_000.0])
        n = np.array([1_200_000.0, 1_248_000.0, 1_078_000.0])
        ref = geoid_undulation(e, n, ALT.LHN95, method="bilinear")
        for m in INTERPOLATION_METHODS:
            np.testing.assert_allclose(
                geoid_undulation(e, n, ALT.LHN95, method=m), ref,
                rtol=0, atol=1e-9,
            )

    def test_methods_differ_subMM_within_cell(self):
        """Within a cell the methods differ, but only at sub-mm level."""
        e = 2_600_500.0
        n = 1_200_000.0
        vals = [
            float(geoid_undulation(e, n, ALT.LHN95, method=m))
            for m in INTERPOLATION_METHODS
        ]
        assert max(vals) - min(vals) > 0.0
        assert max(vals) - min(vals) < 0.002  # < 2 mm

    def test_invalid_method_raises(self):
        with pytest.raises(ReframeError):
            geoid_undulation(2_600_000.0, 1_200_000.0, ALT.LHN95, method="nearest")

    @pytest.mark.parametrize("method", INTERPOLATION_METHODS)
    def test_non_finite_coordinates_give_nan(self, method):
        """NaN / inf positions yield NaN heights (no IndexError, no cast warning)
        while the finite points of the same batch are unaffected."""
        import warnings

        pts = np.array([
            [np.nan, 1_200_000.0, 500.0],
            [2_600_000.0, np.inf, 500.0],
            [2_600_000.0, 1_200_000.0, 500.0],
        ])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            out, _ = compute_reframe(pts, PLA.LV95, PLA.LV95, ALT.LHN95, ALT.Ellipsoid,
                                     grid_interpolation=method)
        assert np.isnan(out[:2, 2]).all()
        ref, _ = compute_reframe(pts[2], PLA.LV95, PLA.LV95, ALT.LHN95, ALT.Ellipsoid,
                                 grid_interpolation=method)
        assert out[2, 2] == ref[2]

    def test_compute_reframe_accepts_grid_interpolation(self):
        for m in INTERPOLATION_METHODS:
            pts, _ = compute_reframe(
                POINTS[0], PLA.LV95, PLA.LV95, ALT.LN02, ALT.LHN95,
                height_backend="grid", grid_interpolation=m,
            )
            assert np.isfinite(pts[2])


class TestGridBackendVsProj:
    @pytest.mark.parametrize("alt_in,alt_out", HEIGHT_CASES)
    def test_matches_proj_backend(self, alt_in, alt_out):
        """The combined LN02 grid agrees with the PROJ route for all height paths.

        Both use 2D grids of the same swisstopo data (PROJ's TIFF grids are
        resampled from them). The default ``ln02_method="htrans"`` is height
        dependent and is checked against REFRAME in test_htrans.py instead.
        """
        pts_proj, _ = compute_reframe(
            POINTS, PLA.LV95, PLA.LV95, alt_in, alt_out, height_backend="proj"
        )
        pts_grid, _ = compute_reframe(
            POINTS, PLA.LV95, PLA.LV95, alt_in, alt_out, height_backend="grid",
            ln02_method="combined",
        )
        np.testing.assert_allclose(pts_grid[:, :2], pts_proj[:, :2],
                                   rtol=0, atol=1e-9)
        assert np.max(np.abs(pts_grid[:, 2] - pts_proj[:, 2])) < BACKEND_TOL

    def test_roundtrip_ln02_lhn95(self):
        """LN02 → LHN95 → LN02 with the grid backend closes to < 0.1 mm."""
        e, n, h = POINTS[:, 0], POINTS[:, 1], POINTS[:, 2]
        h_fwd = transform_height_grid(e, n, h, PLA.LV95, ALT.LN02, ALT.LHN95)
        h_back = transform_height_grid(e, n, h_fwd, PLA.LV95, ALT.LHN95, ALT.LN02)
        np.testing.assert_allclose(h_back, h, rtol=0, atol=1e-4)

    def test_lv03_input_frame(self):
        """Grid backend works with LV03 coordinates (constant-shift lookup)."""
        pts_lv03 = POINTS - [2_000_000.0, 1_000_000.0, 0.0]
        pts_grid, _ = compute_reframe(
            pts_lv03,
            PLA.LV03_Military,
            PLA.LV03_Military,
            ALT.LN02,
            ALT.LHN95,
            height_backend="grid",
        )
        pts_ref, _ = compute_reframe(
            POINTS, PLA.LV95, PLA.LV95, ALT.LN02, ALT.LHN95, height_backend="grid"
        )
        np.testing.assert_allclose(pts_grid[:, 2], pts_ref[:, 2],
                                   rtol=0, atol=1e-4)

    def test_invalid_backend_raises(self):
        with pytest.raises(ValueError):
            compute_reframe(
                POINTS[0], PLA.LV95, PLA.LV95, ALT.LN02, ALT.LHN95,
                height_backend="bogus",
            )

    def test_outside_grid_gives_nan_height(self):
        """Height becomes NaN outside the geoid grid; planimetry unaffected."""
        pts, _ = compute_reframe(
            [2_000_000.0, 900_000.0, 100.0],
            PLA.LV95,
            PLA.LV95,
            ALT.LN02,
            ALT.LHN95,
            height_backend="grid",
        )
        assert np.isnan(pts[2])


LV03_FRAMES = [PLA.LV03_Military, PLA.LV03_Civil]


def _points_in(pla):
    """POINTS (LV95) in another planimetric frame via FINELTRA; heights unchanged."""
    return compute_reframe(POINTS, PLA.LV95, pla, ALT.LHN95, ALT.LHN95)[0]


class TestLV03Frames:
    @pytest.mark.parametrize("pla", LV03_FRAMES, ids=lambda p: p.name)
    @pytest.mark.parametrize("alt_in,alt_out", HEIGHT_CASES)
    def test_grid_heights_match_lv95(self, pla, alt_in, alt_out):
        """The same points give the same heights in LV03 (military or civil) as in
        LV95: all grids are looked up at the LV03 position either way."""
        h_lv03 = compute_reframe(_points_in(pla), pla, pla, alt_in, alt_out)[0][:, 2]
        h_lv95 = compute_reframe(POINTS, PLA.LV95, PLA.LV95, alt_in, alt_out)[0][:, 2]
        np.testing.assert_allclose(h_lv03, h_lv95, rtol=0, atol=1e-9)

    @pytest.mark.parametrize("pla", LV03_FRAMES, ids=lambda p: p.name)
    @pytest.mark.parametrize("alt_in,alt_out", HEIGHT_CASES)
    def test_proj_backend(self, pla, alt_in, alt_out):
        """height_backend="proj" with LV03 input, including the Ellipsoid routes
        (which convert to LV95 internally for the Helmert step), agrees with the
        2D grids of the grid backend."""
        pts = _points_in(pla)
        h_proj = compute_reframe(pts, pla, pla, alt_in, alt_out, height_backend="proj")[0][:, 2]
        h_grid = compute_reframe(pts, pla, pla, alt_in, alt_out, ln02_method="combined")[0][:, 2]
        assert np.max(np.abs(h_proj - h_grid)) < BACKEND_TOL


class TestMissingProjGrids:
    def test_proj_backend_raises_without_grids(self, tmp_path):
        """With no PROJ grids and no network, the proj backends must raise
        ReframeError instead of silently returning unchanged heights or a
        ballpark (constant-shift) planimetry, while the grid backend keeps
        working."""
        import subprocess
        import sys
        from pathlib import Path

        repo_src = Path(__file__).resolve().parents[1] / "src"
        code = f"""
import os
os.environ['PROJ_USER_WRITABLE_DIRECTORY'] = r'{tmp_path}'
os.environ['PROJ_NETWORK'] = 'OFF'
import sys
sys.path.insert(0, r'{repo_src}')
import warnings
warnings.simplefilter('ignore')
from swiss_coordinate_transform.pyreframe import (
    compute_reframe, PlanimetricFrame, AltimetricFrame, ReframeError)
for alt_out in (AltimetricFrame.LHN95, AltimetricFrame.Ellipsoid):
    try:
        compute_reframe([2600000.0, 1200000.0, 555.0], PlanimetricFrame.LV95,
                        PlanimetricFrame.LV95, AltimetricFrame.LN02,
                        alt_out, height_backend='proj')
        print('NO_ERROR', alt_out.name)
    except ReframeError:
        print('RAISED', alt_out.name)
try:
    compute_reframe([601000.0, 197500.0, 555.0], PlanimetricFrame.LV03_Military,
                    PlanimetricFrame.LV95, AltimetricFrame.LN02,
                    AltimetricFrame.LN02, planimetry_backend='proj')
    print('NO_ERROR planimetry')
except ReframeError:
    print('RAISED planimetry')
pts, _ = compute_reframe([2600000.0, 1200000.0, 555.0], PlanimetricFrame.LV95,
                         PlanimetricFrame.LV95, AltimetricFrame.LN02,
                         AltimetricFrame.LHN95, height_backend='grid')
print('GRID_OK', abs(pts[2] - 554.959) < 0.01)
"""
        result = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True
        )
        assert "RAISED LHN95" in result.stdout, result.stdout + result.stderr
        assert "RAISED Ellipsoid" in result.stdout, result.stdout + result.stderr
        assert "RAISED planimetry" in result.stdout, result.stdout + result.stderr
        assert "GRID_OK True" in result.stdout, result.stdout + result.stderr


class TestEtrsGridConsistency:
    def test_etrs_grid_matches_helmert_route(self):
        """ETRS89 undulation equals h_GRS80 − H from the Bessel grid + Helmert."""
        from swiss_coordinate_transform.pyreframe._transformers import (
            gpsref_transformer,
        )

        e, n, h = POINTS[:, 0], POINTS[:, 1], POINTS[:, 2]
        for alt in (ALT.LHN95, ALT.LN02):
            # the ETRS89 grids are the 2D (combined) surfaces
            h_bessel = transform_height_grid(e, n, h, PLA.LV95, alt, ALT.Ellipsoid,
                                             ln02_method="combined")
            lon, lat, h_grs80 = gpsref_transformer(
                from_lv95=True, geographic=True
            ).transform(e, n, h_bessel)
            n_etrs = geoid_undulation(lon, lat, alt, "ETRS89")
            np.testing.assert_allclose(
                np.asarray(h_grs80) - h, n_etrs, rtol=0, atol=BACKEND_TOL
            )
