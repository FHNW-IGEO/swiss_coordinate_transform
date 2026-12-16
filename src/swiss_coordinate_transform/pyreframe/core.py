"""
Core coordinate-transformation functions mirroring the REFRAME DLL API.

Agreement with the swisstopo REFRAME REST service (600 random points at
terrain height; see the "Validation against REFRAME" documentation chapter):

- Planimetry (LV03↔LV95): exact (FINELTRA on the bundled CHENyx06 triangle
  mesh, ≤ 0.001 mm); the optional backend with swisstopo's CHENyx06 NTv2
  grid (via PROJ) deviates by
  median 0.5 mm, 95 % ≤ 9.5 mm, up to 21 cm at isolated spots (106 mm at
  the projection origin in Bern)
- LN02 heights (↔ LHN95 / Ellipsoid): exact at any height (height-dependent
  HTRANS correction from the bundled grids derived from REFRAME); the
  optional combined CHGeo2004 + HTRANS grid deviates by RMS 11 mm, max 55 mm
  at terrain height
- LHN95 ↔ Ellipsoid: exact (bundled CHGeo2004 grid, max 0.0002 mm)
- GPSREF (LV95↔CHTRF95): exact (Helmert pipeline, ≤ 0.01 mm)
"""

from __future__ import annotations

from functools import partial
from typing import Callable, Optional, Tuple, Union

import numpy as np

from .enums import AltimetricFrame, PlanimetricFrame, ProjectionChange, _as_enum
from .exceptions import ReframeError
from ._perimeter import inside_tlm
from ._transformers import (
    gpsref_transformer,
    height_transformer,
    horizontal_transformer,
    transform_points,
)

# ---------------------------------------------------------------------------
# compute_reframe
# ---------------------------------------------------------------------------

_LV03 = (PlanimetricFrame.LV03_Military, PlanimetricFrame.LV03_Civil)

# False-origin offsets relative to LV03_Military, used for the REFRAME
# constant-shift fallback outside the TLM perimeter.  The shift between any
# two frames is the difference of their offsets.
_FALSE_ORIGIN = {
    PlanimetricFrame.LV03_Military: (0.0, 0.0),
    PlanimetricFrame.LV95: (2_000_000.0, 1_000_000.0),
    PlanimetricFrame.LV03_Civil: (-600_000.0, -200_000.0),
}


def _planimetry(
    e: np.ndarray,
    n: np.ndarray,
    pla_in: PlanimetricFrame,
    pla_out: PlanimetricFrame,
    backend: str,
) -> Tuple[np.ndarray, np.ndarray]:
    """Planimetric transformation without the perimeter fallback.

    Returns NaN where the selected backend cannot evaluate a point.
    """
    if backend == "proj":
        e_out, n_out = transform_points(horizontal_transformer(pla_in, pla_out), e, n)
        return np.asarray(e_out, dtype=float), np.asarray(n_out, dtype=float)

    # FINELTRA.  LV03 military <-> civil differ by a constant false origin.
    o_in, o_out = _FALSE_ORIGIN[pla_in], _FALSE_ORIGIN[pla_out]
    if pla_in in _LV03 and pla_out in _LV03:
        return e + (o_out[0] - o_in[0]), n + (o_out[1] - o_in[1])
    from ._fineltra import lv03_to_lv95, lv95_to_lv03

    if pla_in in _LV03:  # -> LV95
        e_out, n_out, _ = lv03_to_lv95(e - o_in[0], n - o_in[1])
        return e_out, n_out
    e_out, n_out, _ = lv95_to_lv03(e, n)
    return e_out + o_out[0], n_out + o_out[1]


