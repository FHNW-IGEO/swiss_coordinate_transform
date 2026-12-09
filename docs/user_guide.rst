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

   import swiss_coordinate_transform as sct

.. code-block:: python

   pts_out, inside = sct.compute_reframe(
       [601000.0, 197500.0, 0.0],
       pla_in=sct.PlanimetricFrame.LV03_Military,
       pla_out=sct.PlanimetricFrame.LV95,
       alt_in=sct.AltimetricFrame.LN02,
       alt_out=sct.AltimetricFrame.LN02,   # height untouched
   )

Any pair of ``LV03_Military``, ``LV95`` and ``LV03_Civil`` is supported, in
either direction.

Height transformations
----------------------

Convert heights while leaving the plane frame unchanged
(``pla_in == pla_out``):

.. code-block:: python

   # LN02 → LHN95 at a fixed LV95 position
   pts_out, _ = sct.compute_reframe(
       [2601000.03, 1197500.04, 555.0],
       sct.PlanimetricFrame.LV95, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,  sct.AltimetricFrame.LHN95,
   )

Supported altimetric conversions:

* ``LN02`` ↔ ``LHN95`` — height-dependent **HTRANS** correction
  :math:`a + b\,H`, from the bundled coefficient grids (:doc:`htrans`).
* ``LHN95`` ↔ ``Ellipsoid`` (Bessel 1841) — undulation lookup in the pure
  CHGeo2004 grid.
* ``LN02`` ↔ ``Ellipsoid`` — HTRANS and the CHGeo2004 geoid chained (with
  ``ln02_method="combined"`` or the ``"proj"`` backend: swisstopo's combined
  geoid + HTRANS grid).
* identity (``alt_in == alt_out``) — height returned unchanged.

.. important::

   The plane coordinates supply the horizontal position needed for the geoid
   grid lookup, so they must be valid even for a pure height transformation.
   ``Ellipsoid`` means **Bessel 1841** ellipsoidal height — see
   :doc:`concepts`.

Planimetry backend
~~~~~~~~~~~~~~~~~~

By default LV03 ↔ LV95 uses **FINELTRA** on the CHENyx06 triangle mesh bundled
with the package (``planimetry_backend="fineltra"``), which reproduces
swisstopo's REFRAME exactly. swisstopo's official grid version of CHENyx06
(NTv2 file ``CHENyx06a.gsb``, read through PROJ) can be selected instead:

.. code-block:: python

   pts_out, _ = sct.compute_reframe(
       [601000.0, 197500.0, 555.0],
       sct.PlanimetricFrame.LV03_Military, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,  sct.AltimetricFrame.LN02,
       planimetry_backend="proj",        # default: "fineltra"
   )

The grid deviates from REFRAME by up to 46 mm (95 % within 9.5 mm) and is
downloaded from the PROJ CDN on first use. The accuracy of all backend
combinations is listed in :ref:`validation-backends`.

Height backends and interpolation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

By default heights are converted with the **bundled swisstopo CHGeo2004
grids** (``height_backend="grid"``) using **biquadratic** interpolation —
the method swisstopo's own REFRAME service uses, reproduced to ~0.001 mm.
Both choices can be changed per call:

.. code-block:: python

   pts_out, _ = sct.compute_reframe(
       [2601000.03, 1197500.04, 555.0],
       sct.PlanimetricFrame.LV95, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,  sct.AltimetricFrame.LHN95,
       height_backend="grid",            # or "proj" (PROJ CDN grids)
       grid_interpolation="biquadratic", # or "bilinear" / "bicubic"
   )

LN02 heights
~~~~~~~~~~~~

LN02 ↔ LHN95 reproduces REFRAME exactly with the default
``ln02_method="htrans"``. Two options change this behaviour (also on the
combined callables):

.. code-block:: python

   pts_out, _ = sct.compute_reframe(
       [2601000.03, 1197500.04, 555.0],
       sct.PlanimetricFrame.LV95, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LHN95, sct.AltimetricFrame.LN02,
       ln02_inverse="exact",     # default: "reframe"
       ln02_method="htrans",     # or "combined" (2D grid, RMS 11 mm)
   )

