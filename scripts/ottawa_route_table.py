# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Write the Ottawa signal plan and route table (generic, ASSUMED) to experiments/results/ottawa_route_table.{json,md}."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]
from corridor import network, ottawa_signalling as OS  # noqa: E402


def main():
    cor = network.build()
    rt = OS.route_table(cor)
    out = REPO / "experiments" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / "ottawa_route_table.json").write_text(json.dumps(rt, indent=1))
    L = ["# Ottawa signal plan and route table (generic, ASSUMED)", "", rt["status"] + ".", "",
         "## Signals", "", "| Signal | Kind | Track | Direction | Position (station window u, m) |", "|---|---|---|---|---|"]
    L += [f"| {s['id']} | {s['kind']} | T{s['track']} | {'into the station (east)' if s['direction'] > 0 else 'out (west)'} | {s['u']:.0f} |" for s in rt["signals"]]
    L += ["", "## Routes", "", "| Route | From | To | Diverging | Length in the station [m] | Switches reversed |", "|---|---|---|---|---|---|"]
    for r in rt["routes"]:
        rev = [k.replace("OTT.", "") for k, v in r["switches"].items() if v == "reverse"]
        L.append(f"| {r['id']} | {r['entry']} | {r['exit']} | {'yes' if r['diverging'] else 'no'} | {r['length_m']:.0f} | {', '.join(rev) or '-'} |")
    n = len(rt["routes"])
    pairs = sum(len(v) for v in rt["conflicts"].values()) // 2
    L += ["", "## Conflicts", "", f"{pairs} of {n * (n - 1) // 2} route pairs conflict (shared section, switch in a different position, or diamond).",
          "Every route uses the single approach track T8 at the throat, so in this assumed layout only one movement can pass the throat at a time.",
          "A second lead track or a scissors crossover at the throat would allow parallel moves; that is a design option, not the real station.", ""]
    (out / "ottawa_route_table.md").write_text("\n".join(L))
    print(out / "ottawa_route_table.md", n, "routes,", pairs, "conflicting pairs")


if __name__ == "__main__":
    main()
