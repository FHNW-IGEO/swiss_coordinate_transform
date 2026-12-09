# CHENyx06 mesh for FINELTRA

Builds the CHENyx06 triangle mesh bundled with the package
(`src/swiss_coordinate_transform/pyreframe/data/chenyx06/chenyx06.npz`), which the
default `planimetry_backend="fineltra"` uses for LV03 ↔ LV95. The method and the
data are described in the documentation page *FINELTRA and the CHENyx06 mesh*
(`docs/fineltra.rst`).

## Files

| File | Content |
|---|---|
| `build_mesh.py` | downloads the swisstopo dataset, writes the vertex list, builds and checks the mesh |
| `chenyx06_vertices_lv03.csv` | mesh vertices in LV03 (`Name,E,N,H`, no header, H = dummy 500 m) |
| `chenyx06_vertices_lv95.csv` | the same vertices transformed with REFRAME to LV95 (December 2026) |
| `download/` | the downloaded swisstopo dataset (not tracked by git) |

The committed LV03/LV95 lists also contain 253 vertices of the older FINELTRA-LV
network, which the mesh does not use; `--vertex-list` writes only the 5944
CHENyx06 vertices.

## Sources

- Triangles and LV03 vertices: swisstopo, *Transition of reference frames
  LV03 – LV95: triangular network (CHENyx06 and FINELTRA LV)*, map layer
  `ch.swisstopo.dreiecksvermaschung`, data status 31.12.2006,
  <https://data.geo.admin.ch/ch.swisstopo.dreiecksvermaschung/data.zip>.
- LV95 vertices: swisstopo REFRAME service (LV03 → LV95).

Free geodata of swisstopo (terms of use for free geodata and geoservices, OGD,
version 1.3.2021, `license.txt` in the dataset): use, redistribution and
modification permitted with attribution "© swisstopo".

## Rebuilding

From the repository root:

```bash
# 1. download the dataset and write the vertex list (LV03)
python tools/chenyx06/build_mesh.py --vertex-list

# 2. transform chenyx06_vertices_lv03.csv with REFRAME (LV03 -> LV95) and save
#    the result as chenyx06_vertices_lv95.csv (same format)

# 3. build and check the mesh
python tools/chenyx06/build_mesh.py
```

Step 3 prints the checks (vertex and triangle counts, duplicates, degenerate or
flipped triangles, coverage of the TLM perimeter) and stops if one fails. With
the committed files it reproduces the bundled `chenyx06.npz` byte for byte.
