"""
Validation of ``swiss_coordinate_transform.pyreframe`` against the swisstopo
REFRAME REST service.

The REFRAME web service (https://geodesy.geo.admin.ch/reframe/) is swisstopo's
authoritative implementation of the official Swiss transformations (FINELTRA
with the CHENyx06 triangulation, HTRANS, CHGeo2004 and GPSREF). This module

1. draws a reproducible random sample of points on Swiss territory and attaches
   terrain heights from the swisstopo height service,
2. queries the REFRAME service for every supported transformation
   (:func:`collect_reference`) and stores the results as a CSV file,
3. recomputes the same transformations with the package and returns the
   residuals *package minus REFRAME* (:func:`compute_residuals`),
4. derives explanatory variables (curvature of the LV03/LV95 distortion field,
   HTRANS height gradient) and produces summary tables and map figures.

Steps 3-4 work offline from the stored CSV, so the published figures can be
regenerated without network access. Step 2 needs network access and takes
roughly 3 s per point because requests are sent sequentially and every response
is requested twice (see the notes on service behaviour below).

Usage (from the repository root)::

    # offline: residuals, statistics and figures from the stored reference data
    python validation/reframe_validation.py --figures docs/_static/validation

    # online: draw a new sample and query the REFRAME service (~30 min for 600 points)
    python validation/reframe_validation.py --collect --n 600 --seed 42

    # the 30 largest Swiss cities (offline from the stored data; --collect to re-query)
    python validation/reframe_validation.py --cities --figures docs/_static/validation

    # the 600 points 100 m above / below their terrain height (offline; --collect to query)
    python validation/reframe_validation.py --height-offset 100
    python validation/reframe_validation.py --height-offset -100

Notes on service behaviour observed during the validation (2026-12):

* Under concurrent load (6 parallel requests) the service occasionally returned
  results belonging to other requests. Requests are therefore issued
  sequentially and each response is accepted only if a repeated request
  returns an identical result.
* ``lv95tolv03`` returns exactly 600 000 / 200 000 for the input
  2 600 000 / 1 200 000, whereas inputs 1 m away differ by ~11 cm from the
  constant shift. This is not a service quirk but part of the CHENyx06 mesh:
  vertex 11667410 (the projection origin, zero distortion) and vertex
  11669040, 6 cm away with ~11 cm distortion, form tiny triangles there. The
  package reproduces it with the default FINELTRA backend. Points within a few
  metres of the projection origin are excluded from the sample because the
  NTv2 grid option cannot resolve this.
* ``lv95towgs84`` / ``wgs84tolv95`` expect and return Bessel 1841 ellipsoidal
  heights on the LV95 side (not LHN95 heights).
"""

from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence

import numpy as np

from swiss_coordinate_transform.pyreframe import (
    AltimetricFrame as A,
    PlanimetricFrame as P,
    ProjectionChange as PC,
    compute_gpsref,
    compute_reframe,
)
from swiss_coordinate_transform.pyreframe._perimeter import inside_tlm

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE / "data" / "reframe_reference_n600_seed42.csv"
CITY_DATA = HERE / "data" / "reframe_reference_cities30.csv"

REFRAME_URL = "https://geodesy.geo.admin.ch/reframe/"
HEIGHT_URL = "https://api3.geo.admin.ch/rest/services/height"
IDENTIFY_URL = "https://api3.geo.admin.ch/rest/services/api/MapServer/identify"
SEARCH_URL = "https://api3.geo.admin.ch/rest/services/api/SearchServer"
WMS_URL = "https://wms.geo.admin.ch/"
USER_AGENT = "swiss_coordinate_transform-validation/1.0"

#: LV95 sampling window (inside the TLM perimeter, covering all of Switzerland)
SAMPLE_WINDOW = (2_485_000.0, 2_834_000.0, 1_075_000.0, 1_296_000.0)
#: Map extent used for figures (E_min, E_max, N_min, N_max)
MAP_EXTENT = (2_480_000.0, 2_840_000.0, 1_070_000.0, 1_300_000.0)
#: Height offset used to estimate the HTRANS height gradient
DH_GRADIENT = 1000.0

#: The 30 largest Swiss municipalities by permanent resident population on
#: 31 Dec 2025 (Swiss Federal Statistical Office, BFS, as listed in German
#: Wikipedia, "Liste der Städte in der Schweiz", accessed 2026-12-09).
#: (municipality, settlement name in the swisstopo gazetteer, canton, population)
CITIES = [
    ("Zürich", "Zürich", "ZH", 440_935),
    ("Genève", "Genève", "GE", 211_152),
    ("Basel", "Basel", "BS", 180_097),
    ("Lausanne", "Lausanne", "VD", 145_596),
    ("Bern", "Bern", "BE", 138_562),
    ("Winterthur", "Winterthur", "ZH", 120_741),
    ("Luzern", "Luzern", "LU", 86_699),
    ("St. Gallen", "St. Gallen", "SG", 79_487),
    ("Lugano", "Lugano", "TI", 63_691),
    ("Biel/Bienne", "Biel/Bienne", "BE", 57_462),
    ("Bellinzona", "Bellinzona", "TI", 45_828),
    ("Neuchâtel", "Neuchâtel", "NE", 45_466),
    ("Thun", "Thun", "BE", 44_163),
    ("Köniz", "Köniz", "BE", 43_923),
    ("Chur", "Chur", "GR", 39_753),
    ("Fribourg", "Fribourg", "FR", 39_599),
    ("Schaffhausen", "Schaffhausen", "SH", 39_228),
    ("Vernier", "Vernier", "GE", 38_769),
    ("La Chaux-de-Fonds", "La Chaux-de-Fonds", "NE", 37_858),
    ("Sion", "Sion", "VS", 37_844),
    ("Lancy", "Lancy", "GE", 37_520),
    ("Uster", "Uster", "ZH", 37_031),
    ("Dübendorf", "Dübendorf", "ZH", 33_214),
    ("Emmen", "Emmen", "LU", 32_777),
    ("Zug", "Zug", "ZG", 32_160),
    ("Kriens", "Kriens", "LU", 30_685),
    ("Yverdon-les-Bains", "Yverdon-les-Bains", "VD", 30_590),
    ("Rapperswil-Jona", "Rapperswil SG", "SG", 28_836),
    ("Dietikon", "Dietikon", "ZH", 28_325),
    ("Meyrin", "Meyrin", "GE", 27_380),
]  # fmt: skip


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------


