Installation
============

Requirements
------------

* **Python** ≥ 3.11
* **pyproj** ≥ 3.4 (ships with PROJ 9+)
* **numpy** ≥ 1.23.2

Both runtime dependencies are installed automatically with the package.

Install from PyPI
-----------------

.. code-block:: bash

   pip install swiss_coordinate_transform

Install from source
-------------------

.. code-block:: bash

   git clone https://github.com/FHNW-IGEO/swiss_coordinate_transform.git
   cd swiss_coordinate_transform
   pip install -e .

To also pull in the development/test dependencies (``pytest``,
``pytest-cov`` and ``requests``):

.. code-block:: bash

   pip install -e ".[dev]"

Transformation grids
--------------------

The data of the default transformations are **bundled with the package**:

* **CHENyx06 triangle mesh** (FINELTRA) for LV03 ↔ LV95 (:doc:`fineltra`);
* **HTRANS coefficient grids** for LN02 ↔ LHN95 (:doc:`htrans`);
* **CHGeo2004 geoid grids** for LHN95 ↔ ellipsoidal heights (plus
  swisstopo's combined geoid + HTRANS grid for ``ln02_method="combined"``).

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
``[2601000.03, 1197500.04, 555.0] True`` your installation is working.
