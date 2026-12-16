"""
Cached pyproj.Transformer factory.

Key design decisions:

- Planimetric (LV03↔LV95), optional ``planimetry_backend="proj"`` only:
  TransformerGroup picking the grid-based CHENyx06 NTv2 op. The default
  backend is the exact FINELTRA implementation in ``_fineltra.py``.
- Height (LN02↔LHN95): CompoundCRS (projected + vertical) — required to give PROJ
  the horizontal context for the vgridshift grid lookup. Direct 1D vertical CRS
  transformations do not work because PROJ cannot propagate the grid-lookup position.
- GPSREF (LV95↔CHTRF95): Explicit Helmert pipeline (dx=674.374, dy=15.056, dz=405.346)
  which reproduces the full 3D datum shift including the Bessel→GRS80 height offset.
  The standard PROJ CH1903+→CHTRF95 operation is 2D-only and does not update heights.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pyproj
from pyproj import Transformer
from pyproj.crs import CompoundCRS, CRS
from pyproj.transformer import TransformerGroup

from .enums import AltimetricFrame, PlanimetricFrame

# ---------------------------------------------------------------------------
# EPSG codes
# ---------------------------------------------------------------------------

_PLA_EPSG = {
    PlanimetricFrame.LV03_Military: 21781,
    PlanimetricFrame.LV95: 2056,
    PlanimetricFrame.LV03_Civil: 21782,
}

_ALT_EPSG = {
    AltimetricFrame.LN02: 5728,
    AltimetricFrame.LHN95: 5729,
}

# ---------------------------------------------------------------------------
# GPSREF pipeline strings (swisstopo Helmert parameters)
# 3-parameter translation from Bessel 1841 (CH1903+) to GRS80 (CHTRF95)
# ---------------------------------------------------------------------------

_HELMERT = "+proj=helmert +x=674.374 +y=15.056 +z=405.346"
_SOMERC_LV95 = (
    "+proj=somerc +lat_0=46.9524055555556 +lon_0=7.43958333333333 "
    "+k_0=1 +x_0=2600000 +y_0=1200000 +ellps=bessel"
)

_PIPELINES = {
    # LV95 + Bessel ellipsoidal height → CHTRF95 geographic (lon/lat/h_GRS80)
    "lv95_to_geo": (
        "+proj=pipeline "
        f"+step +inv +{_SOMERC_LV95} "
        "+step +proj=cart +ellps=bessel "
        f"+step +{_HELMERT} "
        "+step +inv +proj=cart +ellps=GRS80 "
        "+step +proj=unitconvert +xy_in=rad +xy_out=deg"
    ),
    # CHTRF95 geographic → LV95 + Bessel ellipsoidal height
    "geo_to_lv95": (
        "+proj=pipeline "
        "+step +proj=unitconvert +xy_in=deg +xy_out=rad "
        "+step +proj=cart +ellps=GRS80 "
        f"+step +inv +{_HELMERT} "
        "+step +inv +proj=cart +ellps=bessel "
        f"+step +{_SOMERC_LV95}"
    ),
    # LV95 + Bessel ellipsoidal height → CHTRF95 geocentric (X/Y/Z)
    "lv95_to_xyz": (
        "+proj=pipeline "
        f"+step +inv +{_SOMERC_LV95} "
        "+step +proj=cart +ellps=bessel "
        f"+step +{_HELMERT}"
    ),
    # CHTRF95 geocentric → LV95 + Bessel ellipsoidal height
    "xyz_to_lv95": (
        "+proj=pipeline "
        f"+step +inv +{_HELMERT} "
        "+step +inv +proj=cart +ellps=bessel "
        f"+step +{_SOMERC_LV95}"
    ),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _reject_ballpark(t: Transformer) -> bool:
    """Return ``True`` when *t* is not a ballpark (approximate) operation.

    Parameters
    ----------
    t : pyproj.Transformer
        Candidate transformer returned by :class:`~pyproj.transformer.TransformerGroup`.

    Returns
    -------
    bool
        ``True`` if the transformer description contains neither ``"Ballpark"``
        nor ``"ballpark"``; ``False`` otherwise.
    """
    desc = t.description or ""
    return "Ballpark" not in desc and "ballpark" not in desc


def transform_points(t: Transformer, *coords: np.ndarray) -> tuple:
    """Call ``t.transform(*coords)``, avoiding pyproj's scalar-array warning.

    ``Transformer.transform`` first tries a fast path optimized for plain
    Python-float point input. When handed length-1 numpy arrays instead
    (as produced throughout this package for single-point calls), that
    fast path implicitly converts them to C doubles via NumPy's
    ndim>0-array-to-scalar coercion, which is deprecated since NumPy 1.25
    and is slated to become a hard error. Unpacking length-1 inputs to
    real Python floats before calling avoids the warning and keeps this
    working once NumPy removes the implicit conversion.

    Parameters
    ----------
    t : pyproj.Transformer
        Transformer to invoke.
    *coords : numpy.ndarray
        Coordinate arrays to pass to ``t.transform``, all of equal length.

    Returns
    -------
    tuple
        The transformed coordinates, one array per input coordinate axis
        (length-1 arrays when *coords* were length-1).
    """
    if all(np.size(c) == 1 for c in coords):
        scalars = _transform(
            t, tuple(float(np.asarray(c).reshape(-1)[0]) for c in coords)
        )
        return tuple(np.array([s], dtype=float) for s in scalars)
    return _transform(t, coords)


def _transform(t: Transformer, coords: tuple) -> tuple:
    """``t.transform`` with 2 or 3 coordinates, spelled out for type checkers
    (pyproj's overloads take explicit positional arguments, not ``*args``)."""
    if len(coords) == 2:
        return t.transform(coords[0], coords[1])
    if len(coords) == 3:
        return t.transform(coords[0], coords[1], coords[2])
    raise ValueError(f"expected 2 or 3 coordinate arrays, got {len(coords)}")


def _first_non_ballpark(tg: TransformerGroup) -> "Transformer | None":
    """Return the first non-ballpark transformer of *tg*, or ``None``.

    Parameters
    ----------
    tg : pyproj.transformer.TransformerGroup
        Candidate transformer group.

    Returns
    -------
    pyproj.Transformer or None
        The first grid-/operation-based transformer, or ``None`` when only
        approximate ballpark operations are available (e.g. because the
        required PROJ grid files are missing).
    """
    for t in tg.transformers:
        if _reject_ballpark(t):
            return t
    return None


# ---------------------------------------------------------------------------
# Public factories (all LRU-cached)
# ---------------------------------------------------------------------------


@lru_cache(maxsize=16)
def horizontal_transformer(
    pla_in: PlanimetricFrame, pla_out: PlanimetricFrame
) -> Transformer:
    """Return the best available 2D projected transformer between planimetric frames.

    Queries :class:`~pyproj.transformer.TransformerGroup` and selects the first
    non-ballpark operation (grid-based CHENyx06 NTv2 where available).  The
    result is cached per ``(pla_in, pla_out)`` pair.

    Parameters
    ----------
    pla_in : PlanimetricFrame
        Source planimetric reference frame.
    pla_out : PlanimetricFrame
        Target planimetric reference frame.

    Returns
    -------
    pyproj.Transformer
        A configured, ``always_xy=True`` transformer ready for
        ``transformer.transform(east, north)``.

    Raises
    ------
    ReframeError
        If no grid-based operation is available between the two frames
        (e.g. the CHENyx06 grid is missing and PROJ network access is off),
        so that only an approximate ballpark operation would remain.
    """
    if pla_in == pla_out:
        return Transformer.from_crs(
            _PLA_EPSG[pla_in], _PLA_EPSG[pla_out], always_xy=True
        )
    tg = TransformerGroup(_PLA_EPSG[pla_in], _PLA_EPSG[pla_out], always_xy=True)
    t = _first_non_ballpark(tg)
    if t is None:
        from .exceptions import ReframeError

        # A ballpark operation would apply only the false-origin shift and
        # ignore the CHENyx06 distortion (errors up to ~1.6 m).
        raise ReframeError(
            f"No grid-based transformation available from {pla_in.name} to "
            f"{pla_out.name}: the CHENyx06 grid is missing and only a "
            "ballpark operation (constant shift, errors up to ~1.6 m) would "
            "remain. Enable PROJ CDN access "
            "(pyproj.network.set_network_enabled(True)) or use "
            "planimetry_backend='fineltra'."
        )
    return t


@lru_cache(maxsize=16)
def height_transformer(
    pla_in: PlanimetricFrame,
    alt_in: AltimetricFrame,
    alt_out: AltimetricFrame,
) -> Transformer | None:
    """Return a 3D compound-CRS transformer for height conversions (LN02 ↔ LHN95).

    Uses a :class:`~pyproj.crs.CompoundCRS` combining the horizontal projected
    CRS with the vertical CRS so that PROJ has the geographic position required
    for the ``vgridshift`` grid lookup.  Direct 1D vertical-CRS transformations
    (e.g. EPSG:5728 → EPSG:5729) are avoided because PROJ cannot propagate the
    horizontal context and returns ``inf``.  The result is cached per
    ``(pla_in, alt_in, alt_out)`` triple.

    Parameters
    ----------
    pla_in : PlanimetricFrame
        Planimetric frame of the input coordinates.  Used to select the
        appropriate compound CRS for the vgridshift lookup.
    alt_in : AltimetricFrame
        Source altimetric frame.  Must be ``LN02`` or ``LHN95``.
    alt_out : AltimetricFrame
        Target altimetric frame.  Must be ``LN02`` or ``LHN95``.

    Returns
    -------
    pyproj.Transformer or None
        A configured ``always_xy=True`` transformer that accepts
        ``(east, north, height_in)`` and returns ``(east, north, height_out)``.
        Returns ``None`` when ``alt_in == alt_out`` (no conversion needed).

    Raises
    ------
    ReframeError
        If either altimetric frame is not ``LN02`` or ``LHN95``, if no
        PROJ pipeline is available for the requested conversion, or if only
        approximate ballpark operations are available because the CHGeo2004
        grid files are missing (heights would pass through unchanged).
    """
    if alt_in == alt_out:
        return None

    alt_epsg_in = _ALT_EPSG.get(alt_in)
    alt_epsg_out = _ALT_EPSG.get(alt_out)

    if alt_epsg_in is None or alt_epsg_out is None:
        from .exceptions import ReframeError

        unsupported = alt_in if alt_epsg_in is None else alt_out
        raise ReframeError(
            f"AltimetricFrame.{unsupported.name} is not directly supported for "
            "standalone height conversion. Use compute_gpsref to obtain GRS80 "
            "ellipsoidal heights."
        )

    pla_epsg = _PLA_EPSG[pla_in]
    src_crs = CompoundCRS(
        f"EPSG:{pla_epsg}+EPSG:{alt_epsg_in}",
        [CRS.from_epsg(pla_epsg), CRS.from_epsg(alt_epsg_in)],
    )
    dst_crs = CompoundCRS(
        f"EPSG:{pla_epsg}+EPSG:{alt_epsg_out}",
        [CRS.from_epsg(pla_epsg), CRS.from_epsg(alt_epsg_out)],
    )
    tg = TransformerGroup(src_crs, dst_crs, always_xy=True)
    t = _first_non_ballpark(tg)
    if t is None:
        from .exceptions import ReframeError

        raise ReframeError(
            f"No grid-based transformation available from {alt_in.name} to "
            f"{alt_out.name}: the CHGeo2004 geoid grids are missing and only "
            "a ballpark operation (heights unchanged) would remain. Enable "
            "PROJ CDN access (pyproj.network.set_network_enabled(True)) or "
            "use height_backend='grid'."
        )
    return t


@lru_cache(maxsize=8)
def gpsref_transformer(from_lv95: bool, geographic: bool) -> Transformer:
    """Return a GPSREF transformer for LV95 ↔ CHTRF95 using an explicit Helmert pipeline.

    Both LV95 and CHTRF95 use ellipsoidal heights: LV95 over Bessel 1841, CHTRF95 over GRS80.

    PROJ's built-in ``CH1903+ to CHTRF95`` operation is 2D-only and leaves
    heights unchanged.  The Bessel 1841 → GRS80 datum-height offset
    (~+49.5 m in central Switzerland) requires the full 3-parameter Helmert
    translation (dx=674.374, dy=15.056, dz=405.346 m) applied via a PROJ
    pipeline string.  This reproduces swisstopo's GPSREF to published
    precision and matches the REFRAME DLL golden values exactly.

    The result is cached per ``(from_lv95, geographic)`` combination.

    Parameters
    ----------
    from_lv95 : bool
        ``True``  → transform LV95 → CHTRF95.
        ``False`` → transform CHTRF95 → LV95.
    geographic : bool
        ``True``  → CHTRF95 side uses geographic coordinates (longitude [°],
        latitude [°], height on GRS80 [m]).
        ``False`` → CHTRF95 side uses geocentric Cartesian coordinates
        (X, Y, Z) [m].

    Returns
    -------
    pyproj.Transformer
        A pipeline-based transformer ready for ``transform(x, y, z)``.
    """
    if from_lv95 and geographic:
        key = "lv95_to_geo"
    elif from_lv95 and not geographic:
        key = "lv95_to_xyz"
    elif not from_lv95 and geographic:
        key = "geo_to_lv95"
    else:
        key = "xyz_to_lv95"
    return Transformer.from_pipeline(_PIPELINES[key])
