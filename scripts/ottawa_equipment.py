# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Write the Ottawa equipment inventory and switch usage per run to experiments/results/ottawa_equipment.{json,md}.

The counts come from the assumed layout, the generic station model and ASSUMED rules (see corridor/ottawa_equipment.py);
switch moves come from the Ottawa recorder block of each simulator run in corridor_demo/data.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]
from corridor import network, ottawa_equipment as OE  # noqa: E402


def main():
    cor = network.build()
    inv = OE.inventory(cor)
    runs = {}
    for f in sorted((REPO / "corridor_demo" / "data").glob("run-*.json")):
        doc = json.loads(f.read_text())
        if doc.get("ottawa"):
            runs[f.stem[4:]] = doc
    usage = OE.switch_usage(runs)
    inv["switch_moves_by_run"] = usage
    out = REPO / "experiments" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / "ottawa_equipment.json").write_text(json.dumps(inv, indent=1))
    L = ["# Ottawa station equipment inventory (generated)", "", inv["status"] + ".", "",
         "Basis: **layout** = counted from the assumed track layout; **model** = counted in the generic station model (kit parts);",
         "**sourced** = stated by the station source (Wikipedia); **founder** = founder statement; **rule** = an ASSUMED rule applied to a counted quantity.", ""]
    cat = None
    for it in inv["items"]:
        if it["category"] != cat:
            cat = it["category"]
            L += ["", f"## {cat}", "", "| Item | Count | Basis | Note |", "|---|---|---|---|"]
        L.append(f"| {it['item']} | {it['count']} | {it['basis']} | {it['note']} |")
    L += ["", "## ASSUMED rules", "", "| Rule | Value |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in inv["rules"].items()]
    sw = [p["id"] for p in inv["point_machines"]]
    L += ["", "## Switch moves per run (point-machine operations)", "",
          "A move is one change of position (normal to reverse or back) recorded by the Ottawa signal-box recorder.",
          "The modelled interlocking does not return switches to normal after a route is released, so a real station would see more moves.", "",
          "| Switch | " + " | ".join(usage) + " |", "|---|" + "---|" * len(usage)]
    for s in sw:
        L.append(f"| {s.replace('OTT.', '')} | " + " | ".join(str(usage[r].get(s, 0)) for r in usage) + " |")
    L.append("| **total** | " + " | ".join(str(sum(usage[r].values())) for r in usage) + " |")
    L.append("")
    (out / "ottawa_equipment.md").write_text("\n".join(L))
    print(out / "ottawa_equipment.md", len(inv["items"]), "items,", len(usage), "runs")


if __name__ == "__main__":
    main()
