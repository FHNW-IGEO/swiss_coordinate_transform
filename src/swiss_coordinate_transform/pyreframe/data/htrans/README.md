# HTRANS coefficient grids (LN02 ↔ LHN95)

Grids used by the default `ln02_method="htrans"` of `compute_reframe` for
LN02 ↔ LHN95 (see `pyreframe/_geoid.py`). REFRAME's height correction is
linear in the LN02 height H:

    D(E, N, H) = a(E, N) + b(E, N) · H        H_LHN95 = H_LN02 + D

`a` and `b` are interpolated biquadratically on a 1 km lattice, looked up at
the LV03 position + (2 000 000, 1 000 000) m, exactly like the bundled
CHGeo2004 grids. This reproduces REFRAME to < 0.001 mm at any height.

`htrans.npz` (NumPy archive, no pickled objects):

| Array | Shape | Content |
|---|---|---|
| `a` | (279, 407) float64 | correction at H = 0 [m], row 0 = south |
| `b` | (279, 407) float64 | height gradient [m/m] |
| `x0`, `y0` | scalar | lower-left node, LV03 + offset: 2 461 000, 1 043 000 [m] |
| `cellsize` | scalar | 1000 [m] |

The lattice covers the LV03 nodes E 461 000 – 867 000, N 43 000 – 321 000.
Values are returned inside the open box E 460 000 – 868 000,
N 42 000 – 322 000 (REFRAME's domain; REFRAME rejects points on its edge).
In the outermost ~1.5 km of that box, outside Switzerland, the deviation from
REFRAME can reach 0.3 mm.

## Source and licence

The coefficients are not published as a file by swisstopo. They were derived
from results of the swisstopo REFRAME service (GeoSuite file tool, December
2026): every lattice node was transformed from LV03 + LN02 to LV03 + LHN95 at
H = 0 m and H = 1000 m, which gives `a = D(0)` and `b = (D(1000) - D(0)) / 1000`.
See `tools/htrans/`.

Data © swisstopo. Under the swisstopo terms of use for free geodata and
geoservices (OGD, version 1.3.2021,
<https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices>), swisstopo's free geodata and
geoservices may be used, distributed, enriched, processed and used
commercially, provided the source is given ("© swisstopo").

Rebuild with `tools/htrans/build_htrans.py`; see `tools/htrans/README.md`.
