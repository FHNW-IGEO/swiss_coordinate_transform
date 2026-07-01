User guide
==========

This guide covers practical usage beyond the basics: input/output conventions,
every supported frame combination, batch processing, performance, and error
handling.

Input and output conventions
-----------------------------

Both :func:`~swiss_coordinate_transform.pyreframe.compute_reframe` and
:func:`~swiss_coordinate_transform.pyreframe.compute_gpsref` follow the same
convention:

* **Input** ``points`` is array-like with shape ``(3,)`` (a single point) or
  ``(n, 3)`` (a batch). Lists, tuples and NumPy arrays are all accepted; they
  are converted to ``float`` internally.
* **Output** is a :class:`numpy.ndarray` whose shape matches the input:
  ``(3,)`` for a single point, ``(n, 3)`` for a batch.

A point is always three numbers. Their meaning depends on the frame:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Context
     - ``[x, y, z]`` meaning
   * - LV03 / LV95 plane
     - easting (m), northing (m), height (m)
   * - CHTRF95 geographic
     - longitude (°), latitude (°), GRS80 ellipsoidal height (m)
   * - CHTRF95 geocentric
     - X (m), Y (m), Z (m)

.. note::

   ``compute_reframe`` returns a **2-tuple** ``(points_out, inside)``, whereas
   ``compute_gpsref`` returns **just the array**. Unpack accordingly.

Planimetric transformations
---------------------------

Convert horizontal coordinates while leaving the height frame unchanged
(``alt_in == alt_out``):

All examples on this page use these imports:

.. code-block:: python

   from swiss_coordinate_transform.pyreframe import (
       compute_reframe,
       compute_gpsref,
       PlanimetricFrame,
       AltimetricFrame,
       ProjectionChange,
   )

.. code-block:: python

   pts_out, inside = compute_reframe(
       [601000.0, 197500.0, 0.0],
       pla_in=PlanimetricFrame.LV03_Military,
       pla_out=PlanimetricFrame.LV95,
       alt_in=AltimetricFrame.LN02,
       alt_out=AltimetricFrame.LN02,   # height untouched
   )

Any pair of ``LV03_Military``, ``LV95`` and ``LV03_Civil`` is supported, in
either direction.

Height transformations
----------------------

Convert heights while leaving the plane frame unchanged
(``pla_in == pla_out``):

.. code-block:: python

   # LN02 → LHN95 at a fixed LV95 position
   pts_out, _ = compute_reframe(
       [2601000.03, 1197500.04, 555.0],
       PlanimetricFrame.LV95, PlanimetricFrame.LV95,
       AltimetricFrame.LN02,  AltimetricFrame.LHN95,
   )

Supported altimetric conversions:

* ``LN02`` ↔ ``LHN95`` — via the CHGeo2004 geoid (compound CRS).
* ``LN02`` / ``LHN95`` ↔ ``Ellipsoid`` (Bessel 1841) — a two-step route through
  CHTRF95 geographic 3D and the Helmert pipeline.
* identity (``alt_in == alt_out``) — height returned unchanged.

.. important::

   The plane coordinates supply the horizontal position needed for the geoid
   grid lookup, so they must be valid even for a pure height transformation.
   ``Ellipsoid`` means **Bessel 1841** ellipsoidal height — see
   :doc:`concepts`.

Combined plane + height
~~~~~~~~~~~~~~~~~~~~~~~~

You can change both at once; the planimetric transformation is applied first
and its output frame is used as the horizontal context for the height
conversion:

.. code-block:: python

   pts_out, inside = compute_reframe(
       [601000.0, 197500.0, 555.0],
       PlanimetricFrame.LV03_Military, PlanimetricFrame.LV95,
       AltimetricFrame.LN02,           AltimetricFrame.LHN95,
   )

GPSREF: LV95 ↔ CHTRF95 / ETRS89
-------------------------------

