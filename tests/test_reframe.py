"""
Tests for compute_reframe using golden values from the developer manual §6.4
and the swisstopo REST API.

Planimetry uses the default FINELTRA backend, which reproduces REFRAME
exactly; the tolerances below reflect the precision of the published golden
values. The systematic, territory-wide comparison with REFRAME — including the
optional NTv2 grid backend (differences up to ~21 cm) and LN02 heights (up to
~5.5 cm) — is covered by ``test_reframe_reference.py`` and documented in
``docs/validation.rst``.
"""

import numpy as np
import pytest

from swiss_coordinate_transform.pyreframe import (
    AltimetricFrame,
    PlanimetricFrame,
    ProjectionChange,
    ReframeError,
    compute_gpsref,
    compute_reframe,
    geoid_undulation,
    projected_to_global,
    global_to_projected,
)

PLA = PlanimetricFrame
ALT = AltimetricFrame

# Tolerance in metres
PLA_TOL = 0.02
H_TOL = 0.02


class TestPlanimetry:
    def test_lv03_military_to_lv95(self):
        """Manual §6.4 golden value: 601000/197500 → 2601000.030/1197500.037"""
        pts_out, inside = compute_reframe(
            [601000.0, 197500.0, 555.0],
            PLA.LV03_Military,
            PLA.LV95,
            ALT.LN02,
            ALT.LN02,
        )
        e, n, h = pts_out
        assert abs(e - 2_601_000.030) < PLA_TOL
        assert abs(n - 1_197_500.037) < PLA_TOL
        assert inside is True

    def test_lv95_to_lv03_military_roundtrip(self):
        """Round-trip LV95 → LV03_Military → LV95 stays within tolerance."""
        e0, n0 = 2_601_000.030, 1_197_500.037
        pts_back, _ = compute_reframe(
            [e0, n0, 0.0], PLA.LV95, PLA.LV03_Military, ALT.LN02, ALT.LN02
        )
        pts_rt, _ = compute_reframe(
            pts_back, PLA.LV03_Military, PLA.LV95, ALT.LN02, ALT.LN02
        )
        assert abs(pts_rt[0] - e0) < PLA_TOL
        assert abs(pts_rt[1] - n0) < PLA_TOL

    def test_identity_pla_does_not_shift(self):
        """Same planimetric frame → coordinates unchanged."""
        pts_out, _ = compute_reframe(
            [2_601_000.0, 1_197_500.0, 100.0],
            PLA.LV95,
            PLA.LV95,
            ALT.LN02,
            ALT.LN02,
        )
        assert pts_out[0] == pytest.approx(2_601_000.0, abs=1e-9)
        assert pts_out[1] == pytest.approx(1_197_500.0, abs=1e-9)

    def test_inside_perimeter_true(self):
        """Bern is well inside the TLM perimeter."""
        _, inside = compute_reframe(
            [600_100.0, 200_100.0, 500.0],
            PLA.LV03_Military,
            PLA.LV95,
            ALT.LN02,
            ALT.LHN95,
        )
        assert inside is True

    def test_outside_constant_shift_lv03_to_lv95(self):
        """Outside the TLM perimeter the constant false-origin shift applies."""
        pts_out, inside = compute_reframe(
            [900_000.0, 100_000.0, 555.0],
            PLA.LV03_Military, PLA.LV95, ALT.LN02, ALT.LN02,
        )
        assert inside is False
        assert pts_out[0] == pytest.approx(2_900_000.0, abs=1e-9)
        assert pts_out[1] == pytest.approx(1_100_000.0, abs=1e-9)
        assert pts_out[2] == pytest.approx(555.0, abs=1e-9)  # identity height

    def test_outside_constant_shift_lv95_to_civil(self):
        """Constant shift also covers the LV95 → LV03_Civil pair."""
        pts_out, inside = compute_reframe(
            [2_900_000.0, 1_100_000.0, 0.0],
            PLA.LV95, PLA.LV03_Civil, ALT.LN02, ALT.LN02,
        )
        assert inside is False
        assert pts_out[0] == pytest.approx(300_000.0, abs=1e-9)
        assert pts_out[1] == pytest.approx(-100_000.0, abs=1e-9)

    def test_outside_roundtrip_exact(self):
        """The constant shift is exactly invertible."""
        src = [900_000.0, 100_000.0, 42.0]
        fwd, _ = compute_reframe(src, PLA.LV03_Military, PLA.LV95,
                                 ALT.LN02, ALT.LN02)
        back, _ = compute_reframe(fwd, PLA.LV95, PLA.LV03_Military,
                                  ALT.LN02, ALT.LN02)
        np.testing.assert_allclose(back, src, rtol=0, atol=1e-9)

    def test_outside_height_conversion_is_nan(self):
        """Height conversions outside the geoid grids yield NaN."""
        pts_out, inside = compute_reframe(
            [900_000.0, 100_000.0, 555.0],
            PLA.LV03_Military, PLA.LV95, ALT.LN02, ALT.LHN95,
        )
        assert inside is False
        assert np.isfinite(pts_out[:2]).all()
        assert np.isnan(pts_out[2])

    def test_mixed_batch_inside_and_outside(self):
        """Inside points keep grid results; outside rows get the shift."""
        pts_in = np.array([
            [601_000.0, 197_500.0, 555.0],   # Bern, inside
            [900_000.0, 100_000.0, 555.0],   # far outside
        ])
        pts_out, inside = compute_reframe(
            pts_in, PLA.LV03_Military, PLA.LV95, ALT.LN02, ALT.LN02
        )
        assert list(inside) == [True, False]
        assert abs(pts_out[0, 0] - 2_601_000.030) < PLA_TOL  # grid applied
        assert pts_out[1, 0] == pytest.approx(2_900_000.0, abs=1e-9)  # shift

    def test_combined_callables_raise_outside(self):
        """projected_to_global / global_to_projected reject outside points."""
        to_global = projected_to_global(
            PLA.LV03_Military, ALT.LN02,
            ProjectionChange.LV95ToCHTRF95Geographic,
        )
        with pytest.raises(ReframeError, match="perimeter"):
            to_global([900_000.0, 100_000.0, 555.0])

        to_swiss = global_to_projected(
            PLA.LV03_Military, ALT.LN02,
            ProjectionChange.CHTRF95GeographicToLV95,
        )
        with pytest.raises(ReframeError, match="perimeter"):
            to_swiss([5.0, 46.0, 500.0])  # west of the TLM perimeter

    def test_outside_perimeter_false(self):
        """A point far outside Switzerland returns inside=False."""
        _, inside = compute_reframe(
            [100_000.0, 100_000.0, 0.0],
            PLA.LV03_Military,
            PLA.LV95,
            ALT.LN02,
            ALT.LN02,
        )
        assert inside is False


