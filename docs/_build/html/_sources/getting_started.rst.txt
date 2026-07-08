Getting started
===============

This page walks through the public functions of the package and the most
common transformation tasks. If you have not installed the package yet, see
:doc:`installation`.

The entry points
----------------

Almost everything you need lives in :mod:`swiss_coordinate_transform.pyreframe` and is
re-exported from the top-level :mod:`swiss_coordinate_transform` package:

* :func:`~swiss_coordinate_transform.pyreframe.compute_reframe` — transform between
  Swiss **plane** coordinate frames (LV03 ↔ LV95) and **height** frames
  (LN02 ↔ LHN95 ↔ Bessel ellipsoidal). Mirrors REFRAME's ``ComputeReframe``.
* :func:`~swiss_coordinate_transform.pyreframe.compute_gpsref` — transform between
  **LV95** and the global **CHTRF95 / ETRS89** frame, in either geographic
  (lon/lat) or geocentric (X/Y/Z) form. Mirrors REFRAME's ``ComputeGpsref``.
* :func:`~swiss_coordinate_transform.pyreframe.projected_to_global` /
  :func:`~swiss_coordinate_transform.pyreframe.global_to_projected` — factories
  that **chain the two** into a single reusable callable for one-call
  Swiss-national ↔ CHTRF95/ETRS89 conversions (see :doc:`user_guide`).

Three enums select the frames and direction:

* :class:`~swiss_coordinate_transform.pyreframe.PlanimetricFrame`
* :class:`~swiss_coordinate_transform.pyreframe.AltimetricFrame`
* :class:`~swiss_coordinate_transform.pyreframe.ProjectionChange`

All errors raised by the package are
:class:`~swiss_coordinate_transform.pyreframe.ReframeError`.

Importing
---------

Import the functions and enums directly from the ``pyreframe`` sub-package:

.. code-block:: python

   from swiss_coordinate_transform.pyreframe import (
       compute_reframe,
       compute_gpsref,
       projected_to_global,
       global_to_projected,
       PlanimetricFrame,
       AltimetricFrame,
       ProjectionChange,
       ReframeError,
   )

The same names are also re-exported from the top-level package, so
``from swiss_coordinate_transform import compute_reframe`` works as well.

The examples below import only the names each one needs.

The point convention
---------------------

Both functions take a single ``points`` argument and return NumPy arrays. A
point is always a triple ``[x, y, z]`` (easting/northing/height, or
lon/lat/height, or X/Y/Z depending on the frame). You may pass:

* **A single point** as a length-3 sequence — the result is a 1-D array of
  shape ``(3,)``.
* **Many points** as an array of shape ``(n, 3)`` — the result is an array of
  shape ``(n, 3)``.

The output shape always matches the input shape.

Example 1 — LV03 → LV95, LN02 → LHN95
-------------------------------------

.. code-block:: python

   from swiss_coordinate_transform.pyreframe import (
       compute_reframe, PlanimetricFrame, AltimetricFrame,
   )

   pts_out, inside = compute_reframe(
       [601000.0, 197500.0, 555.0],          # LV03 military E, N + LN02 height
       pla_in=PlanimetricFrame.LV03_Military,
       pla_out=PlanimetricFrame.LV95,
       alt_in=AltimetricFrame.LN02,
       alt_out=AltimetricFrame.LHN95,
   )

   e, n, h = pts_out
   print(f"LV95 E={e:.3f}  N={n:.3f}  LHN95 h={h:.3f}")
   print("inside Swiss TLM perimeter:", inside)

``compute_reframe`` returns a *second* value, ``inside`` — a boolean (or boolean
array for batch input) that is ``True`` when the point lies inside the official
Swiss TLM perimeter where the CHENyx06 grid applies. See :doc:`concepts` for
what happens outside the perimeter.

Example 2 — LV95 → CHTRF95 / ETRS89 geographic
----------------------------------------------

