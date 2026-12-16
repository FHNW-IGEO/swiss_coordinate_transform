"""
FINELTRA: triangle-wise affine LV03 <-> LV95 transformation on the CHENyx06 mesh.

swisstopo's official transformation between the reference frames LV03 and
LV95 (FINELTRA, as implemented in REFRAME) applies, within each triangle of
the CHENyx06 triangulation, the unique affine transformation that maps the
three vertices from one frame to the other. This is equivalent to barycentric
(linear) interpolation of the vertex coordinates, so the transformation is
continuous across triangle edges and exactly invertible.

The mesh (5944 vertices, 11882 triangles covering the TLM perimeter
460000/42000 - 868000/322000 in LV03) is bundled as
``data/chenyx06/chenyx06.npz``; see the README there for source and
licence (© swisstopo). It is loaded lazily on first use.
"""

from __future__ import annotations

from functools import lru_cache
from importlib import resources
from typing import Tuple

import numpy as np

_DATA = ("data", "chenyx06", "chenyx06.npz")
_CELL = 2000.0  # spatial-index cell size [m]
_EPS = 1e-9  # barycentric tolerance (points on edges belong to both triangles)
_CHUNK = 200_000  # points processed per vectorized block


class _Mesh:
    """Triangle mesh with a uniform-grid spatial index in one frame."""

    def __init__(self, src: np.ndarray, dst: np.ndarray, tri: np.ndarray) -> None:
        self.src, self.dst, self.tri = src, dst, tri
        a, b, c = src[tri[:, 0]], src[tri[:, 1]], src[tri[:, 2]]
        self.a = a
        self.ab, self.ac = b - a, c - a
        self.det = self.ab[:, 0] * self.ac[:, 1] - self.ac[:, 0] * self.ab[:, 1]
        da = dst[tri[:, 0]]
        self.da = da
        self.dab, self.dac = dst[tri[:, 1]] - da, dst[tri[:, 2]] - da

        lo = np.minimum(np.minimum(a, b), c)
        hi = np.maximum(np.maximum(a, b), c)
        self.origin = src.min(axis=0)
        span = src.max(axis=0) - self.origin
        self.shape = (np.floor(span / _CELL).astype(int) + 1).tolist()
        i0 = np.floor((lo - self.origin) / _CELL).astype(int)
        i1 = np.floor((hi - self.origin) / _CELL).astype(int)
        # (cell, triangle) pairs for every cell overlapped by a triangle's bbox
        cell_parts: list = []
        tri_parts: list = []
        nx = self.shape[0]
        for t in range(len(tri)):
            ix = np.arange(i0[t, 0], i1[t, 0] + 1)
            iy = np.arange(i0[t, 1], i1[t, 1] + 1)
            cc = (iy[:, None] * nx + ix[None, :]).ravel()
            cell_parts.append(cc)
            tri_parts.append(np.full(cc.size, t, dtype=np.int32))
        cells = np.concatenate(cell_parts)
        tris = np.concatenate(tri_parts)
        order = np.argsort(cells, kind="stable")
        self.cell_tri = tris[order]
        ncell = self.shape[0] * self.shape[1]
        self.cell_ptr = np.zeros(ncell + 1, dtype=np.int64)
        np.cumsum(np.bincount(cells, minlength=ncell), out=self.cell_ptr[1:])

    def transform(self, x: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Interpolate the target coordinates; NaN where no triangle contains the point."""
        out_x = np.full(x.shape, np.nan)
        out_y = np.full(x.shape, np.nan)
        found = np.zeros(x.shape, dtype=bool)
        for s in range(0, x.size, _CHUNK):
            sl = slice(s, s + _CHUNK)
            fx, fy, ok = self._transform_block(x[sl], y[sl])
            out_x[sl], out_y[sl], found[sl] = fx, fy, ok
        return out_x, out_y, found

    def _transform_block(self, x, y):
        nx, ny = self.shape
        ix = np.floor((x - self.origin[0]) / _CELL)
        iy = np.floor((y - self.origin[1]) / _CELL)
        # points exactly on the upper bound belong to the last cell
        ix = np.where(ix == nx, nx - 1, ix)
        iy = np.where(iy == ny, ny - 1, iy)
        valid = np.isfinite(ix) & np.isfinite(iy) & (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
        cell = np.zeros(x.shape, dtype=np.int64)
        cell[valid] = (iy[valid] * nx + ix[valid]).astype(np.int64)
        start = self.cell_ptr[cell]
        count = np.where(valid, self.cell_ptr[cell + 1] - start, 0)

        # flatten all (point, candidate triangle) pairs
        pt = np.repeat(np.arange(x.size), count)
        offs = np.arange(pt.size) - np.repeat(np.cumsum(count) - count, count)
        t = self.cell_tri[start[pt] + offs]
        dx = x[pt] - self.a[t, 0]
        dy = y[pt] - self.a[t, 1]
        det = self.det[t]
        l1 = (dx * self.ac[t, 1] - dy * self.ac[t, 0]) / det
        l2 = (self.ab[t, 0] * dy - self.ab[t, 1] * dx) / det
        inside = (l1 >= -_EPS) & (l2 >= -_EPS) & (l1 + l2 <= 1 + _EPS)

        hit = np.flatnonzero(inside)
        first_pt, first = np.unique(pt[hit], return_index=True)
        k = hit[first]  # first containing candidate of each located point
        tk = t[k]
        out_x = np.full(x.shape, np.nan)
        out_y = np.full(x.shape, np.nan)
        out_x[first_pt] = self.da[tk, 0] + l1[k] * self.dab[tk, 0] + l2[k] * self.dac[tk, 0]
        out_y[first_pt] = self.da[tk, 1] + l1[k] * self.dab[tk, 1] + l2[k] * self.dac[tk, 1]
        found = np.zeros(x.shape, dtype=bool)
        found[first_pt] = True
        return out_x, out_y, found


@lru_cache(maxsize=1)
def _load() -> dict:
    ref = resources.files("swiss_coordinate_transform.pyreframe").joinpath(*_DATA)
    with resources.as_file(ref) as path, np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in ("lv03", "lv95", "triangles", "names")}


@lru_cache(maxsize=2)
def _mesh(to_lv95: bool) -> _Mesh:
    d = _load()
    if to_lv95:
        return _Mesh(d["lv03"], d["lv95"], d["triangles"])
    return _Mesh(d["lv95"], d["lv03"], d["triangles"])


def lv03_to_lv95(e: np.ndarray, n: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """FINELTRA LV03 (military) -> LV95.

    Returns
    -------
    e95, n95 : numpy.ndarray
        LV95 coordinates; NaN where the point lies outside the mesh.
    found : numpy.ndarray of bool
        ``True`` where a containing triangle was found.
    """
    return _mesh(True).transform(np.asarray(e, float), np.asarray(n, float))


def lv95_to_lv03(e: np.ndarray, n: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """FINELTRA LV95 -> LV03 (military); see :func:`lv03_to_lv95`."""
    return _mesh(False).transform(np.asarray(e, float), np.asarray(n, float))
