Examples
========

A collection of copy-paste recipes. All examples assume:

.. code-block:: python

   import numpy as np
   from swiss_coordinate_transform.pyreframe import (
       compute_reframe,
       compute_gpsref,
       projected_to_global,
       global_to_projected,
       PlanimetricFrame,
       AltimetricFrame,
       ProjectionChange,
   )

LV03 military → LV95
--------------------

.. code-block:: python

   pts_out, inside = compute_reframe(
       [601000.0, 197500.0, 555.0],
       PlanimetricFrame.LV03_Military, PlanimetricFrame.LV95,
       AltimetricFrame.LN02,           AltimetricFrame.LN02,
   )
   # pts_out ≈ [2601000.030, 1197500.037, 555.0], inside is True

LV95 → LV03 military
--------------------

.. code-block:: python

   pts_out, _ = compute_reframe(
       [2601000.03, 1197500.037, 0.0],
       PlanimetricFrame.LV95, PlanimetricFrame.LV03_Military,
       AltimetricFrame.LN02,  AltimetricFrame.LN02,
   )

LN02 → LHN95 height correction
------------------------------

.. code-block:: python

   pts_out, _ = compute_reframe(
       [601000.0, 197500.0, 555.0],
       PlanimetricFrame.LV03_Military, PlanimetricFrame.LV95,
       AltimetricFrame.LN02,           AltimetricFrame.LHN95,
   )
   lhn95_height = pts_out[2]

LN02 → Bessel ellipsoidal height
--------------------------------

.. code-block:: python

   pts_out, _ = compute_reframe(
       [601000.0, 197500.0, 555.0],
       PlanimetricFrame.LV03_Military, PlanimetricFrame.LV95,
       AltimetricFrame.LN02,           AltimetricFrame.Ellipsoid,
   )
   # pts_out[2] ≈ 554.335  (Bessel 1841 ellipsoidal height)

LV95 → ETRS89 longitude / latitude
----------------------------------

.. code-block:: python

   lon, lat, h = compute_gpsref(
       [2601000.03, 1197500.037, 554.335],   # height must be Bessel ellipsoidal
       ProjectionChange.LV95ToCHTRF95Geographic,
   )
   # lon ≈ 7.451764°, lat ≈ 46.928595°, h ≈ 604.004 m (GRS80)

ETRS89 → LV95
-------------

.. code-block:: python

   pts_lv95 = compute_gpsref(
       [7.451764, 46.928595, 604.004],
       ProjectionChange.CHTRF95GeographicToLV95,
   )
   # pts_lv95 ≈ [2601000.03, 1197500.037, 554.335]  (Bessel height)

LV95 → geocentric X / Y / Z
---------------------------

.. code-block:: python

   X, Y, Z = compute_gpsref(
       [2601000.03, 1197500.037, 554.335],
       ProjectionChange.LV95ToCHTRF95Geocentric,
   )
   # roughly X≈4327000, Y≈566000, Z≈4637000

Full chain: LN02 Gebrauchshöhe → ETRS89
---------------------------------------

.. code-block:: python

   # 1. LN02 height → Bessel ellipsoidal (also moves LV03 → LV95)
   pts_bessel, _ = compute_reframe(
       [601000.0, 197500.0, 555.0],
       PlanimetricFrame.LV03_Military, PlanimetricFrame.LV95,
       AltimetricFrame.LN02,           AltimetricFrame.Ellipsoid,
   )

   # 2. LV95 + Bessel height → ETRS89 geographic
   lon, lat, h = compute_gpsref(
       pts_bessel, ProjectionChange.LV95ToCHTRF95Geographic
   )

Same chain, as a single callable
---------------------------------

``projected_to_global`` / ``global_to_projected`` build a reusable callable
that performs the two-step chain above (and its inverse) in one call —
handy when the same frame pair is converted repeatedly:

.. code-block:: python

   lv03_ln02_to_chtrf95_geographic = projected_to_global(
       PlanimetricFrame.LV03_Military, AltimetricFrame.LN02,
       ProjectionChange.LV95ToCHTRF95Geographic,
   )
   lon, lat, h = lv03_ln02_to_chtrf95_geographic([601000.0, 197500.0, 555.0])

   # ...and back
   chtrf95_geographic_to_lv03_ln02 = global_to_projected(
       PlanimetricFrame.LV03_Military, AltimetricFrame.LN02,
       ProjectionChange.CHTRF95GeographicToLV95,
   )
   e, n, h = chtrf95_geographic_to_lv03_ln02([lon, lat, h])

Batch processing many points
----------------------------

.. code-block:: python

   pts_in = np.array([
       [601000.0, 197500.0, 555.0],
       [600000.0, 198000.0, 600.0],
       [700000.0, 100000.0, 800.0],
   ])

   pts_out, inside = compute_reframe(
       pts_in,
       PlanimetricFrame.LV03_Military, PlanimetricFrame.LV95,
       AltimetricFrame.LN02,           AltimetricFrame.LHN95,
   )
   for (e, n, h), ok in zip(pts_out, inside):
       print(f"E={e:.3f} N={n:.3f} h={h:.3f} inside={ok}")

Round-trip sanity check
-----------------------

.. code-block:: python

   src = [2601000.03, 1197500.037, 554.335]
   geo = compute_gpsref(src, ProjectionChange.LV95ToCHTRF95Geographic)
   back = compute_gpsref(geo, ProjectionChange.CHTRF95GeographicToLV95)
   # rtol=0: with the default rtol, the ~2.6e6 m coordinates would allow
   # tens of metres of error — only the absolute tolerance is meaningful here
   assert np.allclose(src, back, rtol=0, atol=1e-3)   # recovers to sub-mm
