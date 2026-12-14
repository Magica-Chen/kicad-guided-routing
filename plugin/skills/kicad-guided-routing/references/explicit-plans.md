# Explicit plans and DRC feedback

Use the strict policy in [the skill](../SKILL.md#strict-no-autorouting-mode) throughout planning, not only while writing. A complete route plan and an engine-generated plan can look identical. Keep a record of the planner, baseline, rule files, expanded plan, tool calls, rejected attempts and saved results. Hash inputs **before** applying each plan. An audit checks the saved projection, not authorship.

## Inspect and plan

Use Python 3 with KiCad 10 `pcbnew` (tested on 10.0.8). Set `s` to the `scripts` directory next to this skill's `SKILL.md`. The following commands assume a baseline and an empty candidate directory already populated with the matching project settings, rules, footprint table and libraries. Keep the same basename and relative library paths. Never edit a file concurrently with the GUI.

```sh
python3 "$s/board_inspector.py" base/panel.kicad_pcb --net SCAN3 --net GND > pads.json
```

Omit `--net` for all pads and existing routes. `metrics_by_net` summarizes existing copper: centerline lengths by layer (including arcs, no via barrels), track counts by width and via counts. Coincident primitives count separately; these totals are not pin-to-pin delays or an optimization score. Check pad UUID, actual drill, attribute, orientation and per-layer lands. The drawing bounds include stroke width. Pad summaries and bounds do **not** encode arbitrary shapes, copper cutouts, keepout interiors or an obstacle map. Inspect the source, rules and [routing constraints](routing.md) as well. Board entry points are millimetres in the original frame, not screen pixels.

A plan is one JSON object, not routing instructions in prose. This example explicitly connects two front pads on `SCAN3` by a back segment. There is no inferred via, net, corner or layer change.

```json
{
  "tracks": [
    {"net":"SCAN3", "layer":"F.Cu", "width_mm":0.254, "points":[[18,10],[20,10]]},
    {"net":"SCAN3", "layer":"B.Cu", "width_mm":0.254, "points":[[20,10],[20,14]]},
    {"net":"SCAN3", "layer":"F.Cu", "width_mm":0.254, "points":[[20,14],[22,14]]}
  ],
  "vias": [
    {"net":"SCAN3", "at":[20,10], "diameter_mm":0.6, "drill_mm":0.3},
    {"net":"SCAN3", "at":[20,14], "diameter_mm":0.6, "drill_mm":0.3}
  ]
}
```

- One or both groups, at least one primitive. Each consecutive point pair is a separate straight segment. Use enabled `F.Cu`/`B.Cu` and exact existing net names. Through vias always span front to back. No blind vias, new arcs, zone edits, deletions or implicit connections.
- Exactly representable multiples of 0.000001 mm (1 nm), each coordinate within ±1000 mm. Positive widths, diameters and drills up to 100 mm; drill smaller than diameter. Duplicate JSON keys, unknown fields, non-finite numbers and zero-length strokes are errors. These are software limits, **not** board rules. Use decimal JSON literals; avoid passing through a binary-float millimetre conversion in KiCad.

## Fixed geometry templates

With `scripts` on the Python import path, use the following helpers to record a repeated motif. Here the net, transform, pin mapping and side are decided in advance. `pad(board, 'U1', '4')` returns `{'at': [x,y], 'net': name}` for one unambiguous pad. For repeated pin numbers inspect each landing instead of choosing the first.

```python
from explicit_geometry import F, B, V, transform, validate

unit = {'tracks': [F('SCAN3', 0.254, [(0,0), (2,0)]),
                   B('SCAN3', 0.254, [(2,0), (2,4)]),
                   F('SCAN3', 0.254, [(2,4), (4,4)])],
        'vias': [V('SCAN3', (2,0), 0.6, 0.3), V('SCAN3', (2,4), 0.6, 0.3)]}
plan = transform(unit, offset=(18,10), rotate=0, mirror=False)
tracks_nm, vias_nm = validate(plan)
```

`transform` first negates x if mirrored, then rotates clockwise about (0,0) in board coordinates (y down, 0/90/180/270 degrees), then translates. It never swaps copper layers or relabels nets. Recheck pad alignment and the intended net on every copy. Fixed bus pitch, prescribed shifts and transforms are allowed. Do not enumerate shifts, score alternatives or adapt offsets to obstacles in code. Save the fully expanded JSON before writing.

## Write once and check twice

```sh
python3 "$s/explicit_geometry.py" base/panel.kicad_pcb plan.json trial/panel.kicad_pcb
python3 "$s/audit_plan.py" base/panel.kicad_pcb plan.json trial/panel.kicad_pcb > trial/audit.json
kicad-cli pcb drc --severity-all --all-track-errors --format json -o trial/drc.json trial/panel.kicad_pcb
python3 "$s/conflict_report.py" trial/drc.json --board trial/panel.kicad_pcb > trial/details.json
python3 "$s/drc_summary.py" --require-all trial/drc.json
```

1. The [writer](../scripts/explicit_geometry.py) adds the plan to a copy. It requires an existing output directory and hard-link support for exclusive, non-replacing publication. It does not copy settings, refill zones, check clearance or change the source. `execute(input_path, plan, output_path)` returns segment and via counts, not a sign-off.
2. The [auditor](../scripts/audit_plan.py) reloads both boards. It requires **baseline multiset + expanded plan = saved routes**, including multiplicities. Compare net, layer, unordered endpoints and width, arc midpoints, via center, drill, type, span and diameters per enabled layer in integer nm. It also checks placement, named pad locations and layer stack. Equal copper area or merged collinear segments do not suffice. It does not compare UUIDs, full pad shapes, outline, rules, pours or file bytes. Exit 0 matches, 1 differs, 2 is a usage/input failure. It shares input validation with the writer: review the expanded plan independently.
3. The [conflict reader](../scripts/conflict_report.py) preserves raw descriptions and report units. `--board` enriches tracks, arcs and vias by UUID; use the **exact** board that produced this report, not a later save with reused IDs. A reported position is not necessarily a closest point. Recognized English clearance descriptions give `required_mm`, `actual_mm`, `deficit_mm`; uncertain values are `null`, not zero. `--errors-only` filters out warnings and exclusions; retain the complete report. Exit 0 means extraction succeeded even when there are errors. Do not accept a report just because a process exited successfully.
4. Stop on audit mismatch. For clearance violations the planner revises the plan from the recorded baseline; no script retries with guessed coordinates. Give the iteration a fixed budget, stop on recurrence and escalate contradictory constraints. Review all errors, opens, warnings, exclusions and ignored checks. Only promote a checked snapshot. [Pre- and post-fill procedure](routing.md#check-the-saved-stages).