def compute_reframe(
    points: Union[np.ndarray, list],
    pla_in: PlanimetricFrame,
    pla_out: PlanimetricFrame,
    alt_in: AltimetricFrame,
    alt_out: AltimetricFrame,
    height_backend: str = "grid",
    grid_interpolation: Optional[str] = None,
    planimetry_backend: str = "fineltra",
    ln02_method: str = "htrans",
    ln02_inverse: str = "reframe",
) -> Tuple[np.ndarray, Union[bool, np.ndarray]]:
    """Transform Swiss plane coordinates and/or heights between reference frames.

    Mirrors the ``ComputeReframe`` method of the swisstopo REFRAME DLL.

    Parameters
    ----------
    points : array-like, shape (n_points, 3) or (3,)
        Input coordinates as ``[east, north, height]`` rows (metres).
        A single point may be passed as a 1-D sequence of length 3.
    pla_in : PlanimetricFrame
        Source planimetric reference frame.
    pla_out : PlanimetricFrame
        Target planimetric reference frame.
    alt_in : AltimetricFrame
        Source altimetric reference frame.
    alt_out : AltimetricFrame
        Target altimetric reference frame.
    height_backend : str
        ``"grid"`` (default) uses the grids bundled with this package (the
        swisstopo CHGeo2004 geoid and the HTRANS grids), so height
        conversions work without any PROJ data download and reproduce
        REFRAME exactly.  ``"proj"`` resolves the CHGeo2004 geoid through
        PROJ's grid files instead (downloaded from the PROJ CDN on first
        use); compared with REFRAME it deviates by RMS 0.8 mm for LHN95 ↔
        Ellipsoid and RMS 9 mm (max ~5.5 cm) for LN02 at terrain height.
        See the "Validation against REFRAME" chapter of the documentation.
    grid_interpolation : str, optional
        Interpolation method for the ``"grid"`` backend: ``"bilinear"``,
        ``"biquadratic"`` or ``"bicubic"``.  Defaults to
        :data:`~swiss_coordinate_transform.pyreframe._geoid.DEFAULT_INTERPOLATION`
        (``"biquadratic"``, which reproduces the swisstopo REFRAME
        interpolation to ~0.001 mm).  Ignored for ``height_backend="proj"``.
    planimetry_backend : str
        ``"fineltra"`` (default) applies swisstopo's official FINELTRA
        transformation on the CHENyx06 triangle mesh bundled with this
        package, reproducing REFRAME exactly.  ``"proj"`` uses swisstopo's
        CHENyx06 NTv2 grid ``CHENyx06a.gsb`` through PROJ (as GeoTIFF from
        the PROJ CDN, downloaded on first use) with bilinear interpolation,
        an approximation that deviates from REFRAME by less than 1 cm for
        95 % of the points but by up to ~21 cm at isolated spots (106 mm at
        the projection origin in Bern).  Raises :exc:`ReframeError` if the
        grid is unavailable.  Only relevant for LV03 ↔ LV95.
    ln02_method : {"htrans", "combined"}
        Which model converts LN02 heights.  Only used when *alt_in* or
        *alt_out* is ``LN02`` and ``height_backend="grid"``.

        * ``"htrans"`` (default): REFRAME's HTRANS correction, which depends
          on the height of the point:
          ``H_LHN95 = H_LN02 + a + b · H_LN02``, with ``a`` and ``b`` from
          the bundled grids.  Reproduces REFRAME exactly at any height.
        * ``"combined"``: swisstopo's published 2D grid of geoid + HTRANS
          (``chgeo2004_htrans_LV95.agr``).  It ignores the height of the
          point and applies the correction for the terrain height instead:
          RMS 11 mm, max 55 mm at terrain height, up to 24 cm 1000 m above
          it.  Use it only to match software that uses this grid.

        ``height_backend="proj"`` always uses the combined grid and ignores
        this option.
    ln02_inverse : {"reframe", "exact"}
        Which formula converts heights *into* LN02 (``LHN95`` or
        ``Ellipsoid`` → ``LN02``).  Only used with ``ln02_method="htrans"``
        and ``height_backend="grid"``; the combined grid is exactly
        invertible anyway.  REFRAME's formula
        is not the exact inverse of LN02 → LHN95, so this option chooses
        between matching REFRAME and an exact round trip:

        * ``"reframe"`` (default): ``H_LN02 = H_LHN95 − (a + b · H_LHN95)``,
          as REFRAME computes it.  Same result as REFRAME, but converting a
          height to LHN95 and back to LN02 changes it by up to 0.1 mm.
        * ``"exact"``: ``H_LN02 = (H_LHN95 − a) / (1 + b)``.  The round trip
          is exact, but the result differs from REFRAME by up to 0.1 mm.

    Returns
    -------
    points_out : numpy.ndarray, shape (n_points, 3) or (3,)
        Transformed ``[east, north, height]`` rows in metres.
        Shape matches the input: 2-D for 2-D input, 1-D for 1-D input.
    inside_perimeter : numpy.ndarray of bool, shape (n_points,), or bool
        ``True`` where the CHENyx06 transformation was applied (point is
        within the official Swiss TLM perimeter).  ``False`` where a constant
        false-origin shift (±2'000'000 / ±1'000'000 m between LV03 and LV95)
        was used instead.  Height *conversions* (``alt_in != alt_out``) for
        such points fall outside the geoid grids and yield ``NaN``.

    Raises
    ------
    ReframeError
        If ``alt_in`` or ``alt_out`` is ``CHGeo98`` (no grid available), or if
        a required grid file cannot be located.
    ValueError
        If *points* does not have shape ``(n, 3)`` or ``(3,)``, if a frame
        argument is not a member (or value) of its enum, if
        *height_backend* is neither ``"proj"`` nor ``"grid"``, if
        *planimetry_backend* is neither ``"fineltra"`` nor ``"proj"``, or if
        *ln02_method* / *ln02_inverse* is not one of the values above.
    """
    pla_in = _as_enum(PlanimetricFrame, pla_in, "pla_in")
    pla_out = _as_enum(PlanimetricFrame, pla_out, "pla_out")
    alt_in = _as_enum(AltimetricFrame, alt_in, "alt_in")
    alt_out = _as_enum(AltimetricFrame, alt_out, "alt_out")
    if ln02_method not in ("htrans", "combined"):
        raise ValueError(
            f"ln02_method must be 'htrans' or 'combined'; got {ln02_method!r}"
        )
    if ln02_inverse not in ("reframe", "exact"):
        raise ValueError(
            f"ln02_inverse must be 'reframe' or 'exact'; got {ln02_inverse!r}"
        )
    if height_backend not in ("proj", "grid"):
        raise ValueError(
            f"height_backend must be 'proj' or 'grid'; got {height_backend!r}"
        )
    if planimetry_backend not in ("fineltra", "proj"):
        raise ValueError(
            "planimetry_backend must be 'fineltra' or 'proj'; "
            f"got {planimetry_backend!r}"
        )
    if alt_in == AltimetricFrame.CHGeo98 or alt_out == AltimetricFrame.CHGeo98:
        raise ReframeError(
            "AltimetricFrame.CHGeo98 is not supported: no public CHGeo98 grid "
            "is distributed with PROJ."
        )

    pts = np.asarray(points, dtype=float)
    squeeze = pts.ndim == 1
    if squeeze:
        pts = pts[np.newaxis, :]
    if pts.ndim != 2 or pts.shape[1] != 3:
        raise ValueError(
            f"points must have shape (n, 3) or (3,); got {np.asarray(points).shape}"
        )

    e, n, h = pts[:, 0], pts[:, 1], pts[:, 2]

    # Perimeter check on input coordinates
    inside = inside_tlm(e, n, pla_in)

    # --- planimetric ---
    if pla_in != pla_out:
        e_out, n_out = _planimetry(e, n, pla_in, pla_out, planimetry_backend)
        # REFRAME fallback: outside the TLM perimeter (or wherever the
        # CHENyx06 transformation could not be evaluated) apply the
        # constant false-origin shift.
        de = _FALSE_ORIGIN[pla_out][0] - _FALSE_ORIGIN[pla_in][0]
        dn = _FALSE_ORIGIN[pla_out][1] - _FALSE_ORIGIN[pla_in][1]
        fallback = (
            ~np.asarray(inside, dtype=bool)
            | ~np.isfinite(e_out)
            | ~np.isfinite(n_out)
        )
        if fallback.any():
            e_out = np.where(fallback, e + de, e_out)
            n_out = np.where(fallback, n + dn, n_out)
    else:
        e_out, n_out = e.copy(), n.copy()

    # --- altimetric ---
    if height_backend == "grid":
        from ._geoid import DEFAULT_INTERPOLATION, transform_height_grid

        h_out = transform_height_grid(
            e_out,
            n_out,
            h,
            pla_out,
            alt_in,
            alt_out,
            method=grid_interpolation or DEFAULT_INTERPOLATION,
            ln02_method=ln02_method,
            ln02_inverse=ln02_inverse,
        )
    else:
        h_out = _transform_height(
            e_out, n_out, h, pla_out, alt_in, alt_out, planimetry_backend
        )

    pts_out = np.column_stack([e_out, n_out, h_out])
    if squeeze:
        return pts_out[0], bool(np.asarray(inside)[0])
    return pts_out, np.asarray(inside)


