from enum import IntEnum
from typing import Any, Type, TypeVar

_E = TypeVar("_E", bound=IntEnum)


def _as_enum(cls: Type[_E], value: Any, name: str) -> _E:
    """Return *value* as a member of *cls*, accepting members and their integer values.

    Raises
    ------
    ValueError
        If *value* is neither a member of *cls* nor one of its values.
    """
    try:
        return cls(value)
    except (ValueError, TypeError):
        options = ", ".join(f"{cls.__name__}.{m.name}" for m in cls)
        raise ValueError(f"{name} must be one of {options}; got {value!r}") from None


class PlanimetricFrame(IntEnum):
    """Horizontal reference frame for Swiss plane coordinates.

    Used as ``pla_in`` / ``pla_out`` arguments of :func:`compute_reframe`.

    Attributes
    ----------
    LV03_Military : int
        Swiss military plane coordinates LV03 (CH1903), EPSG:21781.
    LV95 : int
        Swiss plane coordinates LV95 (CH1903+), EPSG:2056.
    LV03_Civil : int
        Swiss civil plane coordinates LV03C-G (CH1903), EPSG:21782.
    """

    LV03_Military = 0
    LV95 = 1
    LV03_Civil = 2


class AltimetricFrame(IntEnum):
    """Vertical reference frame for Swiss height coordinates.

    Used as ``alt_in`` / ``alt_out`` arguments of :func:`compute_reframe`.

    Attributes
    ----------
    LN02 : int
        National levelling network LN02 (Gebrauchshöhen — levelled usage
        heights without rigorous orthometric correction).
    LHN95 : int
        National height network LHN95 (orthometric heights on geoid CHGeo2004).
    Ellipsoid : int
        Bessel 1841 ellipsoidal heights (as used by CH1903 / CH1903+).
        Supported as both ``alt_in`` and ``alt_out`` in :func:`compute_reframe`.
    CHGeo98 : int
        Preliminary orthometric heights on geoid CHGeo98.  Not supported
        (no public grid available): :func:`compute_reframe` raises
        :exc:`ReframeError`.
    """

    LN02 = 0
    LHN95 = 1
    Ellipsoid = 2
    CHGeo98 = 3


class ProjectionChange(IntEnum):
    """Direction and coordinate type for GPSREF transformations.

    Used as the ``transformation`` argument of :func:`compute_gpsref`.
    ``CHTRF95`` in the member names stands for global CHTRS95/ETRS89
    coordinates.

    Attributes
    ----------
    CHTRF95GeocentricToLV95 : int
        Geocentric CHTRS95/ETRS89 coordinates (X, Y, Z) [m] → LV95 (E, N) [m] and
        Bessel ellipsoidal height [m].
    CHTRF95GeographicToLV95 : int
        Geographic CHTRS95/ETRS89 coordinates (longitude, latitude) [°] and GRS80
        ellipsoidal height [m] → LV95 (E, N) [m] and Bessel ellipsoidal
        height [m].
    LV95ToCHTRF95Geocentric : int
        LV95 (E, N) [m] and Bessel ellipsoidal height [m] → geocentric
        CHTRS95/ETRS89 (X, Y, Z) [m].
    LV95ToCHTRF95Geographic : int
        LV95 (E, N) [m] and Bessel ellipsoidal height [m] → geographic
        CHTRS95/ETRS89 (longitude, latitude) [°] and GRS80 ellipsoidal height [m].
    """

    CHTRF95GeocentricToLV95 = 0
    CHTRF95GeographicToLV95 = 1
    LV95ToCHTRF95Geocentric = 2
    LV95ToCHTRF95Geographic = 3
