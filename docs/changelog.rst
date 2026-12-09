Changelog
=========

All notable changes to this project are documented here. The format is loosely
based on `Keep a Changelog <https://keepachangelog.com/>`_ and the project
follows `Semantic Versioning <https://semver.org/>`_.

Unreleased
----------

* **Exact LN02 ↔ LHN95 (HTRANS)** — LN02 heights now use the height-dependent
  HTRANS correction :math:`a + b\,H` with coefficient grids bundled with the
  package (``pyreframe/data/htrans/``, derived from REFRAME results, © swisstopo)
  and reproduce REFRAME to < 0.001 mm at any height (previously RMS 11 mm,
  max 55 mm at terrain height and up to 24 cm 1000 m above it). New parameters
  on ``compute_reframe``, ``projected_to_global`` and ``global_to_projected``:
  ``ln02_method`` (``"htrans"`` default, ``"combined"`` for the previous 2D
  geoid + HTRANS grid) and ``ln02_inverse`` (``"reframe"`` default, REFRAME's
  LHN95 → LN02 formula; ``"exact"`` for an exactly closing round trip). New
  documentation page :doc:`htrans`; build scripts in ``tools/htrans/``.
* Packaging: licence metadata as SPDX expression (``license = "MIT"``,
  PEP 639; requires setuptools ≥ 77); continuous integration on GitHub Actions
  (tests on Python 3.12–3.14 under Linux and Windows, distribution check,
  documentation build); PDF documentation built with XeLaTeX.
* **Exact LV03 ↔ LV95 (FINELTRA)** — the planimetric transformation now uses
  swisstopo's CHENyx06 triangle mesh, bundled with the package
  (``pyreframe/data/chenyx06/``, © swisstopo), and reproduces REFRAME exactly
  (< 10⁻⁶ mm at 630 reference points, previously up to 46 mm). New parameter
  ``planimetry_backend`` (``"fineltra"`` default, ``"proj"`` for the previous
  swisstopo CHENyx06 NTv2 grid via PROJ) on ``compute_reframe``, ``projected_to_global`` and
  ``global_to_projected``. All default transformations now work offline
  without any PROJ grid download. Build script: ``tools/chenyx06/build_mesh.py``.
* **Exact LHN95 ↔ Ellipsoid** — the bundled geoid grids are now evaluated at
  the point's LV03 position (LV95 input transformed with FINELTRA), as REFRAME
  does. The residuals drop from max 1.13 mm to 0.0002 mm.
* New documentation page :doc:`fineltra`: the FINELTRA interpolation, the
  open data used and how the bundled mesh is rebuilt (``build_mesh.py
  --vertex-list`` now writes the vertex list for REFRAME).
* Documentation of all backend combinations (``planimetry_backend`` ×
  ``height_backend`` × ``grid_interpolation``) with their agreement with
  REFRAME (:ref:`validation-backends`); new option ``--backends`` of
  ``validation/reframe_validation.py``.
* The value at the projection origin, previously described as a peculiarity of
  the REFRAME service, is explained by two CHENyx06 vertices 6 cm apart and is
  reproduced by the new backend.

* **Validation against REFRAME** — new documentation chapter
  (:doc:`validation`) comparing all transformations with the swisstopo REFRAME
  REST service at 600 random points on Swiss territory, with an analysis of the
  causes of the differences (grid versus triangle-wise interpolation of
  CHENyx06; height-dependent HTRANS term frozen in the 2D LN02 grid).
* ``validation/`` directory: reproducible validation module and command-line
  tool (``reframe_validation.py``), an interactive notebook, and the stored
  REFRAME reference values; new optional dependency group ``validation``.
* ``tests/test_reframe_reference.py`` — offline regression test against the
  stored REFRAME reference values.
* Revised accuracy statements throughout README and documentation. The previous
  figures (planimetry "~1 cm", LN02 "≤ 7 mm", based on 35 towns) understated the
  maxima: planimetry differs by up to ≈ 5 cm at isolated locations and LN02
  heights by up to ≈ 5.5 cm in rugged terrain.
