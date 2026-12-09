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
² LHN95 → LN02 uses REFRAME's formula by default, whose round trip closes to < 0.1 mm; `ln02_inverse="exact"` closes it exactly instead. The optional combined 2D grid (`ln02_method="combined"`) deviates by RMS 11 mm, max 55 mm at terrain height.

`CHGeo98` orthometric heights are **not supported** — no public grid ships with PROJ, so requesting them raises `ReframeError`.

### Height backends

**Which models are applied:** LHN95 ↔ ellipsoid uses swisstopo's **CHGeo2004** geoid. LN02 ↔ LHN95 uses **HTRANS**, the LN02 levelling-network correction, evaluated like REFRAME as `a(E, N) + b(E, N)·H` with the coefficients bundled in `pyreframe/data/htrans/` (`ln02_method="htrans"`, default). LN02 ↔ ellipsoid chains the two. How HTRANS works and how the coefficient grids were derived is described in the documentation page *HTRANS: LN02 ↔ LHN95* (`docs/htrans.rst`) and in `tools/htrans/README.md`.

Two parameters select variants (on `compute_reframe` and the combined callables):

- `ln02_inverse`: `"reframe"` (default) computes LHN95 → LN02 with REFRAME's formula, which is not the exact inverse (round trip LN02 → LHN95 → LN02 off by < 0.1 mm); `"exact"` uses the exact inverse, which closes the round trip but deviates from REFRAME by the same amount.
- `ln02_method="combined"`: swisstopo's 2D grid of geoid + HTRANS for a fixed reference height per node (`chgeo2004_htrans_*.agr`; in the grid filenames `htrans` marks this combined surface). It ignores the height dependence (see below).

Height conversions support two backends via the `height_backend` argument of `compute_reframe` (also accepted by `projected_to_global` / `global_to_projected`):

- `"grid"` (default) — reads the official swisstopo CHGeo2004 ESRI ASCII grids (`pyreframe/data/geoid/`) and the HTRANS coefficient grids (`pyreframe/data/htrans/`) bundled with the package, so **height conversions need no PROJ data download** and work fully offline. Points outside the grid extent get `NaN` heights.
- `"proj"` — resolves the CHGeo2004 geoid (combined surface for LN02) through PROJ's grid files, downloaded from the PROJ CDN on first use. It always uses the 2D LN02 grid.

The grid backend interpolates with a selectable method via `grid_interpolation` (also on the combined callables) or the `method` argument of `geoid_undulation`: `"biquadratic"` (default — the method used by swisstopo [1]; a transect probe reproduces the REFRAME service to ~0.001 mm), `"bilinear"`, or `"bicubic"`.

Compared with REFRAME, the bundled grids reproduce LHN95 ↔ Ellipsoid exactly (max 0.0002 mm, vs RMS 0.81 mm for the PROJ route), because they are evaluated at the same LV03 lookup position as REFRAME; LN02 paths are exact with the default HTRANS method, while the combined grid and the PROJ backend deviate by RMS 11 mm and 8.8 mm (maxima ≈ 5.5 cm).

### Planimetry backends

LV03 ↔ LV95 supports two backends via the `planimetry_backend` argument (also on the combined callables):

- `"fineltra"` (default) — swisstopo's FINELTRA transformation: the affine transformation of the CHENyx06 triangle that contains the point, using the triangle mesh published by swisstopo [7] and bundled with the package (`pyreframe/data/chenyx06/`, © swisstopo). It reproduces REFRAME exactly and needs no download. How the interpolation works, which open data are used and how the mesh is rebuilt is described in the documentation page *FINELTRA and the CHENyx06 mesh* (`docs/fineltra.rst`) and in `tools/chenyx06/README.md`.
- `"proj"` — swisstopo's official CHENyx06 grid (NTv2 file `CHENyx06a.gsb`, 30″ spacing), distributed by PROJ as GeoTIFF [3] and interpolated bilinearly, downloaded from the PROJ CDN on first use. It deviates from REFRAME by up to 46 mm (median 0.5 mm, 95 % ≤ 9.5 mm).

All default transformations therefore work fully offline. The bundled geoid grids are also exposed directly through `geoid_undulation(x, y, alt, horizontal)`, returning the CHGeo2004 undulation *N* (`h_ellipsoidal = H + N`, with *H* the LN02 Gebrauchshöhe or LHN95 orthometric height) relative to Bessel 1841 (`horizontal="LV95"`) or GRS80 (`horizontal="ETRS89"`).

## Accuracy and validation

All transformations were compared with swisstopo's authoritative implementation, the REFRAME web service [2], at 600 random points on Swiss territory at terrain height (223–3524 m). With the defaults, every transformation is reproduced exactly: LV03 ↔ LV95 (FINELTRA), LN02 ↔ LHN95 (HTRANS, also 1000 m above the terrain), the ellipsoidal heights and LV95 ↔ ETRS89. Residuals *package − REFRAME* remain only for the optional grid-based variants, for two distinct reasons:

