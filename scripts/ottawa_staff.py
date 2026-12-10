# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Write the Ottawa staff needs of every simulator run to experiments/results/ottawa_staff.{json,md}.

Roles and durations are ASSUMED (corridor/ottawa_staff.py); VIA Rail's real staffing is BLOCKED.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]
from corridor import network, ottawa_staff as S  # noqa: E402


def hm(s):
    s = int(round(s))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}"


def main():
    cor = network.build()
    res = {}
    for f in sorted((REPO / "corridor_demo" / "data").glob("run-*.json")):
        doc = json.loads(f.read_text())
        a = S.analyse(doc, cor)
        res[f.stem[4:]] = {"roster": a["roster"], "peak": {r: max(v) for r, v in a["demand"]["profile"].items()},
                           "task_count": len(a["tasks"]), "end_time_s": doc.get("end_time_s")}
    out = REPO / "experiments" / "results"
    (out / "ottawa_staff.json").write_text(json.dumps({"status": S.STATUS, "roles": S.ROLES, "runs": res}, indent=1))
    L = ["# Ottawa station staff needs per simulator run (generated)", "", S.STATUS + ".", "",
         "Tasks are generated from each run's Ottawa events; the roster assigns them greedily to the fewest people per role",
         "(posts = the largest number of that role's tasks running at once). Times are seconds from the run start.", "",
         "## Roles (ASSUMED)", "", "| Role | Work |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in S.ROLES.items()]
    L += ["", "## Assumed durations", "",
          f"route set {S.ROUTE_TASK_S} s · aid after arrival {S.ALIGHT_S} s · aid before departure {S.BOARD_S} s · "
          f"dispatch {S.DISPATCH_BEFORE_S} s before to {S.DISPATCH_AFTER_S} s after · turn servicing {S.CLEAN_CREW} people x {S.CLEAN_S} s · shift {S.SHIFT_S // 3600} h", "",
          "## Posts and task hours per run", "",
          "| Run | " + " | ".join(S.ROLES) + " | tasks |", "|---|" + "---|" * (len(S.ROLES) + 1)]
    for n, r in res.items():
        cells = [f"{r['roster'][k]['posts']} ({r['roster'][k]['task_hours']} h)" for k in S.ROLES]
        L.append(f"| {n} | " + " | ".join(cells) + f" | {r['task_count']} |")
    L += ["", "Cell: posts (task hours). The signaller is one continuous post while Ottawa routes are being set; the other",
          "roles are counted only while they have tasks. Station agents, ticket office and baggage staff are not modelled.", ""]
    (out / "ottawa_staff.md").write_text("\n".join(L))
    print(out / "ottawa_staff.md", len(res), "runs")


if __name__ == "__main__":
    main()
