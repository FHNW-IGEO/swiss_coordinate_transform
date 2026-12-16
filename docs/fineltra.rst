.. _fineltra:

FINELTRA and the CHENyx06 mesh
==============================

This page explains how the package transforms between LV03 and LV95
(``planimetry_backend="fineltra"``, the default), which open data it uses, and
how the bundled mesh is rebuilt from these data.

Principle
---------

The national survey LV03 contains distortions of up to 1.6 m relative to the
homogeneous frame LV95 (:doc:`concepts`). swisstopo models them with the
**CHENyx06** triangulation: a network of triangles whose vertices are points
of the national and cadastral control networks with known coordinates in
both frames. The program FINELTRA applies, within each triangle, the **affine
transformation** that maps the three vertices from one frame onto the other
:cite:p:`swisstopo2016formeln,swisstopo_transformations3d`.

An affine transformation in the plane has six parameters; the three vertex
pairs give exactly six equations, so the transformation of each triangle is
unique. It is equivalent to **linear (barycentric) interpolation** of the
vertex coordinates. For a point :math:`(x, y)` in the triangle :math:`ABC`
(source frame), the barycentric coordinates are

.. math::

   \lambda_B = \frac{(x - x_A)(y_C - y_A) - (y - y_A)(x_C - x_A)}{D}, \qquad
   \lambda_C = \frac{(x_B - x_A)(y - y_A) - (y_B - y_A)(x - x_A)}{D},

with :math:`D = (x_B - x_A)(y_C - y_A) - (x_C - x_A)(y_B - y_A)` (twice the
signed area of the triangle) and :math:`\lambda_A = 1 - \lambda_B - \lambda_C`.
The point lies in the triangle if all three are non-negative. The transformed
coordinates follow from the vertex coordinates :math:`(x', y')` in the target
frame:

.. math::

   x' = x'_A + \lambda_B\,(x'_B - x'_A) + \lambda_C\,(x'_C - x'_A), \qquad
   y' = y'_A + \lambda_B\,(y'_B - y'_A) + \lambda_C\,(y'_C - y'_A).

Properties that follow directly from this definition:

* **Exact at the vertices.** Every vertex maps onto its coordinates in the
  other frame.
* **Continuous.** Two triangles that share an edge interpolate linearly
  between the same two vertices along it, so the result does not depend on
  which triangle a point on the edge is assigned to. The distortion field is
  piecewise linear; its gradient changes only across the triangle edges.
* **Invertible.** The same procedure on the LV95 positions of the vertices
  gives the inverse transformation, because the triangles keep their
  orientation in both frames (checked when the mesh is built).
* **Local.** The density of the triangulation follows the control networks:
  small triangles on the Central Plateau and around the cities, large ones in
  the Alps.

The NTv2 grid ``CHENyx06a.gsb`` (``planimetry_backend="proj"``) samples the
same distortion field on a regular 30″ grid and interpolates it bilinearly.
It cannot represent the kinks along the triangle edges or very small
triangles, which explains its differences from REFRAME: below 9.5 mm for
95 % of the points, but up to 21 cm at isolated spots, e.g. 106 mm at the
projection origin in Bern, which the mesh keeps fixed
(:ref:`validation-planimetry`).

Implementation
--------------

The module ``pyreframe/_fineltra.py`` implements the transformation with NumPy
only:

1. **Mesh.** The bundled file ``pyreframe/data/chenyx06/chenyx06.npz`` holds
   the vertex coordinates in LV03 and LV95 and the vertex indices of the
   triangles. It is loaded on first use and cached.
2. **Spatial index.** For each direction, the triangles are registered in a
   uniform grid of 2 km cells covering the mesh (every cell overlapped by a
   triangle's bounding box). The cells are stored in compressed form (one
   array of triangle indices plus one array of offsets per cell).
3. **Point location.** Each point is tested, vectorised, against the
   candidate triangles of its cell with the barycentric formulas above (with a
   tolerance of 10⁻⁹, so that points on edges and vertices are found). The
   first containing triangle is used; by continuity any containing triangle
   gives the same result.
4. **Interpolation.** The target coordinates follow from the formulas above,
   computed relative to vertex :math:`A` to avoid cancellation with
   coordinates of the order of 10⁶ m.

