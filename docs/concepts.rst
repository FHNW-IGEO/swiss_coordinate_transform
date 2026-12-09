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
     - Old Swiss national grid (CH1903), "Landeskoordinaten". The projection
       centre (old observatory in Bern) has the coordinates 600 000 / 200 000 m
       to avoid negative values and confusion between easting and northing.
   * - ``LV95``
     - 2056
     - Current Swiss national grid (CH1903+). Seven-digit coordinates; the
       projection centre has the false easting / northing 2 600 000 /
       1 200 000 m, i.e. LV95 ≈ LV03 + 2 000 000 / 1 000 000 m.
   * - ``LV03_Civil``
     - 21782
     - Old Swiss civil grid (CH1903, "Zivilkoordinaten"), projection centre at
       0 / 0. EPSG:21782 is formally *CH1903 / LV03C-G*; REFRAME uses the same
       code :cite:p:`ray2016reframedll`.

All three are the Swiss oblique conformal cylindrical projection (PROJ:
``somerc``) on the **Bessel 1841** ellipsoid and differ only in the
coordinates of the projection centre :cite:p:`swisstopo2016formeln`.
LV03 ↔ LV95 is not a simple constant shift: because of distortions in the
historical LV03 network, the two frames differ by up to 1.6 m. swisstopo
models these distortions with local affine transformations within the
triangles of the **CHENyx06** dataset (program FINELTRA)
:cite:p:`swisstopo2016formeln,swisstopo_transformations3d`, i.e. REFRAME
interpolates linearly within each triangle. The package does the same: it
bundles the CHENyx06 triangle mesh published by swisstopo
:cite:p:`swisstopo_chenyx06_mesh` (11 882 triangles, 5944 vertices) and
reproduces REFRAME exactly; see :doc:`fineltra` for the method, the data and
how the mesh is built. As an option (``planimetry_backend="proj"``),
swisstopo's official grid version of the same model can be used instead: the
NTv2 file ``CHENyx06a.gsb`` with a 30″ spacing, which PROJ distributes
unchanged in content as GeoTIFF :cite:p:`projdata_ch_swisstopo` and
interpolates bilinearly. It agrees with REFRAME to
9.5 mm for 95 % of the territory, with isolated differences of up to 46 mm
where the distortion field is strongly curved (see
:ref:`validation-planimetry`).

Altimetric (vertical) frames
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Frame
     - Description
   * - ``LN02``
     - Landesnivellement 1902 — the classic levelling network, defined by the
       height of the Repère Pierre du Niton (373.6 m) in Geneva. Its heights
       are **Gebrauchshöhen** (usage heights): derived from levelling alone,
       without considering the gravity field, and constrained to the nodal
       points of the Nivellement de Précision (1864–1891)
       :cite:p:`swisstopo2016formeln`; they are *not* orthometric heights.
       Still the official height frame and in widespread use on maps and plans.
   * - ``LHN95``
     - Landeshöhennetz 1995 — the modern height network. Its heights result
       from a kinematic adjustment of the national levelling including gravity
       measurements and are released as orthometric heights. The **CHGeo2004**
       geoid connects them with ellipsoidal heights in CH1903+ and CHTRS95
       :cite:p:`swisstopo2016formeln`.
   * - ``Ellipsoid``
     - **Bessel 1841 ellipsoidal height** (not GRS80!). This is the ellipsoidal
       height used by CH1903 / CH1903+ :cite:p:`ray2016reframedll`, and is the
       height that
       :func:`~swiss_coordinate_transform.pyreframe.compute_gpsref` expects on the
       LV95 side.
   * - ``CHGeo98``
     - "Preliminary orthometric heights (on geoid CHGeo98)"
       :cite:p:`ray2016reframedll`. **Not supported** — PROJ distributes only
       the CHGeo2004 grids :cite:p:`projdata_ch_swisstopo`; requesting it
       raises :class:`~swiss_coordinate_transform.pyreframe.ReframeError`.

Height conversions combine two swisstopo models:

