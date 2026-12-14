# Two layers, two plans, two different checks

Run from the source root with KiCad 10 `pcbnew` and `kicad-cli` (tested on 10.0.8). Provide a **new** output folder. The replay copies the baseline, settings, exact-width rules and shared `Demo.pretty` footprint into an isolated tree. It never calls a router, generates a detour, scores alternatives or selects a plan.

```sh
python3 examples/crossing/replay.py crossing-run
```

The 38 × 28 mm demonstration board has 12 plated test points on six nets, a pre-existing front power rail, no zones, and five open connections. The front layer carries two straight rows. Two signals (`DATA` and `ESC`) each change layers twice to cross the power rail. The bottom layer carries the return. Signal width is 0.254 mm, supply and return widths are 0.508 mm, and the minimum clearance is 0.254 mm. Each fixed JSON plan adds 12 segments and four 0.6/0.3 mm through vias to the **same** input, not to the preceding output.

| Saved board | Audit vs `attempt.json` | Audit vs `revision.json` | DRC rule errors | Opens |
| --- | --- | --- | ---: | ---: |
| Baseline | — | — | 0 | 5 |
| Attempt | match | mismatch | 3 | 0 |
| Revision | mismatch | match | 0 | 0 |

All three KiCad 10.0.8 runs gave zero warnings and zero exclusions. Check `ignored_checks` in each full report; no schematic comparison was run. The replay preserves both boards and reports even though a rejected attempt is expected. A mismatch is expected **only** for crossed inputs, not a malfunction of the writer. The two errors of interpretation this prevents are treating a matching plan as DRC approval, and accepting an arbitrary DRC-passing board as the planned board.

## How to read the feedback

In `attempt/details.json`, the three `clearance` entries describe one neighbourhood on `F.Cu`. The two slopes and the horizontal span of `DATA` approach `PWR`. The centerlines at y = 16.4 and 17.0 mm leave `0.600 − (0.254 + 0.508)/2 = 0.219` mm of copper gap, 0.035 mm short. The revision specifies `(17.2,16.2)` and `(23.2,16.2)` instead of `(17.4,16.4)` and `(23,16.4)`. That leaves 0.419 mm at the parallel span while retaining the diagonal angles. The authored bend change affects **three** straight segments; the crossed audits show three missing and three extra, not six unrelated changes. No script computes those revised bends.

`summary.json` is a quick index. Consult the raw `drc.json`, `details.json` and both `audit-*.json` reports under the relevant stage. To examine the baseline in the working copy:

```sh
s=plugin/skills/kicad-guided-routing/scripts
python3 "$s/board_inspector.py" crossing-run/baseline/crossing.kicad_pcb --net PWR --net DATA
python3 "$s/drc_summary.py" --require-all crossing-run/revision/drc.json
```

See [explicit plans](../../plugin/skills/kicad-guided-routing/references/explicit-plans.md) for the writer, audit scope and fixed-template API. This is a controlled replay, not an autonomous planner or a manufacturing design.