def _transform_height(
    e: np.ndarray,
    n: np.ndarray,
    h: np.ndarray,
    pla: PlanimetricFrame,
    alt_in: AltimetricFrame,
    alt_out: AltimetricFrame,
    planimetry_backend: str = "fineltra",
) -> np.ndarray:
    """Apply the altimetric part of a :func:`compute_reframe` transformation.

    Dispatches to the appropriate height conversion strategy depending on the
    requested ``alt_in`` / ``alt_out`` combination:

    * **Identity** (``alt_in == alt_out``): returns *h* unchanged.
    * **LN02 ↔ LHN95**: delegates to :func:`height_transformer`, which uses a
      compound CRS to supply horizontal context to the PROJ ``vgridshift``.
    * **LN02 / LHN95 → Ellipsoid**: two-step route — compound CRS to CHTRF95
      geographic 3D (GRS80 height), then inverse Helmert to extract the Bessel
      1841 ellipsoidal height.
    * **Ellipsoid → LN02 / LHN95**: inverse two-step — forward Helmert to CHTRF95
      geographic 3D, then compound CRS to apply the CHGeo2004 geoid in reverse.

    Parameters
    ----------
    e : numpy.ndarray
        Easting coordinates in the *output* planimetric frame (metres).
        Used as the horizontal context for grid lookups.
    n : numpy.ndarray
        Northing coordinates in the *output* planimetric frame (metres).
    h : numpy.ndarray
        Input height values in metres, in the frame given by *alt_in*.
    pla : PlanimetricFrame
        Planimetric frame of *e* / *n* (the output frame after any planimetric
        transformation has been applied).
    alt_in : AltimetricFrame
        Source altimetric frame.
    alt_out : AltimetricFrame
        Target altimetric frame.
    planimetry_backend : str
        Backend for the LV03 → LV95 step needed when *pla* is an LV03 frame
        and the input height is ellipsoidal (see :func:`compute_reframe`).

    Returns
    -------
    numpy.ndarray
        Output height values in metres, in the frame given by *alt_out*.

    Raises
    ------
    ReframeError
        If the requested combination is not supported (e.g. ``CHGeo98``, or
        ``Ellipsoid`` paired with an unsupported target frame).
    """
    if alt_in == alt_out:
        return h.copy()

    if alt_in == AltimetricFrame.Ellipsoid:
        # Bessel 1841 ellipsoidal h (LV95 side) → LN02 or LHN95.
        #
        # Route:
        #   1. LV95 (E, N, h_Bessel) → CHTRF95 geographic 3D (lon, lat, h_GRS80)
        #      via the explicit Helmert pipeline (gpsref forward).
        #   2. CHTRF95 geographic 3D (EPSG:4937) → CompoundCRS(LV95 + alt_out)
        #      via PROJ's CHGeo2004 vgridshift (inverse direction).
        from pyproj.crs import CompoundCRS, CRS
        from pyproj.transformer import TransformerGroup
        from ._transformers import (
            _PLA_EPSG,
            _ALT_EPSG,
            _first_non_ballpark,
            gpsref_transformer,
        )

        alt_epsg_out = _ALT_EPSG.get(alt_out)
        if alt_epsg_out is None:
            raise ReframeError(
                f"AltimetricFrame.{alt_out.name} is not supported as a target "
                "when converting from Ellipsoid input."
            )

        # gpsref_transformer expects LV95 coordinates; convert from LV03 if needed.
        if pla != PlanimetricFrame.LV95:
            e_lv95, n_lv95 = _planimetry(
                e, n, pla, PlanimetricFrame.LV95, planimetry_backend
            )
        else:
            e_lv95, n_lv95 = e, n

        # Step 1: LV95 + Bessel h → CHTRF95 geographic 3D
        lon, lat, h_grs80 = transform_points(
            gpsref_transformer(from_lv95=True, geographic=True),
            e_lv95,
            n_lv95,
            h,
        )

        # Step 2: CHTRF95 geographic 3D → CompoundCRS(LV95 + alt_out) to get geoid h
        lv95_epsg = _PLA_EPSG[PlanimetricFrame.LV95]
        dst_crs = CompoundCRS(
            f"EPSG:{lv95_epsg}+EPSG:{alt_epsg_out}",
            [CRS.from_epsg(lv95_epsg), CRS.from_epsg(alt_epsg_out)],
        )
        tg = TransformerGroup(4937, dst_crs, always_xy=True)
        t2 = _first_non_ballpark(tg)
        if t2 is None:
            raise ReframeError(
                "Cannot convert from Ellipsoidal height: no grid-based PROJ "
                "pipeline available (CHGeo2004 geoid grids missing). Enable "
                "PROJ CDN access or use height_backend='grid'."
            )
        _, _, h_out = transform_points(
            t2,
            np.asarray(lon, dtype=float),
            np.asarray(lat, dtype=float),
            np.asarray(h_grs80, dtype=float),
        )
        return np.asarray(h_out, dtype=float)

    if alt_out == AltimetricFrame.Ellipsoid:
        # LN02/LHN95 → Bessel 1841 ellipsoidal height (as REFRAME defines "Ellipsoid"
        # for Swiss CRS).
        #
        # Route:
        #   1. CompoundCRS(projected + LN02/LHN95) → CHTRF95 geographic 3D (GRS80 h)
        #   2. Inverse Helmert CHTRF95 → LV95 Bessel → extract Bessel ellipsoidal h
        from pyproj.crs import CompoundCRS, CRS
        from pyproj.transformer import TransformerGroup
        from ._transformers import (
            _PLA_EPSG,
            _ALT_EPSG,
            _first_non_ballpark,
            gpsref_transformer,
        )

        pla_epsg = _PLA_EPSG[pla]
        alt_epsg = _ALT_EPSG.get(alt_in)
        if alt_epsg is None:
            raise ReframeError(
                f"AltimetricFrame.{alt_in.name} → Ellipsoid is not supported."
            )

        # Step 1: compound → CHTRF95 geographic 3D
        src_crs = CompoundCRS(
            f"EPSG:{pla_epsg}+EPSG:{alt_epsg}",
            [CRS.from_epsg(pla_epsg), CRS.from_epsg(alt_epsg)],
        )
        tg = TransformerGroup(src_crs, 4937, always_xy=True)
        t1 = _first_non_ballpark(tg)
        if t1 is None:
            raise ReframeError(
                "Cannot convert to Ellipsoidal height: no grid-based PROJ "
                "pipeline available (CHGeo2004 geoid grids missing). Enable "
                "PROJ CDN access or use height_backend='grid'."
            )
        lon, lat, h_grs80 = transform_points(t1, e, n, h)

        # Step 2: inverse Helmert CHTRF95 geographic → LV95 + extract Bessel h
        t2 = gpsref_transformer(from_lv95=False, geographic=True)
        _, _, h_out = transform_points(
            t2,
            np.asarray(lon, dtype=float),
            np.asarray(lat, dtype=float),
            np.asarray(h_grs80, dtype=float),
        )
        return np.asarray(h_out, dtype=float)

    # LN02 ↔ LHN95 (the normal case)
    t_alt = height_transformer(pla, alt_in, alt_out)
    if t_alt is None:
        return h.copy()
    _, _, h_out = transform_points(t_alt, e, n, h)
    return np.asarray(h_out, dtype=float)


