# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Phase 5.1 geospatial reconstruction: coordinate contract, alignment pipeline, terrain, layers, versioned export.

See docs/GEOSPATIAL.md. Requires ``pyproj`` (``pip install -e .[geospatial]``); the rolling-stock coordinate conventions in
docs/COORDINATES.md are unchanged by this package.
"""
EXPORT_SCHEMA = "railwayassets.geo-export/1.0.0"
