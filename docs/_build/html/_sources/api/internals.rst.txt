Internals
=========

.. note::

   These modules are **internal** (their names begin with an underscore). They
   are documented here for contributors and the curious, but they are not part
   of the stable public API and may change without notice.

Transformer factories
---------------------

Cached :class:`pyproj.Transformer` factories. Each is wrapped in
:func:`functools.lru_cache`, keyed by its frame arguments.

.. automodule:: swiss_coordinate_transform.pyreframe._transformers
   :members:
   :undoc-members:
   :private-members:

Perimeter check
---------------

The Swiss TLM perimeter test that drives the ``inside`` flag returned by
:func:`~swiss_coordinate_transform.pyreframe.compute_reframe`.

.. automodule:: swiss_coordinate_transform.pyreframe._perimeter
   :members:
   :undoc-members:
