# Coordinate conventions

## Vehicle (asset) frame — Blender / generators
| axis | meaning |
|---|---|
| +X | towards the No. 1 end (cab end for locomotives and cab cars) |
| +Y | left, looking towards +X |
| +Z | up |
| origin | top of rail, midway between the bogie centres, on the track centreline |

Units are metres. Blender `scene.unit_settings.scale_length = 1`.

## glTF / GLB (three.js, game engines)
The glTF 2.0 exporter is run with `export_yup=True`, giving the standard glTF right-handed Y-up frame:

| Blender | glTF |
|---|---|
| +X (forward) | +X |
| +Y (left) | −Z |
| +Z (up) | +Y |

Consequences: a bogie yaws about its local glTF **Y** axis; a wheelset rolls about its local glTF **Z**
axis (Blender Y). Forward travel at speed *v* with wheel radius *r* is a rotation rate of −*v*/*r*
about glTF +Z (right-hand rule, wheels turning forward).

## Track / physics frame (`railwayassets.geometry`)
* Chainage *s* [m] along the alignment; vehicle 0 of a consist is at the A end (highest chainage).
* Plan coordinates (x, y) with heading measured anticlockwise from +x; elevation z.
* Cant is positive when the outer rail is raised; `TrackPoint.cant_angle` = asin(cant / 1.500 m).
* A vehicle placed with `geometry.kinematics.vehicle_pose` maps the asset frame onto the track: asset +X
  along the chord between bogie pivots, asset +Z normal to the canted rail plane.

## Physics sign conventions
* Velocity is positive in the direction of increasing chainage; the reverser (±1) selects the traction
  direction relative to chainage.
* Gradient is positive uphill in the direction of increasing chainage.
* Coupler force is positive in tension.

## Geographic frames (phase 5.1)
Geographic reconstruction uses WGS 84 lon/lat for storage, a per-segment local transverse Mercator (metres, x east / y north) for chainage and curvature, and EPSG:3161 only to join
segments; none of this changes the vehicle, glTF or track/physics conventions above. Chainage sign, heading (anticlockwise from +x) and curvature sign (positive = left) follow `geometry.alignment`.
Contract, error budget and the `corridor.georef.LocalPlane` finding (GEO-D1): [GEOSPATIAL.md](GEOSPATIAL.md).
