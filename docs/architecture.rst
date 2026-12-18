Package structure
=================

This page describes how the package is laid out and how the pieces fit
together. It is aimed at contributors and anyone who wants to understand or
extend the internals.

Module layout
-------------

.. code-block:: text

   swiss_coordinate_transform/                 # top-level package
   ├── __init__.py                       # re-exports the public API
   ├── pyreframe/                        # the REFRAME-compatible sub-package
   │   ├── __init__.py                   # public API of the sub-package
   │   ├── core.py                       # compute_reframe / compute_gpsref / projected_to_global / global_to_projected
   │   ├── enums.py                      # PlanimetricFrame, AltimetricFrame, ProjectionChange
   │   ├── exceptions.py                 # ReframeError
   │   ├── _transformers.py              # cached pyproj.Transformer factories (internal)
   │   ├── _perimeter.py                 # Swiss TLM perimeter check (internal)
   │   ├── _fineltra.py                  # FINELTRA on the bundled CHENyx06 mesh (internal)
   │   ├── _geoid.py                     # bundled CHGeo2004 / HTRANS grids + height transforms (internal)
   │   ├── data/chenyx06/                # CHENyx06 triangle mesh (FINELTRA)
   │   ├── data/geoid/                   # official swisstopo CHGeo2004 (+ HTRANS) ESRI ASCII grids
   │   ├── data/htrans/                  # HTRANS coefficient grids a, b (derived from REFRAME)
   │   └── py.typed                      # PEP 561 marker (ships type information)
   └── kinematic_transform/              # placeholder: kinematic (time-dependent) transforms
       └── __init__.py                   # planned CHKM95 epoch handling — no public API yet

The top-level :mod:`swiss_coordinate_transform` package is a thin shell: it re-exports
the public names from :mod:`swiss_coordinate_transform.pyreframe`, so
``import swiss_coordinate_transform as sct`` followed by ``sct.compute_reframe(...)``
(the convention used throughout this documentation),
``from swiss_coordinate_transform import compute_reframe`` and
``from swiss_coordinate_transform.pyreframe import compute_reframe`` all work.

Public vs. internal
-------------------

**Public API** (stable, documented in :doc:`api/index`):

* :func:`~swiss_coordinate_transform.pyreframe.compute_reframe`
* :func:`~swiss_coordinate_transform.pyreframe.compute_gpsref`
* :func:`~swiss_coordinate_transform.pyreframe.projected_to_global`
* :func:`~swiss_coordinate_transform.pyreframe.global_to_projected`
* :class:`~swiss_coordinate_transform.pyreframe.PlanimetricFrame`
* :class:`~swiss_coordinate_transform.pyreframe.AltimetricFrame`
* :class:`~swiss_coordinate_transform.pyreframe.ProjectionChange`
* :class:`~swiss_coordinate_transform.pyreframe.ReframeError`
* :func:`~swiss_coordinate_transform.pyreframe.geoid_undulation`

**Internal modules** (prefixed with ``_``; documented in
:doc:`api/internals` for contributors, but not part of the stable API):

* ``_transformers`` — builds and caches the PROJ transformers.
* ``_perimeter`` — the TLM bounding-box check.
* ``_fineltra`` — loads the bundled CHENyx06 triangle mesh and implements the
  default ``"fineltra"`` planimetry backend (point location and barycentric
  interpolation).
* ``_geoid`` — reads the bundled CHGeo2004 grids and HTRANS coefficient grids
  and implements the default ``"grid"`` height backend with selectable
  interpolation (height-dependent HTRANS for LN02, :doc:`htrans`).

How a ``compute_reframe`` call flows
------------------------------------

.. code-block:: text

   compute_reframe(points, pla_in, pla_out, alt_in, alt_out)
     │
     ├─ validate shape, reject CHGeo98
     ├─ inside_tlm(e, n, pla_in)            ── _perimeter.py
     │
     ├─ planimetric step (if pla_in != pla_out)
     │     planimetry_backend="fineltra" (default)
     │        → _fineltra.lv03_to_lv95 / lv95_to_lv03: locate the CHENyx06
     │          triangle, interpolate the vertex coordinates (exact REFRAME)
     │     planimetry_backend="proj"
     │        → horizontal_transformer(pla_in, pla_out) ── _transformers.py
     │          (CHENyx06 NTv2 grid)
     │     outside the TLM perimeter: constant false-origin shift
     │
     └─ altimetric step
           │
           ├─ height_backend="grid" (default) → _geoid.transform_height_grid(...)
           │     lookup at the LV03 position in the bundled grids,
           │     interpolation per grid_interpolation (default biquadratic):
           │     LHN95 ↔ Ellipsoid: CHGeo2004 geoid
           │     LN02 ↔ LHN95: HTRANS a + b·H (ln02_method="htrans", default;
           │        inverse per ln02_inverse) or the combined 2D grid
           │        (ln02_method="combined")
           │     LN02 ↔ Ellipsoid: both chained
           │
           └─ height_backend="proj"           → _transform_height(...)
                 ├─ identity                  → height unchanged
                 ├─ LN02 ↔ LHN95              → height_transformer (CompoundCRS + CHGeo2004)
                 ├─ * → Ellipsoid             → CompoundCRS to CHTRS95/ETRS89 3D, inverse Helmert
                 └─ Ellipsoid → *             → forward Helmert, CompoundCRS inverse geoid

