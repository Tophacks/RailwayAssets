# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""GLB helpers: parse chunks and compute a content digest.

The content digest covers the glTF JSON (canonicalised, *without* the ``asset`` block, which only
holds generator/version/copyright strings) plus the binary buffer. Two files with the same digest
contain identical geometry, materials, node hierarchy and textures. Founder approvals are bound
to this digest so that changing the copyright/generator string does not alter what was approved.
"""
from __future__ import annotations

import hashlib
import json
import struct


def read_glb_bytes(b: bytes) -> tuple[dict, bytes]:
    magic, version, length = struct.unpack_from("<4sII", b, 0)
    if magic != b"glTF" or version != 2 or length != len(b):
        raise ValueError("not a valid glTF 2.0 binary")
    off, js, binc = 12, None, b""
    while off < length:
        clen, ctype = struct.unpack_from("<I4s", b, off)
        chunk = b[off + 8: off + 8 + clen]
        if ctype == b"JSON":
            js = json.loads(chunk)
        elif ctype == b"BIN\x00":
            binc = chunk
        off += 8 + clen
    if js is None:
        raise ValueError("GLB without JSON chunk")
    return js, binc


def content_digest(b: bytes) -> str:
    js, binc = read_glb_bytes(b)
    js = {k: v for k, v in js.items() if k != "asset"}
    h = hashlib.sha256()
    h.update(json.dumps(js, sort_keys=True, separators=(",", ":")).encode())
    h.update(binc)
    return h.hexdigest()