:func:`~swiss_coordinate_transform.pyreframe.compute_gpsref` is driven by the
:class:`~swiss_coordinate_transform.pyreframe.ProjectionChange` enum:

.. list-table::
   :header-rows: 1
   :widths: 38 62

   * - ``ProjectionChange``
     - Direction
   * - ``LV95ToCHTRF95Geographic``
     - LV95 + Bessel h → lon°, lat°, GRS80 h
   * - ``LV95ToCHTRF95Geocentric``
     - LV95 + Bessel h → X, Y, Z (m)
   * - ``CHTRF95GeographicToLV95``
     - lon°, lat°, GRS80 h → LV95 + Bessel h
   * - ``CHTRF95GeocentricToLV95``
     - X, Y, Z (m) → LV95 + Bessel h

.. code-block:: python

   # Forward and back (round-trip recovers the input to sub-mm)
   geo = compute_gpsref(
       [2601000.03, 1197500.037, 554.335],
       ProjectionChange.LV95ToCHTRF95Geographic,
   )
   lv95 = compute_gpsref(geo, ProjectionChange.CHTRF95GeographicToLV95)

Chaining the two functions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To go from an orthometric height all the way to ETRS89 longitude/latitude,
chain the functions through a Bessel ellipsoidal height:

.. code-block:: python

   # LHN95 orthometric → Bessel ellipsoidal → CHTRF95 geographic
   pts_bessel, _ = compute_reframe(
       [2601000.03, 1197500.04, 554.804],
       PlanimetricFrame.LV95, PlanimetricFrame.LV95,
       AltimetricFrame.LHN95, AltimetricFrame.Ellipsoid,
   )
   lon, lat, h = compute_gpsref(
       pts_bessel, ProjectionChange.LV95ToCHTRF95Geographic
   )

Working with batches
--------------------

Pass an ``(n, 3)`` array to transform many points in a single, vectorised
call:

.. code-block:: python

   import numpy as np

   pts_in = np.column_stack([eastings, northings, heights])  # shape (n, 3)
   pts_out, inside = compute_reframe(
       pts_in,
       PlanimetricFrame.LV03_Military, PlanimetricFrame.LV95,
       AltimetricFrame.LN02,           AltimetricFrame.LHN95,
   )
   # pts_out.shape == (n, 3); inside.shape == (n,)

Prefer batch calls over Python loops — the PROJ pipeline and grid interpolation
run in compiled code over the whole array at once.

Performance and caching
-----------------------

The underlying :class:`pyproj.Transformer` objects are relatively expensive to
construct, so the package builds and **caches** them with
:func:`functools.lru_cache`, keyed by the frame combination:

* ``horizontal_transformer(pla_in, pla_out)`` — planimetric operations.
* ``height_transformer(pla_in, alt_in, alt_out)`` — geoid height conversions.
* ``gpsref_transformer(from_lv95, geographic)`` — Helmert pipelines.

The first call for a given frame combination pays the construction cost (and may
trigger a grid download); subsequent calls reuse the cached transformer. For
best throughput, group your work by frame combination and use large batches.

Error handling
--------------

All package-specific failures raise
:class:`~swiss_coordinate_transform.pyreframe.ReframeError` (a subclass of
:class:`RuntimeError`). It is raised when:

* ``CHGeo98`` is requested as an altimetric frame (no public grid).
* an ``Ellipsoid`` height conversion targets an unsupported frame.
* no PROJ pipeline is available for the requested frame pair.
* a required PROJ grid file cannot be located.

Invalid input *shapes* raise :class:`ValueError` instead:

.. code-block:: python

   compute_reframe(
       [601000.0, 197500.0],   # only 2 values → ValueError
       PlanimetricFrame.LV03_Military, PlanimetricFrame.LV95,
       AltimetricFrame.LN02, AltimetricFrame.LN02,
   )

Always wrap calls that depend on network grid downloads in a ``try`` /
``except ReframeError`` block when running in environments where the PROJ CDN
may be unreachable.
