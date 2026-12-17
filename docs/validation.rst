.. _validation:

Validation against REFRAME
==========================

This chapter quantifies how closely :mod:`swiss_coordinate_transform.pyreframe`
reproduces swisstopo's authoritative implementation of the Swiss reference-frame
transformations, identifies the causes of the remaining differences, and places
them in the context of the accuracy of the underlying geodetic models. All
results can be reproduced with the material in the ``validation/`` directory of
the repository (see :ref:`validation-reproduce`).

.. note::

   The residuals reported here measure the **agreement with REFRAME**, not the
   accuracy with respect to physical reality. The official transformations
   themselves are approximations whose model uncertainties (Section
   :ref:`validation-context`) are considerably larger than the residuals of
   this package.

Reference and method
--------------------

Reference implementation
~~~~~~~~~~~~~~~~~~~~~~~~

The reference is the swisstopo REFRAME REST service
:cite:p:`swisstopo_reframe_rest`, which implements FINELTRA with the CHENyx06
triangulation for LV03 ↔ LV95, the HTRANS program for LN02 ↔ LHN95, the
CHGeo2004 geoid for orthometric ↔ ellipsoidal heights and the GPSREF Helmert
translation for LV95 ↔ CHTRS95/ETRS89. :numref:`tab-methods` contrasts the
methods with those used by the package.

.. _tab-methods:

.. list-table:: Interpolation methods of REFRAME and of the package.
   :header-rows: 1
   :widths: 22 39 39

   * - Transformation
     - REFRAME
     - Package
   * - LV03 ↔ LV95
     - FINELTRA: affine (linear) interpolation within the triangles of the
       CHENyx06 triangulation
     - identical: FINELTRA on the CHENyx06 triangle mesh, bundled with the
       package :cite:p:`swisstopo_chenyx06_mesh` (default); optionally
       swisstopo's CHENyx06 NTv2 grid ``CHENyx06a.gsb`` (30″ ≈
       0.6 km × 0.9 km), bilinear interpolation (read through PROJ,
       ``planimetry_backend="proj"``)
       :cite:p:`projdata_ch_swisstopo`
   * - LN02 ↔ LHN95
     - HTRANS: three 1 km grids, biquadratic interpolation, height term
       evaluated with the input height :cite:p:`schlatter2005htrans`
     - identical: HTRANS coefficient grids :math:`a`, :math:`b` derived from
       REFRAME, biquadratic interpolation, height term evaluated with the
       input height (default, :doc:`htrans`); optionally CHGeo2004 + HTRANS
       combined into one 2D 1 km grid (``chgeo2004_htrans_LV95.agr``,
       ``ln02_method="combined"``)
   * - LHN95 ↔ Bessel
     - CHGeo2004, 1 km grid, biquadratic interpolation
     - identical grid (``chgeo2004_LV95.agr``), interpolation and lookup
       position (LV03 coordinates)
   * - LV95 ↔ ETRS89
     - 3-parameter Helmert translation
     - identical Helmert translation (explicit PROJ pipeline)

Sample
~~~~~~

600 points were drawn uniformly at random (seed 42) within Swiss national
territory as defined by swissBOUNDARIES3D, lakes included. Each point was
assigned the terrain height of the swisstopo height service
(223–3524 m), which serves as input height for all height
transformations. This choice is deliberate: the HTRANS correction depends on
height (Section :ref:`validation-ln02`), and practical applications mostly
concern points at or near the terrain surface.

For every point the service was queried for ``lv95tolv03``, ``lv03tolv95``,
``lhn95toln02``, ``ln02tolhn95`` (at terrain height and at terrain + 1000 m),
``lhn95tobessel``, ``besseltolhn95``, ``ln02tobessel``, ``lv95towgs84`` and
``wgs84tolv95``. Residuals are defined as **package − REFRAME**; statistics are
computed on their absolute values (horizontal: 2D norm).

A second, smaller data set covers the inhabited areas: the 30 largest Swiss
municipalities by permanent resident population (Swiss Federal Statistical
Office, 31 December 2025). Each city is represented by the position of its
settlement name in the swisstopo landscape model (gazetteer of the
geo.admin.ch search service), at terrain height (227–992 m), and was queried
for the same transformations (Section :ref:`validation-cities`).

Results
-------

