# Station surroundings with passengers: review renders

Status: **AWAITING VISUAL REVIEW**. `scripts/render_passengers.py --samples 32 --scale 0.6`.
Generic and ASSUMED surroundings (no site plan, map or photograph used); not the real stations.

Per station (`gta.bramalea`, `terminal.generic-union-style`, `corridor.FF`): `01_aerial`, `02_plaza`, `03_platform`.
Each scene: the station model, straight tracks, `exports/glb/surroundings/<station>.glb` (with equipment), the example GO
consist stopped at the first train's platform (base BiLevel GLBs, doors drawn closed), and every passenger present 25 s
after that train's doors open in the example scenario, placed from `passengers/sim.py` (`snapshot.json` per station).

## What I looked at (all nine images were viewed)
- Bramalea: plaza and open concourse shelter at mid-platform, drop-off driveway, two parking lots with stall markings and
  lights, street, trees; equipment on the platforms; passengers walking and waiting on the island beside the train.
- Terminal: plaza and long concourse across the buffer-stop end, street with trees beyond; tracks stop at the buffers.
- Fallowfield: same street-side layout; passengers queue in lines at the train doors on the island platform.

## Known limits
- Train doors are shown closed while people board (the doors variant was not used in these renders).
- People in queues stand in single lines perpendicular to the edge; no crowd spacing beyond that.
- Surroundings sit on a slab at top-of-rail level; no terrain, kerbs at road edges are simple strips.
- Corridor stations are drawn in the straightened CP window frame.
