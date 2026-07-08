Changelog
=========

All notable changes to this project are documented here. The format is loosely
based on `Keep a Changelog <https://keepachangelog.com/>`_ and the project
follows `Semantic Versioning <https://semver.org/>`_.

Unreleased
----------

* :func:`~swiss_coordinate_transform.pyreframe.projected_to_global`
  and :func:`~swiss_coordinate_transform.pyreframe.global_to_projected`
  — factories that chain ``compute_reframe`` and ``compute_gpsref`` into a
  single callable for Swiss-national ↔ CHTRF95/ETRS89 conversions.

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
