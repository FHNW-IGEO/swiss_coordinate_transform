"""
Write the node lists for reconstructing swisstopo's HTRANS (LN02 <-> LHN95) with REFRAME.

REFRAME evaluates the LN02 -> LHN95 correction as ``D(E, N, H) = a(E, N) + b(E, N) * H``
(linear in the input height H to within 0.001 mm), where ``a`` and ``b`` are
interpolated biquadratically on a 1 km lattice and looked up at the point's LV03
position (plus the false origin 2 000 000 / 1 000 000 m). The lattice is that of
the bundled CHGeo2004 grids, but REFRAME's grids extend beyond them: at the edge
of the bundled grid and outside it, REFRAME is reproduced only with an unclamped
stencil on the extended lattice. The node list therefore covers the whole TLM
perimeter (LV03 460 000 / 42 000 - 868 000 / 322 000).

Transforming every node at two heights yields both grids: ``a = D(H0)`` and
``b = (D(H1) - D(H0)) / (H1 - H0)``. The other directions follow from them
(verified against REFRAME to 0.0 mm):

* LHN95 -> LN02:  ``H_LN02 = H_LHN95 - D(H_LHN95)`` (correction evaluated at the
  LHN95 height, not the exact inverse)
* LN02 -> Bessel: LN02 -> LHN95, then the CHGeo2004 geoid
* Bessel -> LN02: CHGeo2004 geoid to LHN95, then LHN95 -> LN02

This script writes one CSV per height (``Name,E,N,H``, no header) with the node
positions in **LV03**. Transform them with REFRAME from LV03 + LN02 to
LV03 + LHN95, keeping full precision, and save the results next to the inputs as
``htrans_nodes_lv03_h<H>_LHN95.csv`` (``..._missing_h<H>_LHN95.csv`` for the --missing lists).

Usage (from the repository root)::

    python tools/htrans/make_node_list.py            # all nodes
    python tools/htrans/make_node_list.py --missing  # only nodes without REFRAME results yet

Result files may be split (any file matching ``htrans_nodes_lv03*_h<H>*_LHN95.csv``
is used); nodes are matched by their LV03 coordinates.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEIGHTS = (0.0, 1000.0)
#: Node lattice in LV03 [m]: TLM perimeter, 1 km spacing (same lattice as the bundled grids)
E_RANGE = (460_000, 868_000)
N_RANGE = (42_000, 322_000)
STEP = 1_000


def transformed_nodes(h: float) -> set:
    """LV03 positions already contained in REFRAME results for height *h*."""
    done = set()
    for path in HERE.glob(f"htrans_nodes_lv03*_h{h:.0f}*_LHN95.csv"):
        with open(path, encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split(",")
                if len(parts) >= 3:
                    done.add((round(float(parts[1])), round(float(parts[2]))))
    return done


def main() -> None:
    missing_only = "--missing" in sys.argv[1:]
    es = range(E_RANGE[0], E_RANGE[1] + 1, STEP)
    ns = range(N_RANGE[0], N_RANGE[1] + 1, STEP)
    for h in HEIGHTS:
        done = transformed_nodes(h) if missing_only else set()
        suffix = "_missing" if missing_only else ""
        path = HERE / f"htrans_nodes_lv03{suffix}_h{h:.0f}.csv"
        count = 0
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            for j, n in enumerate(ns):
                for i, e in enumerate(es):
                    if (e, n) in done:
                        continue
                    f.write(f"n{j:03d}_{i:03d},{e},{n},{h:.0f}\n")
                    count += 1
        print(f"Wrote {path.name}: {count} nodes at H = {h:.0f} m")


if __name__ == "__main__":
    main()