How a ``compute_gpsref`` call flows
-----------------------------------

.. code-block:: text

   compute_gpsref(points, transformation)
     │
     ├─ validate shape
     ├─ derive (from_lv95, geographic) from the ProjectionChange enum
     └─ transform_points(gpsref_transformer(from_lv95, geographic), x, y, z)
                                               ── _transformers.py (explicit Helmert pipeline)

``projected_to_global`` / ``global_to_projected``
--------------------------------------------------

Convenience factories that chain the two calls above into a single callable:

.. code-block:: text

   projected_to_global(pla_in, alt_in, transformation, ...)
     └─ returns _call(points):
           ├─ compute_reframe(points, pla_in→LV95, alt_in→Ellipsoid)
           └─ compute_gpsref(..., transformation)      # LV95 → CHTRS95/ETRS89

   global_to_projected(pla_out, alt_out, transformation, ...)
     └─ returns _call(points):
           ├─ compute_gpsref(points, transformation)   # CHTRS95/ETRS89 → LV95
           └─ compute_reframe(..., LV95→pla_out, Ellipsoid→alt_out)

Unlike ``compute_reframe``, the returned callables raise :class:`~swiss_coordinate_transform.pyreframe.ReframeError`
for points outside the Swiss TLM perimeter instead of returning an ``inside``
flag, since there is no single frame left to report the constant-shift
fallback against. For the same reason they raise when any output coordinate
is not finite (e.g. a point inside the perimeter but outside the geoid grid).

Design decisions
----------------

A few non-obvious choices drive the implementation:

Compound CRS for heights
   Direct 1-D vertical-CRS transformations (e.g. EPSG:5728 → EPSG:5729) do not
   work in PROJ because the ``vgridshift`` geoid lookup needs a horizontal
   position. The package therefore builds a :class:`pyproj.crs.CompoundCRS`
   (projected + vertical) so PROJ can locate the point on the geoid grid.

Explicit Helmert pipeline for GPSREF
   PROJ's built-in *CH1903+ to CHTRS95 (1)* operation is 2D-only, so the package
   uses an explicit 3-parameter pipeline (see :doc:`concepts`).

Non-ballpark operation selection
   When pyproj offers several candidate operations, the factory skips any whose
   description is a "Ballpark" (approximate) transformation and selects the
   grid-based operation instead. If only a ballpark operation remains
   (typically because the grid is missing and PROJ network access is off), it
   raises :class:`~swiss_coordinate_transform.pyreframe.ReframeError` rather
   than return approximate results.

LRU caching
   Transformer construction is expensive, so every factory is wrapped in
   :func:`functools.lru_cache`, keyed by its frame arguments. See
   :doc:`user_guide` for the performance implications.

Vectorisation and shape handling
   ``core`` normalises input to a 2-D ``(n, 3)`` array, runs the whole batch
   through PROJ at once, then squeezes the result back to 1-D when the caller
   passed a single point.

Testing
-------

The test suite under ``tests/`` checks the transformations against golden
values from the REFRAME developer manual (§6.4) and the REFRAME REST service,
one module per area (``test_reframe``, ``test_gpsref``, ``test_fineltra``,
``test_geoid``, ``test_htrans``, ``test_combined``), plus the regression test
``test_reframe_reference`` against the 600-point validation sample, at
terrain height and 100 m above and below it (:ref:`validation-reproduce`). Run them with:

.. code-block:: bash

   pip install -e ".[dev]"
   pytest

To measure the test coverage with ``pytest-cov``:

.. code-block:: bash

   pytest --cov=swiss_coordinate_transform --cov-report=term-missing

``--cov-report=html`` writes a browsable report to ``htmlcov/`` instead.

The tests of the optional ``"proj"`` backends download swisstopo's grids from
the PROJ CDN, so network access is required on a cold cache. All other tests,
including the REFRAME reference test, run offline.
