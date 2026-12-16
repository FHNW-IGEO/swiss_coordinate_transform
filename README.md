# swiss_coordinate_transform

Swiss geodetic coordinate and height transformations for Python — a cross-platform implementation built on swisstopo's official data and pyproj/PROJ that mirrors the REFRAME DLL API and reproduces the REFRAME service exactly.

## Supported transformations

The working core lives in the `swiss_coordinate_transform.pyreframe` sub-package, which mirrors swisstopo's REFRAME DLL (`compute_reframe` for the national frames, `compute_gpsref` for the bridge to the global frame).

| Operation | Method | Agreement with REFRAME¹ |
| --- | --- | --- |
| LV03 ↔ LV95 planimetry (incl. `LV03_Military`/`LV03_Civil`) | FINELTRA on the bundled CHENyx06 triangle mesh | exact (< 10⁻⁶ mm) |
| LN02 ↔ LHN95 heights | height-dependent HTRANS from bundled coefficient grids (1 km), biquadratic | exact (< 0.001 mm) at any height² |
| LN02 / LHN95 ↔ Ellipsoid (Bessel 1841) heights | bundled CHGeo2004 geoid grid (+ HTRANS for LN02) | exact (max 0.0002 mm) |
| LV95 + Bessel 1841 ellipsoidal height ↔ CHTRF95 / ETRS89 — geographic (lon/lat) and geocentric (X/Y/Z) | 3-parameter Helmert translation | ≤ 0.01 mm (exact) |

