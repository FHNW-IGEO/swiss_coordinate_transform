.. _htrans:

HTRANS: LN02 ↔ LHN95
====================

This page explains how the package converts between LN02 and LHN95 heights
(``ln02_method="htrans"``, the default; the alternative is described in
:ref:`htrans-method`), how accurate the conversion is, how
the exact transformation was derived from REFRAME, and how the bundled
coefficient grids are rebuilt.

Principle
---------

LN02 heights are levelled heights without gravity reduction; LHN95 heights
are orthometric heights of the national levelling network. The difference
between the two ranges from about −20 cm in the north of the country to +50 cm
on the highest Alpine peaks :cite:p:`swisstopo2016formeln`.
swisstopo's transformation **HTRANS** separates it with the normal heights
:math:`H^*` into a position-dependent part :math:`H^* - H_\mathrm{LN02}` and a
height-dependent part :math:`H_\mathrm{LHN95} - H^*`. The latter is modelled
as the product of the Bouguer anomaly and the point height :math:`H`, and the
remaining residuals by a position-dependent surface
:cite:p:`schlatter2005htrans,willi2022hoehensystem`:

.. math::

   H_\mathrm{LHN95} - H_\mathrm{LN02}
   = f_\mathrm{Norm-LN02}(y, x) + f_\mathrm{rest}(y, x) - \Delta g_\mathrm{Boug}(y, x)\,H,

with :math:`(y, x)` the LV03 position (equation 3.3 in
:cite:t:`willi2022hoehensystem`, where :math:`H` carries no subscript).
REFRAME evaluates the product with the height of the input point: the LN02
height :math:`H_\mathrm{LN02}` for LN02 → LHN95 and the LHN95 height for the
inverse (see :ref:`htrans-directions`). Written as a correction :math:`D` to
the LN02 height,

.. math::

   D(E, N, H_\mathrm{LN02}) = a(E, N) + b(E, N)\,H_\mathrm{LN02}, \qquad
   H_\mathrm{LHN95} = H_\mathrm{LN02} + D(E, N, H_\mathrm{LN02}),

where :math:`a` collects the position-dependent parts (the correction at
:math:`H_\mathrm{LN02} = 0`) and :math:`b` is the height gradient. In Switzerland :math:`a`
ranges from −275 mm to +232 mm and :math:`b` from −0.13 to +0.23 mm per metre
of height, i.e. the correction changes by up to 23 cm per 1000 m.

Grids and interpolation
~~~~~~~~~~~~~~~~~~~~~~~

:math:`a` and :math:`b` are given on a **1 km grid** with nodes at whole
kilometres, the same node positions as the CHGeo2004 geoid grids, but extending
further (to the TLM perimeter, :ref:`htrans-domain`). They are looked up at the
point's **LV03** position plus the false origin (2 000 000, 1 000 000) m, not at
its LV95 position, and interpolated **biquadratically**:
a quadratic through the 3 × 3 nodes centred on the node nearest to the point.
With :math:`u, v \in [-\tfrac12, \tfrac12]` the offset from that node in units
of the grid spacing and :math:`f_{ij}` the node values,

.. math::

   f(u, v) = \sum_{i=-1}^{1}\sum_{j=-1}^{1} w_i(u)\,w_j(v)\,f_{ij}, \qquad
   w_{-1}(t) = \tfrac12 t(t-1),\quad w_0(t) = 1 - t^2,\quad w_1(t) = \tfrac12 t(t+1).

This is the same method as for the geoid (:ref:`height-accuracy`). At a node
the interpolation returns the node value; this is what makes the coefficients
recoverable from REFRAME (see :ref:`htrans-derivation`).

.. _htrans-directions:

Directions
~~~~~~~~~~

All directions follow from :math:`a` and :math:`b`. The formulas are those of
REFRAME, verified against the service:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Direction
     - Formula
   * - LN02 → LHN95
     - :math:`H_\mathrm{LHN95} = H_\mathrm{LN02} + a + b\,H_\mathrm{LN02}`
   * - LHN95 → LN02
     - :math:`H_\mathrm{LN02} = H_\mathrm{LHN95} - (a + b\,H_\mathrm{LHN95})`:
       the correction evaluated at the LHN95 height (``ln02_inverse="reframe"``,
       default); with ``ln02_inverse="exact"``:
       :math:`H_\mathrm{LN02} = (H_\mathrm{LHN95} - a) / (1 + b)`
   * - LN02 → ellipsoid
     - LN02 → LHN95, then + CHGeo2004 geoid undulation
   * - ellipsoid → LN02
     - − CHGeo2004 geoid undulation, then LHN95 → LN02