class TestHeights:
    def test_ln02_to_lhn95(self):
        """LN02 → LHN95 height correction is small and location-dependent."""
        pts_out, _ = compute_reframe(
            [601_000.0, 197_500.0, 555.0],
            PLA.LV03_Military,
            PLA.LV95,
            ALT.LN02,
            ALT.LHN95,
        )
        # Difference should be O(0.1-1 m); result should be physically plausible
        assert 500.0 < pts_out[2] < 600.0

    def test_ln02_to_lhn95_roundtrip(self):
        """LN02 → LHN95 → LN02 round-trip within height tolerance."""
        pts1, _ = compute_reframe(
            [2_601_000.03, 1_197_500.037, 555.0],
            PLA.LV95,
            PLA.LV95,
            ALT.LN02,
            ALT.LHN95,
        )
        pts_back, _ = compute_reframe(
            pts1, PLA.LV95, PLA.LV95, ALT.LHN95, ALT.LN02
        )
        assert abs(pts_back[2] - 555.0) < H_TOL

    def test_ln02_to_ellipsoid_bessel(self):
        """Manual §6.4: LN02 555.0 → Bessel ellipsoidal ≈ 554.335 m"""
        pts_out, _ = compute_reframe(
            [601_000.0, 197_500.0, 555.0],
            PLA.LV03_Military,
            PLA.LV95,
            ALT.LN02,
            ALT.Ellipsoid,
        )
        assert abs(pts_out[2] - 554.335) < H_TOL

    def test_identity_alt_does_not_shift(self):
        """Same altimetric frame → height unchanged."""
        pts_out, _ = compute_reframe(
            [2_601_000.0, 1_197_500.0, 123.456],
            PLA.LV95,
            PLA.LV95,
            ALT.LHN95,
            ALT.LHN95,
        )
        assert pts_out[2] == pytest.approx(123.456, abs=1e-9)

    def test_chgeo98_raises(self):
        with pytest.raises(ReframeError, match="CHGeo98"):
            compute_reframe(
                [601_000.0, 197_500.0, 555.0],
                PLA.LV03_Military,
                PLA.LV95,
                ALT.LN02,
                ALT.CHGeo98,
            )

    def test_ellipsoid_to_ln02(self):
        """Inverse of §6.4: Bessel h 554.335 → LN02 ≈ 555.0 m"""
        pts_out, _ = compute_reframe(
            [2_601_000.030, 1_197_500.037, 554.335],
            PLA.LV95,
            PLA.LV95,
            ALT.Ellipsoid,
            ALT.LN02,
        )
        assert abs(pts_out[2] - 555.0) < H_TOL

    def test_ellipsoid_to_lhn95(self):
        """Bessel h → LHN95 gives a physically plausible result near Bern."""
        pts_out, _ = compute_reframe(
            [2_601_000.030, 1_197_500.037, 554.335],
            PLA.LV95,
            PLA.LV95,
            ALT.Ellipsoid,
            ALT.LHN95,
        )
        assert 500.0 < pts_out[2] < 600.0

    def test_ln02_ellipsoid_ln02_roundtrip(self):
        """LN02 → Ellipsoid → LN02 recovers the original height."""
        pts_bessel, _ = compute_reframe(
            [2_601_000.030, 1_197_500.037, 555.0],
            PLA.LV95,
            PLA.LV95,
            ALT.LN02,
            ALT.Ellipsoid,
        )
        pts_back, _ = compute_reframe(
            pts_bessel, PLA.LV95, PLA.LV95, ALT.Ellipsoid, ALT.LN02
        )
        assert abs(pts_back[2] - 555.0) < H_TOL

    def test_lhn95_ellipsoid_lhn95_roundtrip(self):
        """LHN95 → Ellipsoid → LHN95 recovers the original height."""
        pts_bessel, _ = compute_reframe(
            [2_601_000.030, 1_197_500.037, 555.0],
            PLA.LV95,
            PLA.LV95,
            ALT.LHN95,
            ALT.Ellipsoid,
        )
        pts_back, _ = compute_reframe(
            pts_bessel, PLA.LV95, PLA.LV95, ALT.Ellipsoid, ALT.LHN95
        )
        assert abs(pts_back[2] - 555.0) < H_TOL

    def test_ellipsoid_to_ln02_with_lv03_input(self):
        """Ellipsoid → LN02 works when starting from LV03 planimetric frame."""
        pts_out, _ = compute_reframe(
            [601_000.0, 197_500.0, 554.335],
            PLA.LV03_Military,
            PLA.LV95,
            ALT.Ellipsoid,
            ALT.LN02,
        )
        assert abs(pts_out[2] - 555.0) < H_TOL


