Changelog
=========

All notable changes to this project are documented here. The format is loosely
based on `Keep a Changelog <https://keepachangelog.com/>`_ and the project
follows `Semantic Versioning <https://semver.org/>`_.

1.0.1 (2026-12-18)
------------------

Documentation only; no functional changes.

* The global side of GPSREF is now consistently called **CHTRS95/ETRS89**,
  following swisstopo; :doc:`concepts` adds swisstopo's table of Swiss
  reference systems and frames. The ``ProjectionChange`` member names are
  unchanged.
* Corrected EPSG and PROJ operation names in docstrings and comments.

1.0.0 (2026-12-17)
------------------

First public release on PyPI. With the default options all transformations
now reproduce swisstopo's REFRAME exactly; results differ from 0.1.0 by less
than 1 cm in planimetry for 95 % of the points but by up to 21 cm at isolated
spots (e.g. 106 mm at the projection origin in Bern), and by up to several
centimetres in LN02 heights.

* **Exact LV03 ↔ LV95 (FINELTRA)** — swisstopo's CHENyx06 triangle mesh is
  bundled with the package (© swisstopo) and interpolated as REFRAME does
  (< 10⁻⁶ mm, :doc:`fineltra`). New parameter ``planimetry_backend``
  (``"fineltra"`` default, ``"proj"`` for the NTv2 grid of 0.1.0).
* **Exact heights** — new parameter ``height_backend``: ``"grid"`` (default)
  reads the bundled swisstopo CHGeo2004 grids at the point's LV03 position
  with biquadratic interpolation, as REFRAME does; ``"proj"`` keeps the
  PROJ route of 0.1.0. New parameter ``grid_interpolation``
  (``"biquadratic"``, ``"bilinear"``, ``"bicubic"``).
* **Exact LN02 ↔ LHN95 (HTRANS)** — height-dependent correction
  :math:`a + b\,H_\mathrm{LN02}` with bundled coefficient grids derived from REFRAME
  (< 0.001 mm at any height, :doc:`htrans`). New parameters ``ln02_method``
  (``"htrans"`` default, ``"combined"`` for swisstopo's 2D geoid + HTRANS
  grid) and ``ln02_inverse`` (``"reframe"`` default, ``"exact"`` for an
  exactly closing round trip).
* Supports Python 3.11 to 3.15 (previously 3.12 to 3.14), so the package
  installs in environments such as ArcGIS Pro 3.x. Requires numpy ≥ 1.23.2
  (the first release for Python 3.11) and pyproj ≥ 3.4; CI tests these
  oldest versions.
* Frame and transformation arguments that are not a member (or value) of
  their enum raise ``ValueError``. Previously ``compute_reframe`` raised
  ``KeyError`` and ``compute_gpsref`` silently ran the geocentric → LV95
  transformation for an unknown ``transformation``.
* All default transformations work offline; only the ``"proj"`` backends
  download grids.
* New functions
  :func:`~swiss_coordinate_transform.pyreframe.projected_to_global` and
  :func:`~swiss_coordinate_transform.pyreframe.global_to_projected`
  (``compute_reframe`` and ``compute_gpsref`` chained into one callable) and
  :func:`~swiss_coordinate_transform.pyreframe.geoid_undulation`.
* Points outside the Swiss TLM perimeter receive REFRAME's constant
  false-origin shift (previously ``inf``); their height conversions yield NaN.
  The chained callables raise
  :class:`~swiss_coordinate_transform.pyreframe.ReframeError` for such points,
  and also for points whose result is not finite (inside the perimeter but
  outside the geoid grid), instead of returning NaN.
* ``height_backend="proj"`` and ``planimetry_backend="proj"`` raise
  :class:`~swiss_coordinate_transform.pyreframe.ReframeError` when the grids
  are unavailable, instead of silently leaving heights unchanged or applying
  only PROJ's approximate ballpark shift.
* The bilinear grid interpolation no longer fails with ``IndexError`` on NaN
  coordinates; such points get NaN heights as with the other methods.
* Fixed a NumPy ``DeprecationWarning`` on every single-point call.
* **Validation** against the REFRAME service at 600 random points and the 30
  largest cities (:doc:`validation`), with the ``validation/`` tools, the
  stored reference values and an offline regression test.
* Documentation: new pages :doc:`fineltra`, :doc:`htrans` and
  :doc:`validation`; bibliography; ``sphinx-book-theme``; PDF built with
  XeLaTeX.
* Packaging: SPDX licence metadata (PEP 639), version read from
  ``swiss_coordinate_transform.__version__``, continuous integration on
  GitHub Actions, publishing with trusted publishing (:doc:`releasing`).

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