``compute_gpsref`` needs a **Bessel 1841 ellipsoidal height** on the LV95 side.
If you are starting from a national height (LN02 Gebrauchshöhe or LHN95
orthometric height), first convert it to an ellipsoidal height with
``compute_reframe``:

.. code-block:: python

   from swiss_coordinate_transform.pyreframe import (
       compute_reframe, compute_gpsref,
       PlanimetricFrame, AltimetricFrame, ProjectionChange,
   )

   # Step 1: LHN95 orthometric height → Bessel ellipsoidal height (LV95 stays LV95)
   pts_bessel, _ = compute_reframe(
       [2601000.03, 1197500.04, 554.962],
       pla_in=PlanimetricFrame.LV95,
       pla_out=PlanimetricFrame.LV95,
       alt_in=AltimetricFrame.LHN95,
       alt_out=AltimetricFrame.Ellipsoid,
   )

   # Step 2: LV95 + Bessel height → CHTRF95 geographic (lon°, lat°, GRS80 height)
   lon, lat, h_grs80 = compute_gpsref(
       pts_bessel, ProjectionChange.LV95ToCHTRF95Geographic
   )
   print(f"lon={lon:.6f}°  lat={lat:.6f}°  h={h_grs80:.3f} m")
   # lon≈7.451764°  lat≈46.928595°  h≈604.004 m

The returned longitude/latitude are GRS80/ETRS89-compatible degrees, ready for
use in web maps or GNSS workflows.

When the same frame pair is converted repeatedly, build the two-step chain
once with :func:`~swiss_coordinate_transform.pyreframe.projected_to_global`
(or its inverse
:func:`~swiss_coordinate_transform.pyreframe.global_to_projected`) and reuse
the returned callable:

.. code-block:: python

   lv95_lhn95_to_chtrf95_geographic = projected_to_global(
       PlanimetricFrame.LV95, AltimetricFrame.LHN95,
       ProjectionChange.LV95ToCHTRF95Geographic,
   )
   lon, lat, h_grs80 = lv95_lhn95_to_chtrf95_geographic(
       [2601000.03, 1197500.04, 554.962]
   )

See the :doc:`user_guide` for the full description of the two factories.

Example 3 — many points at once
-------------------------------

Pass an ``(n, 3)`` array to transform a whole batch in one call:

.. code-block:: python

   import numpy as np
   from swiss_coordinate_transform.pyreframe import (
       compute_reframe, PlanimetricFrame, AltimetricFrame,
   )

   pts_in = np.array([
       [601000.0, 197500.0, 555.0],
       [600000.0, 198000.0, 600.0],
       [700000.0, 100000.0, 800.0],
   ])

   pts_out, inside = compute_reframe(
       pts_in,
       PlanimetricFrame.LV03_Military,
       PlanimetricFrame.LV95,
       AltimetricFrame.LN02,
       AltimetricFrame.LHN95,
   )

   print(pts_out.shape)   # (3, 3)
   print(inside)          # [ True  True  True]

Batch calls are dramatically faster than looping in Python, because the
underlying PROJ pipeline and grid lookups are vectorised.

Handling errors
---------------

Unsupported frame combinations raise
:class:`~swiss_coordinate_transform.pyreframe.ReframeError`:

.. code-block:: python

   from swiss_coordinate_transform.pyreframe import ReframeError

   try:
       compute_reframe(
           [601000.0, 197500.0, 555.0],
           PlanimetricFrame.LV03_Military,
           PlanimetricFrame.LV95,
           AltimetricFrame.LN02,
           AltimetricFrame.CHGeo98,   # no public grid → unsupported
       )
   except ReframeError as exc:
       print("transformation not available:", exc)

Where to next
-------------

* :doc:`concepts` — the reference frames, the geodetic background, and the
  perimeter check explained.
* :doc:`user_guide` — vectorisation, performance/caching, and recipes for every
  frame combination.
* :doc:`examples` — copy-paste snippets for the most common tasks.
* :doc:`api/index` — the full API reference.
