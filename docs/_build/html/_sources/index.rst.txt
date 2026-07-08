swiss_coordinate_transform
==========================

**Swiss geodetic coordinate and height transformations for Python.**

``swiss_coordinate_transform`` is a cross-platform Python package that builds on
pyproj/PROJ to transform coordinates between the Swiss national reference frames. Its
:mod:`swiss_coordinate_transform.pyreframe` sub-package mirrors the API of swisstopo's
official `REFRAME <https://www.swisstopo.admin.ch/en/rec-tool-reframe-dll>`_
DLL, but is built on top of `pyproj <https://pyproj4.github.io/pyproj/>`_ and
the `PROJ <https://proj.org/>`_ library together with swisstopo's official
transformation grids — so it runs anywhere Python and PROJ run (Windows, Linux,
macOS), with no Windows-only DLL dependency.

Overview
--------

**Content.** The package bundles its functionality into focused sub-packages:

* :mod:`swiss_coordinate_transform.pyreframe` — the working core. Static
  transformations between the Swiss frames (LV03/LV95 planimetry, LN02/LHN95
  heights) and the global CHTRF95/ETRS89 frame, via two functions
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
``pyreframe`` wraps cached :class:`pyproj.Transformer` objects built from
swisstopo's official grids. See :doc:`architecture` for the full layout.

**Intended use.** Convert survey, GIS, GNSS and AR/3D data between Swiss and
global reference frames from Python — as a cross-platform, scriptable,
batch-capable alternative to the Windows-only REFRAME DLL. All functions accept a
single point or an ``(n, 3)`` array and return NumPy arrays.

.. rubric:: Supported transformations

.. list-table::
   :header-rows: 1
   :widths: 55 45

   * - Operation
     - Accuracy vs. REFRAME DLL
   * - LV03 ↔ LV95 planimetry (CHENyx06 NTv2 grid)
     - ~1 cm
   * - LN02 ↔ LHN95 / Ellipsoid heights (bundled CHGeo2004 **+ HTRANS** grids)
     - ≤ 7 mm at terrain height
   * - LHN95 ↔ Ellipsoid (Bessel 1841) heights (bundled pure CHGeo2004 geoid)
     - ≤ 0.4 mm
   * - LV95 ↔ CHTRF95 / ETRS89 (3-parameter Helmert)
     - exact (sub-mm)

.. note::

   **Deviation from the REFRAME DLL:** ``CHGeo98`` orthometric heights are
   **not supported** — no public CHGeo98 grid ships with PROJ, so requesting
   :class:`~swiss_coordinate_transform.pyreframe.AltimetricFrame.CHGeo98` raises
   :class:`~swiss_coordinate_transform.pyreframe.ReframeError`. See :doc:`concepts`.

.. rubric:: A 30-second example

.. code-block:: python

   from swiss_coordinate_transform.pyreframe import (
       compute_reframe, PlanimetricFrame, AltimetricFrame,
   )

   # LV03 Military → LV95, LN02 Gebrauchshöhe → LHN95 orthometric height
   pts_out, inside = compute_reframe(
       [601000.0, 197500.0, 555.0],
       pla_in=PlanimetricFrame.LV03_Military,
       pla_out=PlanimetricFrame.LV95,
       alt_in=AltimetricFrame.LN02,
       alt_out=AltimetricFrame.LHN95,
   )
   e, n, h = pts_out
   print(f"LV95: E={e:.3f}  N={n:.3f}  h={h:.3f}  inside={inside}")
   # LV95: E=2601000.030  N=1197500.037  h=554.962  inside=True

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
   user_guide
   examples
   kinematic_transform
   architecture

.. toctree::
   :maxdepth: 2
   :caption: Reference

   api/index
   building_docs
   changelog

Indices and tables
------------------

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