- **LV03 ↔ LV95 with the optional NTv2 grid backend — interpolation method.** REFRAME interpolates the CHENyx06 distortion model linearly within the triangles of the CHENyx06 triangulation (FINELTRA); swisstopo's NTv2 grid `CHENyx06a.gsb` samples the same model on a regular 30″ (≈ 0.6 km × 0.9 km) grid, which PROJ interpolates bilinearly [3]. The FINELTRA field bends only along triangle edges; where its gradient changes abruptly, the grid smooths the kink. The residual correlates with the curvature of the distortion field (Spearman ρ = 0.73) but not with altitude (ρ = −0.05).
- **LN02 heights with the combined 2D grid — height-dependent HTRANS term.** HTRANS models LHN95 − LN02 as a position-dependent part plus a term −Δg<sub>Boug</sub>(x, y)·H proportional to the point height [1, 4]. REFRAME (and the default `ln02_method="htrans"`) evaluates it with the actual height (gradient −0.02 to 0.20 mm/m), whereas the distributed 2D grid was computed once per 1 km node with the heights of an elevation model [1]. The residual therefore grows with terrain roughness (RMS 3.3 mm below 800 m, 17 mm above 2500 m) and with the distance from the terrain (RMS 133 mm at terrain + 1000 m). Schlatter & Marti [1] state that this simplification costs up to 10 cm in the Jura, the Prealps and the high mountains.

For context, the official models themselves are approximations: CHENyx06 reproduces LV03 to ±3 cm on average [5], CHGeo2004 is accurate to 1–3 cm [6], and HTRANS deviates by up to 10–20 cm from existing LN02 heights away from the levelling lines [4]. The residuals of the optional grid variants are below these model uncertainties, except for LN02 conversions with the combined grid far from the terrain surface.

At the 30 largest Swiss cities, planimetry and LN02 heights are exact; the combined LN02 grid agrees there to 7.3 mm at most (RMS 1.9 mm). The NTv2 grid option agrees there to 22 mm at most and is not better than elsewhere, because the CHENyx06 triangles are smallest, and the distortion field bends most, around the cities.

![Horizontal residual vectors LV95 → LV03 of the NTv2 grid option at 600 random points](docs/_static/validation/planimetry_residual_vectors.png)

*Horizontal residual vectors of LV95 → LV03 (package − REFRAME) with the optional NTv2 grid backend at 600 random points, exaggerated 1.5 × 10⁶; grey: below 2 mm. The default FINELTRA backend has no residuals. Relief © swisstopo.*

The full analysis — method, results for every transformation and both height backends, figures and discussion — is in the documentation chapter *Validation against REFRAME* (`docs/validation.rst`). It is reproducible with the material in [`validation/`](validation/):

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

See [`docs/kinematic_transform.rst`](docs/kinematic_transform.rst) for the intended API and geodetic background.

## Install 

### Install via PyPI (once publicly available)

```bash
pip install swiss_coordinate_transform
```

Requires Python ≥ 3.12, pyproj ≥ 3.4 and numpy ≥ 1.21. The CHGeo2004 geoid grids, the HTRANS coefficient grids and the CHENyx06 triangle mesh are bundled with the package, so the default transformations need no download; only the optional `"proj"` backends fetch grids from the PROJ CDN on first use.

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

The combined callables return only the coordinate array (no `inside` flag), so they raise `ReframeError` for points outside the Swiss TLM perimeter instead of silently returning degraded coordinates; use `compute_reframe` / `compute_gpsref` directly if you need the constant-shift fallback.

## Documentation

Full guide and API reference: see the `docs/` directory (built with Sphinx) or the hosted Read the Docs site.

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

## References

1. Schlatter, A., Marti, U. (2005). Höhentransformation zwischen LHN95 und den Gebrauchshöhen LN02. *Geomatik Schweiz* 103(8), 450–453. https://doi.org/10.5169/seals-236251
2. swisstopo. REFRAME web service (REST API). https://www.swisstopo.admin.ch/en/rest-api-geoservices-reframe-web
3. PROJ contributors. PROJ-data: `ch_swisstopo` grids. https://github.com/OSGeo/PROJ-data/tree/master/ch_swisstopo
4. Willi, D., Schlatter, A., Marti, U., Guillaume, S. (2022). *Neues Schweizer Höhensystem, Teil I – Grundlagen, Stand der Technik und internationaler Vergleich*. swisstopo Report 22-07, Wabern.
5. swisstopo. Local Swiss reference frames. https://www.swisstopo.admin.ch/en/local-swiss-reference-frames
6. swisstopo. Geoid. https://www.swisstopo.admin.ch/en/geoid-en
7. swisstopo (2006). Transition of reference frames LV03 – LV95: triangular network (CHENyx06 and FINELTRA LV), map layer `ch.swisstopo.dreiecksvermaschung`. https://data.geo.admin.ch/ch.swisstopo.dreiecksvermaschung/data.zip

Further sources (EUREF'05 poster on LHN95, swisstopo formula document, PoC report 25-03) are listed in the documentation's *References* page.
