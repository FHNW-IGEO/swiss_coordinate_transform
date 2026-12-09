# CHENyx06 triangle mesh (FINELTRA)

Triangular network used by the default `planimetry_backend="fineltra"` of
`compute_reframe` for LV03 ↔ LV95 (see `pyreframe/_fineltra.py`). Within each
triangle the transformation is the affine map of its three vertices, which
reproduces swisstopo's FINELTRA / REFRAME exactly.

`chenyx06.npz` (NumPy archive, no pickled objects):

| Array | Shape | Content |
|---|---|---|
| `lv03` | (5944, 2) | vertex coordinates in LV03 (E, N) [m] |
| `lv95` | (5944, 2) | vertex coordinates in LV95 (E, N) [m] |
| `triangles` | (11882, 3) int32 | vertex indices, counter-clockwise |
| `names` | (5944,) | swisstopo vertex names |

## Source and licence

- Triangles and LV03 vertices: swisstopo, *Transition of reference frames
  LV03 – LV95: triangular network (CHENyx06 and FINELTRA LV)*, map layer
  `ch.swisstopo.dreiecksvermaschung`, data status 31.12.2006,
  <https://data.geo.admin.ch/ch.swisstopo.dreiecksvermaschung/data.zip>.
  Only the 11 882 triangles of type `CHENyx06` are used.
- LV95 vertices: the LV03 vertices transformed with the swisstopo REFRAME
  service (December 2026); see `tools/chenyx06/`.

Data © swisstopo. Free geodata under the swisstopo terms of use for free
geodata and geoservices (OGD, version 1.3.2021, `license.txt` in the dataset):
use, redistribution and modification, including commercial use, are permitted
provided the source is given ("© swisstopo").

Rebuild with `tools/chenyx06/build_mesh.py`; see `tools/chenyx06/README.md`.
