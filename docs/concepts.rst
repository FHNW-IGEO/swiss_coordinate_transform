Concepts and background
=======================

This page explains the Swiss reference frames the package works with, what the
transformations actually do, and a few geodetic subtleties that matter for
correct results. You do not need to read it to use the package, but it will help
you choose the right frames and interpret the output.

Swiss reference frames at a glance
----------------------------------

Switzerland uses a combination of a horizontal (planimetric) frame, a vertical
(altimetric) frame, and a global geocentric frame.

Planimetric (horizontal) frames
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 24 12 64

   * - Frame
     - EPSG
     - Description
   * - ``LV03_Military``
     - 21781
     - Old Swiss national grid (CH1903), military notation. Origin offset of
       600 000 / 200 000 m so easting > northing.
   * - ``LV95``
     - 2056
     - Current Swiss national grid (CH1903+). Seven-digit coordinates with a
       2 000 000 / 1 000 000 m false origin.
   * - ``LV03_Civil``
     - 21782
     - Old Swiss civil grid (CH1903, "Zivilkoordinaten"), Bern observatory at
       origin 0 / 0.

All three are oblique Mercator (``somerc``) projections on the **Bessel 1841**
ellipsoid. LV03 ↔ LV95 is not a simple constant shift: it uses swisstopo's
**CHENyx06** NTv2 distortion grid (~1 cm agreement with the exact FINELTRA
triangulation).

Altimetric (vertical) frames
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Frame
     - Description
   * - ``LN02``
     - Landesnivellement 1902 — the classic levelled height network. Its
       heights are **Gebrauchshöhen** (usage heights): levelled heights
       without rigorous orthometric correction, *not* orthometric heights.
       Still in widespread use on maps and plans.
   * - ``LHN95``
     - Landeshöhennetz 1995 — the modern orthometric height network, referenced
       to the **CHGeo2004** geoid.
   * - ``Ellipsoid``
     - **Bessel 1841 ellipsoidal height** (not GRS80!). This is the ellipsoidal
       height used by CH1903 / CH1903+, and is the height that
       :func:`~swiss_coordinate_transform.pyreframe.compute_gpsref` expects on the
       LV95 side.
   * - ``CHGeo98``
     - Preliminary CHGeo98 orthometric heights. **Not supported** — no public
       grid is distributed with PROJ; requesting it raises
       :class:`~swiss_coordinate_transform.pyreframe.ReframeError`.

Height conversions are based on the **CHGeo2004** geoid model — but the two
vertical frames use it differently, and the distinction matters:

* **LHN95** conversions use the **pure CHGeo2004 geoid model** (grid files
  *without* ``htrans`` in the name).
* **LN02** conversions use the **CHGeo2004 geoid model combined with the
  HTRANS correction surface** (grid files *with* ``htrans`` in the name).
  HTRANS models the distortions of the historic LN02 levelling network
  relative to the rigorous LHN95 heights.

The difference between the two networks is location-dependent and on the
order of decimetres. See :ref:`height-accuracy` for the backends, grid files
and validated accuracy.

Global frame: CHTRF95 / CHTRS95 / ETRS89
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Three closely related names appear in this context; they differ in the
distinction between a reference *system* (the abstract definition) and a
reference *frame* (its concrete realisation through measured points):

* **ETRS89** — the *European Terrestrial Reference System 1989*, fixed to the
  stable part of the Eurasian tectonic plate, so European coordinates do not
  drift with plate motion.
* **CHTRS95** — the *Swiss Terrestrial Reference System 1995*, swisstopo's
  national reference **system**, defined to coincide with ETRS89.
* **CHTRF95** — the *Swiss Terrestrial Reference Frame 1995*, the concrete
  **realisation** of CHTRS95 through the GNSS points of the LV95 national
  survey network (reference epoch 1993.0).

Coordinates in all three are identical for practical purposes, and they are
also practically identical to the global WGS84 frame for most applications
(differences grow slowly over time due to continental drift; see the planned
``kinematic_transform`` sub-package). CHTRF95 coordinates can be expressed
as:

* **Geographic** — longitude, latitude (degrees) and ellipsoidal height on the
  **GRS80** ellipsoid.
* **Geocentric** — Cartesian ``X, Y, Z`` (metres) in the Earth-centred frame.

:func:`~swiss_coordinate_transform.pyreframe.compute_gpsref` converts between LV95
(Bessel side) and CHTRF95 (GRS80 side) in either representation.

The two transformation functions
--------------------------------