* **CHGeo2004**, the geoid, links LHN95 orthometric heights with ellipsoidal
  heights.
* **HTRANS** models the differences between the historic LN02 heights and the
  LHN95 heights. LN02 ↔ ellipsoid chains HTRANS and the geoid. HTRANS depends
  on the height of the point (:doc:`htrans`).

The difference between the two networks ranges from about −20 cm in the north
of the country to +50 cm on the highest Alpine peaks and correlates strongly
with height. It cannot be modelled by a simple offset, because the two
networks differ in the treatment of the gravity field, in the consideration of
vertical movements and in the constrained datum of LN02
:cite:p:`swisstopo2016formeln`. See :ref:`height-accuracy` for the backends, grid files
and validated accuracy.

Global frame: CHTRF95 / CHTRS95 / ETRS89
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Three closely related names appear in this context; they differ in the
distinction between a reference *system* (the abstract definition) and a
reference *frame* (its concrete realisation through measured points):

* **ETRS89** — the *European Terrestrial Reference System 1989*, attached to
  the stable part of the Eurasian tectonic plate and coincident with the
  ITRS at epoch 1989.0, so European coordinates do not drift with plate
  motion :cite:p:`epsg8405`.
* **CHTRS95** — the *Swiss Terrestrial Reference System 1995*, swisstopo's
  national reference **system**, identical to ETRS89 at epoch 1993.0 and
  kept identical to it until further notice :cite:p:`swisstopo2016formeln`.
* **CHTRF95** — the *Swiss Terrestrial Reference Frame 1995*, the first
  concrete **realisation** of CHTRS95 through the GNSS points of the national
  survey network. It and the later realisations (CHTRF98, CHTRF2004,
  CHTRF2010, CHTRF2016) are based on the coordinates of the fundamental
  station Zimmerwald in ETRF93 at epoch 1993.0 :cite:p:`swisstopo2016formeln`.

Coordinates in these three agree at the centimetre level: CHTRF95 realises
CHTRS95/ETRS89, and because ETRS89 is attached to the Eurasian plate, the
remaining motion within Switzerland is small — horizontal velocities well
below 1 mm/a relative to Zimmerwald, and uplift rates of up to about
1.5 mm/a relative to the levelling benchmark in Aarburg
:cite:p:`villiger2013kinematic,schlatter2005euref`. Global frames such as
ITRF and the current WGS84 realisations (WGS 84 (G2296) is aligned to
ITRF2020 :cite:p:`epsg_wgs84_g2296`), by contrast, are not attached to a
plate. Relative to them, Switzerland moves about 2.5 cm/a towards the
north-east: evaluating the EUREF transformation ITRF2014 → ETRF2000
:cite:p:`epsg8405` at Zimmerwald gives a horizontal offset of about 0.96 m
for epoch 2026.0, growing by ≈ 2.5 cm/a. Treating ETRS89 as WGS84 is
therefore adequate only at the metre level (e.g. navigation). Precise work
needs an epoch-aware ITRF ↔ ETRF transformation (see the planned
``kinematic_transform`` sub-package).

CHTRF95 coordinates can be expressed as:

* **Geographic** — longitude, latitude (degrees) and ellipsoidal height on the
  **GRS80** ellipsoid :cite:p:`swisstopo2016formeln`.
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

REFRAME applies the CHENyx06 distortion model only within the official Swiss
TLM (Topographic Landscape Model) perimeter, which the REFRAME manual equates
with the extent of the CHENyx06 triangular network
:cite:p:`ray2016reframedll`. ``compute_reframe`` checks every
input point against this perimeter and returns the result as the ``inside``
value:

* **inside == True** — the point lies within the TLM box and the CHENyx06
  transformation was applied (agreement with REFRAME as quantified in
  :ref:`validation`).
* **inside == False** — the point lies outside; REFRAME (and this package, to
  match it) falls back to a constant 2 000 000 / 1 000 000 m planimetric shift
  between LV03 and LV95 instead of the CHENyx06 transformation. Outside the perimeter
  the transformation is officially defined as this translation
  :cite:p:`ray2016reframedll`, so the result is still a valid LV03↔LV95
  conversion, but without the local distortion correction.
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