Round trip and ``ln02_inverse``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

REFRAME computes the inverse with the LHN95 height in place of the unknown
LN02 height. This is not the exact inverse: a round trip LN02 → LHN95 → LN02
returns :math:`H_\mathrm{LN02} - b\,D`, i.e. it is off by :math:`b\,D`, at most
~0.1 mm in Switzerland. The parameter
``ln02_inverse`` of :func:`~swiss_coordinate_transform.pyreframe.compute_reframe`
(and of the combined callables) selects the inverse:

``"reframe"`` (default)
   REFRAME's formula. Results are identical to REFRAME; the round trip closes
   to < 0.1 mm.

``"exact"``
   The exact inverse :math:`(H_\mathrm{LHN95} - a)/(1 + b)`. The round trip
   closes exactly, but LHN95 → LN02 and ellipsoid → LN02 deviate from REFRAME
   by the same < 0.1 mm.

LN02 → LHN95 and LN02 → ellipsoid do not depend on this option.

.. code-block:: python

   from swiss_coordinate_transform.pyreframe import (
       AltimetricFrame as A, PlanimetricFrame as P, compute_reframe,
   )

   pts = [[2_790_000.0, 1_190_000.0, 1200.0]]
   lhn95, _ = compute_reframe(pts, P.LV95, P.LV95, A.LN02, A.LHN95)
   ln02, _ = compute_reframe(lhn95, P.LV95, P.LV95, A.LHN95, A.LN02,
                             ln02_inverse="exact")
   # ln02[0, 2] == 1200.0 (to floating-point precision)

.. _htrans-method:

``ln02_method``: HTRANS or the combined grid
--------------------------------------------

``ln02_method`` selects the model for every conversion involving LN02
(LN02 ↔ LHN95 and LN02 ↔ ellipsoid) with the default ``height_backend="grid"``.
It is a parameter of
:func:`~swiss_coordinate_transform.pyreframe.compute_reframe`,
:func:`~swiss_coordinate_transform.pyreframe.projected_to_global` and
:func:`~swiss_coordinate_transform.pyreframe.global_to_projected`.

``"htrans"`` (default)
   The method described on this page: the correction
   :math:`a + b\,H_\mathrm{LN02}` is evaluated with the actual height of the
   point, as in REFRAME. Exact at any
   height. ``ln02_inverse`` selects the formula for LHN95 → LN02.

``"combined"``
   swisstopo's published grid ``chgeo2004_htrans_LV95.agr``, which holds the
   sum of geoid undulation and HTRANS correction, computed once per node for
   the height of an elevation model. The actual height of the point is
   ignored, so the result is correct only near that height: RMS 11 mm and max
   55 mm at terrain height, up to 24 cm 1000 m above it
   (:ref:`validation-ln02`). ``ln02_inverse`` has no effect.

Use ``"combined"`` only to reproduce results of software that uses this grid,
e.g. PROJ and GIS software (``ch_swisstopo_chgeo2004_ETRS89_LN02.tif``).
``height_backend="proj"`` always uses the combined grid and ignores
``ln02_method``.

.. code-block:: python

   import swiss_coordinate_transform as sct

   pts_out, _ = sct.compute_reframe(
       [2_601_000.0, 1_197_500.0, 555.0],
       sct.PlanimetricFrame.LV95, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02, sct.AltimetricFrame.LHN95,
       ln02_method="combined",   # default: "htrans"
   )

.. _htrans-accuracy:

Expected accuracy
-----------------

Agreement with REFRAME (package − REFRAME) at 630 reference points (600 random
points on Swiss territory and the 30 largest cities, :ref:`validation`):

.. list-table::
   :header-rows: 1
   :widths: 45 55

   * - Transformation
     - Agreement with REFRAME
   * - LN02 → LHN95, at terrain height and 1000 m above
     - < 0.001 mm
   * - LHN95 → LN02 (``ln02_inverse="reframe"``)
     - < 0.001 mm
   * - LN02 → Bessel ellipsoidal
     - max 0.0002 mm (geoid lookup)
   * - LHN95 / ellipsoid → LN02 with ``ln02_inverse="exact"``
     - up to 0.10 mm (0.03 mm at the cities); the round trip closes exactly
   * - round trip LN02 → LHN95 → LN02 (``"reframe"``)
     - closes to 0.10 mm at most (RMS 0.04 mm)
   * - outermost ~1.5 km of the domain (outside Switzerland)
     - up to 0.3 mm (see :ref:`htrans-domain`)
   * - outside the domain
     - NaN (REFRAME rejects these points)

