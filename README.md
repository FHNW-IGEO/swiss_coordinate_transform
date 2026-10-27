# swiss_coordinate_transform

Swiss geodetic coordinate and height transformations for Python — a cross-platform, pyproj/PROJ-based wrapper around swisstopo's official grids that mirrors the REFRAME DLL API.

## Supported transformations

The working core lives in the `swiss_coordinate_transform.pyreframe` sub-package, which mirrors swisstopo's REFRAME DLL (`compute_reframe` for the national frames, `compute_gpsref` for the bridge to the global frame).

| Operation                                                                                                                      | Method                                                                                       | Accuracy vs. REFRAME DLL         |
| ------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------- | -------------------------------- |
| LV03 ↔ LV95 planimetry (incl. `LV03_Military`/`LV03_Civil`)                                                                    | CHENyx06 NTv2 distortion grid                                                                | ~1 cm                            |
| LN02 ↔ LHN95 heights                                                                                                           | bundled CHGeo2004 geoid, with the HTRANS correction applied on the LN02 side (default grids) | ≤ 7 mm at terrain height         |
| LN02 / LHN95 ↔ Ellipsoid (Bessel 1841) heights                                                                                 | bundled CHGeo2004 geoid + Helmert; HTRANS applied only for LN02 heights, not LHN95           | ≤ 7 mm (LN02) / ≤ 0.4 mm (LHN95) |
| LV95 planimetric coordinates + Bessel 1841 ellipsoidal height ↔ CHTRF95 / ETRS89 — geographic (lon/lat) and geocentric (X/Y/Z) | 3-parameter Helmert pipeline                                                                 | exact (sub-mm)                   |

`CHGeo98` orthometric heights are **not supported** — no public grid ships with PROJ, so requesting them raises `ReframeError`.

### Height backends

**Which geoid model is applied:** height conversions are based on swisstopo's **CHGeo2004** geoid model — for **LHN95** targets the *pure geoid* is used, while for **LN02** targets the *geoid combined with the HTRANS correction surface* (the LN02 levelling-network distortion model) is used. In the grid filenames, `htrans` always marks the combined LN02 surface (`chgeo2004_htrans_*.agr`, `ch_swisstopo_chgeo2004_*_LN02.tif`); files without it contain the pure geoid.

Height conversions support two backends via the `height_backend` argument of `compute_reframe` (also accepted by `projected_to_global` / `global_to_projected`):

- `"grid"` (default) — reads the official swisstopo CHGeo2004 ESRI ASCII grids bundled with the package (`pyreframe/data/geoid/`), so **height conversions need no PROJ data download** and work fully offline. Points outside the geoid grid extent get `NaN` heights.
- `"proj"` — resolves the CHGeo2004 geoid through PROJ's grid files, downloaded from the PROJ CDN on first use.

The grid backend interpolates with a selectable method via `grid_interpolation` (also on the combined callables) or the `method` argument of `geoid_undulation`: `"biquadratic"` (default — reproduces swisstopo's own interpolation to ~0.001 mm), `"bilinear"`, or `"bicubic"`.

**Validated accuracy** (against the swisstopo REFRAME REST service at 35 towns, true terrain heights): the bundled grids agree to ≤ 0.4 mm for LHN95 ↔ Ellipsoid and ≤ 7 mm for LN02 paths, versus ≤ 2.6 mm / ≤ 20 mm for the PROJ route. A transect probe inside a single grid cell showed swisstopo itself interpolates **biquadratically** — the default method reproduces the REFRAME service to ~0.001 mm, whereas bilinear deviates by up to ~1.4 mm where the geoid curvature is strong.

**Accuracy limit of LN02 conversions:** REFRAME's LN02 ↔ LHN95 conversion (HTRANS) is *height-dependent* — the correction changes linearly by up to ~0.14 mm per metre of input height in the high Alps. Any 2D grid, bundled or PROJ, freezes this correction at the terrain height of the elevation model used when the grid was computed. The ≤ 7 mm agreement at terrain height is therefore the intrinsic limit of the 2D-grid approach; for points far above or below ground the LN02 conversion drifts accordingly (~0.01–0.14 mm/m). Matching REFRAME exactly at arbitrary heights would require the full HTRANS model, which is not publicly available. LHN95 and ellipsoidal conversions have no height dependence and are unaffected.

Only the planimetric LV03 ↔ LV95 step still requires the PROJ CHENyx06 grid. The bundled grids are also exposed directly through `geoid_undulation(x, y, alt, horizontal)`, returning the CHGeo2004 undulation *N* (`h_ellipsoidal = H + N`, with *H* the LN02 Gebrauchshöhe or LHN95 orthometric height) relative to Bessel 1841 (`horizontal="LV95"`) or GRS80 (`horizontal="ETRS89"`).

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

Requires Python ≥ 3.12, pyproj ≥ 3.4 and numpy ≥ 1.21. The CHGeo2004 geoid grids for height conversions are bundled with the package; only the CHENyx06 grid for LV03 ↔ LV95 planimetry is downloaded automatically from the PROJ CDN on first use.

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

# LV03 Military → LV95, LN02 Gebrauchshöhe → LHN95 orthometric height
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

The second return value `inside` reports whether each point lies inside the official Swiss TLM perimeter. Outside points still get a valid LV03 ↔ LV95 conversion — the REFRAME constant false-origin shift (±2 000 000 / ±1 000 000 m) instead of CHENyx06 grid interpolation — but their *height conversions* fall outside the geoid grids and yield `NaN`.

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

The combined callables return only the coordinate array (no `inside` flag), so they raise `ReframeError` for points outside the Swiss TLM perimeter instead of silently returning degraded coordinates; use `compute_reframe` / `compute_gpsref` directly if you need the constant-shift fallback.

## Documentation

Full guide and API reference: see the `docs/` directory (built with Sphinx) or the hosted Read the Docs site.

## Tests

```bash
pip install -e ".[dev]"
pytest
```
