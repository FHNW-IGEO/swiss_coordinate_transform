Kinematic transformations (``kinematic_transform``)
===================================================

.. note::

   The :mod:`swiss_coordinate_transform.kinematic_transform` sub-package is currently a
   **placeholder**. It is importable but exposes no transformation functions
   yet. This page describes the intended scope so that the planned API and the
   underlying geodesy are documented up front.

Why a separate sub-package?
---------------------------

:mod:`swiss_coordinate_transform.pyreframe` performs **static** transformations: it
moves a coordinate between the Swiss frames (LV03/LV95, LN02/LHN95) and the
global CHTRS95/ETRS89 reference system, treating every position as fixed in time.

In reality a point on the Earth's surface **moves**. In the Alpine region,
tectonic plate motion shifts positions and heights by measurable amounts from
year to year. For high-precision 3D work this temporal component cannot be
ignored, so swisstopo defines its
`3D position transformations <https://www.swisstopo.admin.ch/en/transformations-3d-position>`_
with an explicit **time** (epoch) dimension. The ``kinematic_transform`` sub-package
is intended to cover exactly this dimension, complementing the static
transformations in ``pyreframe``.

Background: epochs and the CHKM95 model
---------------------------------------

A few concepts underpin the planned functionality:

Reference epoch 1993.0
   **ETRS89** and **CHTRS95** are defined to be identical at epoch **1993.0**.
   Coordinates expressed at any other epoch differ from this reference because
   the ground has moved in the meantime.

Kinematic model CHKM95
   swisstopo provides the **CHKM95** kinematic model — a velocity field that
   describes the temporal change of horizontal positions and heights across
   Switzerland due to Alpine tectonic movement. Applying this velocity field
   lets you propagate a coordinate from one epoch to another.

Global frames realised at different epochs
   Global reference frames such as **ITRF**\ yyyy and **ETRF** are realised at
   particular epochs. Converting precisely between them (and into CHTRS95 /
   ETRS89) involves both a frame transformation **and** an epoch shift.

Planned functionality
---------------------

Once implemented, ``kinematic_transform`` is expected to provide:

* **Epoch propagation** — move coordinates between observation epochs using the
  CHKM95 velocity field (e.g. bring GNSS measurements taken at epoch *t* back to
  the 1993.0 reference, or forward to a survey epoch).
* **Time-aware frame conversion** — convert between global frames realised at
  different epochs (ITRFyyyy ↔ ETRF / CHTRS95) including the associated epoch
  shift.
* **Interoperation with pyreframe** — hand epoch-corrected positions to
  :func:`swiss_coordinate_transform.pyreframe.compute_gpsref` /
  :func:`~swiss_coordinate_transform.pyreframe.compute_reframe` so a full workflow can
  go from a time-tagged global observation to a Swiss national coordinate.

Status
------

This is a roadmap placeholder. Importing the module today works but provides no
callable API:

.. code-block:: python

   import swiss_coordinate_transform as sct
   print(sct.kinematic_transform.__all__)   # []

See :doc:`api/kinematic_transform` for the (currently empty) module reference.
