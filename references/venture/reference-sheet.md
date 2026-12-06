# Venture coach and cab car: reference sheet

Status: **AWAITING VISUAL REVIEW**. The values below drive `generators/vehicles/venture.py`
(`VLAYOUT`). "Data sheet" means the Siemens VIA Venture data sheet (`siemens-via-venture-datasheet-2024`);
everything else is estimated from the photographs in `photos.json` (not stored in the repository).
No drawings were available, so every photo-derived value carries the stated uncertainty.

| Feature | Value used | Source | Confidence |
|---|---|---|---|
| Length over couplers | 25.908 m | data sheet | verified |
| Width | 3.201 m | data sheet | verified |
| Height | 4.268 m | data sheet | verified |
| Floor height | 1.296 m (door sill) | data sheet | verified |
| Side door clear width | 0.864 m | data sheet | verified |
| Truck centres | 18.136 m | data sheet | verified |
| Bogie wheelbase / wheel diameter | 2.6 m / 0.914 m | spec estimate | low |
| Body side bottom edge | 1.10 m | photo 8 (ratio to window band) | ±0.10 m |
| Yellow pinstripe | 1.90–1.95 m | photo 8 | ±0.08 m |
| Dark window band | 1.95–3.02 m | photo 8 | ±0.10 m |
| Side windows | 2.06–2.83 m high, 1.20 m wide, 1.70 m pitch, chamfered corners | photos 8, 17, 43 | ±0.10 m, pitch ±0.15 m |
| Yellow upper band / roof boundary | 3.02–3.72 m | photo 8 | ±0.10 m |
| Doors | one per side at the No. 2 end, 0.62 m from the end wall | photos 15, 17, 8 | arrangement medium, position ±0.2 m |
| Gangway | full-height bellows, 0.45 m from end wall to coupler face | photos 8, 43 | low |
| Roof HVAC | lowered section with grilles over the door end | photo 8 | low |
| Cab section (cab car) | SCV-42 nose (founder approved), widened to 3.201 m | secondary source + photo 76 | medium |
| Cab-car dark swath | diagonal from 5.30 m (roof) to 6.10 m (bottom) behind the cab seam, in SCV-42 x (+2.0575 m on the car) | photo 76 | ±0.3 m |

Not reproduced: VIA wordmark, maple leaf, "VIA RAIL CANADA" and class lettering (branding).
Not verified: per-car mass (VALIDATION.md D-1), window count per car type (business and economy
cars may differ), whether doors exist at both ends of some cars.
