"""
Tests for the combined projected_to_global /
global_to_projected callables, which chain compute_reframe and
compute_gpsref into a single call.
"""

import pytest

from swiss_coordinate_transform.pyreframe import (
    AltimetricFrame,
    PlanimetricFrame,
    ProjectionChange,
    ReframeError,
    compute_gpsref,
    global_to_projected,
    projected_to_global,
)

PLA = PlanimetricFrame
ALT = AltimetricFrame
PC = ProjectionChange

LON_TOL = 1e-5  # degrees
LAT_TOL = 1e-5
PLA_TOL = 0.02  # metres
H_TOL = 0.02  # metres


class TestProjectedToGlobal:
    def test_lv03_ln02_to_geographic(self):
        """Manual §6.4 golden value, chained through LN02 -> Ellipsoid -> CHTRF95."""
        to_global = projected_to_global(
            PLA.LV03_Military, ALT.LN02, PC.LV95ToCHTRF95Geographic
        )
        lon, lat, h = to_global([601_000.0, 197_500.0, 555.0])
        assert abs(lon - 7.451764) < LON_TOL
        assert abs(lat - 46.928595) < LAT_TOL
        assert abs(h - 604.004) < H_TOL

    def test_lv95_ellipsoid_to_geocentric(self):
        """LV95 + Ellipsoid input, geocentric CHTRF95 output stays in the Swiss ballpark."""
        to_global = projected_to_global(
            PLA.LV95, ALT.Ellipsoid, PC.LV95ToCHTRF95Geocentric
        )
        X, Y, Z = to_global([2_601_000.03, 1_197_500.037, 554.335])
        assert 4_200_000 < X < 4_500_000
        assert 400_000 < Y < 700_000
        assert 4_500_000 < Z < 4_800_000

    def test_rejects_wrong_transformation_direction(self):
        with pytest.raises(ValueError, match="LV95ToCHTRF95"):
            projected_to_global(
                PLA.LV95, ALT.Ellipsoid, PC.CHTRF95GeographicToLV95
            )


class TestGlobalToProjected:
    def test_geographic_to_lv03_ln02(self):
        """Inverse of the manual §6.4 golden value.

        Uses the actual forward-transform output as input (full precision)
        rather than the 6-decimal-place lon/lat printed in the manual, to
        avoid round-trip error from the rounded golden values themselves.
        """
        to_global = projected_to_global(
            PLA.LV03_Military, ALT.LN02, PC.LV95ToCHTRF95Geographic
        )
        lon, lat, h_grs80 = to_global([601_000.0, 197_500.0, 555.0])

        to_swiss = global_to_projected(
            PLA.LV03_Military, ALT.LN02, PC.CHTRF95GeographicToLV95
        )
        e, n, h = to_swiss([lon, lat, h_grs80])
        assert abs(e - 601_000.0) < PLA_TOL
        assert abs(n - 197_500.0) < PLA_TOL
        assert abs(h - 555.0) < H_TOL

    def test_rejects_wrong_transformation_direction(self):
        with pytest.raises(ValueError, match="CHTRF95"):
            global_to_projected(
                PLA.LV95, ALT.Ellipsoid, PC.LV95ToCHTRF95Geographic
            )


class TestNonFiniteResults:
    """Points inside the TLM perimeter but outside the geoid grid (LV95 grid
    starts at E 2 480 000) get a NaN height from compute_reframe; the combined
    callables have no way to report this and must raise instead."""

    STRIP = [2_470_000.0, 1_200_000.0, 500.0]  # inside TLM, west of the geoid grid

    def test_projected_to_global_raises_outside_geoid(self):
        to_global = projected_to_global(PLA.LV95, ALT.LHN95, PC.LV95ToCHTRF95Geographic)
        with pytest.raises(ReframeError, match="non-finite"):
            to_global(self.STRIP)

    def test_global_to_projected_raises_outside_geoid(self):
        lon, lat, _ = compute_gpsref(self.STRIP, PC.LV95ToCHTRF95Geographic)
        to_swiss = global_to_projected(PLA.LV95, ALT.LHN95, PC.CHTRF95GeographicToLV95)
        with pytest.raises(ReframeError, match="non-finite"):
            to_swiss([lon, lat, 550.0])

    def test_one_bad_point_rejects_the_batch(self):
        to_global = projected_to_global(PLA.LV95, ALT.LHN95, PC.LV95ToCHTRF95Geographic)
        with pytest.raises(ReframeError):
            to_global([[2_601_000.0, 1_197_500.0, 554.0], self.STRIP])

    def test_ellipsoid_input_needs_no_geoid(self):
        """Ellipsoid -> CHTRF95 needs no geoid, so the strip point converts fine."""
        to_global = projected_to_global(PLA.LV95, ALT.Ellipsoid, PC.LV95ToCHTRF95Geographic)
        lon, lat, h = to_global(self.STRIP)
        assert 5.0 < lon < 6.5 and 46.0 < lat < 47.5 and h > 500.0


class TestRoundTrip:
    def test_lv03_ln02_roundtrip_through_geographic(self):
        to_global = projected_to_global(
            PLA.LV03_Military, ALT.LN02, PC.LV95ToCHTRF95Geographic
        )
        to_swiss = global_to_projected(
            PLA.LV03_Military, ALT.LN02, PC.CHTRF95GeographicToLV95
        )
        original = [601_000.0, 197_500.0, 555.0]
        roundtrip = to_swiss(to_global(original))
        assert abs(roundtrip[0] - original[0]) < PLA_TOL
        assert abs(roundtrip[1] - original[1]) < PLA_TOL
        assert abs(roundtrip[2] - original[2]) < H_TOL

    def test_lv95_ellipsoid_roundtrip_through_geocentric(self):
        to_global = projected_to_global(
            PLA.LV95, ALT.Ellipsoid, PC.LV95ToCHTRF95Geocentric
        )
        to_swiss = global_to_projected(
            PLA.LV95, ALT.Ellipsoid, PC.CHTRF95GeocentricToLV95
        )
        original = [2_601_000.0, 1_197_500.0, 554.0]
        roundtrip = to_swiss(to_global(original))
        assert abs(roundtrip[0] - original[0]) < PLA_TOL
        assert abs(roundtrip[1] - original[1]) < PLA_TOL
        assert abs(roundtrip[2] - original[2]) < H_TOL