# ---------------------------------------------------------------------------
# compute_gpsref
# ---------------------------------------------------------------------------


def compute_gpsref(
    points: Union[np.ndarray, list],
    transformation: ProjectionChange,
) -> np.ndarray:
    """Transform between LV95 and global CHTRF95 / CHTRS95 / ETRS89 coordinates.

    Mirrors the ``ComputeGpsref`` method of the swisstopo REFRAME DLL.
    The height conversion between Bessel 1841 ellipsoidal heights (LV95 side)
    and GRS80 ellipsoidal heights (CHTRF95 side) is handled by an explicit
    3-parameter Helmert pipeline, reproducing swisstopo's GPSREF algorithm.

    Parameters
    ----------
    points : array-like, shape (n_points, 3) or (3,)
        Input coordinates as ``[x, y, z]`` rows, where the column meaning
        depends on *transformation*:

        * LV95 input — ``[easting (m), northing (m), Bessel ellipsoidal h (m)]``
        * CHTRF95 geographic input — ``[longitude (°), latitude (°), GRS80 h (m)]``
        * CHTRF95 geocentric input — ``[X (m), Y (m), Z (m)]``

        A single point may be passed as a 1-D sequence of length 3.
    transformation : ProjectionChange
        Defines the transformation direction and the CHTRF95 coordinate type.
        See :class:`ProjectionChange` for all four options.

    Returns
    -------
    numpy.ndarray, shape (n_points, 3) or (3,)
        Transformed ``[x, y, z]`` rows.  Shape matches the input.

    Raises
    ------
    ReframeError
        If coordinates fall outside the supported transformation domain or a
        required PROJ resource is unavailable.
    ValueError
        If *points* does not have shape ``(n, 3)`` or ``(3,)``, or
        *transformation* is not a :class:`ProjectionChange` member (or value).
    """
    transformation = _as_enum(ProjectionChange, transformation, "transformation")
    pts = np.asarray(points, dtype=float)
    squeeze = pts.ndim == 1
    if squeeze:
        pts = pts[np.newaxis, :]
    if pts.ndim != 2 or pts.shape[1] != 3:
        raise ValueError(
            f"points must have shape (n, 3) or (3,); got {np.asarray(points).shape}"
        )

    xa, ya, za = pts[:, 0], pts[:, 1], pts[:, 2]

    from_lv95 = transformation in (
        ProjectionChange.LV95ToCHTRF95Geocentric,
        ProjectionChange.LV95ToCHTRF95Geographic,
    )
    geographic = transformation in (
        ProjectionChange.CHTRF95GeographicToLV95,
        ProjectionChange.LV95ToCHTRF95Geographic,
    )

    t = gpsref_transformer(from_lv95=from_lv95, geographic=geographic)
    x_out, y_out, z_out = transform_points(t, xa, ya, za)

    result = np.column_stack(
        [
            np.asarray(x_out, dtype=float),
            np.asarray(y_out, dtype=float),
            np.asarray(z_out, dtype=float),
        ]
    )
    if squeeze:
        return result[0]
    return result


