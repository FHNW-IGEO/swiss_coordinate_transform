swiss_coordinate_transform
==========================

**Transformations between the Swiss reference frames in Python —
LV03/LV95, LN02/LHN95 and CHTRS95/ETRS89 — validated against swisstopo's REFRAME.**

``swiss_coordinate_transform`` implements the official transformations between
the Swiss national reference frames and the global CHTRS95/ETRS89 reference system on top
of `pyproj <https://pyproj4.github.io/pyproj/>`_ / `PROJ <https://proj.org/>`_
and swisstopo's published transformation grids. Its
:mod:`swiss_coordinate_transform.pyreframe` sub-package mirrors the API of
swisstopo's `REFRAME library
<https://www.swisstopo.admin.ch/en/geodetic-software-resources-dll-jar>`_
(DLL/JAR), so existing REFRAME workflows translate directly, but it requires
neither a .NET/Mono nor a Java runtime: it runs wherever Python and PROJ run
(Windows, Linux, macOS).

Overview
--------

**Content.** The package bundles its functionality into focused sub-packages:

* :mod:`swiss_coordinate_transform.pyreframe` — the working core. Static
  transformations between the Swiss frames (LV03/LV95 planimetry, LN02/LHN95
  heights) and the global CHTRS95/ETRS89 reference system, via two functions
  (:func:`~swiss_coordinate_transform.pyreframe.compute_reframe`,
  :func:`~swiss_coordinate_transform.pyreframe.compute_gpsref`), two factories
  that chain them into a single callable
  (:func:`~swiss_coordinate_transform.pyreframe.projected_to_global`,
  :func:`~swiss_coordinate_transform.pyreframe.global_to_projected`) and three
  selector enums.
* :mod:`swiss_coordinate_transform.kinematic_transform` — a placeholder for *time-dependent*
  (kinematic, CHKM95-based) transformations between epochs. Not yet implemented;
  see :doc:`kinematic_transform`.

**Structure.** The top-level :mod:`swiss_coordinate_transform` package re-exports the
public ``pyreframe`` API, so you can import either from the package root or from
the sub-package directly. Frames and directions are chosen with enums; failures
raise :class:`~swiss_coordinate_transform.pyreframe.ReframeError`. Internally,
``pyreframe`` uses swisstopo's official data bundled with the package (the
CHENyx06 triangle mesh, the CHGeo2004 grids and the HTRANS coefficient grids)
and cached
:class:`pyproj.transformer.Transformer` objects. See :doc:`architecture` for the full layout.

**Intended use.** Convert coordinates between Swiss and
global reference frames from Python — as a scriptable, batch-capable
alternative to the REFRAME library and web service. All functions accept a
single point or an ``(n, 3)`` array and return NumPy arrays.

.. role:: vertical

.. rubric:: Supported transformations

.. table::
   :class: transform-table
   :widths: 6 52 42

   +------------------------+--------------------------------------------------------------------+--------------------------------------------+
   |                        | Operation                                                          | Agreement with REFRAME (package − REFRAME) |
   +========================+====================================================================+============================================+
   | :vertical:`Planimetry` | LV03 ↔ LV95 (FINELTRA, bundled CHENyx06 triangle mesh)             | exact (< 10⁻⁶ mm)                          |
   +------------------------+--------------------------------------------------------------------+--------------------------------------------+
   | :vertical:`Height`     | LN02 ↔ LHN95 / Ellipsoid (height-dependent HTRANS, bundled grids)  | exact (< 0.001 mm) at any height           |
   |                        +--------------------------------------------------------------------+--------------------------------------------+
   |                        | LHN95 ↔ Ellipsoid (Bessel 1841) (bundled CHGeo2004 geoid)          | exact (max 0.0002 mm)                      |
   +------------------------+--------------------------------------------------------------------+--------------------------------------------+
   | :vertical:`3D`         | LV95 + Bessel 1841 height ↔ CHTRS95/ETRS89 (3-parameter Helmert)   | max 0.008 mm (exact)                       |
   +------------------------+--------------------------------------------------------------------+--------------------------------------------+

Residuals with respect to the swisstopo REFRAME web service at 600 random
points on Swiss territory at terrain height; LN02 heights also 1000 m above
the terrain. Optional grid-based variants deviate by up to a few centimetres
at most points, but by up to about 20 cm at isolated spots (NTv2 planimetry)
or away from the terrain (the combined 2D LN02 grid); methodology and causes:
:doc:`validation`.

.. note::

   **Deviation from REFRAME:** ``CHGeo98`` orthometric heights are
   **not supported** — no public CHGeo98 grid ships with PROJ, so requesting
   :class:`~swiss_coordinate_transform.pyreframe.AltimetricFrame.CHGeo98` raises
   :class:`~swiss_coordinate_transform.pyreframe.ReframeError`. See :doc:`concepts`.

.. rubric:: Example

.. code-block:: python

   import swiss_coordinate_transform as sct

   # LV03 Military → LV95, LN02 Gebrauchshöhe → LHN95 orthometric height
   pts_out, inside = sct.compute_reframe(
       [601000.0, 197500.0, 555.0],
       pla_in=sct.PlanimetricFrame.LV03_Military,
       pla_out=sct.PlanimetricFrame.LV95,
       alt_in=sct.AltimetricFrame.LN02,
       alt_out=sct.AltimetricFrame.LHN95,
   )
   e, n, h = pts_out
   print(f"LV95: E={e:.3f}  N={n:.3f}  h={h:.3f}  inside={inside}")
   # LV95: E=2601000.030  N=1197500.037  h=554.963  inside=True  (as REFRAME)

Continue with :doc:`getting_started` for a guided tour, or jump straight to the
:doc:`api/index`.

.. toctree::
   :maxdepth: 2
   :caption: Getting started

   installation
   getting_started

.. toctree::
   :maxdepth: 2
   :caption: User guide

   concepts
   fineltra
   htrans
   validation
   user_guide
   examples
   kinematic_transform
   architecture

.. toctree::
   :maxdepth: 2
   :caption: Reference

   api/index
   references
   building_docs
   releasing
   changelog

Development and use of AI
-------------------------

This package was developed with the assistance of Claude (Anthropic), an AI
assistant, which was used for writing and reviewing code, tests and
documentation. The design, the validation and the release are the
responsibility of the author, who reviewed all changes. The correctness of
the transformations does not rest on this process but on the validation
against swisstopo's REFRAME service described in :doc:`validation`, which the
test suite checks on every change.

Indices and tables
------------------

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