The perimeter box, expressed per frame (the REFRAME manual gives the LV03
values :cite:p:`ray2016reframedll`; the other rows follow from the constant
offsets between the frames):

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

PROJ's built-in operation *CH1903+ to ETRS89 (1)* between the geographic
CRSs is **2D only**: its pipeline wraps the Helmert step in
``+proj=push +v_3`` / ``+proj=pop +v_3``, so heights are left untouched. But
the Bessel 1841 and GRS80 ellipsoids differ in size and position, producing a
height offset of roughly **+49.5 m** in central Switzerland (approximately
:math:`h_\mathrm{GRS80} = h_\mathrm{Bessel} + 49.55\,\mathrm{m}` plus small
position-dependent terms :cite:p:`swisstopo2016formeln`). To reproduce
swisstopo's GPSREF exactly, the package applies the full **3-parameter
translation** from CH1903+ to CHTRS95 (dx = 674.374 m, dy = 15.056 m,
dz = 405.346 m :cite:p:`swisstopo2016formeln`) through an explicit PROJ
pipeline string, which updates all three coordinates. This matches the REFRAME DLL golden values to published
precision.

What "Ellipsoid" really means
-----------------------------

``AltimetricFrame.Ellipsoid`` is the **Bessel 1841** ellipsoidal height, *not*
the GRS80 ellipsoidal height returned by ``compute_gpsref``. The two differ by
about 49.5 m in central Switzerland. This is consistent with the REFRAME DLL
definition :cite:p:`ray2016reframedll`. When chaining the two functions, always:

#. convert a national height (LN02 Gebrauchshöhe or LHN95 orthometric) to
   ``Ellipsoid`` (Bessel) with ``compute_reframe``, then
#. pass that to ``compute_gpsref`` to obtain the GRS80 height.

.. _height-accuracy:

Height backends, geoid models and accuracy
------------------------------------------

Which grids are used
~~~~~~~~~~~~~~~~~~~~

The bundled grids (``height_backend="grid"``):

.. list-table::
   :header-rows: 1
   :widths: 30 38 32

   * - Conversion
     - Model
     - Bundled grid file
   * - LHN95 ↔ Ellipsoid
     - pure CHGeo2004 geoid
     - ``data/geoid/chgeo2004_LV95.agr``
   * - LN02 ↔ LHN95 (default)
     - height-dependent HTRANS :math:`a + b\,H`
     - ``data/htrans/htrans.npz``
   * - LN02 ↔ LHN95 / Ellipsoid, ``ln02_method="combined"``
     - CHGeo2004 geoid **+ HTRANS** for a fixed height per node
     - ``data/geoid/chgeo2004_htrans_LV95.agr``

The same rule applies to the ETRS89/GRS80 variants (``chgeo2004_ETRS.agr``,
``chgeo2004_htrans_ETRS.agr``) exposed through
:func:`~swiss_coordinate_transform.pyreframe.geoid_undulation`, and to the
equivalent PROJ CDN files used by ``height_backend="proj"``
(``ch_swisstopo_chgeo2004_ETRS89_LHN95.tif`` /
``..._LN02.tif``). ``htrans`` (or ``LN02``) in a filename of these grids marks
the combined geoid + HTRANS surface; a file without it is the pure geoid. The
PROJ backend has only the combined surface for LN02.

Backends and validated accuracy
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:func:`~swiss_coordinate_transform.pyreframe.compute_reframe` (and the
combined callables
:func:`~swiss_coordinate_transform.pyreframe.projected_to_global` /
:func:`~swiss_coordinate_transform.pyreframe.global_to_projected`) offer two
independent backend choices:

* ``planimetry_backend`` (LV03 ↔ LV95)

  * ``"fineltra"`` (default) — FINELTRA on the CHENyx06 triangle mesh bundled
    with the package; exact, works offline.
  * ``"proj"`` — swisstopo's official CHENyx06 NTv2 grid (``CHENyx06a.gsb``, 30″ ≈ 0.6 km × 0.9 km), read through PROJ with bilinear
    interpolation; downloaded from the PROJ CDN on first use.

* ``height_backend`` (LN02 / LHN95 / Ellipsoid)

  * ``"grid"`` (default) — interpolates the bundled swisstopo ESRI ASCII grids
    directly, with ``grid_interpolation`` ``"biquadratic"`` (default),
    ``"bilinear"`` or ``"bicubic"``; works offline.
  * ``"proj"`` — uses PROJ's CDN-downloaded TIFF resamplings of the
    CHGeo2004 grids via a compound CRS (combined grid for LN02).

* ``ln02_method`` (LN02, grid backend)

  * ``"htrans"`` (default) — height-dependent HTRANS; exact.
  * ``"combined"`` — swisstopo's 2D geoid + HTRANS grid.

* ``ln02_inverse`` (LHN95 / Ellipsoid → LN02, ``ln02_method="htrans"``)

  * ``"reframe"`` (default) — REFRAME's formula; round trip closes to < 0.1 mm.
  * ``"exact"`` — exact inverse; round trip closes exactly, but deviates from
    REFRAME by up to ~0.1 mm (:doc:`htrans`).

All combinations were compared with the swisstopo REFRAME REST service at 600
random points on Swiss territory at terrain height
(:ref:`validation-backends`):

.. list-table:: Residuals (package − REFRAME), RMS / maximum in mm. Height rows: ``height_backend``, ``grid_interpolation``, ``ln02_method``.
   :header-rows: 1
   :widths: 32 17 17 17 17

   * - Option
     - LV03 ↔ LV95
     - LN02 ↔ LHN95
     - LN02 ↔ Ellipsoid
     - LHN95 ↔ Ellipsoid
   * - ``planimetry_backend="fineltra"`` (default)
     - 0.00 / 0.00
     - —
     - —
     - —
   * - ``planimetry_backend="proj"``
     - 5.2 / 46
     - —
     - —
     - —
   * - ``"grid"``, biquadratic, ``"htrans"`` (default)
     - —
     - 0.00 / 0.00
     - 0.00 / 0.0002
     - 0.00 / 0.0002
   * - ``"grid"``, bilinear, ``"htrans"``
     - —
     - 0.55 / 6.4
     - 1.0 / 7.4
     - 0.87 / 4.3
   * - ``"grid"``, bicubic, ``"htrans"``
     - —
     - 0.33 / 4.9
     - 0.37 / 5.0
     - 0.18 / 1.1
   * - ``"grid"``, biquadratic, ``"combined"``
     - —
     - 11 / 55
     - 11 / 55
     - 0.00 / 0.0002
   * - ``"grid"``, bilinear, ``"combined"``
     - —
     - 11 / 65
     - 11 / 67
     - 0.87 / 4.3
   * - ``"grid"``, bicubic, ``"combined"``
     - —
     - 9.9 / 57
     - 9.9 / 58
     - 0.18 / 1.1
   * - ``height_backend="proj"``
     - —
     - 8.8 / 53
     - 8.9 / 53
     - 0.81 / 4.6

Because the planimetric backend affects only the horizontal and the height
options only the vertical residual, any combination has the accuracy of its
two rows. Only the defaults reproduce REFRAME exactly throughout. With the
default HTRANS method this also holds 1000 m above the terrain; the combined
grid and the PROJ backend deviate there by up to 24 cm
(see :ref:`ln02-height-dependence`).

Grid interpolation methods
~~~~~~~~~~~~~~~~~~~~~~~~~~

