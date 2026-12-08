# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Export station walking networks, example scenarios and their run summaries (passengers/data).

    .venv/bin/python scripts/export_passengers.py
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from passengers import sim as S          # noqa: E402
from passengers import stations as ST    # noqa: E402


def main():
    idx = ST.export()
    out = REPO / "passengers" / "data" / "scenarios"
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    for s in idx["stations"]:
        nav = json.loads((REPO / s["file"]).read_text())
        sc = S.example_scenario(nav)
        (out / f"{nav['id']}.example.json").write_text(json.dumps(sc, indent=1))
        r = S.Sim(nav, sc).run()
        summary.append(dict(station=nav["id"], scenario=sc["id"], trains=r["trains"], events=len(r["events"])))
        print(nav["id"], [(t["boarded"], t["missed"], t["exited"]) for t in r["trains"]])
    params = dict(schema="railwayassets.passenger-params/1.0.0", params=S.PARAMS)
    (REPO / "passengers" / "data" / "params.json").write_text(json.dumps(params, indent=1))
    (REPO / "passengers" / "data" / "example_runs.json").write_text(json.dumps(
        dict(schema="railwayassets.passenger-run-summary/1.0.0", status="GENERATED",
             not_real="Assumed demand and behaviour; for testing the model, not a prediction.", runs=summary), indent=1))


if __name__ == "__main__":
    main()
