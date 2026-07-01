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
     - Landesnivellement 1902 — the classic levelled (orthometric) height
       network. Still in widespread use on maps and plans.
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

LN02 ↔ LHN95 conversions apply the **CHGeo2004** geoid model. The difference
between the two networks is location-dependent and on the order of decimetres.

Global frame: CHTRF95 / CHTRS95 / ETRS89
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

CHTRF95 is the Swiss realisation of ETRS89 and is practically identical to the
global WGS84 frame for most applications. It can be expressed as:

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

#. convert an orthometric height to ``Ellipsoid`` (Bessel) with
   ``compute_reframe``, then
#. pass that to ``compute_gpsref`` to obtain the GRS80 height.

Accuracy summary
----------------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - Transformation
     - Agreement with REFRAME DLL
   * - LV03 ↔ LV95 planimetry
     - ~1 cm (PROJ NTv2 grid vs. exact FINELTRA triangulation)
   * - LN02 ↔ LHN95 ↔ Ellipsoid heights
     - ~1 cm (CHGeo2004 geoid + Helmert via compound CRS)
   * - LV95 ↔ CHTRF95 (GPSREF)
     - exact (Helmert pipeline matches DLL golden values)
