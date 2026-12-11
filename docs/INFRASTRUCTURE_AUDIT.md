# Phase 5.2 infrastructure and track-engineering audit

Branch `phase5/infrastructure` (base `claude/integration-v0.2`). Evidence classes: sourced / independent / forum / derived / estimated / assumed / hypothetical / blocked.
All benchmark numbers are **simulated comparisons on a token-block model, not railway performance** (`railnet/benchmark.py` is not a physics or signalling engine).

## 1. Track configuration audit

A mapped centreline is not assumed to be one physical track.

| Location | Finding | Class | Action |
|---|---|---|---|
| Toronto Union | Station track field is 14 numbered tracks in the public record; older sources say 16. The model keeps its six-track throat; no track was added without interlocking access. `hyp-union-8-track` is a hypothetical variant only. | independent (search snippets) / conflicting | no change to baseline |
| Brampton - Georgetown | CN-owned Bramalea-Georgetown (~26 km), Metrolinx purchase agreement in principle. Third-track phasing appears only in forum posts. | forum | `planned-third-track-brampton-georgetown` (planned) |
| Georgetown - Kitchener | Guelph/Halton subdivisions mostly single track. | independent | `hyp-georgetown-kitchener-double` (hypothetical) |
| Breslau | 2.6 km passing track completed. Position estimated. | independent (secondary) | lines.json now status `sourced`, `length_m` 2600, position `estimated` |
| Bramalea / Bloor / Weston | Not modelled. Needs sourced track counts and chainages. | blocked (data) | listed in OPEN_ISSUES |
| Guelph Central | Station track layout unresolved. | blocked (data) | unchanged |
| Smiths Falls - Brockville | 45 km single track (VIA, bought from CP). Two new sidings plus CTC were planned; locations and lengths unknown. | independent | stays single; `hyp-ottawa-smiths-falls-double` for the Ottawa side only |
| Strathroy Sub (London-Sarnia) | Formerly double, now single with several sidings, no locations found. Loop assumptions are unsupported; `hyp-western-loops` is hypothetical. `evidence-only` removes unsourced sidings. | independent | variants only |

The brief's premise of an existing Ottawa-Smiths Falls double-track implementation is not true on integration-v0.2. The benchmark models it structurally and `variants.json` records this.

## 2. Geometry

* `geometry/validate.py`: independent joint (gap, heading, curvature), radius, parallel-spacing and bidirectional traversal audits.
* `geometry/engineering.py`: clothoid transition retrofit (core elements keep sourced poses), cant estimate. Result on the NRWN-fitted corridor: curvature steps 989 -> 0, heading kinks up to 0.80 deg -> 0.0006 deg, max lateral shift 6.5 cm. Cant and grade remain zero in the source and cant is only estimated (`estimated`).
* Brockville axis frame tangent fix removes a ~5 deg kink (`heading_kink_removed_deg` in the frame).
* Network audit including yards: 0 joint defects, max gap 0.023 m, min radius 96.4 m (SF crossover diagonals), spacing error 6e-11 m, 36/36 neighbouring window pairs traversable both ways.
* Curvature and gradient for the new Union-Sarnia lines remain a schematic chainage-true axis; NRWN shapefiles are unreachable (**blocked**).

## 3. Yards

`railnet/yards.py` builds traversable ladders (No. 15 lead, No. 8 yard turnouts, S-curves) for Willowbrook (16 tracks) and VIA Toronto Maintenance Centre (15 tracks); 132 edges, traversable both ways. No yard interlocking exists, which is a documented limitation.

## 4. Benchmarks

See `experiments/results/infrastructure_variants.md` (identical timetable, fleet and settings per variant). Summary: the western bottleneck is Guelph~Breslau; the planned third track east of Georgetown changes nothing; Georgetown-Kitchener double track cuts simulated mean delay from 12.0 to 2.2 min (moderate load); western loops and an eight-track Union have no visible effect here; removing unsourced sidings worsens delay.

## 5. Blockers and missing inputs

* TransitOps docs `railwayassets-upstream-corrections.md`, `railops-topology-audit.md`, `railops-track-configuration.md` were not found on any accessible branch.
* Agent 1 alignment data and Agent 2 branches: none present on the remote when checked; no merge was possible.
* Wikipedia and Metrolinx pages were unreachable; evidence is from search snippets only.
* Platform/clearance and wheel/bogie checks for the new yard geometry are not yet added.
