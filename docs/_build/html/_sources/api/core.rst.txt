Core functions
==============

The two public transformation functions, mirroring the REFRAME DLL's
``ComputeReframe`` and ``ComputeGpsref`` methods, plus two factories that
chain both into a single callable
(:func:`~swiss_coordinate_transform.pyreframe.projected_to_global` /
:func:`~swiss_coordinate_transform.pyreframe.global_to_projected`) and the
direct CHGeo2004 geoid-undulation lookup
(:func:`~swiss_coordinate_transform.pyreframe.geoid_undulation`).

.. automodule:: swiss_coordinate_transform.pyreframe.core
   :members: compute_reframe, compute_gpsref, projected_to_global, global_to_projected
   :undoc-members:

.. autofunction:: swiss_coordinate_transform.pyreframe.geoid_undulation
