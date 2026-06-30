# swiss_coordinate_transform

Swiss geodetic coordinate and height transformations for Python — a cross-platform, pyproj/PROJ-based wrapper around swisstopo's official grids that mirrors the REFRAME DLL API.

| Operation                                     | Accuracy vs. REFRAME DLL |
| --------------------------------------------- | ------------------------ |
| LV03 ↔ LV95 planimetry (CHENyx06 NTv2 grid)   | ~1 cm                    |
| LN02 ↔ LHN95 heights (CHGeo2004 geoid grid)   | ~1 cm                    |
| LV95 ↔ CHTRF95 / ETRS89 (3-parameter Helmert) | sub-mm                   |

## Install

```bash
pip install swiss_coordinate_transform
```

Requires Python ≥ 3.8, pyproj ≥ 3.4 and numpy ≥ 1.21. Swiss grid files are downloaded automatically from the PROJ CDN on first use.

## Quick start

Points are `[easting, northing, height]` triples, passed as a single `(3,)` sequence or an `(n, 3)` array; the output shape matches the input.

```python
from swiss_coordinate_transform.pyreframe import (
    compute_reframe, compute_gpsref,
    PlanimetricFrame, AltimetricFrame, ProjectionChange,
)

# LV03 Military → LV95, orthometric height LN02 → LHN95
pts_out, inside = compute_reframe(
    [601000.0, 197500.0, 555.0],
    PlanimetricFrame.LV03_Military, PlanimetricFrame.LV95,
    AltimetricFrame.LN02, AltimetricFrame.LHN95,
)

# LV95 + Bessel ellipsoidal height → CHTRF95 / ETRS89 geographic
lon, lat, h = compute_gpsref(
    [2601000.03, 1197500.04, 554.335],
    ProjectionChange.LV95ToCHTRF95Geographic,
)
```

## Documentation

Full guide and API reference: see the `docs/` directory (built with Sphinx) orthe hosted Read the Docs site.

## Tests

```bash
pip install -e ".[dev]"
pytest
```
