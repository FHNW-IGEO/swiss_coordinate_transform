Examples
========

A collection of copy-paste recipes. All examples assume:

.. code-block:: python

   import numpy as np
   import swiss_coordinate_transform as sct

LV03 military → LV95
--------------------

.. code-block:: python

   pts_out, inside = sct.compute_reframe(
       [601000.0, 197500.0, 555.0],
       sct.PlanimetricFrame.LV03_Military, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,           sct.AltimetricFrame.LN02,
   )
   # pts_out ≈ [2601000.037, 1197500.033, 555.0], inside is True
   # (REFRAME: 2601000.030 / 1197500.037; see the validation chapter)

LV95 → LV03 military
--------------------

.. code-block:: python

   pts_out, _ = sct.compute_reframe(
       [2601000.03, 1197500.037, 0.0],
       sct.PlanimetricFrame.LV95, sct.PlanimetricFrame.LV03_Military,
       sct.AltimetricFrame.LN02,  sct.AltimetricFrame.LN02,
   )

LN02 → LHN95 height correction
------------------------------

.. code-block:: python

   pts_out, _ = sct.compute_reframe(
       [601000.0, 197500.0, 555.0],
       sct.PlanimetricFrame.LV03_Military, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,           sct.AltimetricFrame.LHN95,
   )
   lhn95_height = pts_out[2]

LN02 → Bessel ellipsoidal height
--------------------------------

.. code-block:: python

   pts_out, _ = sct.compute_reframe(
       [601000.0, 197500.0, 555.0],
       sct.PlanimetricFrame.LV03_Military, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,           sct.AltimetricFrame.Ellipsoid,
   )
   # pts_out[2] ≈ 554.335  (Bessel 1841 ellipsoidal height)

LV95 → ETRS89 longitude / latitude
----------------------------------

.. code-block:: python

   lon, lat, h = sct.compute_gpsref(
       [2601000.03, 1197500.037, 554.335],   # height must be Bessel ellipsoidal
       sct.ProjectionChange.LV95ToCHTRF95Geographic,
   )
   # lon ≈ 7.451764°, lat ≈ 46.928595°, h ≈ 604.004 m (GRS80)

ETRS89 → LV95
-------------

.. code-block:: python

   pts_lv95 = sct.compute_gpsref(
       [7.451764, 46.928595, 604.004],
       sct.ProjectionChange.CHTRF95GeographicToLV95,
   )
   # pts_lv95 ≈ [2601000.03, 1197500.037, 554.335]  (Bessel height)

LV95 → geocentric X / Y / Z
---------------------------

.. code-block:: python

   X, Y, Z = sct.compute_gpsref(
       [2601000.03, 1197500.037, 554.335],
       sct.ProjectionChange.LV95ToCHTRF95Geocentric,
   )
   # roughly X≈4327000, Y≈566000, Z≈4637000

Full chain: LN02 Gebrauchshöhe → ETRS89
---------------------------------------

.. code-block:: python

   # 1. LN02 height → Bessel ellipsoidal (also moves LV03 → LV95)
   pts_bessel, _ = sct.compute_reframe(
       [601000.0, 197500.0, 555.0],
       sct.PlanimetricFrame.LV03_Military, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,           sct.AltimetricFrame.Ellipsoid,
   )

   # 2. LV95 + Bessel height → ETRS89 geographic
   lon, lat, h = sct.compute_gpsref(
       pts_bessel, sct.ProjectionChange.LV95ToCHTRF95Geographic
   )

Same chain, as a single callable
---------------------------------

``projected_to_global`` / ``global_to_projected`` build a reusable callable
that performs the two-step chain above (and its inverse) in one call —
handy when the same frame pair is converted repeatedly:

.. code-block:: python

   lv03_ln02_to_chtrf95_geographic = sct.projected_to_global(
       sct.PlanimetricFrame.LV03_Military, sct.AltimetricFrame.LN02,
       sct.ProjectionChange.LV95ToCHTRF95Geographic,
   )
   lon, lat, h = lv03_ln02_to_chtrf95_geographic([601000.0, 197500.0, 555.0])

   # ...and back
   chtrf95_geographic_to_lv03_ln02 = sct.global_to_projected(
       sct.PlanimetricFrame.LV03_Military, sct.AltimetricFrame.LN02,
       sct.ProjectionChange.CHTRF95GeographicToLV95,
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

   pts_out, inside = sct.compute_reframe(
       pts_in,
       sct.PlanimetricFrame.LV03_Military, sct.PlanimetricFrame.LV95,
       sct.AltimetricFrame.LN02,           sct.AltimetricFrame.LHN95,
   )
   for (e, n, h), ok in zip(pts_out, inside):
       print(f"E={e:.3f} N={n:.3f} h={h:.3f} inside={ok}")

Round-trip sanity check
-----------------------

.. code-block:: python

   src = [2601000.03, 1197500.037, 554.335]
   geo = sct.compute_gpsref(src, sct.ProjectionChange.LV95ToCHTRF95Geographic)
   back = sct.compute_gpsref(geo, sct.ProjectionChange.CHTRF95GeographicToLV95)
   # rtol=0: with the default rtol, the ~2.6e6 m coordinates would allow
   # tens of metres of error — only the absolute tolerance is meaningful here
   assert np.allclose(src, back, rtol=0, atol=1e-3)   # recovers to sub-mm
