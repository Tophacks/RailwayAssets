# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Coordinate transformation contract (docs/GEOSPATIAL.md section 2).

Frames
------
``geographic``   WGS84 lon/lat degrees (EPSG:4326). NRWN is NAD83(CSRS) (EPSG:4617); the two agree to about 1-2 m in Ontario, which
                 is far below NRWN's declared 10 m accuracy, so source coordinates are *not* shifted and the difference is carried in
                 the error budget as ``DATUM_UNCERTAINTY_M``.
``engineering``  Per-segment local transverse Mercator on GRS80: central meridian through the segment centroid, scale 1.0 on that
                 meridian, no false origin offset (x east, y north, metres). Over the longest segments (about 175 km east-west) the
                 grid scale stays within 1e-4 of 1 (8 m per 100 km at worst; 3e-6 on the NRWN segments), so engineering chainage equals ground chainage to 0.01 %. A single UTM zone is not
                 used because the corridor crosses the 78 degrees W zone boundary (UTM 17N / 18N) near Cobourg and Trenton, and a
                 UTM grid carries a 0.9996 scale factor (0.04 %, 400 m per 100 km) that would bias every length.
``network``      NAD83 / Ontario MNR Lambert (EPSG:3161): one continuous grid for the whole network, used only to join and display
                 segments (its scale factor varies from about 0.9989 to 1.0024 across the corridor, so lengths are never measured in it).
``utm``          NAD83(CSRS) UTM 17N / 18N (EPSG:2958 / 2959), recorded per station for reference and cross-checks.

Rolling-stock, vehicle-asset and physics conventions (docs/COORDINATES.md) are untouched: ``engineering`` is a plan frame with
x east / y north, chainage-compatible with ``geometry.alignment`` (heading anticlockwise from +x).
"""
from __future__ import annotations

import math
from functools import lru_cache

from pyproj import CRS, Proj, Transformer

EPSG_GEOGRAPHIC = 4326
EPSG_NRWN = 4617
EPSG_NETWORK = 3161
UTM_EPSG = {17: 2958, 18: 2959}
DATUM_UNCERTAINTY_M = 2.0          # NAD83(CSRS) vs WGS84 (ITRF) treated as identical
NRWN_DECLARED_ACCURACY_M = 10.0    # NRWN GEOACCURA attribute on every feature used here
VERTICAL = {"datum": "unspecified-MSL-approx", "note": "terrain tiles are a blend of national DEMs on a mean-sea-level-like datum; not CGVD2013-certified"}


def utm_zone(lon: float) -> int:
    return int((lon + 180.0) // 6) + 1


def utm_epsg(lon: float) -> int:
    z = utm_zone(lon)
    if z not in UTM_EPSG:
        raise ValueError(f"longitude {lon} is outside the corridor UTM zones 17-18")
    return UTM_EPSG[z]


def _proj4(lon0: float, lat0: float) -> str:
    return f"+proj=tmerc +lat_0={lat0:.9f} +lon_0={lon0:.9f} +k_0=1 +x_0=0 +y_0=0 +ellps=GRS80 +units=m +no_defs"


@lru_cache(maxsize=64)
def _tm(lon0: float, lat0: float) -> CRS:
    return CRS.from_proj4(_proj4(lon0, lat0))


class SegmentFrame:
    """Local engineering frame of one segment: ``fwd(lon, lat) -> (x, y)`` and ``inv(x, y) -> (lon, lat)`` in metres.

    Same duck type as ``corridor.georef.LocalPlane`` so the existing ``SegmentGraph`` runs in it unchanged.
    """

    def __init__(self, lon0: float, lat0: float):
        self.lon0, self.lat0 = round(lon0, 6), round(lat0, 6)
        crs = _tm(self.lon0, self.lat0)
        self._f = Transformer.from_crs(EPSG_GEOGRAPHIC, crs, always_xy=True)
        self._i = Transformer.from_crs(crs, EPSG_GEOGRAPHIC, always_xy=True)
        self._p = Proj(crs)

    @classmethod
    def around(cls, lonlats) -> "SegmentFrame":
        """Frame centred on the mid-point of the bounding box of ``lonlats`` (rounded, so it is reproducible)."""
        xs = [p[0] for p in lonlats]
        ys = [p[1] for p in lonlats]
        return cls((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)

    def fwd(self, lon: float, lat: float) -> tuple[float, float]:
        return self._f.transform(lon, lat)

    def inv(self, x: float, y: float) -> tuple[float, float]:
        return self._i.transform(x, y)

    def scale_factor(self, lon: float, lat: float) -> float:
        """Grid scale (grid length / ground length on the ellipsoid) at a point; 1.0 on the central meridian."""
        return float(self._p.get_factors(lon, lat).meridional_scale)      # conformal: meridian and parallel scale agree

    def spec(self) -> dict:
        return {"kind": "local-transverse-mercator", "lon_0": self.lon0, "lat_0": self.lat0, "k_0": 1.0, "ellipsoid": "GRS80",
                "proj4": _proj4(self.lon0, self.lat0), "axes": "x east, y north, metres"}

    @classmethod
    def from_spec(cls, spec: dict) -> "SegmentFrame":
        return cls(spec["lon_0"], spec["lat_0"])


@lru_cache(maxsize=1)
def _network():
    crs = CRS.from_epsg(EPSG_NETWORK)
    return (Transformer.from_crs(EPSG_GEOGRAPHIC, crs, always_xy=True), Transformer.from_crs(crs, EPSG_GEOGRAPHIC, always_xy=True),
            Proj(crs))


def to_network(lon: float, lat: float) -> tuple[float, float]:
    return _network()[0].transform(lon, lat)


def from_network(x: float, y: float) -> tuple[float, float]:
    return _network()[1].transform(x, y)


def network_scale(lon: float, lat: float) -> float:
    f = _network()[2].get_factors(lon, lat)
    return float(math.sqrt(f.meridional_scale * f.parallel_scale))


@lru_cache(maxsize=4)
def _utm(epsg: int):
    crs = CRS.from_epsg(epsg)
    return Transformer.from_crs(EPSG_GEOGRAPHIC, crs, always_xy=True), Transformer.from_crs(crs, EPSG_GEOGRAPHIC, always_xy=True)


def to_utm(lon: float, lat: float) -> tuple[int, float, float]:
    e = utm_epsg(lon)
    x, y = _utm(e)[0].transform(lon, lat)
    return e, x, y


def from_utm(epsg: int, x: float, y: float) -> tuple[float, float]:
    return _utm(epsg)[1].transform(x, y)


def geodesic_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Ellipsoidal distance (GRS80 geodesic) between two lon/lat points: the contract's independent length reference."""
    from pyproj import Geod
    return Geod(ellps="GRS80").inv(a[0], a[1], b[0], b[1])[2]


