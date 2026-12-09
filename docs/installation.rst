Installation
============

Requirements
------------

* **Python** ≥ 3.12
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

To also pull in the development/test dependencies (``pytest``,
``pytest-cov`` and ``requests``):

.. code-block:: bash

   pip install -e ".[dev]"

Transformation grids
--------------------

The Swiss transformations rely on swisstopo's official grid files:

* **CHGeo2004 geoid grids** (pure geoid for LHN95, geoid + HTRANS for LN02)
  — **bundled with the package** as ESRI ASCII grids and used by the default
  ``height_backend="grid"``. Height conversions therefore need **no
  download** and work fully offline.
* **HTRANS coefficient grids** for LN02 ↔ LHN95 (height-dependent, derived
  from REFRAME results, :doc:`htrans`) — **bundled with the package**.
* **CHENyx06 triangle mesh** (FINELTRA) for LV03 ↔ LV95 planimetry —
  **bundled with the package** and used by the default
  ``planimetry_backend="fineltra"``.

All default transformations therefore work **fully offline**. Only the
optional backends download grids from the PROJ CDN on first use:
``planimetry_backend="proj"`` swisstopo's CHENyx06 NTv2 grid (as GeoTIFF), and
``height_backend="proj"`` the CHGeo2004 TIFF grids.

Offline / air-gapped installations
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

All default transformations work offline out of the box. If you want to use
the optional PROJ backends without internet access, populate the PROJ data
directory ahead of time with the PROJ tooling that ships with pyproj:

.. code-block:: bash

   # On a connected machine, then copy the grid cache to the target host.
   projsync --target-dir <proj-data-dir> --file ch_swisstopo_CHENyx06a.tif

Point pyproj at that directory by setting the ``PROJ_DATA`` (or legacy
``PROJ_LIB``) environment variable, or via
:func:`pyproj.datadir.set_data_dir`. See the
:doc:`pyproj documentation <pyproj:index>` for details.

Verifying the installation
--------------------------

.. code-block:: python

   import swiss_coordinate_transform as sct
   print(sct.__version__)

   pts_out, inside = sct.compute_reframe(
       [601000.0, 197500.0, 555.0],
       sct.PlanimetricFrame.LV03_Military,
       sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,
       sct.AltimetricFrame.LN02,
   )
   print(pts_out, inside)

If this prints transformed coordinates close to
``[2601000.03, 1197500.04, 555.0] True`` your installation (and grid access)
is working.