class TestVectorized:
    def test_array_input(self):
        """(n, 3) array input produces (n, 3) output with matching shape."""
        pts_in = np.array([
            [601_000.0, 197_500.0, 555.0],
            [600_000.0, 198_000.0, 600.0],
        ])
        pts_out, inside = compute_reframe(
            pts_in,
            PLA.LV03_Military,
            PLA.LV95,
            ALT.LN02,
            ALT.LN02,
        )
        assert pts_out.shape == (2, 3)
        assert inside.shape == (2,)
        assert abs(pts_out[0, 0] - 2_601_000.030) < PLA_TOL


class TestInvalidFrames:
    """Frame arguments accept enum members and their integer values only."""

    PT = [601_000.0, 197_500.0, 555.0]

    def test_plain_int_values_accepted(self):
        out_int, _ = compute_reframe(self.PT, 0, 1, 0, 1)
        out_enum, _ = compute_reframe(self.PT, PLA.LV03_Military, PLA.LV95, ALT.LN02, ALT.LHN95)
        np.testing.assert_array_equal(out_int, out_enum)

    @pytest.mark.parametrize("arg", ["pla_in", "pla_out", "alt_in", "alt_out"])
    @pytest.mark.parametrize("bad", [7, -1, "LV95", None])
    def test_compute_reframe_rejects(self, arg, bad):
        kw = dict(pla_in=PLA.LV03_Military, pla_out=PLA.LV95, alt_in=ALT.LN02, alt_out=ALT.LHN95)
        kw[arg] = bad
        with pytest.raises(ValueError, match=arg):
            compute_reframe(self.PT, **kw)

    def test_compute_gpsref_rejects(self):
        # previously ran the geocentric -> LV95 transformation without complaint
        with pytest.raises(ValueError, match="transformation"):
            compute_gpsref([2_600_000.0, 1_200_000.0, 500.0], 7)

    def test_factories_reject(self):
        with pytest.raises(ValueError, match="pla_in"):
            projected_to_global(7, ALT.LN02)
        with pytest.raises(ValueError, match="alt_out"):
            global_to_projected(PLA.LV95, 9)
        with pytest.raises(ValueError, match="transformation"):
            projected_to_global(PLA.LV95, ALT.LN02, 7)

    def test_geoid_undulation_rejects(self):
        with pytest.raises(ValueError, match="alt"):
            geoid_undulation(2_600_000.0, 1_200_000.0, 7)
