# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Terrain (ground) elevation from public Terrarium-encoded elevation tiles on AWS Open Data.

This is TERRAIN elevation, not railhead elevation: bridges, embankments, cuttings and tunnels are not represented, the vertical
datum is a mean-sea-level-like blend, and the source resolution is tens of metres. It is exported as context (``z_terrain_m``) and
must never be differentiated into a track gradient without a surveyed profile (docs/GEOSPATIAL.md section 5).

Tile source: https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png   elevation = R*256 + G + B/256 - 32768 (m).
Raw tiles are cached under references/terrain/cache/ (git-ignored); the derived samples are what the export carries.
"""
from __future__ import annotations

import math
import time
import urllib.request
from io import BytesIO
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "references" / "terrain" / "cache"
URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
ZOOM = 12                     # ~28 m per pixel at 44 degrees N
USER_AGENT = "railwayassets-geospatial/0.1"
SOURCE = {
    "id": "aws-terrain-tiles-terrarium",
    "title": "Terrain Tiles (Terrarium encoding), AWS Open Data Registry",
    "url": "https://registry.opendata.aws/terrain-tiles/",
    "tile_url": URL,
    "zoom": ZOOM,
    "nominal_resolution_m": 28,
    "stated_composition": "blend of national and global DEMs (Canada: NRCan CDEM is expected to supply the corridor; SRTM elsewhere). "
                          "The per-tile source was NOT inspected, so the exact upstream dataset, vintage and licence per tile are UNVERIFIED.",
    "vertical_accuracy": "not stated for this product; DEMs of this class are typically several metres, worse under tree canopy and on structures",
    "licence": "per the AWS Open Data Registry entry (attribution to the upstream elevation providers); upstream licences not individually confirmed",
    "retrieved": "2026-12-11",
}


def tile_xy(lon: float, lat: float, z: int = ZOOM) -> tuple[float, float]:
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n
    return x, y


def _fetch(z: int, x: int, y: int, offline: bool = False) -> np.ndarray | None:
    p = CACHE / str(z) / str(x) / f"{y}.png"
    if not p.exists():
        if offline:
            return None
        p.parent.mkdir(parents=True, exist_ok=True)
        last = None
        for k in range(4):
            try:
                req = urllib.request.Request(URL.format(z=z, x=x, y=y), headers={"User-Agent": USER_AGENT})
                p.write_bytes(urllib.request.urlopen(req, timeout=60).read())
                break
            except Exception as e:           # noqa: BLE001 - network errors are retried then reported
                last = e
                time.sleep(1.5 * (k + 1))
        else:
            raise RuntimeError(f"terrain tile {z}/{x}/{y} not retrievable: {last!r}")
    from PIL import Image
    a = np.asarray(Image.open(p).convert("RGB"), dtype=np.float64)
    return a[..., 0] * 256.0 + a[..., 1] + a[..., 2] / 256.0 - 32768.0


class Terrain:
    def __init__(self, offline: bool = False):
        self.offline, self._tiles = offline, {}

    def _tile(self, x: int, y: int):
        k = (x, y)
        if k not in self._tiles:
            self._tiles[k] = _fetch(ZOOM, x, y, self.offline)
        return self._tiles[k]

    def elevation(self, lon: float, lat: float) -> float | None:
        """Bilinear terrain elevation in metres, or None when the tile is not available offline."""
        fx, fy = tile_xy(lon, lat)
        px, py = fx * 256.0 - 0.5, fy * 256.0 - 0.5
        x0, y0 = math.floor(px), math.floor(py)
        tx, ty = x0 // 256, y0 // 256
        vals = []
        for dy in (0, 1):
            for dx in (0, 1):
                gx, gy = x0 + dx, y0 + dy
                t = self._tile(gx // 256, gy // 256)
                if t is None:
                    return None
                vals.append(t[gy % 256, gx % 256])
        ax, ay = px - x0, py - y0
        return float((vals[0] * (1 - ax) + vals[1] * ax) * (1 - ay) + (vals[2] * (1 - ax) + vals[3] * ax) * ay)

    def profile(self, lonlats) -> list[float | None]:
        return [self.elevation(lo, la) for lo, la in lonlats]

    @property
    def tiles_used(self) -> int:
        return len(self._tiles)
