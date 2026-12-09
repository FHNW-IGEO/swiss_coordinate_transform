# Rebuilding the HTRANS grids

These scripts derive the bundled HTRANS coefficient grids
(`src/swiss_coordinate_transform/pyreframe/data/htrans/htrans.npz`) from results
of the swisstopo REFRAME service. swisstopo does not publish HTRANS as a file,
but its model is simple enough to recover from REFRAME output.

## Model

REFRAME computes LN02 → LHN95 as `H_LHN95 = H + D(E, N, H)` with

    D(E, N, H) = a(E, N) + b(E, N) · H

- linear in the LN02 height H (non-linearity < 0.001 mm);
- `a` and `b` interpolated **biquadratically** on a **1 km lattice** with nodes
  at whole kilometres (the node positions of the bundled CHGeo2004 grids, but
  extending to the TLM perimeter);
- looked up at the point's **LV03** position + (2 000 000, 1 000 000) m, also
  for LV95 input (via FINELTRA).

The other directions, verified against REFRAME:

| Direction | REFRAME formula |
|---|---|
| LN02 → LHN95 | `H + a + b·H` |
| LHN95 → LN02 | `H − (a + b·H)`: correction at the LHN95 height, not the exact inverse |
| LN02 → Bessel | LN02 → LHN95, then + CHGeo2004 geoid |
| Bessel → LN02 | − CHGeo2004 geoid, then LHN95 → LN02 |

REFRAME's inverse leaves a round-trip error of `b · D`, at most ~0.1 mm in
Switzerland. The package reproduces it by default (`ln02_inverse="reframe"`);
`ln02_inverse="exact"` uses `(H − a) / (1 + b)` instead.

With two heights per node, both grids follow directly:
`a = D(0)` and `b = (D(1000) − D(0)) / 1000`.

## Steps

1. **Write the node lists** (from the repository root):

       python tools/htrans/make_node_list.py

   This writes `htrans_nodes_lv03_h0.csv` and `htrans_nodes_lv03_h1000.csv`
   (`Name,E,N,H`, no header, LV03): every 1 km node of the TLM perimeter
   LV03 460 000 / 42 000 – 868 000 / 322 000 (409 × 281 nodes) at H = 0 m and
   H = 1000 m.

2. **Transform them with REFRAME** (GeoSuite file tool): from LV03 + LN02 to
   LV03 + LHN95, with full output precision. Save the results next to the inputs
   as `htrans_nodes_lv03_h0_LHN95.csv` and `htrans_nodes_lv03_h1000_LHN95.csv`.
   Keep the log files.

   If a run is incomplete, `make_node_list.py --missing` writes
   `htrans_nodes_lv03_missing_h<H>.csv` with only the nodes that have no result
   yet. Save their results as `htrans_nodes_lv03_missing_h<H>_LHN95.csv`. Every
   file matching `htrans_nodes_lv03*_h<H>*_LHN95.csv` is used, and nodes are
   matched by their coordinates.

3. **Build the grids and archive the results:**

       python tools/htrans/build_htrans.py --archive

   `--archive` packs the REFRAME results and logs into `reframe_results.zip`
   (kept in git; the loose CSV and log files are ignored). Without `--archive`
   the script reads the zip if present, otherwise the loose files.

   The script checks that every node has a result and that the nodes REFRAME
   rejected are exactly the boundary ring.

## Boundary nodes

REFRAME rejects the 1376 nodes on the boundary of the TLM perimeter
(LV03 E = 460 000 or 868 000, N = 42 000 or 322 000) with the log warning
"out of definition's scope of CHGEO/HTRANS. Vertical transformation ignored",
and returns the height unchanged. They are dropped. The grid then covers the
interior lattice 461 000 / 43 000 – 867 000 / 321 000 (279 × 407 nodes).

Near the boundary, REFRAME's biquadratic stencil still uses the rejected ring
internally, which the bundled grid cannot. In the outermost ~1.5 km strip of the
perimeter, which lies outside Switzerland, the package therefore deviates from
REFRAME by up to 0.3 mm. Everywhere else the deviation is < 0.001 mm.

## Licence

Results of the swisstopo REFRAME service, © swisstopo. See
`src/swiss_coordinate_transform/pyreframe/data/htrans/README.md`.