For comparison, the options that do not reproduce REFRAME:

.. list-table::
   :header-rows: 1
   :widths: 45 55

   * - Option
     - LN02 → LHN95, RMS / max
   * - ``grid_interpolation="bilinear"``
     - 0.55 / 6.4 mm
   * - ``grid_interpolation="bicubic"``
     - 0.33 / 4.9 mm
   * - ``ln02_method="combined"`` (2D grid)
     - 11 / 55 mm at terrain height; 133 / 236 mm 1000 m above it
   * - ``height_backend="proj"`` (2D grid via PROJ)
     - 8.8 / 53 mm at terrain height; 134 / 236 mm 1000 m above it

The agreement with REFRAME says nothing about the accuracy of HTRANS itself.
swisstopo states ±1 mm at the 1430 support points, a few millimetres to 1 cm
along the levelling lines, and up to 10–20 cm against existing LN02 heights
away from the lines, owing to distortions of LN02
:cite:p:`schlatter2005htrans,willi2022hoehensystem`.

Implementation
--------------

The module ``pyreframe/_geoid.py`` implements the transformation with NumPy
only:

1. **Grids.** The bundled file ``pyreframe/data/htrans/htrans.npz`` holds
   :math:`a` and :math:`b` on the 1 km grid. It is loaded on first use and
   cached.
2. **Lookup position.** LV95 input is converted to LV03 with FINELTRA
   (:doc:`fineltra`), as for the geoid; LV03 input is used directly. Both are
   shifted by the false origin (2 000 000, 1 000 000) m.
3. **Interpolation.** :math:`a` and :math:`b` are interpolated
   biquadratically (``grid_interpolation``, default ``"biquadratic"``) at the
   lookup position.
4. **Height.** The formulas of the selected direction are applied; for
   ellipsoidal heights the CHGeo2004 undulation is added or subtracted.

One million points are converted in about one second with LV95 input (most of
it for the FINELTRA lookup) and in about 0.4 s with LV03 input.

.. _htrans-domain:

Domain
~~~~~~

The grids cover the 1 km nodes LV03 E 461 000 – 867 000, N 43 000 – 321 000
(279 × 407 nodes). Values are returned in the open rectangle
E 460 000 – 868 000, N 42 000 – 322 000, the TLM perimeter; points on or
outside its edge give NaN, as REFRAME rejects them. LN02 → LHN95 therefore also
works slightly beyond the CHGeo2004 grids, whereas directions that need the
geoid give NaN there.

REFRAME rejects the nodes on the edge of the perimeter, so the bundled grids
lack them. Between the outermost node and the edge the values are held
constant, and in the half cell inside the outermost node the biquadratic
stencil is shifted inwards. In this outermost ~1.5 km strip the result
deviates from REFRAME by up to 0.3 mm. The strip lies outside Switzerland;
Swiss territory is at least ~20 km from the edges.

.. _htrans-derivation:

How the exact transformation was derived
----------------------------------------

swisstopo does not publish the HTRANS coefficients as a file. The only grid
distributed, ``chgeo2004_htrans_LV95.agr``, combines geoid and HTRANS for one
fixed height per node, and therefore deviates from REFRAME by 11 mm RMS
(:ref:`validation-ln02`). The exact transformation was reconstructed from
REFRAME in five steps:

1. **Linear in height.** REFRAME queries at 0, 1500 and 3000 m at 45 grid
   nodes showed that the correction is linear in the LN02 height to within
   0.001 mm (``validation/reframe_validation.py --htrans-nodes``). Two heights per position therefore determine :math:`a` and
   :math:`b`.
2. **Grid, lookup and interpolation.** The working hypothesis was that
   HTRANS uses the same scheme as the geoid in REFRAME, which had been
   established before: 1 km nodes at the positions of the CHGeo2004 grid
   nodes, looked up at the LV03 position, biquadratic interpolation (HTRANS also interpolates its
   grids biquadratically :cite:p:`schlatter2005htrans`).
3. **Node values from REFRAME.** Because the interpolation returns the node
   value at a node, transforming each grid node from LV03 + LN02 to
   LV03 + LHN95 with REFRAME at :math:`H_\mathrm{LN02} = 0` m and
   :math:`H_\mathrm{LN02} = 1000` m gives the coefficients directly:

   .. math::

      a = D(0), \qquad b = \frac{D(1000) - D(0)}{1000}.

