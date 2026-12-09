Core functions
==============

The two public transformation functions, mirroring the REFRAME DLL's
``ComputeReframe`` and ``ComputeGpsref`` methods, plus two factories that
chain both into a single callable
(:func:`~swiss_coordinate_transform.pyreframe.projected_to_global` /
:func:`~swiss_coordinate_transform.pyreframe.global_to_projected`) and the
direct CHGeo2004 geoid-undulation lookup
(:func:`~swiss_coordinate_transform.pyreframe.geoid_undulation`).

.. currentmodule:: swiss_coordinate_transform.pyreframe

.. autofunction:: compute_reframe

.. autofunction:: compute_gpsref

.. autofunction:: projected_to_global

.. autofunction:: global_to_projected

.. autofunction:: geoid_undulation

Constants
---------

.. autodata:: INTERPOLATION_METHODS
   :no-value:

   Interpolation methods of the ``"grid"`` height backend:
   ``("bilinear", "biquadratic", "bicubic")``.

.. autodata:: DEFAULT_INTERPOLATION
   :no-value:

   Default interpolation, ``"biquadratic"``, the method REFRAME uses.