¹ Absolute residuals *package − REFRAME* with respect to the swisstopo REFRAME web service at 600 random points on Swiss territory at terrain height; see [Accuracy and validation](#accuracy-and-validation).
² Both directions match REFRAME. REFRAME's formula for LHN95 → LN02 is not the exact inverse of LN02 → LHN95, so converting a height to LHN95 and back to LN02 returns it with an error of up to 0.1 mm. `ln02_inverse="exact"` removes this round-trip error; LHN95 → LN02 then differs from REFRAME by up to 0.1 mm. See [Height backends](#height-backends).

`CHGeo98` orthometric heights are **not supported** — no public grid ships with PROJ, so requesting them raises `ReframeError`.

### Height backends

**Which models are applied:** LHN95 ↔ ellipsoid uses swisstopo's **CHGeo2004** geoid. LN02 ↔ LHN95 uses **HTRANS**, the LN02 levelling-network correction, evaluated like REFRAME as `a(E, N) + b(E, N)·H` with the coefficients bundled in `pyreframe/data/htrans/` (`ln02_method="htrans"`, default). LN02 ↔ ellipsoid chains the two. How HTRANS works and how the coefficient grids were derived is described in the documentation page [*HTRANS: LN02 ↔ LHN95*](https://swiss-coordinate-transform.readthedocs.io/en/latest/htrans.html) and in [`tools/htrans/README.md`](https://github.com/FHNW-IGEO/swiss_coordinate_transform/blob/main/tools/htrans/README.md).

Two parameters of `compute_reframe`, `projected_to_global` and `global_to_projected` control LN02 conversions:

- `ln02_method` — the LN02 model:
  - `"htrans"` (default): HTRANS `a + b·H`, evaluated with the actual height of the point as in REFRAME; exact at any height.
  - `"combined"`: swisstopo's published 2D grid `chgeo2004_htrans_LV95.agr` (geoid + HTRANS), computed once per node for the height of an elevation model. It ignores the actual height: RMS 11 mm, max 55 mm at terrain height, up to 24 cm 1000 m above it. Use it only to reproduce results of software that uses this grid (e.g. PROJ/GIS software). `height_backend="proj"` always uses this grid.
- `ln02_inverse` — the formula for LHN95 → LN02 (with `ln02_method="htrans"`):
  - `"reframe"` (default): REFRAME's formula, `H_LN02 = H_LHN95 − (a + b·H_LHN95)`. Identical to REFRAME, but not the exact inverse: LN02 → LHN95 → LN02 returns the height with an error of up to 0.1 mm.
  - `"exact"`: the exact inverse, `H_LN02 = (H_LHN95 − a) / (1 + b)`. The round trip is exact, but LHN95 → LN02 differs from REFRAME by up to 0.1 mm.

Height conversions support two backends via the `height_backend` argument of `compute_reframe` (also accepted by `projected_to_global` / `global_to_projected`):

- `"grid"` (default) — reads the official swisstopo CHGeo2004 ESRI ASCII grids (`pyreframe/data/geoid/`) and the HTRANS coefficient grids (`pyreframe/data/htrans/`) bundled with the package, so **height conversions need no PROJ data download** and work fully offline. Points outside the grid extent get `NaN` heights.
- `"proj"` — resolves the CHGeo2004 geoid (combined surface for LN02) through PROJ's grid files, downloaded from the PROJ CDN on first use. It always uses the 2D LN02 grid.

The grid backend interpolates with a selectable method via `grid_interpolation` (also on the combined callables) or the `method` argument of `geoid_undulation`: `"biquadratic"` (default — the method used by swisstopo [1]; a transect probe reproduces the REFRAME service to ~0.001 mm), `"bilinear"`, or `"bicubic"`.

Compared with REFRAME, the bundled grids reproduce LHN95 ↔ Ellipsoid exactly (max 0.0002 mm, vs RMS 0.81 mm for the PROJ route), because they are evaluated at the same LV03 lookup position as REFRAME; LN02 paths are exact with the default HTRANS method, while the combined grid and the PROJ backend deviate by RMS 11 mm and 8.8 mm (maxima ≈ 5.5 cm).

### Planimetry backends

LV03 ↔ LV95 supports two backends via the `planimetry_backend` argument (also on the combined callables):

- `"fineltra"` (default) — swisstopo's FINELTRA transformation: the affine transformation of the CHENyx06 triangle that contains the point, using the triangle mesh published by swisstopo [7] and bundled with the package (`pyreframe/data/chenyx06/`, © swisstopo). It reproduces REFRAME exactly and needs no download. How the interpolation works, which open data are used and how the mesh is rebuilt is described in the documentation page [*FINELTRA and the CHENyx06 mesh*](https://swiss-coordinate-transform.readthedocs.io/en/latest/fineltra.html) and in [`tools/chenyx06/README.md`](https://github.com/FHNW-IGEO/swiss_coordinate_transform/blob/main/tools/chenyx06/README.md).
- `"proj"` — swisstopo's official CHENyx06 grid (NTv2 file `CHENyx06a.gsb`, 30″ spacing), distributed by PROJ as GeoTIFF [3] and interpolated bilinearly, downloaded from the PROJ CDN on first use. It deviates from REFRAME by less than 9.5 mm for 95 % of the points (median 0.5 mm), but by up to 21 cm at isolated spots, e.g. 106 mm at the projection origin in Bern.

All default transformations therefore work fully offline. The bundled geoid grids are also exposed directly through `geoid_undulation(x, y, alt, horizontal)`, returning the CHGeo2004 undulation *N* (`h_ellipsoidal = H + N`, with *H* the LN02 Gebrauchshöhe or LHN95 orthometric height) relative to Bessel 1841 (`horizontal="LV95"`) or GRS80 (`horizontal="ETRS89"`).

## Accuracy and validation

All transformations were compared with swisstopo's authoritative implementation, the REFRAME web service [2], at 600 random points on Swiss territory at terrain height (223–3524 m) and at the 30 largest Swiss cities. **With the default backends the package reproduces REFRAME exactly**: LV03 ↔ LV95 (FINELTRA) to below 10⁻⁶ mm, LN02 ↔ LHN95 (HTRANS) to below 0.001 mm at terrain height and 1000 m above it, the ellipsoidal heights to 0.0002 mm and LV95 ↔ ETRS89 to 0.008 mm.

The optional grid-based variants are kept for comparison with GIS software and earlier results. They use swisstopo's distributed grids instead of REFRAME's methods and therefore deviate from REFRAME:

| Option | Agreement with REFRAME |
| --- | --- |
| `planimetry_backend="proj"`: CHENyx06 as NTv2 grid | median 0.45 mm, 95 % ≤ 9.5 mm, max 46 mm at the 600 points; up to 21 cm at isolated spots (106 mm at the projection origin in Bern) |
| `ln02_method="combined"` or `height_backend="proj"`: combined 2D LN02 grid | RMS 11 mm, max 55 mm at terrain height; up to 24 cm 1000 m above it |

The NTv2 grid samples the CHENyx06 distortion field every 30″ and interpolates bilinearly, which smooths the kinks of the triangle-wise FINELTRA interpolation [3] and cannot resolve very small triangles around fixed points; a dense comparison at 200 000 points finds 0.09 % of them more than 46 mm off. The combined LN02 grid stores the height-dependent HTRANS term for one height per 1 km node, so it deviates in rugged terrain and away from the ground [1].

Maps of the residuals of every option are in the [validation notebook](https://github.com/FHNW-IGEO/swiss_coordinate_transform/blob/main/validation/reframe_validation.ipynb).

For context, the official models themselves are approximations: CHENyx06 reproduces LV03 to ±3 cm on average [5], CHGeo2004 is accurate to 1–3 cm [6], and HTRANS deviates by up to 10–20 cm from existing LN02 heights away from the levelling lines [4].

The full analysis — method, results for every transformation and backend option, maps of the optional variants and discussion — is in the documentation chapter [*Validation against REFRAME*](https://swiss-coordinate-transform.readthedocs.io/en/latest/validation.html). It is reproducible with the material in [`validation/`](https://github.com/FHNW-IGEO/swiss_coordinate_transform/tree/main/validation):

```bash
pip install -e ".[validation]"
python validation/reframe_validation.py --figures docs/_static/validation   # offline, from stored reference data
python validation/reframe_validation.py --collect --n 600 --seed 42         # new sample from the REFRAME service
jupyter notebook validation/reframe_validation.ipynb                        # interactive walk-through
```

The regression test `tests/test_reframe_reference.py` checks the residuals against the stored REFRAME reference values offline.

## Planned: kinematic (time-dependent) transformations

The `swiss_coordinate_transform.kinematic_transform` sub-package is a **placeholder** — importable today but exposing no functions yet. It is intended to add the **epoch (time) dimension** that `pyreframe`'s static transformations omit, based on swisstopo's [3D position transformations](https://www.swisstopo.admin.ch/en/transformations-3d-position):

- **Epoch propagation** — move coordinates between observation epochs using swisstopo's **CHKM95** velocity field (e.g. bring a GNSS measurement back to the ETRS89/CHTRS95 reference epoch 1993.0, or forward to a survey epoch).
- **Time-aware frame conversion** — convert between global frames realised at different epochs (ITRFyyyy ↔ ETRF / CHTRS95) including the associated epoch shift.
- **Interoperation with `pyreframe`** — hand epoch-corrected positions to `compute_gpsref` / `compute_reframe` for a full time-tagged-global → Swiss-national workflow.

See the documentation page [*Kinematic transformations*](https://swiss-coordinate-transform.readthedocs.io/en/latest/kinematic_transform.html) for the intended API and geodetic background.

## Install 

### Install via PyPI

```bash
pip install swiss_coordinate_transform
```

Requires Python ≥ 3.11, pyproj ≥ 3.4 and numpy ≥ 1.23.2. The CHGeo2004 geoid grids, the HTRANS coefficient grids and the CHENyx06 triangle mesh are bundled with the package, so the default transformations need no download; only the optional `"proj"` backends fetch grids from the PROJ CDN on first use.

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
import swiss_coordinate_transform as sct

# LV03 Military → LV95, LN02 Gebrauchshöhe → LHN95 orthometric height
pts_out, inside = sct.compute_reframe(
    [601000.0, 197500.0, 555.0],
    sct.PlanimetricFrame.LV03_Military, sct.PlanimetricFrame.LV95,
    sct.AltimetricFrame.LN02, sct.AltimetricFrame.LHN95,
)

# LV95 + Bessel ellipsoidal height → CHTRF95 / ETRS89 geographic
lon, lat, h = sct.compute_gpsref(
    [2601000.03, 1197500.04, 554.335],
    sct.ProjectionChange.LV95ToCHTRF95Geographic,
)
```

The second return value `inside` reports whether each point lies inside the official Swiss TLM perimeter. Outside points still get a valid LV03 ↔ LV95 conversion — the REFRAME constant false-origin shift (±2 000 000 / ±1 000 000 m) instead of the CHENyx06 transformation — but their *height conversions* fall outside the geoid grids and yield `NaN`.

### Combining both steps

`projected_to_global` / `global_to_projected` build a single callable that
chains `compute_reframe` (into/from LV95 + Bessel ellipsoidal height) and
`compute_gpsref`, for a one-call Swiss-national ↔ global conversion:

```python
import swiss_coordinate_transform as sct

# LV03 Military + LN02 → CHTRF95 / ETRS89 geographic, in one call
lv03_ln02_to_chtrf95_geographic = sct.projected_to_global(
    sct.PlanimetricFrame.LV03_Military, sct.AltimetricFrame.LN02,
    sct.ProjectionChange.LV95ToCHTRF95Geographic,
)
lon, lat, h = lv03_ln02_to_chtrf95_geographic([601000.0, 197500.0, 555.0])
```

The combined callables return only the coordinate array (no `inside` flag), so they raise `ReframeError` for points outside the Swiss TLM perimeter instead of silently returning degraded coordinates. They also raise when a result is not finite, e.g. for points inside the perimeter but outside the geoid grid. Use `compute_reframe` / `compute_gpsref` directly if you need the constant-shift fallback or NaN for such points.

## Documentation

Full guide, background and API reference: <https://swiss-coordinate-transform.readthedocs.io> (sources in [`docs/`](https://github.com/FHNW-IGEO/swiss_coordinate_transform/tree/main/docs), built with Sphinx).

## Tests

```bash
pip install -e ".[dev]"
pytest
```

The tests of the optional `"proj"` backends download PROJ grids from the PROJ CDN, so network access is required on a cold cache. The REFRAME reference test (`tests/test_reframe_reference.py`) runs offline against the stored reference data in `validation/data/`.

To measure the test coverage (via [pytest-cov](https://pytest-cov.readthedocs.io/), part of the `dev` extra):

```bash
pytest --cov=swiss_coordinate_transform --cov-report=term-missing   # summary + uncovered lines
pytest --cov=swiss_coordinate_transform --cov-report=html           # browsable report in htmlcov/
```

## Bundled data

The package ships swisstopo data: the CHGeo2004 geoid and combined HTRANS grids (`pyreframe/data/geoid/`), the CHENyx06 triangle mesh (`pyreframe/data/chenyx06/`, rebuilt with `tools/chenyx06/build_mesh.py`) and the HTRANS coefficient grids (`pyreframe/data/htrans/`, derived from REFRAME results with `tools/htrans/build_htrans.py`). Source: © swisstopo, free geodata under the swisstopo terms of use for open government data; see the README files in those directories.

## License

The source code is licensed under the [MIT License](https://github.com/FHNW-IGEO/swiss_coordinate_transform/blob/main/LICENSE). The bundled swisstopo data are not covered by it; they are used and redistributed under the swisstopo terms of use for free geodata and geoservices (OGD), reproduced in [`LICENSES/swisstopo-OGD.txt`](https://github.com/FHNW-IGEO/swiss_coordinate_transform/blob/main/LICENSES/swisstopo-OGD.txt), which require the source reference "© swisstopo".

## Development and use of AI

This package was developed with the assistance of Claude (Anthropic), an AI assistant, which was used for writing and reviewing code, tests and documentation. The design, the validation and the release are the responsibility of the author, who reviewed all changes. The correctness of the transformations does not rest on this process but on the validation against swisstopo's REFRAME service described in [Accuracy and validation](#accuracy-and-validation), which the test suite checks on every change.

## References

1. Schlatter, A., Marti, U. (2005). Höhentransformation zwischen LHN95 und den Gebrauchshöhen LN02. *Geomatik Schweiz* 103(8), 450–453. https://doi.org/10.5169/seals-236251
2. swisstopo. REFRAME web service (REST API). https://www.swisstopo.admin.ch/en/rest-api-geoservices-reframe-web
3. PROJ contributors. PROJ-data: `ch_swisstopo` grids. https://github.com/OSGeo/PROJ-data/tree/master/ch_swisstopo
4. Willi, D., Schlatter, A., Marti, U., Guillaume, S. (2022). *Neues Schweizer Höhensystem, Teil I – Grundlagen, Stand der Technik und internationaler Vergleich*. swisstopo Report 22-07, Wabern.
5. swisstopo. Local Swiss reference frames. https://www.swisstopo.admin.ch/en/local-swiss-reference-frames
6. swisstopo. Geoid. https://www.swisstopo.admin.ch/en/geoid-en
7. swisstopo (2006). Transition of reference frames LV03 – LV95: triangular network (CHENyx06 and FINELTRA LV), map layer `ch.swisstopo.dreiecksvermaschung`. https://data.geo.admin.ch/ch.swisstopo.dreiecksvermaschung/data.zip

Further sources (EUREF'05 poster on LHN95, swisstopo formula document, PoC report 25-03) are listed in the documentation's *References* page.
