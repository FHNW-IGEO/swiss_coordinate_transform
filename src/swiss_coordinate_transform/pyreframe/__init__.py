"""
pyreframe — swisstopo REFRAME coordinate transformations for Python.

Cross-platform pure-Python implementation built on PROJ/pyproj and
swisstopo's official data.  Agreement with swisstopo's REFRAME service is
quantified in the "Validation against REFRAME" chapter of the documentation
(planimetry: exact, FINELTRA on the bundled CHENyx06 mesh; LN02 heights: exact,
height-dependent HTRANS; LHN95/ellipsoidal heights: exact;
GPSREF: exact).

Quick start::

    import numpy as np
    from swiss_coordinate_transform.pyreframe import (
        compute_reframe, compute_gpsref,
        PlanimetricFrame, AltimetricFrame, ProjectionChange,
    )

    # LV03 → LV95, LN02 → LHN95 (single point)
    pts_out, inside = compute_reframe(
        [601000.0, 197500.0, 555.0],
        pla_in=PlanimetricFrame.LV03_Military,
        pla_out=PlanimetricFrame.LV95,
        alt_in=AltimetricFrame.LN02,
        alt_out=AltimetricFrame.LHN95,
    )
    e, n, h = pts_out  # shape (3,) for a single point

    # Multiple points at once — shape (n, 3)
    pts_in = np.array([[601000.0, 197500.0, 555.0], [600000.0, 198000.0, 600.0]])
    pts_out, inside = compute_reframe(
        pts_in,
        pla_in=PlanimetricFrame.LV03_Military,
        pla_out=PlanimetricFrame.LV95,
        alt_in=AltimetricFrame.LN02,
        alt_out=AltimetricFrame.LHN95,
    )

    # LV95 + Bessel ellipsoidal height → CHTRS95/ETRS89 geographic
    # (first convert LHN95 → Bessel ellipsoidal, then call compute_gpsref)
    pts_bessel, _ = compute_reframe(
        pts_out,
        pla_in=PlanimetricFrame.LV95,
        pla_out=PlanimetricFrame.LV95,
        alt_in=AltimetricFrame.LHN95,
        alt_out=AltimetricFrame.Ellipsoid,
    )
    geo = compute_gpsref(pts_bessel, ProjectionChange.LV95ToCHTRF95Geographic)
    # geo[:, 0] = lon, geo[:, 1] = lat, geo[:, 2] = h_grs80
"""

from .enums import AltimetricFrame, PlanimetricFrame, ProjectionChange
from .exceptions import ReframeError
from .core import (
    compute_reframe,
    compute_gpsref,
    projected_to_global,
    global_to_projected,
)
from ._geoid import DEFAULT_INTERPOLATION, INTERPOLATION_METHODS, geoid_undulation

__all__ = [
    "PlanimetricFrame",
    "AltimetricFrame",
    "ProjectionChange",
    "ReframeError",
    "compute_reframe",
    "compute_gpsref",
    "projected_to_global",
    "global_to_projected",
    "geoid_undulation",
    "INTERPOLATION_METHODS",
    "DEFAULT_INTERPOLATION",
]

__version__ = "1.0.0"  # keep equal to swiss_coordinate_transform.__version__
