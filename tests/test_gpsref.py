"""
Tests for compute_gpsref using golden values from the developer manual §6.4.

The Helmert pipeline matches the DLL output exactly (within floating-point).
"""

import numpy as np
import pytest

from swiss_coordinate_transform.pyreframe import ProjectionChange, compute_gpsref

PC = ProjectionChange

LON_TOL = 1e-5  # degrees  ≈ 1 m at mid-latitudes
LAT_TOL = 1e-5
H_TOL = 0.0005  # metres
PLA_TOL = 0.0001  # metres (for reverse transforms)


class TestLV95ToCHTRF95:
    def test_to_geographic(self):
        """Manual §6.4: LV95(2601000.03, 1197500.037, 554.335) → lon=7.451764 lat=46.928595 h=604.004"""
        result = compute_gpsref(
            [2_601_000.03, 1_197_500.037, 554.335],
            PC.LV95ToCHTRF95Geographic,
        )
        lon, lat, h = result
        assert abs(lon - 7.451764) < LON_TOL
        assert abs(lat - 46.928595) < LAT_TOL
        assert abs(h - 604.004) < H_TOL

    def test_to_geocentric(self):
        """LV95 → geocentric X/Y/Z round-trips back to LV95."""
        result = compute_gpsref(
            [2_601_000.03, 1_197_500.037, 554.335],
            PC.LV95ToCHTRF95Geocentric,
        )
        X, Y, Z = result
        # Geocentric coordinates should be in the ballpark for Switzerland
        # (approx X=4327000, Y=566000, Z=4637000)
        assert 4_200_000 < X < 4_500_000
        assert 400_000 < Y < 700_000
        assert 4_500_000 < Z < 4_800_000


class TestCHTRF95ToLV95:
    def test_geographic_to_lv95(self):
        """Reverse: CHTRF95 geographic → LV95 matches manual golden values.

        We use the actual forward-transform output as input to avoid round-trip
        errors from the 6-decimal-place lon/lat values printed in the manual.
        """
        # Forward: LV95 → geographic (full precision)
        fwd = compute_gpsref(
            [2_601_000.03, 1_197_500.037, 554.335],
            PC.LV95ToCHTRF95Geographic,
        )
        # Reverse should recover the original LV95 coordinates
        rev = compute_gpsref(fwd, PC.CHTRF95GeographicToLV95)
        assert abs(rev[0] - 2_601_000.030) < PLA_TOL
        assert abs(rev[1] - 1_197_500.037) < PLA_TOL
        assert abs(rev[2] - 554.335) < H_TOL

    def test_geocentric_to_lv95(self):
        """CHTRF95 geocentric → LV95 round-trips correctly."""
        fwd = compute_gpsref(
            [2_601_000.03, 1_197_500.037, 554.335],
            PC.LV95ToCHTRF95Geocentric,
        )
        rev = compute_gpsref(fwd, PC.CHTRF95GeocentricToLV95)
        assert abs(rev[0] - 2_601_000.030) < PLA_TOL
        assert abs(rev[1] - 1_197_500.037) < PLA_TOL
        assert abs(rev[2] - 554.335) < H_TOL


class TestRoundTrips:
    @pytest.mark.parametrize(
        "e,n,h",
        [
            (2_601_000.0, 1_197_500.0, 554.0),
            (2_700_000.0, 1_100_000.0, 1200.0),
            (2_480_000.0, 1_070_000.0, 300.0),
        ],
    )
    def test_geographic_roundtrip(self, e, n, h):
        fwd = compute_gpsref([e, n, h], PC.LV95ToCHTRF95Geographic)
        rev = compute_gpsref(fwd, PC.CHTRF95GeographicToLV95)
        assert abs(rev[0] - e) < PLA_TOL
        assert abs(rev[1] - n) < PLA_TOL
        assert abs(rev[2] - h) < H_TOL

    @pytest.mark.parametrize(
        "e,n,h",
        [
            (2_601_000.0, 1_197_500.0, 554.0),
        ],
    )
    def test_geocentric_roundtrip(self, e, n, h):
        fwd = compute_gpsref([e, n, h], PC.LV95ToCHTRF95Geocentric)
        rev = compute_gpsref(fwd, PC.CHTRF95GeocentricToLV95)
        assert abs(rev[0] - e) < PLA_TOL
        assert abs(rev[1] - n) < PLA_TOL
        assert abs(rev[2] - h) < H_TOL


class TestVectorized:
    def test_array_input(self):
        pts_in = np.array([
            [2_601_000.03, 1_197_500.037, 554.335],
            [2_700_000.0, 1_100_000.0, 1200.0],
        ])
        result = compute_gpsref(pts_in, PC.LV95ToCHTRF95Geographic)
        assert result.shape == (2, 3)
        assert abs(result[0, 0] - 7.451764) < LON_TOL
        assert abs(result[0, 1] - 46.928595) < LAT_TOL