The ``"grid"`` backend supports three interpolation methods, selectable with
the ``grid_interpolation`` argument (or ``method`` on
:func:`~swiss_coordinate_transform.pyreframe.geoid_undulation`):
``"biquadratic"`` (default), ``"bilinear"`` and ``"bicubic"``. All reproduce
the grid node values exactly and differ only within cells. Probing the
REFRAME service along a transect inside a single cell of the 1 km grid
:cite:p:`ray2016reframedll` showed that
**swisstopo itself interpolates biquadratically**: the biquadratic method
matches REFRAME to ~0.001 mm, while bilinear deviates by up to ~1.4 mm where
the geoid curvature is strong (Alps) and bicubic by up to ~0.2 mm. This is
consistent with the description of HTRANS, which interpolates its 1 km grids
biquadratically :cite:p:`schlatter2005htrans`.

.. _ln02-height-dependence:

The height dependence of LN02 conversions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

HTRANS models the difference between LHN95 orthometric heights and LN02 usage
heights as a position-dependent part plus a height-dependent part, the latter
being proportional to the point height :math:`H` and the Bouguer anomaly
:cite:p:`schlatter2005htrans,willi2022hoehensystem`:

.. math::

   H_\mathrm{LHN95} - H_\mathrm{LN02}
   = f_\mathrm{LN02-Norm}(y, x) - \Delta g_\mathrm{Boug}(y, x)\,H + f_\mathrm{Rest}(y, x)

REFRAME evaluates this term with the actual input height; across Switzerland
the correction changes by −0.02–0.20 mm per metre of height. The default
``ln02_method="htrans"`` does the same, with the correction written as
:math:`a + b\,H`: :math:`a` collects the position-dependent parts and
:math:`b` the Bouguer term. Both are derived from REFRAME (:doc:`htrans`), so
the result is exact at any height.

The combined CHGeo2004 + HTRANS grid (``ln02_method="combined"`` and the PROJ
backend) was instead computed once per 1 km node with the heights of an
elevation model :cite:p:`schlatter2005htrans`; the validation recovers these
node heights from REFRAME and finds them to agree with today's terrain height
at the node to −7 ± 15 m. Consequently:

* **At terrain height** the combined grid agrees with REFRAME to 11 mm RMS;
  the maximum of 55 mm occurs in rugged terrain, where the actual height
  departs from the smooth height surface through the grid nodes.
  :cite:t:`schlatter2005htrans` state that the simplified height dependence of
  the grid costs up to 10 cm in the Jura, the Prealps and the high mountains.
* **Away from the terrain surface** (e.g. aviation, towers, underground
  structures) the discrepancy grows linearly by the gradient above, i.e. by up
  to ≈ 0.2 m per 1000 m of height offset.

``LHN95`` ↔ ``Ellipsoid`` conversions have no height dependence and are exact
with both methods.

Accuracy summary
----------------

.. list-table:: Agreement with REFRAME (absolute residuals package − REFRAME, 600 points at terrain height) and stated accuracy of the official models.
   :header-rows: 1
   :widths: 26 37 37

   * - Transformation
     - Agreement with REFRAME
     - Accuracy of the official model
   * - LV03 ↔ LV95 planimetry
     - exact (FINELTRA, < 10⁻⁶ mm); NTv2 grid option: P95 9.5 mm, max 46 mm
     - ±3 cm on average :cite:p:`swisstopo_localframes`
   * - LN02 ↔ LHN95 / Ellipsoid
     - exact (HTRANS, < 0.001 mm at any height); combined grid option: RMS
       11 mm, max 55 mm at terrain height (:ref:`ln02-height-dependence`)
     - a few mm to 1 cm along the levelling lines, up to 10–20 cm elsewhere
       :cite:p:`schlatter2005htrans,willi2022hoehensystem`
   * - LHN95 ↔ Ellipsoid
     - exact (max 0.0002 mm)
     - CHGeo2004: 1–3 cm :cite:p:`swisstopo_geoid`
   * - LV95 ↔ CHTRF95 (GPSREF)
     - max 0.008 mm (exact)
     - exact translation :cite:p:`swisstopo_transformations3d`

The causes of the differences of the optional grid variants — the frozen
height term of HTRANS in the combined LN02 grid, and grid versus triangle-wise
interpolation of CHENyx06 — are analysed in
:ref:`validation`.
