# swiss_coordinate_transform

Swiss geodetic coordinate and height transformations for Python — a cross-platform, pyproj/PROJ-based wrapper around swisstopo's official grids that mirrors the REFRAME DLL API.

## Supported transformations

The working core lives in the `swiss_coordinate_transform.pyreframe` sub-package, which mirrors swisstopo's REFRAME DLL (`compute_reframe` for the national frames, `compute_gpsref` for the bridge to the global frame).

| Operation                                                             | Method                                           | Accuracy vs. REFRAME DLL |
| --------------------------------------------------------------------- | ------------------------------------------------ | ------------------------ |
| LV03 ↔ LV95 planimetry (incl. `LV03_Military`/`LV03_Civil`)           | CHENyx06 NTv2 distortion grid                    | ~1 cm                    |
| LN02 ↔ LHN95 heights                                                  | CHGeo2004 geoid (compound CRS)                   | ~1 cm                    |
| LN02 / LHN95 ↔ Ellipsoid (Bessel 1841) heights                        | CHGeo2004 geoid + Helmert via CHTRF95 geographic | ~1 cm                    |
| LV95 ↔ CHTRF95 / ETRS89 — geographic (lon/lat) and geocentric (X/Y/Z) | 3-parameter Helmert pipeline                     | exact (sub-mm)           |

`CHGeo98` orthometric heights are **not supported** — no public grid ships with PROJ, so requesting them raises `ReframeError`.

### Planned: kinematic (time-dependent) transformations

The `swiss_coordinate_transform.kinematic_transform` sub-package is a **placeholder** — importable today but exposing no functions yet. It is intended to add the **epoch (time) dimension** that `pyreframe`'s static transformations omit, based on swisstopo's [3D position transformations](https://www.swisstopo.admin.ch/en/transformations-3d-position):

- **Epoch propagation** — move coordinates between observation epochs using swisstopo's **CHKM95** velocity field (e.g. bring a GNSS measurement back to the ETRS89/CHTRS95 reference epoch 1993.0, or forward to a survey epoch).
- **Time-aware frame conversion** — convert between global frames realised at different epochs (ITRFyyyy ↔ ETRF / CHTRS95) including the associated epoch shift.
- **Interoperation with `pyreframe`** — hand epoch-corrected positions to `compute_gpsref` / `compute_reframe` for a full time-tagged-global → Swiss-national workflow.

See [`docs/kinematic_transform.rst`](docs/kinematic_transform.rst) for the intended API and geodetic background.

## Install 

### Install via PyPI (once publicly available)

```bash
pip install swiss_coordinate_transform
```

Requires Python ≥ 3.8, pyproj ≥ 3.4 and numpy ≥ 1.21. Swiss grid files are downloaded automatically from the PROJ CDN on first use.

### Install from a local repository

If you have the source checked out (e.g. for development or offline use), install it directly from the repository root:

```bash
# Clone, then install
git clone https://github.com/FHNW-IGEO/swiss_coordinate_transform.git
cd swiss_coordinate_transform
pip install .
```

For development, install in **editable** mode so source edits take effect without reinstalling, and include the test dependencies:

```bash
pip install -e ".[dev]"
```

You can also install straight from a local path or a Git URL without cloning first:

```bash
pip install path/to/swiss_coordinate_transform          # local directory
pip install git+https://github.com/FHNW-IGEO/swiss_coordinate_transform.git  # remote Git
```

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

### Combining both steps

`projected_to_global` / `global_to_projected` build a single callable that
chains `compute_reframe` (into/from LV95 + Bessel ellipsoidal height) and
`compute_gpsref`, for a one-call Swiss-national ↔ global conversion:

```python
from swiss_coordinate_transform.pyreframe import (
    projected_to_global,
    PlanimetricFrame, AltimetricFrame, ProjectionChange,
)

# LV03 Military + LN02 → CHTRF95 / ETRS89 geographic, in one call
lv03_ln02_to_chtrf95_geographic = projected_to_global(
    PlanimetricFrame.LV03_Military, AltimetricFrame.LN02,
    ProjectionChange.LV95ToCHTRF95Geographic,
)
lon, lat, h = lv03_ln02_to_chtrf95_geographic([601000.0, 197500.0, 555.0])
```

## Documentation

Full guide and API reference: see the `docs/` directory (built with Sphinx) or the hosted Read the Docs site.

## Tests

```bash
pip install -e ".[dev]"
pytest
```