4. **Extent.** A first run over the extent of the bundled CHGeo2004 grids
   reproduced REFRAME inside, but not near the edges of that extent: REFRAME's
   grids extend further, and its stencil there uses nodes beyond. The node
   list was therefore extended to the whole TLM perimeter. REFRAME rejects
   exactly the 1376 nodes on its boundary (warning "out of definition's
   scope of CHGEO/HTRANS. Vertical transformation ignored"); they are dropped.
5. **Inverse.** For LHN95 → LN02 two candidate formulas were compared with
   REFRAME: the correction evaluated at the LHN95 height matches to 0.0 mm,
   the exact inverse differs by up to 0.1 mm. REFRAME therefore uses the
   former, which became the default.

The hypotheses are confirmed by independent points, which lie between the
nodes and were not used for the grids. At the 630 reference points, all LN02
directions (to and from LHN95 and Bessel ellipsoidal heights) agree with
REFRAME to < 0.001 mm at terrain height. At the 600 random points they agree
just as closely 100 m above and 100 m below the terrain; the tests in
``tests/test_reframe_reference.py`` check both. An example in the Grisons
(LV95 2 790 000 / 1 190 000, LN02 height 1200 m, 1300 m below the terrain)
gives 1200.1398950629082 m in LHN95 with both REFRAME and the package, while
the combined 2D grid is 25 cm off. Bilinear or bicubic interpolation of the
same node values would deviate by up to 6.4 and 4.9 mm, which confirms the
biquadratic method. Evaluating the same grids at the LV95 position instead of
the LV03 position gives deviations of up to 0.31 mm at terrain height and
0.81 mm 1000 m above it, which confirms the LV03 lookup. The 1 km spacing and
the node positions follow from the exact agreement between the nodes: a
grid with another spacing or offset would not be reproduced exactly from
samples at whole kilometres.

Data used
---------

* **HTRANS coefficients.** Results of the swisstopo REFRAME service
  :cite:p:`swisstopo_reframe_rest` (GeoSuite file tool, full output precision,
  December 2026) for all 1 km nodes of the TLM perimeter at two heights. They
  are archived in ``tools/htrans/reframe_results.zip``.
* **CHGeo2004 geoid** for the ellipsoidal heights: the bundled swisstopo grid
  ``chgeo2004_LV95.agr`` (:ref:`height-accuracy`).

Data © swisstopo. Under the swisstopo terms of use for free geodata and
geoservices (OGD, version 1.3.2021), swisstopo's free geodata and
geoservices may be used, distributed, enriched, processed and used
commercially, provided the source is given ("© swisstopo").

Rebuilding the grids
--------------------

The grids are built with the scripts in ``tools/htrans/`` (run from the
repository root; details in ``tools/htrans/README.md``):

.. code-block:: bash

   # 1. Write the node lists (LV03, Name,E,N,H; no header) at H = 0 and 1000 m
   python tools/htrans/make_node_list.py
   #    -> tools/htrans/htrans_nodes_lv03_h0.csv, ..._h1000.csv

   # 2. Transform both files with REFRAME from LV03 + LN02 to LV03 + LHN95
   #    (full precision) and save them as
   #    tools/htrans/htrans_nodes_lv03_h0_LHN95.csv, ..._h1000_LHN95.csv

   # 3. Archive the REFRAME results and build the grids
   python tools/htrans/build_htrans.py --archive
   #    -> src/swiss_coordinate_transform/pyreframe/data/htrans/htrans.npz

Step 3 matches the results to the grid by their coordinates and checks that

* every node has a result at both heights,
* the nodes REFRAME rejected (height returned unchanged) are exactly the
  boundary ring of the perimeter.

It then drops the ring and writes ``a`` [m] and ``b`` [m/m] (shape
(279, 407), row 0 in the south) with the grid origin ``x0``, ``y0``
(2 461 000 / 1 043 000) and the spacing ``cellsize`` (1000 m); 1.4 MB as
NumPy ``.npz`` without pickled objects.

Validation
----------

With the bundled grids, the package reproduces the REFRAME service at all 630
reference points to better than 0.001 mm in every LN02 direction, also
1000 m above the terrain (:ref:`validation`). The tests in
``tests/test_htrans.py`` check the grids, a REFRAME value in the Grisons, the
linearity in height, both inverses and the round trips, LV03 versus LV95
input, the domain and its edge, and the combined grid option;
``tests/test_reframe_reference.py`` checks all reference points, also 100 m
above and below the terrain.
