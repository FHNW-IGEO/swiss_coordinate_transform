"""
swiss_coordinate_transform — Swiss geodetic coordinate transformations.

Sub-packages
------------
pyreframe
    Pure-Python wrapper around PROJ/pyproj implementing swisstopo's REFRAME
    algorithms (CHENyx06 NTv2, CHGeo2004 geoid, Helmert GPSREF).
kinematic_transform
    Placeholder for time-dependent (kinematic) 3D transformations based on the
    CHKM95 model.  Not yet implemented — exposes no public API.

Quick start::

    from swiss_coordinate_transform.pyreframe import (
        compute_reframe, compute_gpsref,
        PlanimetricFrame, AltimetricFrame, ProjectionChange,
    )

    # LV03 → LV95, LN02 → LHN95
    e, n, h, inside = compute_reframe(
        601000.0, 197500.0, 555.0,
        pla_in=PlanimetricFrame.LV03_Military,
        pla_out=PlanimetricFrame.LV95,
        alt_in=AltimetricFrame.LN02,
        alt_out=AltimetricFrame.LHN95,
    )

    # LV95 + Bessel ellipsoidal height → CHTRF95 geographic
    # (first convert LHN95 → Bessel ellipsoidal, then call compute_gpsref)
    _, _, h_bessel, _ = compute_reframe(
        e, n, h,
        pla_in=PlanimetricFrame.LV95,
        pla_out=PlanimetricFrame.LV95,
        alt_in=AltimetricFrame.LHN95,
        alt_out=AltimetricFrame.Ellipsoid,
    )
    lon, lat, h_grs80 = compute_gpsref(
        e, n, h_bessel, ProjectionChange.LV95ToCHTRF95Geographic
    )
"""

from . import kinematic_transform
from .pyreframe import (
    AltimetricFrame,
    PlanimetricFrame,
    ProjectionChange,
    ReframeError,
    compute_gpsref,
    compute_reframe,
)

__all__ = [
    "AltimetricFrame",
    "PlanimetricFrame",
    "ProjectionChange",
    "ReframeError",
    "compute_reframe",
    "compute_gpsref",
    "pyreframe",
    "kinematic_transform",
]

__version__ = "0.1.0"