``compute_reframe`` — national frames
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:func:`~swiss_coordinate_transform.pyreframe.compute_reframe` independently transforms
the **planimetric** part (``pla_in`` → ``pla_out``) and the **altimetric** part
(``alt_in`` → ``alt_out``) of each point. Either part may be an identity (same
frame in and out). It returns the transformed points plus a perimeter flag.

``compute_gpsref`` — going global
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:func:`~swiss_coordinate_transform.pyreframe.compute_gpsref` is the bridge between the
national LV95 frame and the global CHTRF95/ETRS89 frame. The
:class:`~swiss_coordinate_transform.pyreframe.ProjectionChange` enum selects both the
**direction** (LV95 → CHTRF95 or CHTRF95 → LV95) and the **representation**
(geographic or geocentric) of the CHTRF95 side.

The TLM perimeter and the ``inside`` flag
-----------------------------------------

The CHENyx06 distortion grid is only defined within the official Swiss TLM
(Topographic Landscape Model) bounding box. ``compute_reframe`` checks every
input point against this perimeter and returns the result as the ``inside``
value:

* **inside == True** — the point lies within the TLM box and the CHENyx06 grid
  interpolation was applied (full ~1 cm accuracy).
* **inside == False** — the point lies outside; REFRAME (and this package, to
  match it) falls back to a constant 2 000 000 / 1 000 000 m planimetric shift
  between LV03 and LV95 instead of grid interpolation. The result is still a
  valid LV03↔LV95 conversion, but without the local distortion correction.
  Height *conversions* (``alt_in != alt_out``) for such points fall outside
  the CHGeo2004 geoid grids and yield ``NaN``; identity heights pass through
  unchanged.

.. note::

   The combined callables built by
   :func:`~swiss_coordinate_transform.pyreframe.projected_to_global` and
   :func:`~swiss_coordinate_transform.pyreframe.global_to_projected` return
   only the coordinate array and therefore cannot report the fallback. They
   **raise** :class:`~swiss_coordinate_transform.pyreframe.ReframeError` for
   points outside the TLM perimeter instead of silently returning degraded
   coordinates; use ``compute_reframe`` / ``compute_gpsref`` directly if you
   need the constant-shift behaviour.

The perimeter box, expressed per frame:

.. list-table::
   :header-rows: 1
   :widths: 26 36 38

   * - Frame
     - Min E / N
     - Max E / N
   * - ``LV95``
     - 2 460 000 / 1 042 000
     - 2 868 000 / 1 322 000
   * - ``LV03_Military``
     - 460 000 / 42 000
     - 868 000 / 322 000
   * - ``LV03_Civil``
     - −140 000 / −158 000
     - 268 000 / 122 000

Why an explicit Helmert pipeline for GPSREF?
--------------------------------------------

PROJ's built-in ``CH1903+ → CHTRF95`` operation is **2D only** — it leaves
heights untouched. But the Bessel 1841 and GRS80 ellipsoids differ in size and
position, producing a height offset of roughly **+49.5 m** in central
Switzerland. To reproduce swisstopo's GPSREF exactly, the package applies a full
**3-parameter Helmert translation** (dx = 674.374 m, dy = 15.056 m,
dz = 405.346 m) through an explicit PROJ pipeline string, which updates all
three coordinates. This matches the REFRAME DLL golden values to published
precision.

What "Ellipsoid" really means
-----------------------------

``AltimetricFrame.Ellipsoid`` is the **Bessel 1841** ellipsoidal height, *not*
the GRS80 ellipsoidal height returned by ``compute_gpsref``. The two differ by
about 49.5 m in central Switzerland. This is consistent with the REFRAME DLL
definition. When chaining the two functions, always:

#. convert a national height (LN02 Gebrauchshöhe or LHN95 orthometric) to
   ``Ellipsoid`` (Bessel) with ``compute_reframe``, then
#. pass that to ``compute_gpsref`` to obtain the GRS80 height.

.. _height-accuracy:

Height backends, geoid models and accuracy
------------------------------------------

Which grids are used
~~~~~~~~~~~~~~~~~~~~

Height conversions read swisstopo's official **CHGeo2004** grids. To avoid any
confusion:

.. list-table::
   :header-rows: 1
   :widths: 34 33 33

   * - Conversion target
     - Model
     - Bundled grid file (``height_backend="grid"``)
   * - ``LHN95``
     - pure CHGeo2004 geoid
     - ``chgeo2004_LV95.agr``
   * - ``LN02``
     - CHGeo2004 geoid **+ HTRANS** correction surface
     - ``chgeo2004_htrans_LV95.agr``