def _get_json(url: str, retries: int = 4, timeout: float = 30.0) -> dict:
    """GET a JSON document; retry on network/5xx errors, fail fast on 4xx."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            if 400 <= exc.code < 500 or attempt == retries - 1:
                raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if attempt == retries - 1:
                raise
        time.sleep(1.0 + attempt)
    raise RuntimeError("unreachable")


def reframe(endpoint: str, e: float, n: float, h: float, verify: bool = True) -> tuple:
    """Query one REFRAME endpoint and return ``(easting, northing, altitude)``.

    With ``verify=True`` the request is repeated and the result accepted only if
    both responses agree exactly (guards against the mixed-up responses observed
    under load).
    """
    url = (
        f"{REFRAME_URL}{endpoint}?easting={float(e)!r}&northing={float(n)!r}"
        f"&altitude={float(h)!r}&format=json"
    )
    for _ in range(5):
        first = _get_json(url)
        if not verify or _get_json(url) == first:
            return float(first["easting"]), float(first["northing"]), float(first["altitude"])
        time.sleep(1.0)
    raise RuntimeError(f"REFRAME returned inconsistent results for {url}")


def on_swiss_territory(e: float, n: float) -> bool:
    """True if the LV95 point lies inside the national boundary (swissBOUNDARIES3D, lakes included)."""
    url = (
        f"{IDENTIFY_URL}?geometryType=esriGeometryPoint&geometry={float(e):.2f},{float(n):.2f}"
        "&sr=2056&layers=all:ch.swisstopo.swissboundaries3d-land-flaeche.fill"
        "&tolerance=0&returnGeometry=false"
    )
    return any(r.get("featureId") == "CH" for r in _get_json(url).get("results", []))


def terrain_height(e: float, n: float) -> float:
    """Terrain height [m] from the swisstopo height service (NaN outside Switzerland)."""
    try:
        d = _get_json(f"{HEIGHT_URL}?easting={float(e):.2f}&northing={float(n):.2f}&sr=2056")
        return float(d["height"])
    except Exception:
        return float("nan")


def geocode_settlement(name: str, canton: str) -> tuple:
    """LV95 position ``(E, N)`` of a settlement name of the swisstopo landscape model.

    Uses the gazetteer of the geo.admin.ch search service and accepts only
    settlement names (``TLM_SIEDLUNGSNAME``) whose name and canton match.
    """
    import re
    import urllib.parse

    q = urllib.parse.urlencode(
        {"searchText": name, "type": "locations", "origins": "gazetteer", "sr": "2056", "limit": 15}
    )
    for r in _get_json(f"{SEARCH_URL}?{q}")["results"]:
        a = r["attrs"]
        label = " ".join(re.sub("<[^>]+>", "", a["label"]).split())
        m = re.match(r"(?:Ort\s+)?(.+?)\s+\(([A-Z,]+)\)\s+-", label)
        if a.get("objectclass") == "TLM_SIEDLUNGSNAME" and m and m[1] == name and canton in m[2].split(","):
            return float(a["y"]), float(a["x"])
    raise LookupError(f"settlement {name!r} ({canton}) not found in the swisstopo gazetteer")


# ---------------------------------------------------------------------------
# Sampling and reference collection
# ---------------------------------------------------------------------------

#: Reference columns: name -> (endpoint, input columns (E, N, H))
REFERENCE_QUERIES = {
    "lv03": ("lv95tolv03", ("E", "N", "H")),
    "lv95_from_lv03": ("lv03tolv95", ("lv03_E", "lv03_N", "H")),
    "ln02_from_lhn95": ("lhn95toln02", ("E", "N", "H")),
    "lhn95_from_ln02": ("ln02tolhn95", ("E", "N", "H")),
    "lhn95_from_ln02_dh": ("ln02tolhn95", ("E", "N", "H+dh")),
    "bessel_from_lhn95": ("lhn95tobessel", ("E", "N", "H")),
    "lhn95_from_bessel": ("besseltolhn95", ("E", "N", "H")),
    "bessel_from_ln02": ("ln02tobessel", ("E", "N", "H")),
    "etrs": ("lv95towgs84", ("E", "N", "H")),
    "lv95_from_etrs": ("wgs84tolv95", ("etrs_lon", "etrs_lat", "etrs_h")),
}


def sample_points(n: int, seed: int = 42, progress: Optional[Callable] = print) -> np.ndarray:
    """Draw ``n`` random LV95 points on Swiss territory with terrain heights.

    Points are drawn uniformly in :data:`SAMPLE_WINDOW`, restricted to the TLM
    perimeter and to Swiss national territory (swissBOUNDARIES3D, lakes
    included), and given the terrain height of the swisstopo height service.
    Points within 10 m of the projection origin are discarded (see module notes).
    Returns an ``(n, 3)`` array ``[E, N, H]`` rounded to mm / dm.
    """
    rng = np.random.default_rng(seed)
    e0, e1, n0, n1 = SAMPLE_WINDOW
    out: List[tuple] = []
    while len(out) < n:
        cand = np.column_stack([rng.uniform(e0, e1, 4 * n), rng.uniform(n0, n1, 4 * n)])
        cand = cand[np.asarray(inside_tlm(cand[:, 0], cand[:, 1], P.LV95))]
        for e, nn in np.round(cand, 3):
            if len(out) >= n:
                break
            if np.hypot(e - 2_600_000.0, nn - 1_200_000.0) < 10.0 or not on_swiss_territory(e, nn):
                continue
            h = terrain_height(e, nn)
            if np.isfinite(h) and h > 0:
                out.append((e, nn, round(h, 1)))
                if progress and len(out) % 50 == 0:
                    progress(f"  sampled {len(out)}/{n} points")
    return np.array(out)


def query_point(e: float, n: float, h: float) -> Dict[str, float]:
    """Query REFRAME for all transformations in :data:`REFERENCE_QUERIES` at one point."""
    row = {"E": e, "N": n, "H": h, "H+dh": h + DH_GRADIENT}
    for name, (endpoint, (ce, cn, ch)) in REFERENCE_QUERIES.items():
        re_, rn, rh = reframe(endpoint, row[ce], row[cn], row[ch])
        if name == "lv03":
            row.update(lv03_E=re_, lv03_N=rn)
        elif name == "etrs":
            row.update(etrs_lon=re_, etrs_lat=rn, etrs_h=rh)
        elif name in ("lv95_from_lv03", "lv95_from_etrs"):
            row.update({f"{name}_E": re_, f"{name}_N": rn, f"{name}_H": rh})
        else:
            row[name] = rh
    return row


def collect_reference(
    points: np.ndarray,
    n_target: Optional[int] = None,
    checkpoint: Optional[Path] = None,
    progress: Optional[Callable] = print,
) -> Dict[str, np.ndarray]:
    """Query REFRAME for all transformations in :data:`REFERENCE_QUERIES`.

    Points for which the service rejects a request (HTTP 4xx, e.g. outside the
    HTRANS domain) are skipped and reported; collection stops once
    ``n_target`` points (default: all) have been collected. With
    ``checkpoint``, each completed point is appended to that CSV immediately and
    points already present there are not queried again, so an interrupted run
    can be resumed. Returns a column dictionary (see :func:`save_reference`).
    """
    cols = reference_columns()
    n_target = n_target or len(points)
    done: Dict[tuple, List[float]] = {}
    if checkpoint and checkpoint.exists():
        old = load_reference(checkpoint)
        for i in range(len(old["E"])):
            done[(old["E"][i], old["N"][i])] = [old[c][i] for c in cols]
    if checkpoint and not checkpoint.exists():
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        checkpoint.write_text(",".join(cols) + "\n", encoding="utf-8")
    rows: List[List[float]] = []
    for e, n, h in points:
        if len(rows) >= n_target:
            break
        if (e, n) in done:
            rows.append(done[(e, n)])
            continue
        try:
            row = query_point(e, n, h)
        except urllib.error.HTTPError as exc:
            if progress:
                progress(f"  skipped {e:.3f}/{n:.3f}: HTTP {exc.code} ({exc.url.split('?')[0].rsplit('/', 1)[-1]})")
            continue
        rows.append([row[c] for c in cols])
        if checkpoint:
            with open(checkpoint, "a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow([repr(float(x)) for x in rows[-1]])
        if progress and len(rows) % 25 == 0:
            progress(f"  queried {len(rows)}/{n_target} points")
    if len(rows) < n_target:
        raise RuntimeError(f"only {len(rows)} of {n_target} points could be collected; sample more points")
    arr = np.array(rows, dtype=float)
    return {c: arr[:, i] for i, c in enumerate(cols)}


def collect_cities(progress: Optional[Callable] = print) -> Dict[str, np.ndarray]:
    """Geocode :data:`CITIES`, attach terrain heights and query REFRAME (network access)."""
    rows, names = [], []
    for i, (name, settlement, canton, _pop) in enumerate(CITIES, 1):
        e, n = geocode_settlement(settlement, canton)
        h = round(terrain_height(e, n), 1)
        rows.append(query_point(round(e, 1), round(n, 1), h))
        names.append(name)
        if progress:
            progress(f"  {i:2d}/{len(CITIES)} {name}: E={e:.1f} N={n:.1f} H={h:.1f}")
    ref = {c: np.array([r[c] for r in rows], dtype=float) for c in reference_columns()}
    ref["name"] = np.array(names)
    return ref


#: Height conversions queried at shifted heights: name -> REFRAME endpoint.
#: Planimetry does not depend on the height, so only height endpoints (and GPSREF,
#: whose ellipsoidal height does) are queried.
HEIGHT_OFFSET_QUERIES = {
    "lhn95_from_ln02": "ln02tolhn95",
    "ln02_from_lhn95": "lhn95toln02",
    "bessel_from_ln02": "ln02tobessel",
    "ln02_from_bessel": "besseltoln02",
    "bessel_from_lhn95": "lhn95tobessel",
    "lhn95_from_bessel": "besseltolhn95",
    "etrs": "lv95towgs84",
}
HEIGHT_OFFSET_COLUMNS = ["E", "N", "H"] + [k for k in HEIGHT_OFFSET_QUERIES if k != "etrs"] + [
    "etrs_lon", "etrs_lat", "etrs_h",
]  # fmt: skip


def height_offset_path(dh: float, base: Path = DEFAULT_DATA) -> Path:
    """Path of the reference CSV for the points of *base* shifted by *dh* in height."""
    return base.with_name(f"{base.stem}_h{'plus' if dh >= 0 else 'minus'}{abs(dh):g}.csv")


def collect_height_offset(
    base: Dict[str, np.ndarray],
    dh: float,
    checkpoint: Optional[Path] = None,
    progress: Optional[Callable] = print,
) -> Dict[str, np.ndarray]:
    """Query REFRAME for :data:`HEIGHT_OFFSET_QUERIES` at the points of *base*, *dh* metres
    above (or, for negative *dh*, below) their stored height (network access).

    The input height ``H`` of every query is ``base["H"] + dh``; it is used as LN02,
    LHN95 or Bessel ellipsoidal height according to the endpoint. With ``checkpoint``,
    completed points are appended to that CSV, so an interrupted run can be resumed.
    """
    cols = HEIGHT_OFFSET_COLUMNS
    done: Dict[tuple, List[float]] = {}
    if checkpoint and checkpoint.exists():
        old = load_reference(checkpoint)
        for i in range(len(old["E"])):
            done[(old["E"][i], old["N"][i])] = [old[c][i] for c in cols]
    elif checkpoint:
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        checkpoint.write_text(",".join(cols) + "\n", encoding="utf-8")
    rows: List[List[float]] = []
    for e, n, h0 in zip(base["E"], base["N"], base["H"]):
        if (e, n) in done:
            rows.append(done[(e, n)])
            continue
        h = round(float(h0) + dh, 3)
        row = {"E": e, "N": n, "H": h}
        for name, endpoint in HEIGHT_OFFSET_QUERIES.items():
            re_, rn, rh = reframe(endpoint, e, n, h)
            if name == "etrs":
                row.update(etrs_lon=re_, etrs_lat=rn, etrs_h=rh)
            else:
                row[name] = rh
        rows.append([row[c] for c in cols])
        if checkpoint:
            with open(checkpoint, "a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow([repr(float(x)) for x in rows[-1]])
        if progress and len(rows) % 25 == 0:
            progress(f"  queried {len(rows)}/{len(base['E'])} points (dh = {dh:+g} m)")
    arr = np.array(rows, dtype=float)
    return {c: arr[:, i] for i, c in enumerate(cols)}


def height_offset_residuals(ref: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
    """Residuals *package minus REFRAME* [m] for data from :func:`collect_height_offset`.

    Keys are the REFRAME columns (``lhn95_from_ln02`` ...), with the package's
    defaults (``ln02_method="htrans"``, ``ln02_inverse="reframe"``), plus
    ``etrs_E``, ``etrs_N``, ``etrs_h`` for GPSREF (LV95 + Bessel height -> ETRS89).
    """
    pts = np.column_stack([ref["E"], ref["N"], ref["H"]])

    def height(alt_in, alt_out):
        return compute_reframe(pts, P.LV95, P.LV95, alt_in, alt_out)[0][:, 2]

    r = {
        "lhn95_from_ln02": height(A.LN02, A.LHN95),
        "ln02_from_lhn95": height(A.LHN95, A.LN02),
        "bessel_from_ln02": height(A.LN02, A.Ellipsoid),
        "ln02_from_bessel": height(A.Ellipsoid, A.LN02),
        "bessel_from_lhn95": height(A.LHN95, A.Ellipsoid),
        "lhn95_from_bessel": height(A.Ellipsoid, A.LHN95),
    }
    r = {k: v - ref[k] for k, v in r.items()}
    geo = compute_gpsref(pts, PC.LV95ToCHTRF95Geographic)
    m_lon, m_lat = _metres_per_degree(ref["etrs_lat"])
    r["etrs_E"] = (geo[:, 0] - ref["etrs_lon"]) * m_lon
    r["etrs_N"] = (geo[:, 1] - ref["etrs_lat"]) * m_lat
    r["etrs_h"] = geo[:, 2] - ref["etrs_h"]
    return r


def reference_columns() -> List[str]:
    return [
        "E", "N", "H",
        "lv03_E", "lv03_N",
        "lv95_from_lv03_E", "lv95_from_lv03_N",
        "ln02_from_lhn95", "lhn95_from_ln02", "lhn95_from_ln02_dh",
        "bessel_from_lhn95", "lhn95_from_bessel", "bessel_from_ln02",
        "etrs_lon", "etrs_lat", "etrs_h",
        "lv95_from_etrs_E", "lv95_from_etrs_N", "lv95_from_etrs_H",
    ]  # fmt: skip


def save_reference(
    ref: Dict[str, np.ndarray], path: Path, meta: Sequence[str] = (), cols: Optional[Sequence[str]] = None
) -> None:
    """Write the reference data as CSV with ``#`` metadata header lines.

    *cols* defaults to :func:`reference_columns`.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = list(cols or reference_columns())
    named = "name" in ref
    with open(path, "w", newline="", encoding="utf-8") as f:
        for line in meta:
            f.write(f"# {line}\n")
        w = csv.writer(f)
        w.writerow((["name"] if named else []) + cols)
        for i in range(len(ref["E"])):
            w.writerow(([ref["name"][i]] if named else []) + [repr(float(ref[c][i])) for c in cols])


