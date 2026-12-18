"""
swiss_coordinate_transform — Swiss geodetic coordinate transformations.

Sub-packages
------------
pyreframe
    Pure-Python implementation of swisstopo's REFRAME transformations, built
    on PROJ/pyproj and bundled swisstopo data (FINELTRA on the CHENyx06 mesh, CHGeo2004 geoid,
    height-dependent HTRANS, Helmert GPSREF).
kinematic_transform
    Placeholder for time-dependent (kinematic) 3D transformations based on the
    CHKM95 model.  Not yet implemented — exposes no public API.

Quick start::

    from swiss_coordinate_transform import (
        compute_reframe, compute_gpsref,
        projected_to_global,
        global_to_projected,
        PlanimetricFrame, AltimetricFrame, ProjectionChange,
    )

    # LV03 → LV95, LN02 → LHN95
    pts_out, inside = compute_reframe(
        [601000.0, 197500.0, 555.0],
        pla_in=PlanimetricFrame.LV03_Military,
        pla_out=PlanimetricFrame.LV95,
        alt_in=AltimetricFrame.LN02,
        alt_out=AltimetricFrame.LHN95,
    )

    # LV03 + LN02 → CHTRS95/ETRS89 geographic, in one call
    # (chains compute_reframe into LV95 + Bessel ellipsoidal height, then
    # compute_gpsref into CHTRS95/ETRS89)
    lv03_ln02_to_chtrf95_geographic = projected_to_global(
        PlanimetricFrame.LV03_Military, AltimetricFrame.LN02,
        ProjectionChange.LV95ToCHTRF95Geographic,
    )
    lon, lat, h_grs80 = lv03_ln02_to_chtrf95_geographic([601000.0, 197500.0, 555.0])

    # ...and back
    chtrf95_geographic_to_lv03_ln02 = global_to_projected(
        PlanimetricFrame.LV03_Military, AltimetricFrame.LN02,
        ProjectionChange.CHTRF95GeographicToLV95,
    )
    e, n, h = chtrf95_geographic_to_lv03_ln02([lon, lat, h_grs80])
"""

from . import kinematic_transform
from .pyreframe import (
    AltimetricFrame,
    PlanimetricFrame,
    ProjectionChange,
    ReframeError,
    compute_gpsref,
    compute_reframe,
    projected_to_global,
    global_to_projected,
    geoid_undulation,
)

__all__ = [
    "AltimetricFrame",
    "PlanimetricFrame",
    "ProjectionChange",
    "ReframeError",
    "compute_reframe",
    "compute_gpsref",
    "projected_to_global",
    "global_to_projected",
    "geoid_undulation",
    "pyreframe",
    "kinematic_transform",
]

#: Package version; single source for the distribution metadata (pyproject.toml).
__version__ = "1.0.0"
