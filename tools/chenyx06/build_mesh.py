"""
Build the CHENyx06 triangle mesh bundled with ``swiss_coordinate_transform``.

FINELTRA, swisstopo's official LV03 <-> LV95 transformation, applies an affine
transformation within each triangle of the CHENyx06 triangulation, i.e. it
interpolates the vertex coordinates of both frames linearly (barycentrically).
This script assembles that mesh from two sources:

1. **Triangles** — swisstopo dataset "Transition of reference frames
   LV03 - LV95: Triangular network (CHENyx06 and FINELTRA LV)", map layer
   ``ch.swisstopo.dreiecksvermaschung`` (data status 31.12.2006), downloaded
   from ``DATA_URL`` and verified against ``DATA_SHA256``. The shapefile holds the triangles with their vertices in
   LV03 and the vertex names in the attribute ``Nom`` ("A/B/C", listed in
   *reverse* order of the polygon vertices). Only triangles of type
   ``CHENyx06`` are used; the 468 triangles of the older FINELTRA-LV network
   (1993) are superseded.
2. **LV95 vertex coordinates** — ``chenyx06_vertices_lv95.csv``: the vertex
   list ``chenyx06_vertices_lv03.csv`` (``Name,E,N,H``, generated from the
   shapefile; H is a dummy height) transformed LV03 -> LV95 with the swisstopo
   REFRAME service (December 2026). Because FINELTRA is affine within each
   triangle, it reproduces the vertices exactly, so these are the LV95
   coordinates of the mesh nodes.

Output: ``src/swiss_coordinate_transform/pyreframe/data/chenyx06/chenyx06.npz``
with the arrays ``lv03`` and ``lv95`` (vertex coordinates, shape (n, 2)),
``triangles`` (vertex indices, shape (m, 3), counter-clockwise) and ``names``
(vertex names).

Data © swisstopo, free geodata (OGD); use, redistribution and modification
are permitted provided the source is given ("© swisstopo").

Usage (from the repository root)::

    # step 1: list of the mesh vertices in LV03, to be transformed with REFRAME
    python tools/chenyx06/build_mesh.py --vertex-list
    # step 2: transform chenyx06_vertices_lv03.csv with REFRAME (LV03 -> LV95)
    #         and save the result as chenyx06_vertices_lv95.csv
    # step 3: build the mesh
    python tools/chenyx06/build_mesh.py
    # or only check that the bundled mesh matches the inputs
    python tools/chenyx06/build_mesh.py --check

See ``tools/chenyx06/README.md`` for details.
"""

from __future__ import annotations

import csv
import hashlib
import io
import struct
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA_URL = "https://data.geo.admin.ch/ch.swisstopo.dreiecksvermaschung/data.zip"
#: SHA-256 of the dataset the bundled mesh was built from (downloaded December 2026)
DATA_SHA256 = "f6b8f9a6e1592e0ab64e4208c81fb3db8beae465e6d8f17546d719fcebdc88bd"
DATA_ZIP = HERE / "download" / "data.zip"
SHAPE_STEM = "dreieksvermaschung_CHENyx06_FINELTRA"  # sic (swisstopo file name)
LV03_CSV = HERE / "chenyx06_vertices_lv03.csv"
LV95_CSV = HERE / "chenyx06_vertices_lv95.csv"
OUT = ROOT / "src" / "swiss_coordinate_transform" / "pyreframe" / "data" / "chenyx06" / "chenyx06.npz"
TLM_LV03 = (460_000.0, 42_000.0, 868_000.0, 322_000.0)


