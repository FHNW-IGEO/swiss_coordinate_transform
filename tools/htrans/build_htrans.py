"""
Build the HTRANS grids bundled with ``swiss_coordinate_transform``.

REFRAME evaluates the LN02 -> LHN95 correction (HTRANS) as

    D(E, N, H) = a(E, N) + b(E, N) * H

with ``a`` and ``b`` interpolated biquadratically on a 1 km lattice and looked up at
the point's LV03 position (see ``make_node_list.py``). This script reads the
REFRAME results for every lattice node at H = 0 m and H = 1000 m and derives

    a = D(0),    b = (D(1000) - D(0)) / 1000.

Input: ``reframe_results.zip`` in this directory (the REFRAME output files
``htrans_nodes_lv03_h0_LHN95.csv`` and ``htrans_nodes_lv03_h1000_LHN95.csv``), or
the loose CSV files if the archive does not exist yet. With ``--archive`` the
loose files are packed into ``reframe_results.zip`` first.

REFRAME rejects the nodes on the boundary of the TLM perimeter (LV03 E = 460 000
or 868 000, N = 42 000 or 322 000; "out of definition's scope of CHGEO/HTRANS")
and returns the height unchanged. These nodes are dropped; the grids cover the
interior lattice 461 000 / 43 000 - 867 000 / 321 000 (LV03).

Output: ``src/swiss_coordinate_transform/pyreframe/data/htrans/htrans.npz`` with
``a`` [m] and ``b`` [m/m] (shape (279, 407), row index increasing northwards) and
the lattice origin ``x0``, ``y0`` (LV95 numbering of the LV03 lookup position,
i.e. LV03 + 2 000 000 / 1 000 000 m) and spacing ``cellsize``.

Usage (from the repository root)::

    python tools/htrans/build_htrans.py --archive   # pack the REFRAME results, then build
    python tools/htrans/build_htrans.py             # build from reframe_results.zip
    python tools/htrans/build_htrans.py --check     # only check htrans.npz against the archive
"""

from __future__ import annotations

import io
import re
import sys
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARCHIVE = HERE / "reframe_results.zip"
OUT = ROOT / "src" / "swiss_coordinate_transform" / "pyreframe" / "data" / "htrans" / "htrans.npz"
E_RANGE = (460_000, 868_000)  # TLM perimeter, LV03
N_RANGE = (42_000, 322_000)
STEP = 1_000
H1 = 1000.0
RESULT = re.compile(r"htrans_nodes_lv03_h(0|1000)_LHN95\.csv$")


def pack() -> None:
    """Pack the loose REFRAME result files into the archive."""
    files = sorted(p for p in HERE.iterdir() if RESULT.search(p.name))
    if not files:
        raise FileNotFoundError("no REFRAME result files found")
    with zipfile.ZipFile(ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in files:
            z.write(p, p.name)
    print(f"Packed {len(files)} files into {ARCHIVE.name} ({ARCHIVE.stat().st_size / 1e6:.1f} MB)")


def result_files() -> list:
    """(name, text) of all REFRAME result files, from the archive or the folder."""
    if ARCHIVE.exists():
        if any(RESULT.search(p.name) for p in HERE.iterdir()):
            print(f"  note: loose result files ignored, reading {ARCHIVE.name} (use --archive to pack them)")
        with zipfile.ZipFile(ARCHIVE) as z:
            return [(n, z.read(n).decode("utf-8-sig")) for n in z.namelist() if RESULT.search(n)]
    return [(p.name, p.read_text(encoding="utf-8-sig")) for p in HERE.iterdir() if RESULT.search(p.name)]


def build() -> dict:
    ne = (E_RANGE[1] - E_RANGE[0]) // STEP + 1
    nn = (N_RANGE[1] - N_RANGE[0]) // STEP + 1
    d = {0: np.full((nn, ne), np.nan), 1000: np.full((nn, ne), np.nan)}
    for name, text in result_files():
        h = int(RESULT.search(name).group(1))
        for line in io.StringIO(text):
            parts = line.strip().split(",")
            if len(parts) != 4:
                continue
            e, n, v = float(parts[1]), float(parts[2]), float(parts[3])
            d[h][round((n - N_RANGE[0]) / STEP), round((e - E_RANGE[0]) / STEP)] = v - h

    # REFRAME returns the height unchanged for rejected nodes (D == 0 at both heights)
    rejected = (d[0] == 0.0) & (d[1000] == 0.0)
    ring = np.zeros_like(rejected)
    ring[[0, -1], :] = True
    ring[:, [0, -1]] = True
    checks = {
        "lattice": (nn, ne),
        "nodes without result": int(np.isnan(d[0]).sum() + np.isnan(d[1000]).sum()),
        "rejected nodes": int(rejected.sum()),
        "rejected nodes == TLM boundary": bool((rejected == ring).all()),
    }
    a = d[0][1:-1, 1:-1]
    b = (d[1000][1:-1, 1:-1] - a) / H1
    checks["a range [mm]"] = (float(a.min() * 1e3), float(a.max() * 1e3))
    checks["b range [mm/m]"] = (float(b.min() * 1e3), float(b.max() * 1e3))
    for k, v in checks.items():
        print(f"  {k}: {v}")
    if checks["nodes without result"] or not checks["rejected nodes == TLM boundary"]:
        raise ValueError("grid check failed")
    return {
        "a": a,
        "b": b,
        "x0": np.float64(E_RANGE[0] + STEP + 2_000_000),
        "y0": np.float64(N_RANGE[0] + STEP + 1_000_000),
        "cellsize": np.float64(STEP),
    }


def main() -> None:
    args = sys.argv[1:]
    if "--archive" in args:
        pack()
    grids = build()
    if "--check" in args:
        with np.load(OUT) as bundled:
            same = sorted(bundled.files) == sorted(grids) and all(np.array_equal(bundled[k], grids[k]) for k in grids)
        if not same:
            raise SystemExit(f"{OUT.relative_to(ROOT)} does not match {ARCHIVE.name}; rebuild it")
        print(f"{OUT.relative_to(ROOT)} matches {ARCHIVE.name}")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT, **grids)
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KiB)")


if __name__ == "__main__":
    main()
