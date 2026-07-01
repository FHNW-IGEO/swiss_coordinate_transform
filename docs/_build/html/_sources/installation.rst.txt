Installation
============

Requirements
------------

* **Python** ≥ 3.8
* **pyproj** ≥ 3.4 (ships with PROJ 9+)
* **numpy** ≥ 1.21

Both runtime dependencies are installed automatically with the package.

Install from PyPI
-----------------

.. code-block:: bash

   pip install swiss_coordinate_transform

Install from source
-------------------

.. code-block:: bash

   git clone <repo-url>
   cd swiss_coordinate_transform
   pip install -e .

To also pull in the development/test dependencies (``pytest`` and
``requests``):

.. code-block:: bash

   pip install -e ".[dev]"

Transformation grids
--------------------

The Swiss transformations rely on swisstopo's official grid files distributed
through PROJ:

* **CHENyx06** — NTv2 grid for LV03 ↔ LV95 planimetry.
* **CHGeo2004** — geoid grid for LN02 ↔ LHN95 heights.

These grids are **downloaded automatically from the PROJ CDN on first use**
(roughly 4 MB in total). This requires either:

* network access the first time a transformation that needs a grid is run, or
* a pre-populated PROJ data directory in an offline/air-gapped environment.

Offline / air-gapped installations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If your machine has no internet access, populate the PROJ data directory ahead
of time. You can fetch the required grids with the PROJ tooling that ships with
pyproj:

.. code-block:: bash

   # Enable the PROJ network/CDN once on a connected machine, run a
   # transformation, then copy the resulting grid cache to the target host.
   projsync --target-dir <proj-data-dir> --file ch_swisstopo_CHENyx06_ETRS.tif
   projsync --target-dir <proj-data-dir> --file ch_swisstopo_chgeo2004_ETRS.tif

Point pyproj at that directory by setting the ``PROJ_DATA`` (or legacy
``PROJ_LIB``) environment variable, or via
:func:`pyproj.datadir.set_data_dir`. See the
:doc:`pyproj documentation <pyproj:index>` for details.

Verifying the installation
--------------------------

.. code-block:: python

   import swiss_coordinate_transform
   print(swiss_coordinate_transform.__version__)

   from swiss_coordinate_transform.pyreframe import (
       compute_reframe, PlanimetricFrame, AltimetricFrame,
   )
   pts_out, inside = compute_reframe(
       [601000.0, 197500.0, 555.0],
       PlanimetricFrame.LV03_Military,
       PlanimetricFrame.LV95,
       AltimetricFrame.LN02,
       AltimetricFrame.LN02,
   )
   print(pts_out, inside)

If this prints transformed coordinates close to
``[2601000.03, 1197500.04, 555.0] True`` your installation (and grid access)
is working.