# ---------------------------------------------------------------------------
# Combined callables: compute_reframe + compute_gpsref in one step
# ---------------------------------------------------------------------------

_PROJECTED_TO_GLOBAL = (
    ProjectionChange.LV95ToCHTRF95Geocentric,
    ProjectionChange.LV95ToCHTRF95Geographic,
)
_GLOBAL_TO_PROJECTED = (
    ProjectionChange.CHTRF95GeocentricToLV95,
    ProjectionChange.CHTRF95GeographicToLV95,
)


def _check_combined(name: str, inside, result: np.ndarray, fallback: str) -> None:
    """Reject results of a combined callable that cannot be reported otherwise.

    Raises :exc:`ReframeError` if any point lies outside the TLM perimeter, or
    if any output coordinate is not finite (e.g. inside the perimeter but
    outside the geoid grid, where the height conversion yields NaN).
    """
    if not np.all(inside):
        raise ReframeError(
            f"{name}: point(s) outside the Swiss TLM perimeter cannot be "
            f"converted. Use {fallback} directly if you need the "
            "constant-shift fallback behaviour."
        )
    if not np.all(np.isfinite(result)):
        raise ReframeError(
            f"{name}: point(s) could not be converted (non-finite result), "
            "e.g. because they lie outside the CHGeo2004 geoid grid "
            "(LV95 E 2 480 000 - 2 840 000, N 1 060 000 - 1 302 000) or the "
            f"input is not finite. Use {fallback} directly to get NaN for "
            "such points instead of an error."
        )


