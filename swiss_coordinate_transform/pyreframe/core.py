"""
Core coordinate-transformation functions mirroring the REFRAME DLL API.

Accuracy vs. the official REFRAME DLL:
- Planimetry (LV03↔LV95):  ~1 cm  (PROJ NTv2 vs exact FINELTRA triangulation)
- Heights (LN02↔LHN95↔Ellipsoid): ~1 cm  (CHGeo2004 geoid + Helmert, via CompoundCRS)
- GPSREF (LV95↔CHTRF95):    exact  (Helmert pipeline matches DLL golden values)
"""

from __future__ import annotations

from typing import Tuple, Union

import numpy as np

from .enums import AltimetricFrame, PlanimetricFrame, ProjectionChange
from .exceptions import ReframeError
from ._perimeter import inside_tlm
from ._transformers import (
    gpsref_transformer,
    height_transformer,
    horizontal_transformer,
)

# ---------------------------------------------------------------------------
# compute_reframe
# ---------------------------------------------------------------------------


def compute_reframe(
    points: Union[np.ndarray, list],
    pla_in: PlanimetricFrame,
    pla_out: PlanimetricFrame,
    alt_in: AltimetricFrame,
    alt_out: AltimetricFrame,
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

    Returns
    -------
    points_out : numpy.ndarray, shape (n_points, 3) or (3,)
        Transformed ``[east, north, height]`` rows in metres.
        Shape matches the input: 2-D for 2-D input, 1-D for 1-D input.
    inside_perimeter : numpy.ndarray of bool, shape (n_points,), or bool
        ``True`` where the CHENyx06 grid interpolation was applied (point is
        within the official Swiss TLM perimeter).  ``False`` where a constant
        ±2'000'000 / ±1'000'000 m planimetric shift was used instead.

    Raises
    ------
    ReframeError
        If ``alt_in`` or ``alt_out`` is ``CHGeo98`` (no grid available), or if
        a required PROJ grid file cannot be located.
    ValueError
        If *points* does not have shape ``(n, 3)`` or ``(3,)``.
    """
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
        t_pla = horizontal_transformer(pla_in, pla_out)
        e_out, n_out = t_pla.transform(e, n)
        e_out = np.asarray(e_out, dtype=float)
        n_out = np.asarray(n_out, dtype=float)
    else:
        e_out, n_out = e.copy(), n.copy()

    # --- altimetric ---
    h_out = _transform_height(e_out, n_out, h, pla_out, alt_in, alt_out)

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
        from ._transformers import _PLA_EPSG, _ALT_EPSG, gpsref_transformer

        alt_epsg_out = _ALT_EPSG.get(alt_out)
        if alt_epsg_out is None:
            raise ReframeError(
                f"AltimetricFrame.{alt_out.name} is not supported as a target "
                "when converting from Ellipsoid input."
            )

        # gpsref_transformer expects LV95 coordinates; convert from LV03 if needed.
        if pla != PlanimetricFrame.LV95:
            e_lv95, n_lv95 = horizontal_transformer(
                pla, PlanimetricFrame.LV95
            ).transform(e, n)
            e_lv95 = np.asarray(e_lv95, dtype=float)
            n_lv95 = np.asarray(n_lv95, dtype=float)
        else:
            e_lv95, n_lv95 = e, n

        # Step 1: LV95 + Bessel h → CHTRF95 geographic 3D
        lon, lat, h_grs80 = gpsref_transformer(
            from_lv95=True, geographic=True
        ).transform(e_lv95, n_lv95, h)

        # Step 2: CHTRF95 geographic 3D → CompoundCRS(LV95 + alt_out) to get geoid h
        lv95_epsg = _PLA_EPSG[PlanimetricFrame.LV95]
        dst_crs = CompoundCRS(
            f"EPSG:{lv95_epsg}+EPSG:{alt_epsg_out}",
            [CRS.from_epsg(lv95_epsg), CRS.from_epsg(alt_epsg_out)],
        )
        tg = TransformerGroup(4937, dst_crs, always_xy=True)
        if not tg.transformers:
            raise ReframeError(
                "Cannot convert from Ellipsoidal height: no PROJ pipeline available."
            )
        _, _, h_out = tg.transformers[0].transform(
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
        from ._transformers import _PLA_EPSG, _ALT_EPSG, gpsref_transformer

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
        if not tg.transformers:
            raise ReframeError(
                "Cannot convert to Ellipsoidal height: no PROJ pipeline available."
            )
        t1 = tg.transformers[0]
        lon, lat, h_grs80 = t1.transform(e, n, h)

        # Step 2: inverse Helmert CHTRF95 geographic → LV95 + extract Bessel h
        t2 = gpsref_transformer(from_lv95=False, geographic=True)
        _, _, h_out = t2.transform(
            np.asarray(lon, dtype=float),
            np.asarray(lat, dtype=float),
            np.asarray(h_grs80, dtype=float),
        )
        return np.asarray(h_out, dtype=float)

    # LN02 ↔ LHN95 (the normal case)
    t_alt = height_transformer(pla, alt_in, alt_out)
    if t_alt is None:
        return h.copy()
    _, _, h_out = t_alt.transform(e, n, h)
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
        If *points* does not have shape ``(n, 3)`` or ``(3,)``.
    """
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
    x_out, y_out, z_out = t.transform(xa, ya, za)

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