def download() -> Path:
    """Download the swisstopo dataset (once), check its checksum and return its path."""
    if not DATA_ZIP.exists():
        DATA_ZIP.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {DATA_URL}")
        req = urllib.request.Request(DATA_URL, headers={"User-Agent": "swiss_coordinate_transform-build/1.0"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            DATA_ZIP.write_bytes(resp.read())
    digest = hashlib.sha256(DATA_ZIP.read_bytes()).hexdigest()
    if digest != DATA_SHA256:
        raise ValueError(
            f"{DATA_ZIP} has SHA-256 {digest}, expected {DATA_SHA256}: swisstopo has changed "
            "the dataset (or the download is incomplete). Check the new data before updating DATA_SHA256."
        )
    return DATA_ZIP


def read_dbf(data: bytes) -> list:
    """Minimal dBASE III reader: list of dicts of stripped strings."""
    with io.BytesIO(data) as f:
        hdr = f.read(32)
        n, hlen, rlen = struct.unpack("<IHH", hdr[4:12])
        fields = []
        while True:
            d = f.read(32)
            if d[0] == 0x0D:
                break
            fields.append((d[:11].split(b"\0")[0].decode("ascii"), d[16]))
        f.seek(hlen)
        rows = []
        for _ in range(n):
            rec = f.read(rlen)
            pos, row = 1, {}
            for name, length in fields:
                row[name] = rec[pos : pos + length].decode("latin-1").strip()
                pos += length
            rows.append(row)
    return rows


def read_triangles(s: bytes) -> list:
    """Minimal shapefile reader for polygons with one closed 3-vertex ring."""
    off, tris = 100, []
    while off < len(s):
        _, clen = struct.unpack(">2i", s[off : off + 8])
        body = s[off + 8 : off + 8 + 2 * clen]
        off += 8 + 2 * clen
        nparts, npts = struct.unpack("<2i", body[36:44])
        if nparts != 1 or npts != 4:
            raise ValueError(f"unexpected polygon with {nparts} parts / {npts} points")
        pts = struct.unpack(f"<{2 * npts}d", body[44 + 4 * nparts : 44 + 4 * nparts + 16 * npts])
        tris.append([(pts[2 * i], pts[2 * i + 1]) for i in range(3)])
    return tris


def read_vertices(path: Path) -> dict:
    """``Name,E,N[,H]`` CSV (optional header) -> {name: (E, N)}."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.reader(f):
            if not row or row[0] == "Name":
                continue
            out[row[0]] = (float(row[1]), float(row[2]))
    return out


def signed_area(p: np.ndarray, tri: np.ndarray) -> np.ndarray:
    a, b, c = p[tri[:, 0]], p[tri[:, 1]], p[tri[:, 2]]
    return 0.5 * ((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]))


def read_mesh() -> tuple:
    """CHENyx06 triangles of the swisstopo dataset: (names, LV03 vertices, triangles).

    Only triangles of type ``CHENyx06`` that have not been eliminated are used.
    The attribute ``Nom`` ("A/B/C") lists the vertex names in reverse order of
    the polygon ring, so the names are matched to the ring vertices reversed.
    """
    with zipfile.ZipFile(download()) as z:
        rows = read_dbf(z.read(f"{SHAPE_STEM}.dbf"))
        geoms = read_triangles(z.read(f"{SHAPE_STEM}.shp"))
    if len(rows) != len(geoms):
        raise ValueError("attribute and geometry counts differ")

    index, names, c03, tris = {}, [], [], []
    for row, geom in zip(rows, geoms):
        if row["type"] != "CHENyx06" or row["JAHR_ELIM"] not in ("", "0"):
            continue
        tri = []
        for name, p in zip(reversed(row["Nom"].split("/")), geom):
            if name not in index:
                index[name] = len(names)
                names.append(name)
                c03.append(p)
            elif c03[index[name]] != p:
                raise ValueError(f"vertex {name} has inconsistent LV03 coordinates")
            tri.append(index[name])
        tris.append(tri)
    return names, np.array(c03), np.array(tris, dtype=np.int32)


def write_vertex_list(path: Path, height: float = 500.0) -> None:
    """Write the CHENyx06 vertices as ``Name,E,N,H`` (LV03, no header) for REFRAME.

    H is a dummy height: the REFRAME file tool requires one, and the
    planimetric result does not depend on it.
    """
    names, p03, _ = read_mesh()
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        for name, (e, n) in zip(names, p03):
            f.write(f"{name},{e:.3f},{n:.3f},{height:.3f}\n")
    print(f"Wrote {len(names)} vertices to {path}")


def build() -> dict:
    names, p03, tri = read_mesh()
    lv95 = read_vertices(LV95_CSV)
    missing = [k for k in names if k not in lv95]
    if missing:
        raise ValueError(f"{len(missing)} vertices missing in {LV95_CSV.name}, e.g. {missing[:3]}")
    p95 = np.array([lv95[k] for k in names])
    # counter-clockwise orientation in LV03
    a03 = signed_area(p03, tri)
    tri[a03 < 0] = tri[a03 < 0][:, [0, 2, 1]]
    a03, a95 = signed_area(p03, tri), signed_area(p95, tri)

    # --- consistency checks ---
    dup = len({tuple(p) for p in p03}) != len(p03)
    box = (TLM_LV03[2] - TLM_LV03[0]) * (TLM_LV03[3] - TLM_LV03[1])
    checks = {
        "vertices": len(p03),
        "triangles": len(tri),
        "duplicate LV03 positions": dup,
        "degenerate triangles (LV03)": int((a03 <= 0).sum()),
        "flipped triangles (LV95)": int((a95 <= 0).sum()),
        "mesh area / TLM box area": float(a03.sum() / box),
        "LV03 extent": (p03.min(0).tolist(), p03.max(0).tolist()),
        "max |LV95 - LV03 - (2e6, 1e6)| [m]": float(np.abs(p95 - p03 - (2e6, 1e6)).max()),
    }
    for k, v in checks.items():
        print(f"  {k}: {v}")
    if dup or (a03 <= 0).any() or (a95 <= 0).any() or abs(checks["mesh area / TLM box area"] - 1) > 1e-9:
        raise ValueError("mesh check failed")
    return {"lv03": p03, "lv95": p95, "triangles": tri, "names": np.array(names)}


def main() -> None:
    args = sys.argv[1:]
    if "--vertex-list" in args:
        write_vertex_list(LV03_CSV)
        return
    mesh = build()
    if "--check" in args:
        with np.load(OUT) as bundled:
            same = sorted(bundled.files) == sorted(mesh) and all(np.array_equal(bundled[k], mesh[k]) for k in mesh)
        if not same:
            raise SystemExit(f"{OUT.relative_to(ROOT)} does not match the inputs; rebuild it")
        print(f"{OUT.relative_to(ROOT)} matches the inputs")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT, **mesh)
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KiB)")


if __name__ == "__main__":
    main()