def projected_to_global(
    pla_in: PlanimetricFrame,
    alt_in: AltimetricFrame,
    transformation: ProjectionChange = ProjectionChange.LV95ToCHTRF95Geographic,
    height_backend: str = "grid",
    grid_interpolation: Optional[str] = None,
    planimetry_backend: str = "fineltra",
    ln02_method: str = "htrans",
    ln02_inverse: str = "reframe",
) -> Callable[[Union[np.ndarray, list]], np.ndarray]:
    """Build a callable converting Swiss projected coordinates to CHTRF95.

    Chains :func:`compute_reframe` (into LV95 + Bessel ellipsoidal height)
    and :func:`compute_gpsref` (into CHTRF95 geographic or geocentric).

    Parameters
    ----------
    pla_in : PlanimetricFrame
        Planimetric frame of the points the returned callable will accept.
    alt_in : AltimetricFrame
        Altimetric frame of the points the returned callable will accept.
    transformation : ProjectionChange
        Must be one of the ``LV95ToCHTRF95*`` variants; selects geographic
        vs. geocentric CHTRF95 output.
    height_backend : str
        Height-conversion backend passed to :func:`compute_reframe`:
        ``"grid"`` (default, bundled swisstopo geoid grids) or ``"proj"``.
    grid_interpolation : str, optional
        Interpolation method for the ``"grid"`` backend (``"bilinear"``,
        ``"biquadratic"`` or ``"bicubic"``); passed to
        :func:`compute_reframe`.  Defaults to ``"biquadratic"``.
    planimetry_backend : str
        LV03 ↔ LV95 backend passed to :func:`compute_reframe`:
        ``"fineltra"`` (default, bundled CHENyx06 mesh) or ``"proj"``.
    ln02_method : {"htrans", "combined"}
        Which model converts LN02 input heights; only used when *alt_in* is
        ``LN02`` and ``height_backend="grid"``.  ``"htrans"`` (default) reproduces REFRAME exactly at any
        height; ``"combined"`` uses swisstopo's 2D geoid + HTRANS grid, which
        ignores the height of the point (up to 55 mm off at terrain height).
        See :func:`compute_reframe`.
    ln02_inverse : {"reframe", "exact"}
        Has no effect here: this callable only converts heights *from* LN02,
        never into it.  Accepted for symmetry with
        :func:`global_to_projected`.

    Returns
    -------
    Callable[[array-like], numpy.ndarray]
        Takes ``[e, n, h]`` rows (or a single ``(3,)`` point) in the
        ``pla_in`` / ``alt_in`` frame and returns CHTRF95 coordinates.

    Raises
    ------
    ValueError
        Raised immediately if *transformation* is not one of the
        ``LV95ToCHTRF95*`` variants or a frame argument is not a member (or
        value) of its enum.
    ReframeError
        Raised **by the returned callable** when any input point lies outside
        the Swiss TLM perimeter: unlike :func:`compute_reframe`, the combined
        conversion has no ``inside`` flag to report the constant-shift
        fallback, so outside points are rejected instead of silently
        producing degraded CHTRF95 coordinates.  Also raised when any output
        coordinate is not finite, e.g. for points inside the perimeter but
        outside the CHGeo2004 geoid grid (where :func:`compute_reframe`
        returns a NaN height, which the 3D Helmert step propagates to all
        three coordinates).
    """
    pla_in = _as_enum(PlanimetricFrame, pla_in, "pla_in")
    alt_in = _as_enum(AltimetricFrame, alt_in, "alt_in")
    transformation = _as_enum(ProjectionChange, transformation, "transformation")
    if transformation not in _PROJECTED_TO_GLOBAL:
        raise ValueError(
            "projected_to_global requires "
            "transformation to be LV95ToCHTRF95Geocentric or "
            "LV95ToCHTRF95Geographic."
        )

    to_lv95_ellipsoid = partial(
        compute_reframe,
        pla_in=pla_in,
        pla_out=PlanimetricFrame.LV95,
        alt_in=alt_in,
        alt_out=AltimetricFrame.Ellipsoid,
        height_backend=height_backend,
        grid_interpolation=grid_interpolation,
        planimetry_backend=planimetry_backend,
        ln02_method=ln02_method,
        ln02_inverse=ln02_inverse,
    )
    to_global = partial(compute_gpsref, transformation=transformation)

    def _call(points: Union[np.ndarray, list]) -> np.ndarray:
        pts_lv95, inside = to_lv95_ellipsoid(points)
        result = to_global(pts_lv95)
        _check_combined(
            "projected_to_global", inside, result, "compute_reframe/compute_gpsref"
        )
        return result

    return _call


