"""
Swiss TLM perimeter check.

The official Swiss TLM (Topographic Landscape Model) extent, given as
``emin / nmin / emax / nmax`` in each planimetric frame::

    LV95            2460000  1042000  2868000  1322000
    LV03_Military    460000    42000   868000   322000
    LV03_Civil      -140000  -158000   268000   122000

``LV03_Military`` (EPSG:21781) is ``LV95`` minus the false origin
2000000 / 1000000. ``LV03_Civil`` / Zivilkoordinaten (EPSG:21782) places the
Bern observatory at origin 0 / 0, i.e. ``LV03_Military`` minus 600000 / 200000.

REFRAME returns False from ComputeReframe when a point is outside this perimeter
and applies a constant ±2'000'000 / ±1'000'000 m translation instead of the
CHENyx06 (FINELTRA) transformation. The CHENyx06 triangle mesh covers exactly
this box.
"""

from __future__ import annotations

import numpy as np

from .enums import PlanimetricFrame

# TLM bounds in LV95
_TLM_LV95 = (
    2_460_000.0,
    1_042_000.0,
    2_868_000.0,
    1_322_000.0,
)  # emin, nmin, emax, nmax
# TLM bounds in LV03_Military (EPSG:21781): LV95 minus false origin 2e6/1e6
_TLM_LV03 = (460_000.0, 42_000.0, 868_000.0, 322_000.0)
# TLM bounds in LV03_Civil / Zivilkoordinaten (EPSG:21782): LV03_Military minus false origin 600000/200000
_TLM_LV03_CIVIL = (-140_000.0, -158_000.0, 268_000.0, 122_000.0)

_BOUNDS = {
    PlanimetricFrame.LV95: _TLM_LV95,
    PlanimetricFrame.LV03_Military: _TLM_LV03,
    PlanimetricFrame.LV03_Civil: _TLM_LV03_CIVIL,
}


def inside_tlm(
    east: "np.ndarray | float",
    north: "np.ndarray | float",
    frame: PlanimetricFrame,
) -> "np.ndarray | bool":
    """Check whether coordinates lie inside the official Swiss TLM perimeter.

    The TLM (Topographic Landscape Model) bounding box is the area within
    which swisstopo's CHENyx06 transformation is defined.  Points outside
    this box are transformed with a constant ±2'000'000 / ±1'000'000 m shift
    in :func:`~swiss_coordinate_transform.pyreframe.compute_reframe`, matching REFRAME DLL behaviour.

    Parameters
    ----------
    east : float or numpy.ndarray
        Easting coordinate(s) in metres, in the reference frame given by
        *frame*.
    north : float or numpy.ndarray
        Northing coordinate(s) in metres, in the same reference frame.
    frame : PlanimetricFrame
        The planimetric reference frame of the input coordinates.  Bounds are
        automatically selected per frame (LV95, LV03_Military, LV03_Civil).

    Returns
    -------
    bool or numpy.ndarray of bool
        ``True`` where the point is inside the TLM perimeter.  Returns a
        scalar ``bool`` when *east* and *north* are scalars; a boolean
        ``numpy.ndarray`` of the same shape otherwise.
    """
    emin, nmin, emax, nmax = _BOUNDS[frame]
    e = np.asarray(east)
    n = np.asarray(north)
    result = (e >= emin) & (e <= emax) & (n >= nmin) & (n <= nmax)
    # Return scalar bool when input was scalar
    if result.ndim == 0:
        return bool(result)
    return result
