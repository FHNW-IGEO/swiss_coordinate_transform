Internals
=========

.. note::

   These modules are **internal** (their names begin with an underscore). They
   are documented here for contributors and the curious, but they are not part
   of the stable public API and may change without notice.

Transformer factories
---------------------

Cached :class:`pyproj.transformer.Transformer` factories. Each is wrapped in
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

Bundled geoid grids
--------------------

Reads the bundled CHGeo2004 ESRI ASCII grids and HTRANS coefficient grids and
implements the default ``height_backend="grid"``, including the interpolation
methods selectable via ``grid_interpolation`` and the LN02 options
``ln02_method`` / ``ln02_inverse`` (:doc:`../htrans`). The public
:func:`~swiss_coordinate_transform.pyreframe.geoid_undulation` entry point
into this module is documented in :doc:`core`.

.. automodule:: swiss_coordinate_transform.pyreframe._geoid
   :members:
   :undoc-members:
   :private-members:
   :exclude-members: geoid_undulation

FINELTRA (CHENyx06 triangle mesh)
---------------------------------

Loads the bundled CHENyx06 triangle mesh (© swisstopo) and implements the
default ``planimetry_backend="fineltra"``: point location with a uniform-grid
spatial index and barycentric interpolation of the vertex coordinates.

.. automodule:: swiss_coordinate_transform.pyreframe._fineltra
   :members:
   :undoc-members:
