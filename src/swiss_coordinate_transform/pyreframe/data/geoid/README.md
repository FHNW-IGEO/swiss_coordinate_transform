# Geoid grid files (CHGeo2004, ESRI ASCII Grid)

Official swisstopo CHGeo2004 geoid grids used by the ``height_backend="grid"``
option of ``compute_reframe`` (see ``pyreframe/_geoid.py``). The filenames are
swisstopo's official names — **do not rename them**. ``htrans`` in the
filename marks the LN02 variant (CHGeo2004 combined with the HTRANS
correction surface); without it the height frame is LHN95.

| Filename | Lookup coords | Undulation relative to | Height frame |
|---|---|---|---|
| `chgeo2004_LV95.agr` | LV95 (E/N, metres) | Bessel 1841 | LHN95 |
| `chgeo2004_htrans_LV95.agr` | LV95 (E/N, metres) | Bessel 1841 | LN02 |
| `chgeo2004_ETRS.agr` | ETRS89 (lon/lat, degrees) | GRS80 | LHN95 |
| `chgeo2004_htrans_ETRS.agr` | ETRS89 (lon/lat, degrees) | GRS80 | LN02 |

Convention: grid value `N` is the geoid undulation, i.e.
`h_ellipsoidal = H + N`, where `H` is the height in the respective national
frame (LN02 Gebrauchshöhe or LHN95 orthometric height).

## Source and licence

swisstopo, geoid model CHGeo2004 and its combination with the HTRANS LN02
correction, ESRI ASCII grids as distributed by swisstopo
(<https://www.swisstopo.admin.ch/en/geoid-en>).

Data © swisstopo. Under the swisstopo terms of use for free geodata and
geoservices (OGD, version 1.3.2021,
<https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices>), swisstopo's free geodata and
geoservices may be used, distributed, enriched, processed and used
commercially, provided the source is given ("© swisstopo").
