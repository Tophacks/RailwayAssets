# Shunting vehicles (workstream: yards / physical infrastructure)

`specifications/shunters/shunters.json` holds reusable engineering specifications for yard shunting vehicles: **yard-switcher-1200** (generic
four-axle 1,200 hp diesel-electric switcher) and **railcar-mover-light** (rubber-tyred / road-rail railcar mover). Modelled quantities: mass,
starting and continuous tractive effort (adhesion-limited at start), service / loaded / emergency braking, yard / lead / coupling-approach speeds,
physical dimensions, coupler type and height, and the maximum cut mass.

## Status and honesty
* **PROVISIONAL, NOT VALIDATED.** Every number is ASSUMED from typical class data for the vehicle *type*. Which shunting vehicle each real facility
  (TMC, Willowbrook, Whitby RMF, Don Yard, Bathurst North, Georgetown, Heritage Road, Kitchener layovers) actually uses has **not** been verified; RailOps
  therefore defaults to one `yard-switcher-1200` per yard and says so.
* Coupling compatibility with VIA Venture stock is UNVERIFIED; Venture formations are never split in yards.
* Vehicle masses and lengths in `vehicle_masses_lengths` are placeholders for shunting dynamics until reconciled with `specifications/vehicles`.
* No visual asset exists yet: RailOps draws functional boxes. A GLB request is filed in HANDOFFS.md.

## Consumer
TransitOps RailOps `frontend/lib/railops/network/shunting.js` mirrors these values (`SHUNTERS`, `VEHICLE`) until the pinned RailwayAssets revision includes this file.
