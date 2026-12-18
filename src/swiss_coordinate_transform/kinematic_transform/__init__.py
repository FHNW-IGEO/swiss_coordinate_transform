"""
kinematic_transform — time-dependent (kinematic) 3D coordinate transformations.

.. note::

   This sub-package is a **placeholder**. No transformation functions are
   implemented yet; the module currently exposes no public API.

Planned scope
-------------
Where :mod:`swiss_coordinate_transform.pyreframe` handles *static* transformations
between the Swiss frames (LV03/LV95, LN02/LHN95) and CHTRS95/ETRS89,
``kinematic_transform`` is intended to cover the **time** component of swisstopo's
3D position transformations
(https://www.swisstopo.admin.ch/en/transformations-3d-position).

ETRS89 and CHTRS95 are defined to be identical at epoch **1993.0**. For
higher-precision work, the coordinates of a point change over time because of
tectonic (Alpine) plate motion, so a transformation *in time* between epochs is
required. swisstopo provides the **CHKM95** kinematic model — a velocity field
describing the temporal change of positions and heights across Switzerland — for
exactly this purpose.

This sub-package is planned to wrap that workflow, e.g.:

* propagate coordinates between observation epochs using the CHKM95 velocity
  field;
* convert between global frames realised at different epochs (e.g. ITRFyyyy ↔
  ETRF / CHTRS95) including the epoch shift;
* feed epoch-corrected positions into :mod:`swiss_coordinate_transform.pyreframe`.

Until then, importing this module succeeds but provides no callable API.
"""

__all__: list[str] = []

__version__ = "0.0.0"