:numref:`tab-results` summarises the residuals. The PROJ backend columns refer to
``height_backend="proj"`` (PROJ CDN TIFF grids) for heights and to
``planimetry_backend="proj"`` (swisstopo's CHENyx06 NTv2 grid via PROJ) for planimetry; GPSREF
does not depend on either backend.

.. _tab-results:

.. table:: Absolute residuals (package − REFRAME) in millimetres (n = 600, heights at terrain level unless stated otherwise).
   :widths: 34 11 11 11 11 11 11

   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | Transformation                                 | default backends (FINELTRA, ``grid``)        | ``proj`` backend    |
   |                                                +----------+-------------+----------+----------+----------+----------+
   |                                                | RMS [mm] | median [mm] | P95 [mm] | max [mm] | RMS [mm] | max [mm] |
   +================================================+==========+=============+==========+==========+==========+==========+
   | LV95 → LV03 (horizontal)                       | 0.00     | 0.00        | 0.00     | 0.00     | 5.2      | 46       |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LV03 → LV95 (horizontal)                       | 0.00     | 0.00        | 0.00     | 0.00     | 5.2      | 46       |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LN02 → LHN95                                   | 0.00     | 0.00        | 0.00     | 0.00     | 8.8      | 53       |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LHN95 → LN02                                   | 0.00     | 0.00        | 0.00     | 0.00     | 8.8      | 53       |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LN02 → Bessel ellipsoidal                      | 0.00     | 0.00        | 0.00     | 0.00     | 8.9      | 53       |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LN02 → LHN95, terrain + 1000 m                 | 0.00     | 0.00        | 0.00     | 0.00     | 134      | 236      |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LN02 → LHN95, ``ln02_method="combined"``       | 11       | 3.3         | 25       | 55       | —        | —        |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LHN95 → LN02, ``ln02_method="combined"``       | 11       | 3.3         | 25       | 55       | —        | —        |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LN02 → Bessel, ``ln02_method="combined"``      | 11       | 3.3         | 25       | 55       | —        | —        |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LN02 → LHN95, terrain + 1000 m, ``"combined"`` | 133      | 126         | 193      | 236      | —        | —        |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | round trip LN02 → LHN95 → LN02                 | 0.04     | 0.01        | 0.08     | 0.10     | —        | —        |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | round trip, ``ln02_inverse="exact"``           | 0.00     | 0.00        | 0.00     | 0.00     | —        | —        |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LHN95 → Bessel ellipsoidal                     | 0.00     | 0.00        | 0.00     | 0.00     | 0.81     | 4.6      |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | Bessel ellipsoidal → LHN95                     | 0.00     | 0.00        | 0.00     | 0.00     | 0.81     | 4.6      |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | LV95 + Bessel → ETRS89 (height)                | 0.00     | 0.00        | 0.00     | 0.00     | =        | =        |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+
   | ETRS89 → LV95 + Bessel (3D)                    | 0.01     | 0.01        | 0.01     | 0.01     | =        | =        |
   +------------------------------------------------+----------+-------------+----------+----------+----------+----------+

With the default FINELTRA backend the planimetric transformation reproduces
REFRAME exactly (all residuals below 10⁻⁶ mm, i.e. rounding of the floating-point
arithmetic), in both directions. The remaining planimetric differences in this
chapter concern only the optional NTv2 grid backend
(Section :ref:`validation-planimetry`).

The default height backend reproduces REFRAME exactly as well: LHN95 ↔ Bessel
to at most 0.0002 mm, and LN02 conversions to below 0.001 mm, also 1000 m above
the terrain, because the height-dependent HTRANS correction is evaluated as
REFRAME does (:ref:`validation-ln02`). The round trip LN02 → LHN95 → LN02 does
not close exactly (up to 0.10 mm), because REFRAME's inverse is not the exact
inverse; the package reproduces this by default and closes the round trip with
``ln02_inverse="exact"`` (:doc:`htrans`).

The optional variants deviate: the PROJ TIFF grids by an RMS of 0.81 mm for the
pure geoid, and every variant based on the combined 2D LN02 grid
(``ln02_method="combined"`` and the PROJ backend) by about 1 cm RMS at terrain
height and up to 24 cm 1000 m above it.

.. _validation-backends:

Backend combinations
~~~~~~~~~~~~~~~~~~~~

Three choices can be combined freely: the planimetric backend
(``planimetry_backend``: ``"fineltra"`` or ``"proj"``), the height backend
(``height_backend``: ``"grid"`` with one of three ``grid_interpolation``
methods, or ``"proj"``), and for LN02 the method of the grid backend
(``ln02_method``: ``"htrans"`` or ``"combined"``). The planimetric backend
determines only the horizontal residual, the height options only the height
residual, so :numref:`tab-backends` lists the options separately; any
combination has the accuracy of its two rows.

.. _tab-backends:

.. list-table:: Residuals (package − REFRAME) of all backend options, RMS / maximum in mm (n = 600, terrain height unless stated otherwise). Planimetry: LV95 → LV03; heights with LV95 input. Height rows: ``height_backend``, ``grid_interpolation``, ``ln02_method``.
   :header-rows: 1
   :widths: 30 14 14 14 14 14

   * - Option
     - LV03 ↔ LV95
     - LN02 ↔ LHN95
     - LN02 ↔ LHN95, terrain + 1000 m
     - LN02 ↔ Ellipsoid
     - LHN95 ↔ Ellipsoid
   * - ``planimetry_backend="fineltra"`` (default)
     - 0.00 / 0.00
     - —
     - —
     - —
     - —
   * - ``planimetry_backend="proj"``
     - 5.2 / 46
     - —
     - —
     - —
     - —
   * - ``"grid"``, biquadratic, ``"htrans"`` (default)
     - —
     - 0.00 / 0.00
     - 0.00 / 0.00
     - 0.00 / 0.0002
     - 0.00 / 0.0002
   * - ``"grid"``, bilinear, ``"htrans"``
     - —
     - 0.55 / 6.4
     - 0.77 / 8.7
     - 1.0 / 7.4
     - 0.87 / 4.3
   * - ``"grid"``, bicubic, ``"htrans"``
     - —
     - 0.33 / 4.9
     - 0.46 / 6.5
     - 0.37 / 5.0
     - 0.18 / 1.1
   * - ``"grid"``, biquadratic, ``"combined"``
     - —
     - 11 / 55
     - 133 / 236
     - 11 / 55
     - 0.00 / 0.0002
   * - ``"grid"``, bilinear, ``"combined"``
     - —
     - 11 / 65
     - 133 / 245
     - 11 / 67
     - 0.87 / 4.3
   * - ``"grid"``, bicubic, ``"combined"``
     - —
     - 9.9 / 57
     - 133 / 239
     - 9.9 / 58
     - 0.18 / 1.1
   * - ``height_backend="proj"``
     - —
     - 8.8 / 53
     - 134 / 236
     - 8.9 / 53
     - 0.81 / 4.6

The options interact solely when a transformation changes both frames, because
the height grids are looked up at the transformed position. For LV03 + LN02 →
LV95 + Bessel in one call, the height residual of the default combination is at
most 0.0002 mm; with the PROJ planimetry and the default height options it
grows to 0.004 mm, which is negligible. The ``"grid"`` height backend always
evaluates its grids at the point's LV03 position via FINELTRA, whichever
planimetric backend is chosen.

Only the defaults reproduce REFRAME throughout. The other interpolation methods
deviate from REFRAME's biquadratic method by a few millimetres. All variants
based on the combined 2D grid share its frozen height term
(:ref:`validation-ln02`); the interpolation method merely redistributes that
error. Their lower RMS values are coincidental: at the 30 largest cities, for
example, bilinear interpolation of the combined grid gives a smaller LN02
maximum (2.7 mm versus 7.3 mm) but a larger geoid maximum (4.6 mm versus
0.0001 mm). All options can be reproduced with
``python validation/reframe_validation.py --backends``.

Maps of the residuals of every option are in the `validation notebook
<https://github.com/FHNW-IGEO/swiss_coordinate_transform/blob/main/validation/reframe_validation.ipynb>`_
(section *All backend options*).

Discussion
----------

.. note::

   With the default backends the package agrees with REFRAME at every point
   (below 0.001 mm); a map of their residuals would be uniformly grey. All maps
   in this section therefore show the **optional** grid-based variants, to
   explain where and why they deviate: the NTv2 grid backend for planimetry
   and the combined 2D grid for LN02.

.. _validation-planimetry:

Planimetry: triangle-wise versus grid interpolation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The default FINELTRA backend uses the same triangle mesh and the same
interpolation as REFRAME and therefore has no residuals to discuss. This
section explains the differences of the optional NTv2 grid backend, which
remains available for users who work with swisstopo's official grid version
of CHENyx06 (the NTv2 file ``CHENyx06a.gsb``, distributed by PROJ as GeoTIFF;
this is the grid that GIS software typically uses).

The horizontal residuals of the grid backend are small for the majority of
points (median 0.45 mm, 95th percentile 9.5 mm) but reach
46 mm at isolated locations. They originate from the different
interpolation of the same distortion field: REFRAME interpolates linearly
within the triangles of the CHENyx06 triangulation, whose nodes are the
fundamental points of the national and cadastral control networks, while the
NTv2 grid samples the field at a fixed spacing of 30″ and interpolates
bilinearly. Within each triangle the FINELTRA field is exactly linear; its
gradient changes only across the triangle edges. Both methods therefore
coincide wherever the gradient changes little from one triangle to the next,
and diverge near edges across which it changes abruptly, because a grid with a
spacing of 0.6–0.9 km cannot represent such a kink and smooths it out. :cite:t:`projdata_ch_swisstopo` characterise the
difference between the grid and the finite-element transformation as "below
several millimeters", which holds for the bulk of the sample but not for these
isolated maxima.

The 600 points do not capture the largest differences. A dense comparison
with FINELTRA (which equals REFRAME) at 200 000 random points in the sampling
window, in both directions, gives a median of 0.06 mm, a 95th percentile of
6.7 mm, a 99th percentile of 17 mm and a 99.9th percentile of 43 mm, but a
maximum of **214 mm**: 0.09 % of the points differ by more than 46 mm. These
are spots a few hundred metres across around very small CHENyx06 triangles,
where the mesh holds individual fixed points that the 30″ grid cannot resolve
(e.g. 0.20 m near Nyon, LV95 2 503 055 / 1 127 317). The most
prominent is the projection origin in Bern: LV95 2 600 000 / 1 200 000 maps
exactly onto LV03 600 000 / 200 000 by definition, and a mesh vertex 17 cm
away already carries the ~10 cm distortion of the surroundings, so the grid
is 106 mm off at the origin itself. REFRAME confirmed FINELTRA at these
points to 0.0000 mm.

.. _fig-plan-vectors:

.. figure:: _static/validation/planimetry_residual_vectors.png
   :width: 100%
   :alt: Map of Switzerland with horizontal residual vectors

   **Optional NTv2 grid backend, not the default.** Horizontal residual
   vectors (package − REFRAME) of LV95 → LV03 with
   ``planimetry_backend="proj"`` at 600 random points, exaggerated by a
   factor of 1.5 × 10⁶ (arrow at bottom left: 10 mm); colour: residual class, grey below 2 mm. Larger residuals are drawn
   on top. The default FINELTRA backend agrees with REFRAME to below 10⁻⁶ mm at
   every point. Relief © swisstopo.

The residual vectors (:numref:`fig-plan-vectors`) show no systematic direction:
the mean residual vector is 0.1 mm, compared with an RMS of 5.2 mm, and the
directions of the 166 residuals above 2 mm are consistent with a uniform
distribution (Rayleigh test, mean resultant length 0.06, p ≈ 0.5). The
differences are therefore local interpolation effects, not a shift or rotation
between the two implementations.

This interpretation is supported by the data (:numref:`fig-curvature`). The residual correlates with the curvature of
the distortion field, quantified by the norm of its Laplacian :math:`|\nabla^2 \mathbf{d}|`
(Spearman ρ = 0.73), but not with terrain height
(ρ = -0.05); the 95th percentile is about 9 mm in every altitude band
below 2500 m. Evaluated on a 1 km raster, the curvature map
(:numref:`fig-curvature`) makes the edges of the CHENyx06 triangles visible:
small triangles on the Central Plateau, where the control networks are dense,
and large triangles in the Alps. The largest residuals are spatially clustered
rather than tied to altitude—five of the eight residuals above 20 mm lie in
central Valais between Sion and Visp, at altitudes between 480 m and 2900 m.

.. _fig-curvature:

.. figure:: _static/validation/distortion_curvature_map.png
   :width: 100%
   :alt: Map of the curvature of the LV03/LV95 distortion field

   Curvature :math:`|\nabla^2 \mathbf{d}|` of the LV03/LV95 distortion field, evaluated from
   FINELTRA on a 1 km raster (finite differences, 1 km step). This is a
   property of the CHENyx06 model, not a residual. Circles: points where the
   optional NTv2 grid backend deviates by more than 5 mm.
   Relief © swisstopo.

.. _validation-ln02:

LN02 heights: the height-dependent HTRANS term
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The default HTRANS method reproduces REFRAME exactly and has no residuals to
discuss; how it was derived is described in :doc:`htrans`. This section
explains the differences of the combined 2D grid
(``ln02_method="combined"``, and the PROJ height backend).

HTRANS separates the difference between LHN95 orthometric heights and LN02
usage heights into a position-dependent part (normal minus LN02 heights) and a
height-dependent part (orthometric minus normal heights). The latter is
modelled by the product of the point height and the Bouguer anomaly, plus a
residual surface :cite:p:`schlatter2005htrans,willi2022hoehensystem`:

.. math::

   H_\mathrm{LHN95} - H_\mathrm{LN02}
   = f_\mathrm{Norm-LN02}(y, x) + f_\mathrm{rest}(y, x) - \Delta g_\mathrm{Boug}(y, x)\,H

The REFRAME service evaluates this expression with the actual input height,
i.e. :math:`H = H_\mathrm{LN02}` for LN02 → LHN95 (:doc:`htrans`):
across the sample, the correction changes linearly with :math:`H_\mathrm{LN02}` at a rate of
-0.02 to 0.20 mm/m (estimated from the queries at terrain height and
1000 m above), and the package's default method does the same. A 2D grid, by
contrast, can only store the correction for one height per node. According to :cite:t:`schlatter2005htrans`, the combined
correction surface distributed by swisstopo was computed "with a height model
(1 km raster)", and the authors state that this simplified treatment of the
height dependence degrades the accuracy "in the Jura, the Prealps and the high
mountains in places to up to 10 cm", whereas it is nearly unchanged on the
Central Plateau.

The reference height of the grid can be recovered from REFRAME: at a grid node
the grid value :math:`D_\mathrm{grid}` must equal :math:`a + b\,H_\mathrm{ref}`,
where :math:`a` and :math:`b` follow from REFRAME queries at two heights. For
45 nodes with a sufficiently large gradient,
:math:`H_\mathrm{ref}` agrees with today's terrain height **at the node** to
−7 ± 15 m (mean ± standard deviation), but with
the **mean** terrain height of the surrounding 1 km cell only to
−8 ± 51 m. REFRAME's correction is linear in
:math:`H_\mathrm{LN02}` to within 0.001 mm. The grid was therefore evaluated at
point heights of an elevation model sampled at the nodes; the systematic offset
of several metres and the scatter of ≈ 15 m are consistent with an elevation model older and
coarser than today's swissALTI3D, plausibly DHM25, swisstopo's elevation
model of that time. The data do not identify the model uniquely.

Consequently, the LN02 residual of a point is approximately the HTRANS gradient
times the difference between its height and the height surface implied by the
grid nodes. This explains the growth of the residuals with terrain height and
roughness (:numref:`fig-ln02-map`; Spearman ρ = 0.60 with terrain height; RMS 3.3 mm
below 800 m versus 17 mm above 2500 m) and the much larger
residuals for points away from the ground: at terrain + 1000 m the RMS is
133 mm and the maximum 236 mm. The measured maximum at terrain
height (55 mm) lies within the bound of up to 10 cm stated by
:cite:t:`schlatter2005htrans`. Reproducing REFRAME exactly at arbitrary heights
requires the height-dependent term; swisstopo does not distribute the HTRANS
grids, so the package derives them from REFRAME (:doc:`htrans`).

.. _fig-ln02-map:

.. figure:: _static/validation/ln02_residual_map.png
   :width: 100%
   :alt: Map of Switzerland with sample points coloured by LN02 height residual

   **Optional combined LN02 grid, not the default.** Absolute height residual
   (package − REFRAME) of LN02 → LHN95 at terrain height with
   ``ln02_method="combined"`` at 600 random points; colour: residual class,
   grey below 5 mm. The default HTRANS method agrees with REFRAME to below
   0.001 mm at every point. Relief © swisstopo.


Geoid and GPSREF
~~~~~~~~~~~~~~~~

LHN95 ↔ Bessel conversions use the same CHGeo2004 grid values and the same
biquadratic interpolation as REFRAME (HTRANS also interpolates its grids
biquadratically :cite:p:`schlatter2005htrans`). They also use the same
lookup position: REFRAME evaluates the grid at the point's **LV03**
coordinates shifted by the false-origin offset 2 000 000 / 1 000 000 m, not
at its LV95 coordinates. The two positions differ by the local CHENyx06
distortion (up to 1.6 m). The package therefore transforms LV95 input to LV03
with FINELTRA before the lookup. With this, the residuals are at most
0.0002 mm (random sample and cities); a lookup at the LV95 position would
cause deviations of up to about 1 mm.

The GPSREF Helmert translation is reproduced to numerical precision
(≤ 0.008 mm).

.. _validation-cities:

Inhabited areas: the 30 largest cities
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

At the 30 largest cities the default backends are exact as well (below
10⁻⁶ mm in planimetry, below 0.001 mm in height). :numref:`fig-cities` shows the
residuals of the two optional grid variants there. They confirm the
explanations above:

* **LN02 heights** are exact with the default HTRANS method. The combined
  grid option agrees closely in the inhabited areas: RMS 1.9 mm and a
  maximum of 7.3 mm (Sion), compared with an RMS of 11 mm for the random
  sample. The cities lie at moderate heights in smooth terrain, where the
  actual height is close to the height surface through the grid nodes.
* **Planimetry** with the default FINELTRA backend is exact at every city
  (below 10⁻⁶ mm). The optional NTv2 grid backend does not improve in the
  cities: median 1.0 mm, 95th percentile 15 mm and a maximum of 22 mm (Lancy),
  slightly more than in the random sample. Its residual depends on the
  CHENyx06 triangulation, not on settlement. The triangles are smallest where
  the control networks are densest, i.e. around the cities, so the distortion
  field bends more often over short distances (median curvature 19 mm/km² at
  the cities versus 14 mm/km² in the random sample; Spearman ρ = 0.74 between
  the grid residual and curvature at the cities). The largest grid residuals
  occur in the Geneva area (Lancy, Vernier), in Sion and in Neuchâtel.

All residuals at the cities remain well below the average accuracy of
CHENyx06 itself (±3 cm, :numref:`tab-context`).

.. _fig-cities:

.. figure:: _static/validation/cities_residual_map.png
   :width: 100%
   :alt: Two maps of Switzerland with the 30 largest cities coloured by residual

   **Optional grid variants, not the defaults.** Residuals (package − REFRAME)
   at the 30 largest Swiss cities: (a) horizontal residual of LV95 → LV03 with
   the NTv2 grid backend, (b) absolute height residual of LN02 → LHN95 at
   terrain height with the combined LN02 grid; grey: below 2 mm (a) and below
   5 mm (b). The default backends (FINELTRA, HTRANS) are exact at every city.
   Relief © swisstopo.

.. _validation-context:

Comparison with the accuracy of the official models
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:numref:`tab-context` relates the residuals to the accuracies that swisstopo
states for the transformations themselves.

.. _tab-context:

.. list-table:: Package residuals versus stated accuracy of the official models.
   :header-rows: 1
   :widths: 20 40 40

   * - Transformation
     - Stated accuracy of the official model
     - Package − REFRAME (this study)
   * - LV03 ↔ LV95
     - ±3 cm on average :cite:p:`swisstopo_localframes`; a few cm on the
       Central Plateau, below 1 dm in the Alps
       :cite:p:`swisstopo_transformations3d`
     - exact (FINELTRA); NTv2 grid option: P95 9.5 mm, max 46 mm at the
       600 points, up to 21 cm at isolated spots
   * - LN02 ↔ LHN95
     - ±1 mm at the 1430 support points, a few mm to 1 cm along the levelling
       lines; up to ±15 cm against existing LN02 heights in the Alps owing to
       LN02 distortions :cite:p:`schlatter2005htrans`; deviations of up to
       10–20 cm away from the lines :cite:p:`willi2022hoehensystem`
     - exact (< 0.001 mm, HTRANS); combined grid option: RMS 11 mm, max
       55 mm at terrain height, limited to "up to 10 cm" by design
       :cite:p:`schlatter2005htrans`
   * - LHN95 ↔ ellipsoid
     - CHGeo2004: 1–3 cm :cite:p:`swisstopo_geoid`
     - exact (max 0.0002 mm)
   * - LV95 ↔ ETRS89
     - exact translation :cite:p:`swisstopo_transformations3d`
     - max 0.008 mm

With the defaults, the package residuals are negligible for every
transformation. The NTv2 grid option for LV03 ↔ LV95 also stays one to several
orders of magnitude below the model uncertainty. The combined LN02 grid option
is, at terrain height, of the same order as the uncertainty of HTRANS along the
levelling lines but remains well below the distortions of LN02 itself; for
points far above or below the terrain it should not be used.

Conclusions
-----------

* LV95 ↔ ETRS89 and LHN95 ↔ Bessel are reproduced to numerical precision
  (maximum 0.008 mm and 0.0002 mm).
* LN02 ↔ LHN95 and LN02 ↔ Bessel are reproduced exactly (< 0.001 mm), at
  terrain height and 1000 m above it, with the height-dependent HTRANS
  coefficients derived from REFRAME. REFRAME's inverse leaves a round-trip
  error of up to 0.1 mm, which ``ln02_inverse="exact"`` removes.
* LV03 ↔ LV95 is reproduced exactly with the default FINELTRA backend, which
  uses swisstopo's CHENyx06 triangle mesh. The optional NTv2 grid backend
  agrees to better than 9.5 mm for 95 % of the points; isolated differences
  of up to 46 mm at the 600 points, and up to 21 cm at spots around very
  small triangles (106 mm at the projection origin in Bern), arise from grid
  versus triangle-wise interpolation where the distortion gradient changes
  abruptly, independent of altitude.
* The combined 2D LN02 grid option agrees to ≈ 1 cm (RMS) at terrain height,
  with maxima of a few centimetres in rugged terrain, because the grid freezes
  the height-dependent HTRANS term at node heights of a 1 km elevation model.
  Away from the terrain the discrepancy grows by up to ≈ 0.2 mm per metre.
* At the 30 largest cities planimetry and LN02 heights are exact; the combined
  LN02 grid option agrees there to 7.3 mm at most (RMS 1.9 mm). The NTv2 grid option is not better there than
  elsewhere (maximum 22 mm), because the CHENyx06 triangles are smallest
  around the cities.

.. _validation-reproduce:

Reproducibility
---------------

The ``validation/`` directory contains

* ``reframe_validation.py`` — sampling, REFRAME client, residual computation,
  explanatory variables and figures (command-line interface and importable
  module);
* ``reframe_validation.ipynb`` — an interactive notebook walking through the
  analysis, including a cell to compare any point of your choice;
* ``data/reframe_reference_n600_seed42.csv`` and
  ``data/reframe_reference_cities30.csv`` — the REFRAME reference values used
  in this chapter (random sample and the 30 largest cities);
* ``data/reframe_reference_n600_seed42_hplus100.csv`` and
  ``..._hminus100.csv`` — the height conversions (LN02, LHN95, Bessel
  ellipsoidal heights and GPSREF) at the same 600 points 100 m above and below
  their terrain height, used by the regression test.

.. code-block:: bash

   pip install -e ".[validation]"

   # Offline: statistics and figures from the stored reference data
   python validation/reframe_validation.py --figures docs/_static/validation

   # Online: new sample from the REFRAME service (~3 s per point)
   python validation/reframe_validation.py --collect --n 600 --seed 42

   # The 30 largest cities: offline from the stored data, --collect to re-query
   python validation/reframe_validation.py --cities --figures docs/_static/validation

   # All backend combinations (offline)
   python validation/reframe_validation.py --backends

   # Height conversions 100 m above / below the terrain (offline; --collect to re-query)
   python validation/reframe_validation.py --height-offset 100
   python validation/reframe_validation.py --height-offset -100

   # Online: recover the reference height of the combined HTRANS grid
   python validation/reframe_validation.py --htrans-nodes 45

The CHENyx06 mesh bundled with the package is built by
``tools/chenyx06/build_mesh.py`` from the swisstopo triangle dataset and the
REFRAME-transformed vertex list in the same directory (:doc:`fineltra`). The
HTRANS coefficient grids are built by ``tools/htrans/build_htrans.py`` from the
REFRAME results archived in the same directory (:doc:`htrans`).

The regression test ``tests/test_reframe_reference.py`` recomputes all
transformations against the stored reference values and checks the bounds of
:numref:`tab-results`. It also checks every height conversion at the same
points 100 m above and below the terrain against REFRAME (< 0.001 mm, GPSREF
< 0.05 mm). It runs offline as part of the normal test suite.

Cited works are listed in :doc:`references`.