def load_reference(path: Path = DEFAULT_DATA) -> Dict[str, np.ndarray]:
    """Load a reference CSV written by :func:`save_reference`."""
    with open(path, encoding="utf-8") as f:
        rows = [r for r in f if not r.startswith("#")]
    reader = csv.reader(rows)
    header = next(reader)
    records = list(reader)
    names = None
    if header[0] == "name":  # optional first column with point names (city data)
        names = np.array([r[0] for r in records])
        header, records = header[1:], [r[1:] for r in records]
    data = np.array([[float(x) for x in r] for r in records])
    ref = {c: data[:, i] for i, c in enumerate(header)}
    if names is not None:
        ref["name"] = names
    return ref


# ---------------------------------------------------------------------------
# Residuals: package minus REFRAME
# ---------------------------------------------------------------------------


def _metres_per_degree(lat_deg: np.ndarray) -> tuple:
    a, e2 = 6_378_137.0, 0.00669438002290  # GRS80
    phi = np.radians(lat_deg)
    w = np.sqrt(1 - e2 * np.sin(phi) ** 2)
    m_lat = np.pi / 180 * a * (1 - e2) / w**3
    m_lon = np.pi / 180 * a * np.cos(phi) / w
    return m_lon, m_lat


def compute_residuals(ref: Dict[str, np.ndarray], height_backend: str = "grid") -> Dict[str, np.ndarray]:
    """Recompute every transformation with the package; return residuals in metres.

    Keys: ``plan_E, plan_N, plan`` (LV95 -> LV03, 2D norm), ``plan_inv`` (LV03 -> LV95),
    both with the default FINELTRA backend; ``plan_proj_E, plan_proj_N, plan_proj,
    plan_proj_inv``: the same with ``planimetry_backend="proj"`` (NTv2 grid),
    ``ln02`` (LN02 -> LHN95 at terrain height), ``ln02_inv`` (LHN95 -> LN02),
    ``ln02_dh`` (LN02 -> LHN95 at terrain + 1000 m), ``ln02_bessel``, all with the
    default ``ln02_method="htrans"``; ``ln02_comb``, ``ln02_comb_inv``,
    ``ln02_comb_dh``, ``ln02_comb_bessel``: the same with the combined 2D grid
    (``ln02_method="combined"``); ``ln02_rt`` / ``ln02_rt_exact``: round trip
    LN02 -> LHN95 -> LN02 minus the input with ``ln02_inverse="reframe"`` /
    ``"exact"``; ``lhn95_bessel``, ``bessel_lhn95``, ``gpsref_E/N/h``
    (LV95 + Bessel -> ETRS89) and ``gpsref_inv`` (ETRS89 -> LV95, 3D norm).
    """
    pts = np.column_stack([ref["E"], ref["N"], ref["H"]])
    kw = dict(height_backend=height_backend)
    r: Dict[str, np.ndarray] = {}

    lv03_ref = np.column_stack([ref["lv03_E"], ref["lv03_N"], ref["H"]])
    for prefix, backend in (("plan", "fineltra"), ("plan_proj", "proj")):
        lv03, _ = compute_reframe(pts, P.LV95, P.LV03_Military, A.LHN95, A.LHN95, planimetry_backend=backend)
        r[f"{prefix}_E"] = lv03[:, 0] - ref["lv03_E"]
        r[f"{prefix}_N"] = lv03[:, 1] - ref["lv03_N"]
        r[prefix] = np.hypot(r[f"{prefix}_E"], r[f"{prefix}_N"])
        lv95, _ = compute_reframe(lv03_ref, P.LV03_Military, P.LV95, A.LHN95, A.LHN95, planimetry_backend=backend)
        r[f"{prefix}_inv"] = np.hypot(lv95[:, 0] - ref["lv95_from_lv03_E"], lv95[:, 1] - ref["lv95_from_lv03_N"])

    def height(alt_in, alt_out, p=pts, **extra):
        return compute_reframe(p, P.LV95, P.LV95, alt_in, alt_out, **kw, **extra)[0][:, 2]

    pts_dh = pts + [0.0, 0.0, DH_GRADIENT]
    for prefix, method in (("ln02", "htrans"), ("ln02_comb", "combined")):
        m = dict(ln02_method=method)
        r[prefix] = height(A.LN02, A.LHN95, **m) - ref["lhn95_from_ln02"]
        r[f"{prefix}_inv"] = height(A.LHN95, A.LN02, **m) - ref["ln02_from_lhn95"]
        r[f"{prefix}_dh"] = height(A.LN02, A.LHN95, pts_dh, **m) - ref["lhn95_from_ln02_dh"]
        r[f"{prefix}_bessel"] = height(A.LN02, A.Ellipsoid, **m) - ref["bessel_from_ln02"]
    lhn95 = np.column_stack([pts[:, :2], height(A.LN02, A.LHN95)])
    r["ln02_rt"] = height(A.LHN95, A.LN02, lhn95) - pts[:, 2]
    r["ln02_rt_exact"] = height(A.LHN95, A.LN02, lhn95, ln02_inverse="exact") - pts[:, 2]
    r["lhn95_bessel"] = height(A.LHN95, A.Ellipsoid) - ref["bessel_from_lhn95"]
    r["bessel_lhn95"] = height(A.Ellipsoid, A.LHN95) - ref["lhn95_from_bessel"]

    geo = compute_gpsref(pts, PC.LV95ToCHTRF95Geographic)
    m_lon, m_lat = _metres_per_degree(ref["etrs_lat"])
    r["gpsref_E"] = (geo[:, 0] - ref["etrs_lon"]) * m_lon
    r["gpsref_N"] = (geo[:, 1] - ref["etrs_lat"]) * m_lat
    r["gpsref_h"] = geo[:, 2] - ref["etrs_h"]
    etrs = np.column_stack([ref["etrs_lon"], ref["etrs_lat"], ref["etrs_h"]])
    back = compute_gpsref(etrs, PC.CHTRF95GeographicToLV95)
    r["gpsref_inv"] = np.linalg.norm(
        back - np.column_stack([ref["lv95_from_etrs_E"], ref["lv95_from_etrs_N"], ref["lv95_from_etrs_H"]]),
        axis=1,
    )
    return r


#: Planimetry options of :func:`backend_matrix`: (label, planimetry_backend)
PLANIMETRY_OPTIONS = [("fineltra (default)", "fineltra"), ("proj (NTv2 grid)", "proj")]
#: Height options of :func:`backend_matrix`: (label, height_backend, grid_interpolation, ln02_method)
HEIGHT_OPTIONS = [
    ("grid, biquadratic, htrans (default)", "grid", "biquadratic", "htrans"),
    ("grid, bilinear, htrans", "grid", "bilinear", "htrans"),
    ("grid, bicubic, htrans", "grid", "bicubic", "htrans"),
    ("grid, biquadratic, combined", "grid", "biquadratic", "combined"),
    ("grid, bilinear, combined", "grid", "bilinear", "combined"),
    ("grid, bicubic, combined", "grid", "bicubic", "combined"),
    ("proj", "proj", None, "htrans"),
]


def backend_matrix(ref: Dict[str, np.ndarray]) -> Dict[str, Dict[str, np.ndarray]]:
    """Residuals [m] of every planimetry and height option.

    The options act independently (the planimetric backend changes only the
    horizontal result, the height options only the height). Keys per option:
    planimetry ``plan`` (LV95 -> LV03, 2D) and ``plan_inv``; heights ``ln02``
    (LN02 -> LHN95), ``ln02_inv`` (LHN95 -> LN02), ``ln02_dh`` (LN02 -> LHN95
    at terrain + 1000 m), ``ln02_bessel`` (LN02 -> Bessel) and ``lhn95_bessel``
    (LHN95 -> Bessel), LV95 input at terrain height. In addition
    ``combined/<planimetry>/<height>``: LV03 + LN02 -> LV95 + Bessel in one call
    (both options act together), height residual against ``bessel_from_ln02``.
    """
    pts = np.column_stack([ref["E"], ref["N"], ref["H"]])
    p03 = np.column_stack([ref["lv03_E"], ref["lv03_N"], ref["H"]])
    out: Dict[str, Dict[str, np.ndarray]] = {}
    for label, pla_b in PLANIMETRY_OPTIONS:
        lv03, _ = compute_reframe(pts, P.LV95, P.LV03_Military, A.LHN95, A.LHN95, planimetry_backend=pla_b)
        lv95, _ = compute_reframe(p03, P.LV03_Military, P.LV95, A.LHN95, A.LHN95, planimetry_backend=pla_b)
        out[label] = {
            "plan": np.hypot(lv03[:, 0] - ref["lv03_E"], lv03[:, 1] - ref["lv03_N"]),
            "plan_inv": np.hypot(lv95[:, 0] - ref["lv95_from_lv03_E"], lv95[:, 1] - ref["lv95_from_lv03_N"]),
        }
    pts_dh = pts + [0.0, 0.0, DH_GRADIENT]
    for label, h_b, interp, ln02 in HEIGHT_OPTIONS:
        kw = dict(height_backend=h_b, grid_interpolation=interp, ln02_method=ln02)
        r: Dict[str, np.ndarray] = {}
        for key, p, a_in, a_out, col in (
            ("ln02", pts, A.LN02, A.LHN95, "lhn95_from_ln02"),
            ("ln02_inv", pts, A.LHN95, A.LN02, "ln02_from_lhn95"),
            ("ln02_dh", pts_dh, A.LN02, A.LHN95, "lhn95_from_ln02_dh"),
            ("ln02_bessel", pts, A.LN02, A.Ellipsoid, "bessel_from_ln02"),
            ("lhn95_bessel", pts, A.LHN95, A.Ellipsoid, "bessel_from_lhn95"),
        ):
            r[key] = np.abs(compute_reframe(p, P.LV95, P.LV95, a_in, a_out, **kw)[0][:, 2] - ref[col])
        out[label] = r
    for pla_label, pla_b in PLANIMETRY_OPTIONS:
        for h_label, h_b, interp, ln02 in HEIGHT_OPTIONS[:1] + HEIGHT_OPTIONS[-1:]:
            comb, _ = compute_reframe(p03, P.LV03_Military, P.LV95, A.LN02, A.Ellipsoid, planimetry_backend=pla_b,
                                      height_backend=h_b, grid_interpolation=interp, ln02_method=ln02)  # fmt: skip
            out[f"combined/{pla_label}/{h_label}"] = {
                "plan": np.hypot(comb[:, 0] - ref["E"], comb[:, 1] - ref["N"]),
                "ln02_bessel": np.abs(comb[:, 2] - ref["bessel_from_ln02"]),
            }
    return out


def print_backend_matrix(matrix: Dict[str, Dict[str, np.ndarray]]) -> None:
    keys = ["plan", "plan_inv", "ln02", "ln02_inv", "ln02_dh", "ln02_bessel", "lhn95_bessel"]
    print(f"{'option (RMS / max, mm)':64s}" + "".join(f"{k:>20s}" for k in keys))
    for label, r in matrix.items():
        cells = [f"{np.sqrt(np.mean(r[k] ** 2)) * 1e3:8.4f} /{r[k].max() * 1e3:8.4f}" if k in r else "" for k in keys]
        print(f"{label:64s}" + "".join(f"{c:>20s}" for c in cells))


def htrans_gradient(ref: Dict[str, np.ndarray]) -> np.ndarray:
    """Height gradient of REFRAME's LN02 -> LHN95 correction [m/m] at each point."""
    return (ref["lhn95_from_ln02_dh"] - ref["lhn95_from_ln02"] - DH_GRADIENT) / DH_GRADIENT


def htrans_grid_reference_height(
    n_nodes: int = 45, seed: int = 7, min_gradient: float = 4e-5, progress: Optional[Callable] = print
) -> Dict[str, np.ndarray]:
    """Recover the height at which the 2D HTRANS grid was evaluated (network access).

    At a node of the bundled grids, the grid stores
    ``D_grid = N_htrans - N_geoid = H_LHN95 - H_LN02`` for one particular height,
    whereas REFRAME evaluates ``D(H) = a + b * H`` for the actual input height
    (HTRANS height term ``-dg_Boug * H``). Querying REFRAME at H = 0 and 3000 m
    gives ``a`` and ``b``; the grid's reference height is ``(D_grid - a) / b``.
    Nodes with a weak gradient (``|b| < min_gradient``) are skipped because the
    solution is ill-conditioned there.

    Returns columns ``E, N, gradient, nonlinearity, H_ref, H_node, H_cell``
    where ``H_node`` is today's terrain height at the node and ``H_cell`` the
    mean terrain height of the surrounding 1 km cell (5 x 5 samples).
    """
    from swiss_coordinate_transform.pyreframe._geoid import _load_grid

    grid_ln02 = _load_grid("LV95", A.LN02)
    grid_lhn95 = _load_grid("LV95", A.LHN95)
    rng = np.random.default_rng(seed)
    x0, y0, cs = grid_ln02.x0, grid_ln02.y0, grid_ln02.cellsize  # centre of lower-left cell
    nrows, ncols = grid_ln02.data.shape
    rows: List[tuple] = []
    while len(rows) < n_nodes:
        e = float(x0 + rng.integers(5, ncols - 5) * cs)  # grid node (cell centre)
        n = float(y0 + rng.integers(5, nrows - 5) * cs)
        d_grid = float(grid_ln02.interpolate(np.array([e]), np.array([n]), "bilinear")[0]
                       - grid_lhn95.interpolate(np.array([e]), np.array([n]), "bilinear")[0])  # fmt: skip
        if not np.isfinite(d_grid) or not on_swiss_territory(e, n):
            continue
        try:
            a = reframe("ln02tolhn95", e, n, 0.0)[2]
            b = (reframe("ln02tolhn95", e, n, 3000.0)[2] - 3000.0 - a) / 3000.0
        except urllib.error.HTTPError:
            continue
        if abs(b) < min_gradient:
            continue
        mid = reframe("ln02tolhn95", e, n, 1500.0)[2] - 1500.0
        offs = np.arange(-400.0, 401.0, 200.0)
        cell = np.nanmean([terrain_height(e + dx, n + dy) for dx in offs for dy in offs])
        rows.append((e, n, b, abs(mid - (a + 1500.0 * b)), (d_grid - a) / b, terrain_height(e, n), cell))
        if progress and len(rows) % 10 == 0:
            progress(f"  {len(rows)}/{n_nodes} nodes")
    arr = np.array(rows)
    keys = ["E", "N", "gradient", "nonlinearity", "H_ref", "H_node", "H_cell"]
    return {k: arr[:, i] for i, k in enumerate(keys)}


# ---------------------------------------------------------------------------
# Explanatory variable: curvature of the LV03/LV95 distortion field
# ---------------------------------------------------------------------------


