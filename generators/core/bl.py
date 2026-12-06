# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Thin helpers around bpy/bmesh used by all generators (requires Blender's bpy)."""
from __future__ import annotations

import math
from typing import Iterable, Sequence

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def collection(name: str, parent=None):
    col = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    par = parent or bpy.context.scene.collection
    if col.name not in [c.name for c in par.children]:
        par.children.link(col)
    return col


def mesh_object(name: str, verts, faces, col=None, smooth=True, mats: Sequence = (), face_mat=None, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(int(i) for i in f) for f in faces])
    me.validate(clean_customdata=False)
    me.update()
    ob = bpy.data.objects.new(name, me)
    (col or bpy.context.scene.collection).objects.link(ob)
    for m in mats:
        me.materials.append(m)
    if face_mat is not None:
        me.polygons.foreach_set("material_index", np.asarray(face_mat, dtype=np.int32))
    if smooth:
        me.shade_smooth()
    return ob


def bm_object(name: str, bm: bmesh.types.BMesh, col=None, smooth=True, mats: Sequence = ()):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    (col or bpy.context.scene.collection).objects.link(ob)
    for m in mats:
        me.materials.append(m)
    if smooth:
        me.shade_smooth()
    return ob


def set_smooth_by_angle(ob, angle_deg: float = 35.0):
    """Smooth shading with hard edges above an angle (sharp-edge marking, export friendly)."""
    me = ob.data
    me.shade_smooth()
    bm = bmesh.new(); bm.from_mesh(me)
    lim = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < lim
        else:
            e.smooth = False
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True


def boolean(target, cutter, op="DIFFERENCE", solver="EXACT", apply=True, hide_cutter=True):
    mod = target.modifiers.new(f"bool_{cutter.name}", "BOOLEAN")
    mod.operation = op
    mod.object = cutter
    mod.solver = solver
    if apply:
        apply_modifier(target, mod)
        if hide_cutter:
            bpy.data.objects.remove(cutter, do_unlink=True)
    return target


def apply_modifier(ob, mod):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)


def join(objs, name=None):
    objs = [o for o in objs if o is not None]
    if not objs:
        return None
    base = objs[0]
    if len(objs) > 1:
        with bpy.context.temp_override(active_object=base, selected_editable_objects=objs, object=base):
            bpy.ops.object.join()
    if name:
        base.name = name
        base.data.name = name
    return base


def empty(name, loc=(0, 0, 0), col=None, parent=None, kind="PLAIN_AXES", size=0.2, rot=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = kind
    e.empty_display_size = size
    e.location = loc
    e.rotation_euler = rot
    (col or bpy.context.scene.collection).objects.link(e)
    if parent:
        e.parent = parent
    return e


def parent_keep(child, parent):
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_world = mw


def triangle_count(objs: Iterable) -> int:
    dg = bpy.context.evaluated_depsgraph_get()
    n = 0
    for o in objs:
        if o.type != "MESH":
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        n += sum(len(p.vertices) - 2 for p in me.polygons)
        ev.to_mesh_clear()
    return n