* Documentation: switched to ``sphinx-book-theme``; bibliography with
  ``sphinxcontrib-bibtex`` (:doc:`references`).
* Documentation examples use the import convention
  ``import swiss_coordinate_transform as sct``.
* ``pytest-cov`` added to the ``dev`` extra; README and documentation describe
  how to measure the test coverage.
* ``height_backend`` option for
  :func:`~swiss_coordinate_transform.pyreframe.compute_reframe` (and the
  combined callables).  The new default ``"grid"`` reads the official
  swisstopo CHGeo2004 ESRI ASCII grids bundled with the package — no PROJ
  data download required and, validated against the swisstopo REFRAME
  service at terrain height, more accurate than the PROJ route (≤ 7 mm vs
  ≤ 20 mm for LN02 paths).  Pass ``height_backend="proj"`` for the previous
  behaviour; points outside the bundled grid extent now yield NaN heights.
* :func:`~swiss_coordinate_transform.pyreframe.geoid_undulation` — direct
  interpolation of the bundled CHGeo2004 geoid undulation grids
  (LV95/Bessel 1841 and ETRS89/GRS80, each for LN02 and LHN95).
* Selectable grid interpolation (``grid_interpolation`` /  ``method``
  argument): ``"biquadratic"`` (default; matches swisstopo's REFRAME
  interpolation to ~0.001 mm), ``"bilinear"`` and ``"bicubic"``.
* Points outside the Swiss TLM perimeter now receive the documented REFRAME
  constant false-origin shift in
  :func:`~swiss_coordinate_transform.pyreframe.compute_reframe` (previously
  the CHENyx06 lookup returned ``inf``); their height conversions yield NaN.
  The combined callables from
  :func:`~swiss_coordinate_transform.pyreframe.projected_to_global` /
  :func:`~swiss_coordinate_transform.pyreframe.global_to_projected`, which
  cannot report the fallback, raise
  :class:`~swiss_coordinate_transform.pyreframe.ReframeError` for such points.
* Height conversions with ``height_backend="proj"`` now raise
  :class:`~swiss_coordinate_transform.pyreframe.ReframeError` when the
  CHGeo2004 grids are unavailable (e.g. offline with an empty PROJ cache),
  instead of silently applying a ballpark operation that left heights
  unchanged.
* :func:`~swiss_coordinate_transform.pyreframe.projected_to_global`
  and :func:`~swiss_coordinate_transform.pyreframe.global_to_projected`
  — factories that chain ``compute_reframe`` and ``compute_gpsref`` into a
  single callable for Swiss-national ↔ CHTRF95/ETRS89 conversions.
* Fixed a ``DeprecationWarning`` ("Conversion of an array with ndim > 0 to
  a scalar is deprecated") raised by pyproj on every single-point call.
  Single points were passed to :meth:`pyproj.transformer.Transformer.transform` as
  length-1 NumPy arrays, which pyproj's scalar-optimised fast path
  silently coerced via NumPy's deprecated array-to-scalar conversion.
  All transform calls now go through an internal ``transform_points``
  helper that unpacks length-1 input to plain Python floats first.

0.1.0
-----

Initial release.

* :func:`~swiss_coordinate_transform.pyreframe.compute_reframe` — LV03 ↔ LV95
  planimetry (CHENyx06 NTv2) and LN02 ↔ LHN95 ↔ Bessel ellipsoidal heights
  (CHGeo2004 geoid via compound CRS), with a Swiss TLM perimeter flag.
* :func:`~swiss_coordinate_transform.pyreframe.compute_gpsref` — LV95 ↔ CHTRF95 /
  ETRS89 in geographic and geocentric form, using an explicit 3-parameter
  Helmert pipeline.
* Scalar and vectorised (``(n, 3)`` NumPy array) input.
* LRU-cached pyproj transformers.
* PEP 561 type information (``py.typed``).
