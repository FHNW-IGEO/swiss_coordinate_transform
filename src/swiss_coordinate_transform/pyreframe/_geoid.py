"""
Bundled CHGeo2004 geoid grids (swisstopo, ESRI ASCII Grid format).

Grid-backed height transformations that read the official swisstopo geoid
files shipped in ``data/geoid/`` directly, without requiring any PROJ grid
download (PROJ CDN / ``proj-data``).

Files (official swisstopo names — do not rename):

- ``chgeo2004_LV95.agr``        — LV95 E/N lookup, undulation Bessel 1841 → LHN95
- ``chgeo2004_htrans_LV95.agr`` — LV95 E/N lookup, undulation Bessel 1841 → LN02
  (CHGeo2004 combined with the HTRANS LN02 correction surface)
- ``chgeo2004_ETRS.agr``        — ETRS89 lon/lat lookup, undulation GRS80 → LHN95
- ``chgeo2004_htrans_ETRS.agr`` — ETRS89 lon/lat lookup, undulation GRS80 → LN02

Convention: the grid value ``N`` is the geoid undulation, i.e.
``h_ellipsoidal = H + N``, where ``H`` is the height in the respective
national frame (LN02 Gebrauchshöhe or LHN95 orthometric height).

The LV95/Bessel grids alone cover every height conversion offered by
:func:`~.core.compute_reframe` (LN02 ↔ LHN95 ↔ Bessel ellipsoidal); the
ETRS89/GRS80 grids are exposed through :func:`geoid_undulation` for direct
use with CHTRF95/ETRS89 ellipsoidal heights.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from .enums import AltimetricFrame, PlanimetricFrame
from .exceptions import ReframeError

_GRID_DIR = Path(__file__).parent / "data" / "geoid"

#: Supported grid interpolation methods.
INTERPOLATION_METHODS = ("bilinear", "biquadratic", "bicubic")

#: Default interpolation.  Biquadratic reproduces the swisstopo REFRAME
#: service to ~0.001 mm within grid cells; bilinear deviates by up to ~1.4 mm
#: where the geoid curvature is strong (all methods are identical at nodes).
DEFAULT_INTERPOLATION = "biquadratic"

# Official swisstopo filenames: "htrans" in the name marks the LN02 variant,
# otherwise the height frame is LHN95.
_GRID_FILES = {
    ("LV95", AltimetricFrame.LHN95): "chgeo2004_LV95.agr",
    ("LV95", AltimetricFrame.LN02): "chgeo2004_htrans_LV95.agr",
    ("ETRS89", AltimetricFrame.LHN95): "chgeo2004_ETRS.agr",
    ("ETRS89", AltimetricFrame.LN02): "chgeo2004_htrans_ETRS.agr",
}


class EsriAsciiGrid:
    """Minimal ESRI ASCII Grid reader with vectorized bilinear interpolation.

    Values are registered at cell centres: the centre of the lower-left cell
    is at ``(xllcorner + cellsize/2, yllcorner + cellsize/2)`` (or exactly at
    ``xllcenter/yllcenter`` when the header uses centre registration).

    Parameters
    ----------
    path : pathlib.Path or str
        Path to the ``.agr`` / ``.asc`` file.

    Attributes
    ----------
    x0, y0 : float
        Coordinates of the centre of the lower-left (south-west) cell.
    cellsize : float
        Grid spacing in the units of the horizontal frame (m or degrees).
    data : numpy.ndarray, shape (nrows, ncols)
        Grid values with row index increasing northwards; nodata as NaN.
    """

    def __init__(self, path: "Path | str") -> None:
        path = Path(path)
        header: dict = {}
        data_start = ""
        with open(path, "r") as f:
            for line in f:
                parts = line.split()
                if parts and parts[0][0].isalpha():
                    header[parts[0].lower()] = float(parts[1])
                else:
                    data_start = line
                    break
            raw = data_start + f.read()

        ncols = int(header["ncols"])
        nrows = int(header["nrows"])
        self.cellsize = header["cellsize"]
        if "xllcenter" in header:
            self.x0 = header["xllcenter"]
            self.y0 = header["yllcenter"]
        else:
            self.x0 = header["xllcorner"] + self.cellsize / 2.0
            self.y0 = header["yllcorner"] + self.cellsize / 2.0

        values = np.array(raw.split(), dtype=float)
        if values.size != nrows * ncols:
            raise ReframeError(
                f"Geoid grid {path.name}: expected {nrows * ncols} values, "
                f"found {values.size}."
            )
        data = values.reshape(nrows, ncols)
        nodata = header.get("nodata_value")
        if nodata is not None:
            data[data == nodata] = np.nan
        # File rows run north → south; flip so row index increases northwards.
        self.data = np.flipud(data)

    def interpolate(
        self, x: np.ndarray, y: np.ndarray, method: str = DEFAULT_INTERPOLATION
    ) -> np.ndarray:
        """Interpolate grid values at the given positions.

        All methods reproduce the node values exactly and differ only within
        cells: ``"bilinear"`` fits a plane per cell quadrant, ``"biquadratic"``
        a quadratic through the 3×3 nodes around the nearest node, and
        ``"bicubic"`` a Catmull-Rom cubic through the surrounding 4×4 nodes.

        Parameters
        ----------
        x : numpy.ndarray
            X coordinates (easting in metres or longitude in degrees,
            depending on the grid's horizontal frame).
        y : numpy.ndarray
            Y coordinates (northing in metres or latitude in degrees).
        method : str
            One of :data:`INTERPOLATION_METHODS`.

        Returns
        -------
        numpy.ndarray
            Interpolated values; NaN where a query point lies outside the
            grid extent or touches a nodata cell.

        Raises
        ------
        ReframeError
            If *method* is not a supported interpolation method.
        """
        if method not in INTERPOLATION_METHODS:
            raise ReframeError(
                f"Unknown interpolation method {method!r}; "
                f"expected one of {INTERPOLATION_METHODS}."
            )
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        nrows, ncols = self.data.shape

        fx = (x - self.x0) / self.cellsize
        fy = (y - self.y0) / self.cellsize

        valid = (fx >= 0.0) & (fx <= ncols - 1) & (fy >= 0.0) & (fy <= nrows - 1)
        fx = np.clip(fx, 0.0, ncols - 1)
        fy = np.clip(fy, 0.0, nrows - 1)

        if method == "bilinear":
            out = self._bilinear(fx, fy)
        elif method == "biquadratic":
            out = self._biquadratic(fx, fy)
        else:
            out = self._bicubic(fx, fy)
        return np.where(valid, out, np.nan)

    def _bilinear(self, fx: np.ndarray, fy: np.ndarray) -> np.ndarray:
        nrows, ncols = self.data.shape
        i0 = np.minimum(fx.astype(int), ncols - 2)
        j0 = np.minimum(fy.astype(int), nrows - 2)
        tx = fx - i0
        ty = fy - j0

        v00 = self.data[j0, i0]
        v01 = self.data[j0, i0 + 1]
        v10 = self.data[j0 + 1, i0]
        v11 = self.data[j0 + 1, i0 + 1]

        return (
            v00 * (1.0 - tx) * (1.0 - ty)
            + v01 * tx * (1.0 - ty)
            + v10 * (1.0 - tx) * ty
            + v11 * tx * ty
        )

    def _biquadratic(self, fx: np.ndarray, fy: np.ndarray) -> np.ndarray:
        # Quadratic through the 3×3 nodes centred on the nearest node.  At
        # the outermost half-cell the centre is clamped inwards (|u| ≤ 1),
        # where the quadratic still interpolates the window exactly.
        nrows, ncols = self.data.shape
        ic = np.clip(np.rint(fx).astype(int), 1, ncols - 2)
        jc = np.clip(np.rint(fy).astype(int), 1, nrows - 2)
        u = fx - ic
        v = fy - jc

        wu = (0.5 * u * (u - 1.0), 1.0 - u * u, 0.5 * u * (u + 1.0))
        wv = (0.5 * v * (v - 1.0), 1.0 - v * v, 0.5 * v * (v + 1.0))

        out = np.zeros_like(fx)
        for dj in (-1, 0, 1):
            for di in (-1, 0, 1):
                out += wv[dj + 1] * wu[di + 1] * self.data[jc + dj, ic + di]
        return out

    def _bicubic(self, fx: np.ndarray, fy: np.ndarray) -> np.ndarray:
        # Catmull-Rom cubic on the surrounding 4×4 nodes.  In the outermost
        # cell the window is clamped inwards and the cubic extrapolates
        # smoothly over at most one cell.
        nrows, ncols = self.data.shape
        i0 = np.clip(np.floor(fx).astype(int), 1, ncols - 3)
        j0 = np.clip(np.floor(fy).astype(int), 1, nrows - 3)
        t = fx - i0
        s = fy - j0

        def weights(t: np.ndarray) -> tuple:
            t2 = t * t
            t3 = t2 * t
            return (
                0.5 * (-t3 + 2.0 * t2 - t),
                0.5 * (3.0 * t3 - 5.0 * t2 + 2.0),
                0.5 * (-3.0 * t3 + 4.0 * t2 + t),
                0.5 * (t3 - t2),
            )

        wu = weights(t)
        wv = weights(s)

        out = np.zeros_like(fx)
        for dj in (-1, 0, 1, 2):
            for di in (-1, 0, 1, 2):
                out += wv[dj + 1] * wu[di + 1] * self.data[j0 + dj, i0 + di]
        return out


@lru_cache(maxsize=4)
def _load_grid(horizontal: str, alt: AltimetricFrame) -> EsriAsciiGrid:
    """Load (and cache) one bundled geoid grid.

    Parameters
    ----------
    horizontal : str
        ``"LV95"`` (E/N lookup, undulation relative to Bessel 1841) or
        ``"ETRS89"`` (lon/lat lookup, undulation relative to GRS80).
    alt : AltimetricFrame
        ``LN02`` or ``LHN95``.

    Returns
    -------
    EsriAsciiGrid
        The parsed grid, cached per (horizontal, alt) pair.

    Raises
    ------
    ReframeError
        If the combination is unsupported or the grid file is missing.
    """
    filename = _GRID_FILES.get((horizontal, alt))
    if filename is None:
        raise ReframeError(
            f"No bundled geoid grid for {horizontal}/{alt.name}. "
            "Supported: LV95 or ETRS89 with LN02 or LHN95."
        )
    path = _GRID_DIR / filename
    if not path.exists():
        raise ReframeError(
            f"Bundled geoid grid not found: {path}. Place the swisstopo "
            "CHGeo2004 ESRI ASCII grids in the data/geoid directory."
        )
    return EsriAsciiGrid(path)


def geoid_undulation(
    x: "np.ndarray | float",
    y: "np.ndarray | float",
    alt: AltimetricFrame,
    horizontal: str = "LV95",
    method: str = DEFAULT_INTERPOLATION,
) -> np.ndarray:
    """Interpolate the CHGeo2004 geoid undulation from the bundled grids.

    The undulation ``N`` satisfies ``h_ellipsoidal = H + N``, where ``H`` is
    the height in the frame given by *alt* (LN02 Gebrauchshöhe or LHN95
    orthometric height) and the ellipsoid is Bessel 1841 for
    ``horizontal="LV95"`` and GRS80 for ``horizontal="ETRS89"``.

    Parameters
    ----------
    x : float or numpy.ndarray
        Easting in metres (LV95) or longitude in degrees (ETRS89).
    y : float or numpy.ndarray
        Northing in metres (LV95) or latitude in degrees (ETRS89).
    alt : AltimetricFrame
        Height frame the undulation refers to: ``LN02`` (HTRANS-combined
        surface) or ``LHN95`` (pure CHGeo2004 geoid).
    horizontal : str
        ``"LV95"`` (default) or ``"ETRS89"``; selects the lookup frame and
        the reference ellipsoid.
    method : str
        Grid interpolation method, one of :data:`INTERPOLATION_METHODS`
        (``"bilinear"``, ``"biquadratic"``, ``"bicubic"``).  Defaults to
        :data:`DEFAULT_INTERPOLATION`.

    Returns
    -------
    numpy.ndarray
        Undulation values in metres; NaN outside the grid extent.

    Raises
    ------
    ReframeError
        If *alt* is not ``LN02``/``LHN95``, *horizontal* or *method* is
        unknown, or the grid file is missing.
    """
    grid = _load_grid(horizontal, alt)
    return grid.interpolate(
        np.asarray(x, dtype=float), np.asarray(y, dtype=float), method
    )


def _lookup_coords(
    e: np.ndarray, n: np.ndarray, pla: PlanimetricFrame
) -> "tuple[np.ndarray, np.ndarray]":
    """Grid lookup position as used by REFRAME: LV03 shifted by the false origin.

    REFRAME evaluates the CHGeo2004 grids at the point's **LV03** coordinates
    plus the constant false-origin offset 2 000 000 / 1 000 000 m, not at its
    LV95 coordinates. The two positions differ by the local CHENyx06
    distortion (up to 1.6 m), which changes the undulation by up to ~1 mm
    where the biquadratic stencil switches. LV95 input is therefore first
    transformed to LV03 with FINELTRA; outside the CHENyx06 mesh the constant
    shift applies (i.e. the LV95 coordinates are used unchanged).

    Parameters
    ----------
    e, n : numpy.ndarray
        Coordinates in the frame given by *pla* (metres).
    pla : PlanimetricFrame
        Planimetric frame of *e* / *n*.

    Returns
    -------
    tuple of numpy.ndarray
        ``(e_lookup, n_lookup)`` in the LV95 numbering of the grid files.
    """
    e = np.asarray(e, dtype=float)
    n = np.asarray(n, dtype=float)
    if pla == PlanimetricFrame.LV03_Military:
        return e + 2_000_000.0, n + 1_000_000.0
    if pla == PlanimetricFrame.LV03_Civil:
        # Bern observatory at 0/0 = LV03_Military minus 600000/200000
        return e + 2_600_000.0, n + 1_200_000.0
    from ._fineltra import lv95_to_lv03

    e03, n03, found = lv95_to_lv03(e, n)
    return (
        np.where(found, e03 + 2_000_000.0, e),
        np.where(found, n03 + 1_000_000.0, n),
    )


def transform_height_grid(
    e: np.ndarray,
    n: np.ndarray,
    h: np.ndarray,
    pla: PlanimetricFrame,
    alt_in: AltimetricFrame,
    alt_out: AltimetricFrame,
    method: str = DEFAULT_INTERPOLATION,
) -> np.ndarray:
    """Height conversion using the bundled swisstopo CHGeo2004 grids only.

    Grid-backed counterpart of the PROJ route in
    :func:`~.core._transform_height`.  All conversions reduce to undulation
    lookups in the LV95/Bessel grids:

    * **LN02 ↔ LHN95**: ``H_out = H_in + N_in − N_out``
    * **LN02 / LHN95 → Ellipsoid** (Bessel 1841): ``h = H + N_in``
    * **Ellipsoid → LN02 / LHN95**: ``H = h − N_out``

    As in REFRAME, the grids are evaluated at the point's LV03 position
    (see :func:`_lookup_coords`).

    Parameters
    ----------
    e : numpy.ndarray
        Easting coordinates in the frame given by *pla* (metres), used as
        horizontal context for the grid lookup.
    n : numpy.ndarray
        Northing coordinates (metres).
    h : numpy.ndarray
        Input heights in metres, in the frame given by *alt_in*.
    pla : PlanimetricFrame
        Planimetric frame of *e* / *n*.
    alt_in : AltimetricFrame
        Source altimetric frame.
    alt_out : AltimetricFrame
        Target altimetric frame.
    method : str
        Grid interpolation method, one of :data:`INTERPOLATION_METHODS`.
        Defaults to :data:`DEFAULT_INTERPOLATION`.

    Returns
    -------
    numpy.ndarray
        Output heights in metres, in the frame given by *alt_out*.
        NaN where a point lies outside the geoid grid extent.

    Raises
    ------
    ReframeError
        If *alt_in* / *alt_out* is not a supported combination of
        ``LN02``, ``LHN95`` and ``Ellipsoid``, or *method* is unknown.
    """
    if alt_in == alt_out:
        return h.copy()

    e_lv95, n_lv95 = _lookup_coords(e, n, pla)

    if alt_in == AltimetricFrame.Ellipsoid:
        n_out = geoid_undulation(e_lv95, n_lv95, alt_out, method=method)
        return np.asarray(h - n_out, dtype=float)

    if alt_out == AltimetricFrame.Ellipsoid:
        n_in = geoid_undulation(e_lv95, n_lv95, alt_in, method=method)
        return np.asarray(h + n_in, dtype=float)

    n_in = geoid_undulation(e_lv95, n_lv95, alt_in, method=method)
    n_out = geoid_undulation(e_lv95, n_lv95, alt_out, method=method)
    return np.asarray(h + n_in - n_out, dtype=float)
