# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Infrastructure variants (phase 5.2): data patches over ``railnet/data/lines.json`` with an evidence classification.

``apply(data, variant_id)`` returns a patched deep copy; ``build(variant_id)`` writes it to a temporary file and builds the
network with the existing ``railnet.build.build``. The baseline data file is never modified.
"""
from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path

from . import build as B

VARIANTS = B.REPO / "railnet" / "data" / "variants.json"


def load() -> dict:
    return json.loads(VARIANTS.read_text())


def get(variant_id: str) -> dict:
    for v in load()["variants"]:
        if v["id"] == variant_id:
            return v
    raise KeyError(variant_id)


def apply(data: dict, variant_id: str) -> dict:
    out = copy.deepcopy(data)
    v = get(variant_id)
    kgs, sar = out["lines"]
    for p in v["patches"]:
        op = p["op"]
        if op == "remove_passing_with_status":
            hosts = {j["at"] for j in sar["junctions"] if "at" in j}         # a junction needs its window (kept, noted)
            sar["passing_places"] = [q for q in sar["passing_places"] if q["status"] != p["status"] or q["id"] in hosts]
        elif op == "set_main_tracks":
            line = sar if p["line"] == "toronto-sarnia" else kgs
            rows = []
            for r in line["main_tracks"]:                       # cut existing ranges around the patched range
                if r["to_x"] <= p["from_x"] or r["from_x"] >= p["to_x"]:
                    rows.append(r)
                    continue
                if r["from_x"] < p["from_x"]:
                    rows.append(dict(r, to_x=p["from_x"]))
                if r["to_x"] > p["to_x"]:
                    rows.append(dict(r, from_x=p["to_x"]))
            rows.append(dict(from_x=p["from_x"], to_x=p["to_x"], count=p["count"], status=p["status"], note=f"variant {variant_id}"))
            line["main_tracks"] = sorted(rows, key=lambda r: r["from_x"])
        elif op == "set_station_tracks":
            st = next(s for s in sar["stations"] if s["id"] == p["station"])
            st["tracks"] = p["tracks"]
            if len(st["platforms"]) < p["tracks"] and st["platforms"] and not any(len(pl["serves"]) > 1 for pl in st["platforms"]):
                st["platforms"] = st["platforms"] + [dict(id=f"P{len(st['platforms']) + 1}", kind="side", serves=[p["tracks"]])]
        elif op == "add_passing":
            sar["passing_places"].append(dict(id=p["id"], name=p["name"], x=float(p["x"]) - 0.0, length_m=float(p["length_m"]), status="hypothetical",
                                              sources=[], note=f"variant {variant_id}: experiment, not a proposal"))
        elif op == "set_union_tracks":
            out["union"]["tracks_modelled"] = p["tracks"]
            out["union"]["platforms"].append(p["platform"])
        elif op == "corridor_double_from":
            pass                                                # corridor-level; handled by railnet.benchmark.from_corridor
        else:
            raise ValueError(f"unknown patch op {op}")
    out["_variant"] = dict(id=variant_id, name=v["name"], **{"class": v["class"]})
    return out


def build(variant_id: str = "baseline", signals: bool = True):
    data = apply(json.loads(B.DATA.read_text()), variant_id)
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "lines.json"
        path.write_text(json.dumps(data))
        rn = B.build(path, signals=signals)
    rn.variant = dict(id=variant_id, name=get(variant_id)["name"], **{"class": get(variant_id)["class"]})
    return rn
