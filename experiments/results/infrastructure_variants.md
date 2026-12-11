# Infrastructure variants: capacity benchmark (phase 5.2)

> Infrastructure variants for simulation experiments. Only class 'existing' is supported by evidence. 'planned' items are published intentions (status noted per item); 'hypothetical' items are engineering experiments and are NOT claims about real or planned infrastructure. Results compare variants with each other on identical timetables, fleets and controller settings; they are not predictions of real railway performance.

Benchmark: deterministic token-block dispatching on the node/section structure of each built network (`railnet/benchmark.py`);
run times from the fitted section caps; identical timetable, fleet and controller rules for every variant. **Simulated comparison,
not real railway performance; every input is ESTIMATED/ASSUMED.**

| variant | class | line | scenario | completed | mean delay (min) | max delay (min) | meet conflicts | gridlock | top hold cause | busiest section (util.) |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | existing | Union - Sarnia | moderate (locals every 60 min each way) | 16/16 | 12.0 | 35.3 | 16 | no | opposing traffic on a single-track section (173 min) | SAR.guelph~SAR.breslau (0.493) |
| baseline | existing | Union - Sarnia | heavy (locals every 30 min each way) | 28/28 | 25.4 | 60.8 | 35 | no | opposing traffic on a single-track section (657 min) | SAR.guelph~SAR.breslau (0.829) |
| evidence-only | existing | Union - Sarnia | moderate (locals every 60 min each way) | 16/16 | 20.5 | 61.3 | 14 | no | opposing traffic on a single-track section (301 min) | SAR.georgetown~SAR.guelph (0.738) |
| evidence-only | existing | Union - Sarnia | heavy (locals every 30 min each way) | 28/28 | 110.1 | 331.8 | 3 | no | no free track at SAR.malton (846 min) | SAR.georgetown~SAR.guelph (1.037) |
| planned-third-track-brampton-georgetown | planned | Union - Sarnia | moderate (locals every 60 min each way) | 16/16 | 12.0 | 35.3 | 16 | no | opposing traffic on a single-track section (173 min) | SAR.guelph~SAR.breslau (0.493) |
| planned-third-track-brampton-georgetown | planned | Union - Sarnia | heavy (locals every 30 min each way) | 28/28 | 25.4 | 60.8 | 35 | no | opposing traffic on a single-track section (657 min) | SAR.guelph~SAR.breslau (0.829) |
| hyp-georgetown-kitchener-double | hypothetical | Union - Sarnia | moderate (locals every 60 min each way) | 16/16 | 2.2 | 14.0 | 3 | no | opposing traffic on a single-track section (15 min) | UNI.union~SAR.malton (0.409) |
| hyp-georgetown-kitchener-double | hypothetical | Union - Sarnia | heavy (locals every 30 min each way) | 28/28 | 1.9 | 14.0 | 3 | no | opposing traffic on a single-track section (15 min) | UNI.union~SAR.malton (0.716) |
| hyp-western-loops | hypothetical | Union - Sarnia | moderate (locals every 60 min each way) | 16/16 | 11.9 | 35.3 | 17 | no | opposing traffic on a single-track section (168 min) | SAR.guelph~SAR.breslau (0.503) |
| hyp-western-loops | hypothetical | Union - Sarnia | heavy (locals every 30 min each way) | 28/28 | 25.1 | 60.8 | 36 | no | opposing traffic on a single-track section (646 min) | SAR.guelph~SAR.breslau (0.837) |
| hyp-union-8-track | hypothetical | Union - Sarnia | moderate (locals every 60 min each way) | 16/16 | 12.0 | 35.3 | 16 | no | opposing traffic on a single-track section (173 min) | SAR.guelph~SAR.breslau (0.493) |
| hyp-union-8-track | hypothetical | Union - Sarnia | heavy (locals every 30 min each way) | 28/28 | 25.4 | 60.8 | 35 | no | opposing traffic on a single-track section (657 min) | SAR.guelph~SAR.breslau (0.829) |
| baseline-corridor | existing | Brockville - Ottawa | hourly | 12/12 | 10.1 | 22.5 | 13 | no | opposing traffic on a single-track section (113 min) | BRK~L0 (0.62) |
| baseline-corridor | existing | Brockville - Ottawa | every 30 min | 12/12 | 14.3 | 28.0 | 18 | no | opposing traffic on a single-track section (164 min) | BRK~L0 (0.945) |
| hyp-ottawa-smiths-falls-double | hypothetical | Brockville - Ottawa | hourly | 12/12 | 8.8 | 20.2 | 5 | no | opposing traffic on a single-track section (98 min) | BRK~L0 (0.623) |
| hyp-ottawa-smiths-falls-double | hypothetical | Brockville - Ottawa | every 30 min | 12/12 | 14.0 | 50.2 | 8 | no | opposing traffic on a single-track section (124 min) | BRK~L0 (1.01) |

## Geometry validation of each built variant

| variant | edges | switches | joint defects | max joint gap (m) | spacing error (m) | unreachable pairs |
|---|---|---|---|---|---|---|
| baseline | 1122 | 383 | 0 | 0.023 | 6.4e-11 | 0 |
| evidence-only | 1055 | 343 | 0 | 0.023 | 6.4e-11 | 0 |
| planned-third-track-brampton-georgetown | 1152 | 399 | 0 | 0.023 | 6.4e-11 | 0 |
| hyp-georgetown-kitchener-double | 1148 | 391 | 0 | 0.023 | 5.8e-11 | 0 |
| hyp-western-loops | 1190 | 423 | 0 | 0.023 | 6.4e-11 | 0 |
| hyp-union-8-track | 1148 | 399 | 0 | 0.023 | 6.4e-11 | 0 |