def distortion(e: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Residual LV95 -> LV03 distortion [m] (FINELTRA shift minus the 2 000 000 / 1 000 000 m offset)."""
    p = np.column_stack([e, n, np.zeros_like(e)])
    out, _ = compute_reframe(p, P.LV95, P.LV03_Military, A.LHN95, A.LHN95)
    return out[:, :2] - (p[:, :2] - [2_000_000.0, 1_000_000.0])


def distortion_curvature(e: np.ndarray, n: np.ndarray, step: float = 1000.0) -> np.ndarray:
    """Norm of the Laplacian of the distortion field [mm/km^2] (finite differences)."""
    e, n = np.asarray(e, float), np.asarray(n, float)
    s0 = distortion(e, n)
    lap = (
        distortion(e + step, n) + distortion(e - step, n)
        + distortion(e, n + step) + distortion(e, n - step) - 4 * s0
    ) / step**2  # fmt: skip
    return np.linalg.norm(lap, axis=1) * 1e9


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    """Spearman rank correlation (no SciPy dependency)."""
    ra = np.argsort(np.argsort(a))
    rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


@dataclass
class Stat:
    label: str
    rms: float
    p50: float
    p95: float
    p99: float
    max: float

    def row(self, unit: float = 1e3) -> str:
        v = [x * unit for x in (self.rms, self.p50, self.p95, self.p99, self.max)]
        return f"{self.label:42s}" + "".join(f"{x:9.3f}" for x in v)


#: Height conversions of :func:`compute_residuals` that depend on ``height_backend``
#: (all at terrain height unless stated)
_HEIGHT_ROWS = [
    ("ln02", "LN02 -> LHN95"),
    ("ln02_inv", "LHN95 -> LN02"),
    ("ln02_dh", "LN02 -> LHN95, terrain + 1000 m"),
    ("ln02_bessel", "LN02 -> Bessel ellipsoidal"),
    ("lhn95_bessel", "LHN95 -> Bessel ellipsoidal"),
    ("bessel_lhn95", "Bessel ellipsoidal -> LHN95"),
]

#: Rows of :func:`summarise`, grouped by setting: (heading, [(residual key, label)])
SUMMARY_GROUPS = [
    ("Defaults: FINELTRA, HTRANS, CHGeo2004 grid, Helmert GPSREF", [
        ("plan", "LV95 -> LV03 (horizontal, 2D)"),
        ("plan_inv", "LV03 -> LV95 (horizontal, 2D)"),
        *_HEIGHT_ROWS,
        ("gpsref_h", "LV95+Bessel -> ETRS89 (height)"),
        ("gpsref_inv", "ETRS89 -> LV95+Bessel (3D)"),
    ]),
    ('planimetry_backend="proj": CHENyx06 as NTv2 grid (PROJ)', [
        ("plan_proj", "LV95 -> LV03 (horizontal, 2D)"),
        ("plan_proj_inv", "LV03 -> LV95 (horizontal, 2D)"),
    ]),
    ('ln02_method="combined": 2D grid CHGeo2004 + HTRANS', [
        ("ln02_comb", "LN02 -> LHN95"),
        ("ln02_comb_inv", "LHN95 -> LN02"),
        ("ln02_comb_dh", "LN02 -> LHN95, terrain + 1000 m"),
        ("ln02_comb_bessel", "LN02 -> Bessel ellipsoidal"),
    ]),
    ("ln02_inverse: round trip LN02 -> LHN95 -> LN02 minus input", [
        ("ln02_rt", 'ln02_inverse="reframe" (default)'),
        ("ln02_rt_exact", 'ln02_inverse="exact"'),
    ]),
]  # fmt: skip

#: Rows for comparing the height backends: one group for the residuals of
#: ``compute_residuals(..., height_backend="grid")``, one for ``"proj"``.
HEIGHT_BACKEND_GROUPS = {
    "grid": [('height_backend="grid" (default): bundled swisstopo grids', _HEIGHT_ROWS)],
    "proj": [('height_backend="proj": PROJ CDN grids (LN02: combined grid)', _HEIGHT_ROWS)],
}


def summarise(res: Dict[str, np.ndarray], groups=None) -> List[tuple]:
    """Summary statistics of absolute residuals (metres), grouped by setting.

    *groups* defaults to :data:`SUMMARY_GROUPS`. Returns ``[(heading, [Stat, ...]), ...]``
    for :func:`print_summary`; lists from several calls can be concatenated.
    """
    out = []
    for heading, rows in groups or SUMMARY_GROUPS:
        stats = []
        for k, lab in rows:
            a = np.abs(res[k])
            stats.append(Stat("  " + lab, float(np.sqrt(np.mean(a**2))),
                              *np.percentile(a, [50, 95, 99]).tolist(), float(a.max())))  # fmt: skip
        out.append((heading, stats))
    return out


def print_summary(groups: Iterable[tuple]) -> None:
    """Print the output of :func:`summarise`: a blank line and a heading before each group."""
    print(f"{'transformation (|package - REFRAME|, mm)':42s}{'RMS':>9}{'P50':>9}{'P95':>9}{'P99':>9}{'max':>9}")
    for heading, stats in groups:
        print()
        print(heading)
        for s in stats:
            print(s.row())


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

#: Residual classes on the maps: neutral grey for "agrees with REFRAME", then
#: three steps of ColorBrewer OrRd (Harrower & Brewer 2003) for larger residuals
CLASS_COLORS = ["#bdbdbd", "#fc8d59", "#d7301f", "#7f0000"]
#: Relief opacity: faded so that the points dominate
RELIEF_ALPHA = 0.55
#: Class limits [mm]: first class = agreement with REFRAME
PLAN_BOUNDS = [0, 2, 10, 20, 50]
LN02_BOUNDS = [0, 5, 20, 40, 60]
#: Sequential blue ramp, used for single-series plots (scatter, outlines)
SEQ_BLUE = ["#b6d5f8", "#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96", "#0e3d7e"]
TEXT = "#191919"
TEXT_2 = "#666666"


def background_map(cache: Optional[Path] = None, width: int = 1800):
    """Light relief shading of Switzerland from the swisstopo WMS (cached as PNG)."""
    import matplotlib.image as mpimg

    cache = cache or HERE / ".cache" / f"relief_{width}.png"
    if not cache.exists():
        e0, e1, n0, n1 = MAP_EXTENT
        height = int(round(width * (n1 - n0) / (e1 - e0)))
        url = (
            f"{WMS_URL}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap"
            "&LAYERS=ch.swisstopo.leichte-basiskarte_reliefschattierung&STYLES="
            f"&CRS=EPSG:2056&BBOX={e0:.0f},{n0:.0f},{e1:.0f},{n1:.0f}"
            f"&WIDTH={width}&HEIGHT={height}&FORMAT=image/png&TRANSPARENT=TRUE"
        )
        cache.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            cache.write_bytes(resp.read())
    return mpimg.imread(cache)


def _style(ax):
    ax.set_aspect("equal")
    ax.set_xlim(MAP_EXTENT[0], MAP_EXTENT[1])
    ax.set_ylim(MAP_EXTENT[2], MAP_EXTENT[3])
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)


def _class_norm(bounds, colors=None):
    from matplotlib.colors import BoundaryNorm, ListedColormap

    colors = colors or CLASS_COLORS
    if len(colors) != len(bounds) - 1:
        raise ValueError(f"{len(bounds) - 1} classes need {len(bounds) - 1} colours, got {len(colors)}")
    cmap = ListedColormap(colors)
    return cmap, BoundaryNorm(bounds, cmap.N)


def _map_frame(ax, title, background):
    if background is not None:
        ax.imshow(background, extent=MAP_EXTENT, origin="upper", zorder=0, alpha=RELIEF_ALPHA)
    _style(ax)
    ax.set_title(title, loc="left", fontsize=11, color=TEXT)
    ax.text(
        0.995, 0.005, "Relief: © swisstopo", transform=ax.transAxes, ha="right", va="bottom",
        fontsize=7, color=TEXT_2,
    )  # fmt: skip


def _class_colorbar(ax, mappable, bounds, label):
    centres = [(a + b) / 2 for a, b in zip(bounds[:-1], bounds[1:])]
    cb = ax.figure.colorbar(mappable, ax=ax, shrink=0.7, pad=0.01, ticks=centres, spacing="uniform")
    labels = [f"{a:g}–{b:g}" for a, b in zip(bounds[:-2], bounds[1:-1])] + [f"> {bounds[-2]:g}"]
    cb.ax.set_yticklabels(labels, fontsize=8, color=TEXT_2)
    cb.ax.tick_params(length=0)
    cb.set_label(label, fontsize=9, color=TEXT_2)
    cb.outline.set_visible(False)
    return cb


def error_map(ax, e, n, err_mm, bounds, title, background=None, unit="mm", colors=None):
    """Scatter points on the relief map, coloured by residual class.

    Uniform marker size, no outlines; the first class (grey) marks agreement
    with REFRAME, the others use :data:`CLASS_COLORS`.
    """
    cmap, norm = _class_norm(bounds, colors)
    _map_frame(ax, title, background)
    order = np.argsort(err_mm)  # largest errors drawn on top
    shown = np.clip(err_mm, bounds[0], np.nextafter(bounds[-1], bounds[0]))  # top class is open-ended
    sc = ax.scatter(
        e[order], n[order], c=shown[order], s=30, cmap=cmap, norm=norm, linewidths=0, zorder=2,
    )  # fmt: skip
    _class_colorbar(ax, sc, bounds, f"|package − REFRAME| [{unit}]")
    return sc


def vector_map(ax, e, n, dE_mm, dN_mm, bounds, title, background=None, m_per_mm=1500.0, key_mm=10.0):
    """Residual vectors (package − REFRAME) on the relief map.

    Arrow length is exaggerated by ``m_per_mm`` map metres per millimetre of
    residual; colour uses the same classes as :func:`error_map`.
    """
    cmap, norm = _class_norm(bounds)
    _map_frame(ax, title, background)
    mag = np.hypot(dE_mm, dN_mm)
    order = np.argsort(mag)
    shown = np.clip(mag, bounds[0], np.nextafter(bounds[-1], bounds[0]))  # top class is open-ended
    q = ax.quiver(
        e[order], n[order], dE_mm[order], dN_mm[order], shown[order], cmap=cmap, norm=norm,
        angles="xy", scale_units="xy", scale=1.0 / m_per_mm, width=0.0022, zorder=2,
    )  # fmt: skip
    ax.quiverkey(q, 0.08, 0.06, key_mm, f"{key_mm:g} mm", labelpos="E", coordinates="axes",
                 color=TEXT, fontproperties={"size": 8})  # fmt: skip
    _class_colorbar(ax, q, bounds, "horizontal residual [mm]")
    return q


#: Label offsets [m] (dE, dN, horizontal alignment) for crowded city clusters
CITY_LABEL_OFFSETS = {
    "Genève": (-3_000, -5_000, "right"), "Vernier": (-3_500, 1_500, "right"),
    "Lancy": (2_500, -5_500, "left"), "Meyrin": (-3_000, 5_000, "right"),
    "Zürich": (-2_500, -5_500, "right"), "Dübendorf": (2_500, 2_500, "left"),
    "Dietikon": (-2_500, 2_500, "right"), "Uster": (2_500, -4_000, "left"),
    "Winterthur": (2_500, 1_500, "left"),
    "Bern": (-2_500, 2_500, "right"), "Köniz": (-2_500, -5_000, "right"),
    "Luzern": (2_500, -5_000, "left"), "Kriens": (-2_500, -5_000, "right"),
    "Emmen": (-2_500, 2_500, "right"), "Zug": (2_500, 0, "left"),
    "Rapperswil-Jona": (2_500, -4_500, "left"), "Lausanne": (2_500, 1_000, "left"),
    "Neuchâtel": (2_500, -4_500, "left"), "La Chaux-de-Fonds": (-2_500, 1_500, "right"),
    "Biel/Bienne": (2_500, 1_500, "left"), "Fribourg": (2_500, -2_000, "left"),
}


def city_map(ax, ref, err_mm, bounds, title, background=None, unit="mm"):
    """:func:`error_map` for named points (cities), with the names as labels."""
    sc = error_map(ax, ref["E"], ref["N"], err_mm, bounds, title, background, unit)
    for name, e, n in zip(ref["name"], ref["E"], ref["N"]):
        de, dn, ha = CITY_LABEL_OFFSETS.get(str(name), (2_500, -2_000, "left"))
        ax.annotate(
            str(name), (e, n), xytext=(e + de, n + dn), textcoords="data", ha=ha, va="bottom",
            fontsize=6.5, color=TEXT, zorder=4,
            arrowprops=dict(arrowstyle="-", color=TEXT_2, lw=0.4, shrinkA=0, shrinkB=2)
            if abs(de) > 2_600 or abs(dn) > 2_600 else None,
        )  # fmt: skip
    return sc


def make_city_figures(ref, res, outdir: Path, dpi: int = 150) -> List[Path]:
    """Map of the horizontal and LN02 residuals at the cities of :data:`CITIES`."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": TEXT_2, "axes.labelcolor": TEXT})
    outdir.mkdir(parents=True, exist_ok=True)
    bg = background_map()
    fig, axs = plt.subplots(2, 1, figsize=(9, 11.5), constrained_layout=True)
    city_map(axs[0], ref, res["plan_proj"] * 1e3, PLAN_BOUNDS,
             f"(a) {len(ref['E'])} largest cities — LV95 → LV03, optional NTv2 grid backend "
             "(default FINELTRA: exact)", bg)  # fmt: skip
    city_map(axs[1], ref, np.abs(res["ln02_comb"]) * 1e3, LN02_BOUNDS,
             f"(b) {len(ref['E'])} largest cities — LN02 → LHN95, optional combined grid (default HTRANS: exact)",
             bg)  # fmt: skip
    path = outdir / "cities_residual_map.png"
    fig.savefig(path, dpi=dpi)
    plt.close(fig)
    return [path]