* ``ln02_inverse="reframe"`` (default) computes LHN95 → LN02 with REFRAME's
  formula. It is not the exact inverse: a round trip LN02 → LHN95 → LN02 is
  off by up to ~0.1 mm. ``"exact"`` closes the round trip, but then differs
  from REFRAME by the same amount.
* ``ln02_method="combined"`` uses swisstopo's 2D grid of geoid + HTRANS
  instead. It ignores the height dependence of HTRANS (RMS 11 mm at terrain
  height, up to 24 cm 1000 m above the terrain).

Details: :doc:`htrans`.

The CHGeo2004 undulation itself is available through
:func:`~swiss_coordinate_transform.pyreframe.geoid_undulation`. Accuracy
figures for both backends and the LN02 options are documented in
:ref:`height-accuracy`.

Combined plane + height
~~~~~~~~~~~~~~~~~~~~~~~~

You can change both at once; the planimetric transformation is applied first
and its output frame is used as the horizontal context for the height
conversion:

.. code-block:: python

   pts_out, inside = sct.compute_reframe(
       [601000.0, 197500.0, 555.0],
       sct.PlanimetricFrame.LV03_Military, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,           sct.AltimetricFrame.LHN95,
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
   geo = sct.compute_gpsref(
       [2601000.03, 1197500.037, 554.335],
       sct.ProjectionChange.LV95ToCHTRF95Geographic,
   )
   lv95 = sct.compute_gpsref(geo, sct.ProjectionChange.CHTRF95GeographicToLV95)

Chaining the two functions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

To go from a national height (LN02/LHN95) all the way to ETRS89
longitude/latitude, chain the functions through a Bessel ellipsoidal height:

.. code-block:: python

   # LHN95 orthometric → Bessel ellipsoidal → CHTRF95 geographic
   pts_bessel, _ = sct.compute_reframe(
       [2601000.03, 1197500.04, 554.962],
       sct.PlanimetricFrame.LV95, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LHN95, sct.AltimetricFrame.Ellipsoid,
   )
   lon, lat, h = sct.compute_gpsref(
       pts_bessel, sct.ProjectionChange.LV95ToCHTRF95Geographic
   )

One-call conversion: ``projected_to_global`` / ``global_to_projected``
----------------------------------------------------------------------

The chaining above is common enough that the package packages it into two
factory functions.
:func:`~swiss_coordinate_transform.pyreframe.projected_to_global` and
:func:`~swiss_coordinate_transform.pyreframe.global_to_projected` each build a
**reusable callable** that performs the full Swiss-national ↔ CHTRF95/ETRS89
conversion — ``compute_reframe`` (into/from LV95 + Bessel ellipsoidal height)
and ``compute_gpsref`` — in one call:

.. code-block:: python

   # LV03 Military + LN02 → CHTRF95 / ETRS89 geographic, in one call
   lv03_ln02_to_chtrf95_geographic = sct.projected_to_global(
       sct.PlanimetricFrame.LV03_Military, sct.AltimetricFrame.LN02,
       sct.ProjectionChange.LV95ToCHTRF95Geographic,
   )
   lon, lat, h = lv03_ln02_to_chtrf95_geographic([601000.0, 197500.0, 555.0])

   # ...and back
   chtrf95_geographic_to_lv03_ln02 = sct.global_to_projected(
       sct.PlanimetricFrame.LV03_Military, sct.AltimetricFrame.LN02,
       sct.ProjectionChange.CHTRF95GeographicToLV95,
   )
   e, n, h_ln02 = chtrf95_geographic_to_lv03_ln02([lon, lat, h])

The frame arguments always describe the **Swiss side** of the conversion:
``pla_in`` / ``alt_in`` are the frames of the points a
``projected_to_global`` callable accepts, ``pla_out`` / ``alt_out`` the frames
a ``global_to_projected`` callable produces. The ``transformation`` argument
selects the geographic or geocentric CHTRF95 representation
(``LV95ToCHTRF95*`` variants for ``projected_to_global``,
``CHTRF95*ToLV95`` for ``global_to_projected``).

Points of both shapes ``(3,)`` and ``(n, 3)`` are accepted, exactly as with
the underlying functions. Note that the returned callables yield **just the
coordinate array** — the ``inside`` perimeter flag of ``compute_reframe`` is
not passed through. Because the fallback cannot be reported this way, the
callables **raise** :class:`~swiss_coordinate_transform.pyreframe.ReframeError`
when any point lies outside the Swiss TLM perimeter; call ``compute_reframe``
/ ``compute_gpsref`` directly if you need the constant-shift fallback or the
flag itself.

Both factories also accept the ``height_backend`` and ``grid_interpolation``
keyword arguments described under `Height backends and interpolation`_, and
forward them to the internal ``compute_reframe`` step:

.. code-block:: python

   lv95_lhn95_to_chtrf95_geographic = sct.projected_to_global(
       sct.PlanimetricFrame.LV95, sct.AltimetricFrame.LHN95,
       sct.ProjectionChange.LV95ToCHTRF95Geographic,
       height_backend="grid", grid_interpolation="bicubic",
   )

Build the callable once and reuse it — argument validation happens at build
time, and the underlying transformers are cached, so the per-call overhead is
minimal.

Working with batches
--------------------

Pass an ``(n, 3)`` array to transform many points in a single, vectorised
call:

.. code-block:: python

   import numpy as np

   pts_in = np.column_stack([eastings, northings, heights])  # shape (n, 3)
   pts_out, inside = sct.compute_reframe(
       pts_in,
       sct.PlanimetricFrame.LV03_Military, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,           sct.AltimetricFrame.LHN95,
   )
   # pts_out.shape == (n, 3); inside.shape == (n,)

Prefer batch calls over Python loops — the PROJ pipeline and grid interpolation
run in compiled code over the whole array at once.

Performance and caching
-----------------------

The underlying :class:`pyproj.transformer.Transformer` objects are relatively expensive to
construct, so the package builds and **caches** them with
:func:`functools.lru_cache`, keyed by the frame combination:

* ``horizontal_transformer(pla_in, pla_out)`` — planimetric operations of
  the optional ``planimetry_backend="proj"``.
* ``height_transformer(pla_in, alt_in, alt_out)`` — geoid height conversions
  (``"proj"`` backend).
* ``gpsref_transformer(from_lv95, geographic)`` — Helmert pipelines.

The bundled geoid grids of the default ``"grid"`` backend and the CHENyx06
triangle mesh (with its spatial index) of the default ``"fineltra"`` backend
are likewise loaded once and cached. The first call for a given frame
combination pays the construction cost (and may trigger a grid download for
the optional ``"proj"`` backends); subsequent calls reuse the cache. For best
throughput, group your work by frame combination and use large batches.

Error handling
--------------

All package-specific failures raise
:class:`~swiss_coordinate_transform.pyreframe.ReframeError` (a subclass of
:class:`RuntimeError`). It is raised when:

* ``CHGeo98`` is requested as an altimetric frame (no public grid).
* an ``Ellipsoid`` height conversion targets an unsupported frame.
* no PROJ pipeline is available for the requested frame pair.
* a required grid file cannot be located (e.g. the ``"proj"`` height backend
  offline with an empty PROJ cache, or an unknown interpolation method).

Invalid input *shapes* (and an unknown ``height_backend`` or
``planimetry_backend``) raise
:class:`ValueError` instead:

.. code-block:: python

   sct.compute_reframe(
       [601000.0, 197500.0],   # only 2 values → ValueError
       sct.PlanimetricFrame.LV03_Military, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02, sct.AltimetricFrame.LN02,
   )

Points outside the bundled geoid grid extent do not raise — the default
``"grid"`` backend returns **NaN** for their heights; check your results with
:data:`numpy.isnan` when processing data near or beyond the Swiss border.

With the default backends no transformation depends on a download. Only the
optional ``"proj"`` backends fetch grids from the PROJ CDN; wrap such calls in
``try`` / ``except ReframeError`` when the CDN may be unreachable.