The same rule applies to the ETRS89/GRS80 variants (``chgeo2004_ETRS.agr``,
``chgeo2004_htrans_ETRS.agr``) exposed through
:func:`~swiss_coordinate_transform.pyreframe.geoid_undulation`, and to the
equivalent PROJ CDN files used by ``height_backend="proj"``
(``ch_swisstopo_chgeo2004_ETRS89_LHN95.tif`` /
``..._LN02.tif``). ``htrans`` (or ``LN02``) in a filename always marks the
combined geoid + HTRANS surface; a file without it is the pure geoid.

Backends and validated accuracy
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Two height backends are available via the ``height_backend`` argument of
:func:`~swiss_coordinate_transform.pyreframe.compute_reframe`:

* ``"grid"`` (default) — interpolates the bundled swisstopo ESRI ASCII grids
  directly; works fully offline.
* ``"proj"`` — uses PROJ's CDN-downloaded TIFF resamplings of the same data
  via a compound CRS.

Both were validated against the swisstopo **REFRAME REST service** (the
authoritative REFRAME implementation) at 35 towns covering all Swiss regions,
with each point evaluated at its true terrain height:

.. list-table::
   :header-rows: 1
   :widths: 40 30 30

   * - Height conversion
     - ``"grid"`` backend
     - ``"proj"`` backend
   * - LN02 ↔ LHN95
     - ≤ 7 mm (median 1.3 mm)
     - ≤ 18 mm (median 1.3 mm)
   * - LN02 ↔ Ellipsoid
     - ≤ 7 mm (median 1.3 mm)
     - ≤ 20 mm (median 1.5 mm)
   * - LHN95 ↔ Ellipsoid
     - ≤ 0.4 mm (median 0.02 mm)
     - ≤ 2.6 mm (median 0.8 mm)

Grid interpolation methods
~~~~~~~~~~~~~~~~~~~~~~~~~~

The ``"grid"`` backend supports three interpolation methods, selectable with
the ``grid_interpolation`` argument (or ``method`` on
:func:`~swiss_coordinate_transform.pyreframe.geoid_undulation`):
``"biquadratic"`` (default), ``"bilinear"`` and ``"bicubic"``. All reproduce
the grid node values exactly and differ only within cells. Probing the
REFRAME service along a transect inside a single 1 km cell showed that
**swisstopo itself interpolates biquadratically**: the biquadratic method
matches REFRAME to ~0.001 mm, while bilinear deviates by up to ~1.4 mm where
the geoid curvature is strong (Alps) and bicubic by up to ~0.2 mm.

.. _ln02-height-dependence:

The accuracy limit of LN02 conversions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

REFRAME's LN02 ↔ LHN95 conversion (HTRANS) is **height-dependent**: probing
the REFRAME service at Zermatt shows the correction changing linearly by
~0.14 mm per metre of input height (regionally varying, largest in the high
Alps). Any 2D grid — the bundled ``htrans`` files and PROJ's TIFFs alike —
freezes this correction at the terrain height of the elevation model used
when the grid was computed. Consequently:

* **At terrain height** the grid backend agrees with REFRAME to ≤ 7 mm; the
  residual stems from the difference between today's terrain model and the
  one baked into the grid, not from interpolation.
* **Away from the terrain surface** (e.g. aviation, towers) the LN02
  conversion drifts by roughly 0.01–0.14 mm per metre of height offset,
  depending on region.

This is an intrinsic limit of the 2D-grid approach: matching REFRAME's LN02
results exactly at arbitrary heights would require the full HTRANS model,
which is not publicly available. ``LHN95`` and ``Ellipsoid`` conversions are
unaffected — they have no height dependence.

Accuracy summary
----------------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - Transformation
     - Agreement with REFRAME (DLL / REST service)
   * - LV03 ↔ LV95 planimetry
     - ~1 cm (PROJ NTv2 grid vs. exact FINELTRA triangulation)
   * - LN02 ↔ LHN95 / Ellipsoid heights
     - ≤ 7 mm at terrain height (bundled CHGeo2004 + HTRANS grids, default
       backend); see :ref:`ln02-height-dependence`
   * - LHN95 ↔ Ellipsoid heights
     - ≤ 0.4 mm (bundled CHGeo2004 geoid, biquadratic interpolation)
   * - LV95 ↔ CHTRF95 (GPSREF)
     - exact (Helmert pipeline matches DLL golden values)