#: Rows of :func:`options_figure`: (label, keyword arguments of compute_reframe)
OPTION_ROWS = [
    ("Defaults (FINELTRA, HTRANS)", {}),
    ('planimetry_backend="proj" (NTv2 grid)', {"planimetry_backend": "proj"}),
    ('ln02_method="combined" (2D LN02 grid)', {"ln02_method": "combined"}),
    ('height_backend="proj" (PROJ grids)', {"height_backend": "proj"}),
]


def options_figure(ref: Dict[str, np.ndarray], background=None):
    """Map grid: one row per backend option, horizontal and height residual side by side.

    Horizontal: LV95 -> LV03 (2D norm); height: LN02 -> LHN95 at terrain height,
    both with LV95 input. Each option changes only one of the two components; the
    other panel of its row therefore equals the defaults.
    """
    import matplotlib.pyplot as plt

    pts = np.column_stack([ref["E"], ref["N"], ref["H"]])
    e, n = ref["E"], ref["N"]
    fig, axs = plt.subplots(len(OPTION_ROWS), 2, figsize=(15, 4.6 * len(OPTION_ROWS)), constrained_layout=True)
    letters = iter("abcdefghijklmnopqrstuvwxyz")
    for row, (label, kw) in zip(axs, OPTION_ROWS):
        lv03, _ = compute_reframe(pts, P.LV95, P.LV03_Military, A.LHN95, A.LHN95, **kw)
        plan = np.hypot(lv03[:, 0] - ref["lv03_E"], lv03[:, 1] - ref["lv03_N"]) * 1e3
        h = compute_reframe(pts, P.LV95, P.LV95, A.LN02, A.LHN95, **kw)[0][:, 2]
        dh = np.abs(h - ref["lhn95_from_ln02"]) * 1e3
        for ax, err, bounds, what in ((row[0], plan, PLAN_BOUNDS, "horizontal, LV95 → LV03"),
                                      (row[1], dh, LN02_BOUNDS, "height, LN02 → LHN95")):  # fmt: skip
            if err.max() < 0.001:
                stats = "exact (max < 0.001 mm)"
            else:
                stats = f"RMS {np.sqrt(np.mean(err ** 2)):.2g} mm, max {err.max():.2g} mm"
            error_map(ax, e, n, err, bounds, f"({next(letters)}) {label}\n{what}: {stats}", background)
    return fig


