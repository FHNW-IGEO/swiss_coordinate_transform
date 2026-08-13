Changelog
=========

All notable changes to this project are documented here. The format is loosely
based on `Keep a Changelog <https://keepachangelog.com/>`_ and the project
follows `Semantic Versioning <https://semver.org/>`_.

Unreleased
----------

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
  Single points were passed to :meth:`pyproj.Transformer.transform` as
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