LV03 → LV95 uses the mesh in its LV03 positions, LV95 → LV03 in its LV95
positions. ``LV03_Civil`` coordinates are converted to ``LV03_Military`` by
the constant offset 600 000 / 200 000 m before and after. Points outside the
mesh, which covers exactly the TLM perimeter 460 000 / 42 000 –
868 000 / 322 000 (LV03), get the constant false-origin shift
2 000 000 / 1 000 000 m, as in REFRAME. The four corner vertices of the
perimeter have no distortion, so both rules agree along its boundary. One
million points are transformed in about one second.

The same transformation provides the LV03 position at which the bundled geoid
grids are evaluated for LV95 input (as REFRAME does,
:ref:`validation-backends`).

A detail at the projection origin
---------------------------------

The origin of the projection, 600 000 / 200 000 (LV03), is itself a vertex
(11667410) without distortion. A second vertex (11669040) lies only 6 cm away,
at 600 000.04 / 200 000.05, and carries the regional distortion of ≈ 11 cm.
The two are joined by tiny triangles, so a point 1 m from the origin is
transformed ≈ 11 cm differently from the origin itself. REFRAME and the
package agree on this; the NTv2 grid cannot represent it.

Open data used
--------------

Two sources, both from swisstopo, are combined:

1. **Triangles and LV03 vertices.** Dataset *Transition of reference frames
   LV03 – LV95: triangular network (CHENyx06 and FINELTRA LV)*, map layer
   ``ch.swisstopo.dreiecksvermaschung``, data status 31 December 2006
   :cite:p:`swisstopo_chenyx06_mesh`. It is distributed as a shapefile in LV03
   with 12 350 triangles:

   * 11 882 triangles of type ``CHENyx06`` (defined 2006) — the mesh used by
     FINELTRA and by this package;
   * 468 triangles of type ``fineltra_LV`` (defined 1993), an earlier network
     that is not used.

   The attribute ``Nom`` holds the names of the three vertices as
   ``"A/B/C"``, listed in reverse order of the polygon's vertices; the
   geometry provides their LV03 coordinates. The 11 882 CHENyx06 triangles
   share 5944 vertices.
2. **LV95 vertex coordinates.** The dataset contains the geometry in LV03
   only. The LV95 coordinates of the vertices were obtained by transforming
   the LV03 vertices with swisstopo's REFRAME service
   :cite:p:`swisstopo_reframe_rest` (December 2026). Because FINELTRA maps
   every vertex exactly, these are the LV95 coordinates of the mesh nodes;
   random checks against the REFRAME REST service agree to 0.000 mm at
   vertices and inside triangles.

Both are free geodata of swisstopo. The terms of use for free geodata and
geoservices (OGD, version 1.3.2021, included as ``license.txt`` in the
dataset) permit use, redistribution and modification, including commercial
use, provided the source is given: "© swisstopo".

Rebuilding the mesh
-------------------

The mesh is built with ``tools/chenyx06/build_mesh.py`` (run from the
repository root):

.. code-block:: bash

   # 1. Download the swisstopo dataset (once, into tools/chenyx06/download/,
   #    not tracked by git) and write the CHENyx06 vertices in LV03
   python tools/chenyx06/build_mesh.py --vertex-list
   #    -> tools/chenyx06/chenyx06_vertices_lv03.csv (Name,E,N,H; no header)

   # 2. Transform this file with REFRAME from LV03 to LV95 (the height is a
   #    dummy value) and save the result as
   #    tools/chenyx06/chenyx06_vertices_lv95.csv (same format)

   # 3. Build the mesh
   python tools/chenyx06/build_mesh.py
   #    -> src/swiss_coordinate_transform/pyreframe/data/chenyx06/chenyx06.npz

Step 3 keeps only the ``CHENyx06`` triangles, assigns the vertex names in
reverse order to the polygon vertices, orients all triangles
counter-clockwise, and checks that

* every vertex has one LV03 position and an LV95 coordinate,
* no two vertices coincide,
* no triangle is degenerate in LV03 or flipped in LV95,
* the triangles cover exactly the TLM perimeter (total area equal to the box).

The resulting archive (≈ 180 KiB, NumPy ``.npz`` without pickled objects)
contains ``lv03`` and ``lv95`` (vertex coordinates, shape (5944, 2)),
``triangles`` (vertex indices, shape (11 882, 3)) and ``names`` (vertex
names).

Validation
----------

With the bundled mesh, the package reproduces the REFRAME service at all 630
reference points (600 random points and the 30 largest cities) to better than
10⁻⁶ mm in both directions (:ref:`validation`). The tests in
``tests/test_fineltra.py`` check the vertices, round trips, continuity across
edges, the perimeter boundary, the projection origin and the ``LV03_Civil``
frame.