def make_figures(
    ref: Dict[str, np.ndarray],
    res: Dict[str, np.ndarray],
    outdir: Path,
    curvature_raster_step: float = 1000.0,
    dpi: int = 150,
) -> List[Path]:
    """Render the validation figures (PNG) into ``outdir``; return their paths."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": TEXT_2, "axes.labelcolor": TEXT})
    outdir.mkdir(parents=True, exist_ok=True)
    bg = background_map()
    e, n = ref["E"], ref["N"]
    files: List[Path] = []

    # Fig. 1 - horizontal residual vectors (LV95 -> LV03) of the NTv2 grid option
    fig, ax = plt.subplots(figsize=(9, 6), constrained_layout=True)
    vector_map(ax, e, n, res["plan_proj_E"] * 1e3, res["plan_proj_N"] * 1e3, PLAN_BOUNDS,
               f"Random sample (n = {len(e)}) — LV95 → LV03, optional NTv2 grid backend (default FINELTRA: exact)",
               bg)  # fmt: skip
    files.append(outdir / "planimetry_residual_vectors.png")
    fig.savefig(files[-1], dpi=dpi)
    plt.close(fig)

    # Fig. 2 - LN02 residuals at terrain height
    fig, ax = plt.subplots(figsize=(9, 6), constrained_layout=True)
    error_map(ax, e, n, np.abs(res["ln02_comb"]) * 1e3, LN02_BOUNDS,
              f"Random sample (n = {len(e)}) — LN02 → LHN95, optional combined grid (default HTRANS: exact)",
              bg)  # fmt: skip
    files.append(outdir / "ln02_residual_map.png")
    fig.savefig(files[-1], dpi=dpi)
    plt.close(fig)

    # Fig. 3 - curvature of the distortion field with large horizontal residuals
    e0, e1, n0, n1 = MAP_EXTENT
    ge, gn = np.meshgrid(np.arange(e0, e1 + 1, curvature_raster_step), np.arange(n0, n1 + 1, curvature_raster_step))
    inside = np.asarray(inside_tlm(ge.ravel(), gn.ravel(), P.LV95))
    curv = np.full(ge.size, np.nan)
    curv[inside] = distortion_curvature(ge.ravel()[inside], gn.ravel()[inside])
    # mask outside Swiss territory using the relief image alpha / brightness
    curv = curv.reshape(ge.shape)
    bg_rows, bg_cols = bg.shape[:2]
    ci = np.clip(((ge - e0) / (e1 - e0) * (bg_cols - 1)).astype(int), 0, bg_cols - 1)
    ri = np.clip(((n1 - gn) / (n1 - n0) * (bg_rows - 1)).astype(int), 0, bg_rows - 1)
    on_land = bg[ri, ci, 3] > 0.1 if bg.shape[2] == 4 else np.ones_like(curv, bool)
    curv[~on_land] = np.nan
    fig, ax = plt.subplots(figsize=(9, 6), constrained_layout=True)
    ax.imshow(bg, extent=MAP_EXTENT, origin="upper", zorder=0)
    im = ax.imshow(
        np.log10(np.clip(curv, 1, None)), extent=(e0, e1 + curvature_raster_step, n0, n1 + curvature_raster_step),
        origin="lower", cmap="Greys", vmin=0, vmax=3, alpha=0.75, zorder=1, interpolation="nearest",
    )  # fmt: skip
    big = res["plan_proj"] * 1e3 > 5
    ax.scatter(e[big], n[big], s=40, facecolors="none", edgecolors=SEQ_BLUE[4], linewidths=1.5, zorder=3,
               label="random sample: points where the NTv2 grid option deviates > 5 mm")  # fmt: skip
    _style(ax)
    ax.set_title("Curvature of the LV03/LV95 distortion field (CHENyx06, FINELTRA)", loc="left", fontsize=11, color=TEXT)
    cb = fig.colorbar(im, ax=ax, shrink=0.7, pad=0.01, ticks=[0, 1, 2, 3])
    cb.ax.set_yticklabels(["≤1", "10", "100", "≥1000"], fontsize=8, color=TEXT_2)
    cb.set_label("|∇²d| [mm/km²]", fontsize=9, color=TEXT_2)
    cb.outline.set_visible(False)
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.97), frameon=False, fontsize=8, labelcolor=TEXT)
    ax.text(0.995, 0.005, "Relief: © swisstopo", transform=ax.transAxes, ha="right", va="bottom",
            fontsize=7, color=TEXT_2)  # fmt: skip
    files.append(outdir / "distortion_curvature_map.png")
    fig.savefig(files[-1], dpi=dpi)
    plt.close(fig)

    return files


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------


def main(argv: Optional[Sequence[str]] = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--collect", action="store_true", help="query the REFRAME service (network, slow)")
    ap.add_argument("--n", type=int, default=600, help="number of sample points (with --collect)")
    ap.add_argument("--seed", type=int, default=42, help="random seed (with --collect)")
    ap.add_argument("--data", type=Path, default=None, help="reference CSV to write/read")
    ap.add_argument("--figures", type=Path, default=None, help="directory for PNG figures")
    ap.add_argument("--height-backend", default="grid", choices=["grid", "proj"])
    ap.add_argument("--cities", action="store_true",
                    help="use the 30 largest Swiss cities instead of the random sample")  # fmt: skip
    ap.add_argument("--htrans-nodes", type=int, default=0,
                    help="recover the HTRANS grid reference height at this many grid nodes (network)")  # fmt: skip
    ap.add_argument("--backends", action="store_true",
                    help="compare all planimetry/height backend combinations (offline)")  # fmt: skip
    ap.add_argument("--height-offset", type=float, default=None, metavar="DH",
                    help="height conversions at the stored points shifted by DH metres in height")  # fmt: skip
    args = ap.parse_args(argv)

    if args.height_offset is not None:
        dh = args.height_offset
        base_path = args.data or DEFAULT_DATA
        path = height_offset_path(dh, base_path)
        if args.collect:
            print(f"Querying REFRAME at the points of {base_path.name} shifted by {dh:+g} m ...")
            ref = collect_height_offset(load_reference(base_path), dh,
                                        checkpoint=HERE / ".cache" / f"{path.stem}.partial.csv")  # fmt: skip
            save_reference(ref, path, cols=HEIGHT_OFFSET_COLUMNS, meta=[
                "Reference values from the swisstopo REFRAME REST service (https://geodesy.geo.admin.ch/reframe/)",
                f"Collected {time.strftime('%Y-%m-%d')} with validation/reframe_validation.py --collect "
                f"--height-offset {dh:g}",
                f"Points of {base_path.name}; H = terrain height {dh:+g} m, used as input height",
                "(LN02, LHN95 or Bessel ellipsoidal height according to the endpoint)",
            ])  # fmt: skip
            print(f"Wrote {path}")
        ref = load_reference(path)
        res = height_offset_residuals(ref)
        print(f"\n{len(ref['E'])} points at terrain height {dh:+g} m: max |package - REFRAME| [mm]")
        for k, v in res.items():
            print(f"  {k:20s} {np.abs(v).max() * 1e3:.6f}")
        return

    if args.backends:
        for path in (args.data or DEFAULT_DATA, CITY_DATA):
            ref = load_reference(path)
            print()
            print(f"{path.name} ({len(ref['E'])} points)")
            print_backend_matrix(backend_matrix(ref))
        return

    if args.htrans_nodes:
        print(f"Recovering the HTRANS grid reference height at {args.htrans_nodes} nodes ...")
        r = htrans_grid_reference_height(args.htrans_nodes)
        print(f"max non-linearity of REFRAME's LN02 correction in H: {r['nonlinearity'].max() * 1e3:.3f} mm")
        print(f"height gradient: {r['gradient'].min() * 1e3:.3f} ... {r['gradient'].max() * 1e3:.3f} mm/m")
        for lab, k in (("terrain height at node", "H_node"), ("mean terrain height of 1 km cell", "H_cell")):
            d = r["H_ref"] - r[k]
            print(f"H_ref - {lab:33s}: mean {d.mean():7.1f} m, median {np.median(d):7.1f} m, "
                  f"std {d.std():6.1f} m")  # fmt: skip
        return

    if args.cities:
        path = args.data or CITY_DATA
        if args.collect:
            print(f"Geocoding {len(CITIES)} cities and querying REFRAME ...")
            ref = collect_cities()
            save_reference(ref, path, meta=[
                "Reference values from the swisstopo REFRAME REST service (https://geodesy.geo.admin.ch/reframe/)",
                f"Collected {time.strftime('%Y-%m-%d')} with validation/reframe_validation.py --cities --collect",
                "Points: the 30 largest Swiss municipalities (BFS, population 31 Dec 2025), located at the",
                "settlement name of the swisstopo landscape model (gazetteer of the geo.admin.ch search service)",
                "E, N: LV95 [m]; H: terrain height from the swisstopo height service [m], used as input height",
                f"lhn95_from_ln02_dh: ln02tolhn95 evaluated at H + {DH_GRADIENT:g} m",
            ])  # fmt: skip
            print(f"Wrote {path}")
        ref = load_reference(path)
        res = compute_residuals(ref, height_backend=args.height_backend)
        print(f"\n{len(ref['E'])} cities, height backend '{args.height_backend}'")
        print_summary(summarise(res))
        print(f"\n{'city':20s} {'H [m]':>7s} {'horiz. [mm]':>12s} {'LN02 [mm]':>10s} {'comb. [mm]':>11s}")
        for i in range(len(ref["E"])):
            print(f"{ref['name'][i]:20s} {ref['H'][i]:7.1f} {res['plan'][i] * 1e3:12.6f} {res['ln02'][i] * 1e3:10.4f} {res['ln02_comb'][i] * 1e3:11.2f}")
        if args.figures:
            for f in make_city_figures(ref, res, args.figures):
                print(f"Wrote {f}")
        return

    path = args.data or (HERE / "data" / f"reframe_reference_n{args.n}_seed{args.seed}.csv"
                         if args.collect else DEFAULT_DATA)  # fmt: skip
    if args.collect:
        n_draw = int(np.ceil(1.05 * args.n)) + 5  # reserve for points the service rejects
        cache = HERE / ".cache"
        sample_file = cache / f"sample_n{n_draw}_seed{args.seed}.csv"
        if sample_file.exists():
            pts = np.loadtxt(sample_file, delimiter=",")
            print(f"Using cached sample {sample_file}")
        else:
            print(f"Sampling {n_draw} candidate points (seed {args.seed}) ...")
            pts = sample_points(n_draw, args.seed)
            cache.mkdir(parents=True, exist_ok=True)
            np.savetxt(sample_file, pts, delimiter=",", fmt="%.3f")
        print("Querying REFRAME ...")
        ref = collect_reference(pts, n_target=args.n, checkpoint=cache / f"{path.stem}.partial.csv")
        save_reference(ref, path, meta=[
            "Reference values from the swisstopo REFRAME REST service (https://geodesy.geo.admin.ch/reframe/)",
            f"Collected {time.strftime('%Y-%m-%d')} with validation/reframe_validation.py --collect "
            f"--n {args.n} --seed {args.seed}",
            "E, N: LV95 [m]; H: terrain height from the swisstopo height service [m], used as input height",
            f"lhn95_from_ln02_dh: ln02tolhn95 evaluated at H + {DH_GRADIENT:g} m",
        ])  # fmt: skip
        print(f"Wrote {path}")
    ref = load_reference(path)
    res = compute_residuals(ref, height_backend=args.height_backend)
    print(f"\n{len(ref['E'])} points, height backend '{args.height_backend}'")
    print_summary(summarise(res))
    curv = distortion_curvature(ref["E"], ref["N"])
    print(f"\nSpearman rho, NTv2-grid residual vs. distortion curvature: {spearman(curv, res['plan_proj']):.2f}")
    print(f"Spearman rho, NTv2-grid residual vs. terrain height:       {spearman(ref['H'], res['plan_proj']):.2f}")
    print(f"Spearman rho, |LN02 comb. residual| vs. terrain height:           {spearman(ref['H'], np.abs(res['ln02_comb'])):.2f}")
    g = htrans_gradient(ref) * 1e3
    print(f"HTRANS height gradient (REFRAME): {g.min():.3f} ... {g.max():.3f} mm/m")
    if args.figures:
        for f in make_figures(ref, res, args.figures):
            print(f"Wrote {f}")


if __name__ == "__main__":
    main()
