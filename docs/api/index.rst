API reference
=============

The complete public API of ``swiss_coordinate_transform``. Everything below is
re-exported from the top-level :mod:`swiss_coordinate_transform` package and from
:mod:`swiss_coordinate_transform.pyreframe`, and documented under the latter.

.. py:module:: swiss_coordinate_transform

.. py:module:: swiss_coordinate_transform.pyreframe

.. currentmodule:: swiss_coordinate_transform.pyreframe

.. rubric:: Functions

.. autosummary::
   :nosignatures:

   compute_reframe
   compute_gpsref
   projected_to_global
   global_to_projected
   geoid_undulation

.. rubric:: Enumerations

.. autosummary::
   :nosignatures:

   PlanimetricFrame
   AltimetricFrame
   ProjectionChange

.. rubric:: Exceptions

.. autosummary::
   :nosignatures:

   ReframeError

.. toctree::
   :maxdepth: 2
   :caption: Modules

   core
   enums
   exceptions
   internals
   kinematic_transform