def global_to_projected(
    pla_out: PlanimetricFrame,
    alt_out: AltimetricFrame,
    transformation: ProjectionChange = ProjectionChange.CHTRF95GeographicToLV95,
    height_backend: str = "grid",
    grid_interpolation: Optional[str] = None,
    planimetry_backend: str = "fineltra",
    ln02_method: str = "htrans",
    ln02_inverse: str = "reframe",
) -> Callable[[Union[np.ndarray, list]], np.ndarray]:
    """Build a callable converting CHTRF95 coordinates to Swiss projected.

    Chains :func:`compute_gpsref` (into LV95 + Bessel ellipsoidal height)
    and :func:`compute_reframe` (into the requested Swiss frame).

    Parameters
    ----------
    pla_out : PlanimetricFrame
        Planimetric frame the returned callable will produce.
    alt_out : AltimetricFrame
        Altimetric frame the returned callable will produce.
    transformation : ProjectionChange
        Must be one of the ``CHTRF95*ToLV95`` variants; selects geographic
        vs. geocentric CHTRF95 input.
    height_backend : str
        Height-conversion backend passed to :func:`compute_reframe`:
        ``"grid"`` (default, bundled swisstopo geoid grids) or ``"proj"``.
    grid_interpolation : str, optional
        Interpolation method for the ``"grid"`` backend (``"bilinear"``,
        ``"biquadratic"`` or ``"bicubic"``); passed to
        :func:`compute_reframe`.  Defaults to ``"biquadratic"``.
    planimetry_backend : str
        LV03 ↔ LV95 backend passed to :func:`compute_reframe`:
        ``"fineltra"`` (default, bundled CHENyx06 mesh) or ``"proj"``.
    ln02_method : {"htrans", "combined"}
        Which model converts heights into LN02; only used when *alt_out* is
        ``LN02`` and ``height_backend="grid"``.  ``"htrans"`` (default) reproduces REFRAME exactly at any
        height; ``"combined"`` uses swisstopo's 2D geoid + HTRANS grid, which
        ignores the height of the point (up to 55 mm off at terrain height).
        See :func:`compute_reframe`.
    ln02_inverse : {"reframe", "exact"}
        Which formula converts heights into LN02; only used when *alt_out*
        is ``LN02``, ``ln02_method="htrans"`` and ``height_backend="grid"``.
        ``"reframe"`` (default)
        gives the same result as REFRAME; ``"exact"`` is the exact inverse of
        :func:`projected_to_global`'s LN02 conversion, so a height round
        trip through both callables closes to < 0.001 mm (with
        ``"reframe"``: up to 0.1 mm).  See :func:`compute_reframe`.

    Returns
    -------
    Callable[[array-like], numpy.ndarray]
        Takes CHTRF95 ``[x, y, z]`` rows (or a single ``(3,)`` point) and
        returns ``[e, n, h]`` in the ``pla_out`` / ``alt_out`` frame.

    Raises
    ------
    ValueError
        Raised immediately if *transformation* is not one of the
        ``CHTRF95*ToLV95`` variants or a frame argument is not a member (or
        value) of its enum.
    ReframeError
        Raised **by the returned callable** when any point falls outside the
        Swiss TLM perimeter after conversion to LV95: unlike
        :func:`compute_reframe`, the combined conversion has no ``inside``
        flag to report the constant-shift fallback, so outside points are
        rejected instead of silently producing degraded Swiss coordinates.
        Also raised when any output coordinate is not finite, e.g. for points
        inside the perimeter but outside the CHGeo2004 geoid grid (NaN
        height).
    """
    pla_out = _as_enum(PlanimetricFrame, pla_out, "pla_out")
    alt_out = _as_enum(AltimetricFrame, alt_out, "alt_out")
    transformation = _as_enum(ProjectionChange, transformation, "transformation")
    if transformation not in _GLOBAL_TO_PROJECTED:
        raise ValueError(
            "global_to_projected requires "
            "transformation to be CHTRF95GeocentricToLV95 or "
            "CHTRF95GeographicToLV95."
        )

    to_lv95_ellipsoid = partial(compute_gpsref, transformation=transformation)
    to_target = partial(
        compute_reframe,
        pla_in=PlanimetricFrame.LV95,
        pla_out=pla_out,
        alt_in=AltimetricFrame.Ellipsoid,
        alt_out=alt_out,
        height_backend=height_backend,
        grid_interpolation=grid_interpolation,
        planimetry_backend=planimetry_backend,
        ln02_method=ln02_method,
        ln02_inverse=ln02_inverse,
    )

    def _call(points: Union[np.ndarray, list]) -> np.ndarray:
        pts_lv95_ellipsoid = to_lv95_ellipsoid(points)
        pts_out, inside = to_target(pts_lv95_ellipsoid)
        _check_combined(
            "global_to_projected", inside, pts_out, "compute_gpsref/compute_reframe"
        )
        return pts_out

    return _call
