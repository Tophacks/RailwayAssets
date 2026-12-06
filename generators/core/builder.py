# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Role-tagged mesh accumulation: build parts in a temporary bmesh, tag faces with a role."""
from __future__ import annotations

import bmesh
import numpy as np

from . import bl
from .shapes import merge_into


class PartBuilder:
    def __init__(self, name: str):
        self.name = name
        self.bm = bmesh.new()
        self.roles: list[str] = []

    def role_index(self, role: str) -> int:
        if role not in self.roles:
            self.roles.append(role)
        return self.roles.index(role)

    def add(self, role: str, fn, *args, smooth=False, **kw):
        tmp = bmesh.new()
        fn(tmp, *args, **kw)
        mi = self.role_index(role)
        for f in tmp.faces:
            f.material_index = mi
            f.smooth = smooth
        return merge_into(self.bm, tmp)

    def add_bm(self, role: str, tmp: bmesh.types.BMesh, smooth=False):
        mi = self.role_index(role)
        for f in tmp.faces:
            f.material_index = mi
            f.smooth = smooth
        return merge_into(self.bm, tmp)

    def mirrored_y(self, role, fn, *args, smooth=False, **kw):
        """Add geometry and its mirror image in y (fn receives side=+1/-1)."""
        for s in (1, -1):
            self.add(role, fn, *args, side=s, smooth=smooth, **kw)

    def to_object(self, col, materials: dict, smooth_angle=None):
        mats = [materials[r] for r in self.roles]
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        ob = bl.bm_object(self.name, self.bm, col=col, smooth=False, mats=mats)
        if smooth_angle:
            bl.set_smooth_by_angle(ob, smooth_angle)
        return ob