def contract() -> dict:
    """The machine-readable contract embedded in every export."""
    return {
        "geographic": {"epsg": EPSG_GEOGRAPHIC, "name": "WGS 84", "order": "lon, lat (degrees)",
                       "source_datum_note": f"NRWN is NAD83(CSRS) EPSG:{EPSG_NRWN}; treated as WGS 84, uncertainty {DATUM_UNCERTAINTY_M} m"},
        "engineering": {"kind": "per-segment local transverse Mercator (see segment.frame)", "ellipsoid": "GRS80", "k_0": 1.0,
                        "grid_scale_within": 1e-4, "units": "m", "axes": "x east, y north; heading anticlockwise from +x"},
        "network": {"epsg": EPSG_NETWORK, "name": "NAD83 / Ontario MNR Lambert", "use": "joining and display only"},
        "utm": {"zones": {"17": UTM_EPSG[17], "18": UTM_EPSG[18]}, "boundary_lon": -78.0, "use": "reference per station"},
        "vertical": dict(VERTICAL),
        "chainage": {"segment": "metres along the fitted centreline of the segment, from its first station",
                     "route": "metres along the ordered segment chain from Ottawa (sum of segment geometry lengths)",
                     "sourced": "kilometres from VIA timetables / subdivision mileposts where railnet/data/lines.json has them (never derived from geometry)"},
        "inverse": "frame.inv / frame.fwd round trip; verified to 1e-6 m by scripts/verify_geospatial.py",
        "rolling_stock_conventions": "unchanged (docs/COORDINATES.md)",
    }
