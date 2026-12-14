# Import and routing techniques

## Inspect the conversion

Identify the Altium format by its contents or a successful parser probe. Older files can have a `.PCB` extension. On a KiCad installation with PCB import support, check the local command help and import into an empty working directory. Substitute actual paths in the examples. [KiCad CLI manual](https://docs.kicad.org/10.0/en/cli/cli.html)

```sh
kicad-cli pcb import --format altium --report-format json --report-file work/import.json -o work/panel.kicad_pcb source/panel.PcbDoc
```

Compare the import with the source footprint and layer views. A connector can arrive as an SMD land superimposed on a drilled object. Inspect the pin number, net, drill, top and bottom copper, plating and mask. If a plated pin is intended and the repair is authorized, preserve the pin center, drill diameter and top land, then verify the bottom annular ring. Apply the same diagnosis individually to slots or mounting holes. A ring of keepout strokes can mark the perimeter of an area that should exclude copper throughout its interior. Determine from the mechanical source whether it is also a physical cutout.

## Choose paths on the board

PCBRouteAgent separates board-level planning from detailed routing and feeds failed attempts back to the plan. PCBWorld works with individual net, line and via actions and board feedback. For a guided-routing job, borrow these ideas by recording the chosen geometry and measuring each attempt. The two repositories are conceptual references and require no installation for this workflow. [PCBRouteAgent](https://github.com/chip-ai-agent/PCBRouteAgent) · [PCBWorld](https://github.com/LGAI-Research/PCBWorld)

| Board feature | Routing decision |
| --- | --- |
| Repeated key, diode or LED cells | Connect each key to its diode and each LED to its series resistor locally. Check the actual pin and net mapping before repeating a pattern. Footprints can be rotated, mirrored or internally commoned. |
| A bank of displays or a keyboard matrix | Reserve lanes by signal between pad rows. Give the long segment or scan signals a continuous passage. Use short branches and stagger the via escapes where lanes cross. |
| Supply and return | Identify each supply and its matching return. Place the route near its loads and decouplers. In one two-layer panel, signals were 0.254 mm, power and return were 0.508 mm, and minimum copper clearance was 0.254 mm. Choose values from the current design and its operating requirements. |
| Tight connector breakout | Work from the actual pad face and drill geometry. A through-hole pad can carry the route between layers when its plated barrel connects them. An SMD pad needs a trace to a suitable via for a layer change. |

An explicit stroke can be recorded as a short sequence. In this illustrative example both pads are on the front, both belong to `SCAN3`, and coordinates are in board millimetres.

```text
U1.4 at (18,10) on F.Cu
F.Cu to (20,10) → through via → B.Cu to (20,14)
through via at (20,14) → F.Cu to J1.3 at (22,14)
```

Resolve the pad IDs against the board, including duplicate pad numbers on one footprint. Check the full copper width along the selected path, the via annulus on the layers it spans, board-edge and hole clearances, and applicable keepouts. Two parallel 0.254 mm and 0.508 mm tracks need at least **0.635 mm between centerlines** for a 0.254 mm edge clearance. Keep a blocked stroke out of the working board until its replacement is ready. Record the net, layer, obstructing item and coordinates. Adjust the local bend, lane or via and retry. Split a same-net track at a branch landing when needed for KiCad to recognize the junction.

## Two layers: assign space before drawing

1. Inventory the actual netlist, pin faces, keepouts, locked routes, class overrides, high-current loops, impedance and length constraints. Record which nets can use a plane and which must already connect before fill. Ask about unresolved constraints; a width alone is not a current rating.
2. Mark bottlenecks such as a one-track gate between drills. Budget widths **and** both edge gaps. Parallel lines require center distance `(w1 + w2)/2 + clearance`; a via next to a line uses the via diameter in place of one width. Check hole rules separately. Reserve power/return pairs, long buses and critical exits before a repeated local branch consumes their only passage.
3. Pick preferred directions, for example front horizontal and back vertical for crossing buses. Reverse if the pad field warrants it. Allow local exceptions to avoid extra vias. Route a representative short cell, then check net mapping, side, rotation, repeated pins and obstacles at every copy. Do not infer the side or swap nets from a mirror transform.
4. Work from constrained connector escapes out to the agreed lanes. Complete the reserved trunks, then connect matrix branches and remaining point-to-point nets. Check each group against **all** accepted groups. Preserve what passes. On a conflict revise only declared coordinates from the last accepted baseline. If those edits cannot solve it, reconsider the channel assignment rather than asking a script to pick a detour.

### Example: staggered four-pin breakout

Suppose front SMD centers are `(10,10)`, `(11,10)`, `(12,10)`, `(13,10)` mm, land size 0.5 × 1.2 mm. The four nets run to back-layer lanes at the same x. Explicitly choose the following four front vertical segments, each followed by a 0.6/0.3 mm through via and a back vertical segment. No path between via sites is implied.

| Pin | Net | Via center (mm) | Back handoff (mm) |
| --- | --- | --- | --- |
| J1.1 | A | (10,12) | (10,17) |
| J1.2 | B | (11,13) | (11,17) |
| J1.3 | C | (12,12) | (12,17) |
| J1.4 | D | (13,13) | (13,17) |

At 0.254 mm signal width and 0.254 mm clearance, adjacent via-to-track center spacing must be at least 0.681 mm. The 1 mm lane pitch clears that local test, not every rule. Check actual pads, board boundaries, drills and fan-out against the board rules. Inspect via tenting and return-current continuity separately. The example is not a universal connector footprint.

### Multiple planners, one writer

Give each planner a baseline hash, owned nets or bounded region, reserved lanes, allowed layers, forbidden areas and exact interface pins. Handoffs include net, x/y in board mm, layer, width and who owns each via. For example, the breakout owner ends `B` at `(11,17)` on `B.Cu`, width `0.254`; only that owner writes the via at `(11,13)`. Another owner starts at `(11,17)` without a via. Exchange plan files, not independently modified boards. Reject stale baselines or mismatched handoffs. One integrator checks endpoints, merges **declared** primitives, audits the saved board and runs whole-board DRC. Assign any conflict to its owner for a new plan.

### Quality beyond the error count

Record errors, opens, warning categories, exclusions and disabled rules separately. Measure per-net and per-layer centerline length, via count and actual width distribution; flag unnecessary stubs, neck-downs, excessive transitions and detours for human review. Do not let a score choose a route. Inspect both sides of signal layer changes for a nearby return path on the correct domain. After filling, check for broken return corridors, slots under a signal, islands, narrow copper necks and inadequate thermal connections. Never join isolated returns to fix a missing reference. DRC does not establish EMC, impedance, power integrity or production readiness.

## Check the saved stages

Use separate directories for the pre-pour and post-pour projects. On KiCad 10, the first command inspects the routed board as saved. The second refills and writes the board in the **post-pour working copy**, after the intended zones have been defined. Check the local CLI help on another release. [KiCad DRC options](https://docs.kicad.org/10.0/en/cli/cli.html#_pcb_drc)

```sh
kicad-cli pcb drc --severity-all --all-track-errors --format json -o pre/drc.json pre/panel.kicad_pcb
kicad-cli pcb drc --refill-zones --save-board --severity-all --all-track-errors --format json -o post/drc.json post/panel.kicad_pcb
```

Read the reports even when the CLI exits successfully. Check whether connectivity, shorts, clearance and requested width rules were active. If a required check was disabled, measure the constraint separately or report the gap. Review artwork findings on their own merits. Fix a silkscreen collision by moving the authorized text while preserving the component origin. Keep rule severities, ignored checks and exclusions visible. Request schematic parity with `--schematic-parity` when the stage includes a matching KiCad schematic and the comparison is required. Record whether that check ran alongside its finding count.

Run the two read-only helpers from the board's working directory. Set `routing_skill_dir` to the directory containing this skill's `SKILL.md`. The host supplies that directory when it loads the skill. The example below uses a local checkout. [DRC report helper](../scripts/drc_summary.py) · [Layout comparison helper](../scripts/compare_layout.py)

```sh
routing_skill_dir="/path/to/kicad-guided-routing/plugin/skills/kicad-guided-routing"
python3 "$routing_skill_dir/scripts/drc_summary.py" --require-all pre/drc.json post/drc.json
python3 "$routing_skill_dir/scripts/compare_layout.py" imported/panel.kicad_pcb pre/panel.kicad_pcb
python3 "$routing_skill_dir/scripts/compare_layout.py" --same-routing pre/panel.kicad_pcb post/panel.kicad_pcb
```

- The DRC helper needs only Python 3. It groups active errors, warnings and exclusions for violations, missing connections and parity findings. Exit 0 means zero active entries in the supplied reports, 1 means active findings, and 2 means an input or coverage problem. `--require-all` checks that KiCad recorded all severity classes. Older reports may omit coverage metadata. In that case use the recorded invocation and inspect the report.
- The layout helper uses the Python interpreter supplied with compatible KiCad `pcbnew` bindings. It compares component placements and named pad locations. Coincident copies with the same parent, pin number and net count as one electrical landing. The raw pad counts are displayed so an approved connector repair remains visible. `--same-routing` also compares segment, arc and via geometry including layer, width and drill. Differences use millimetres. Exit 1 identifies a difference and exit 2 an unreadable input or unavailable binding. A GUI or IPC client can compare the same fields when the binding is unavailable.
- Inspect drill plating, pad shapes, board outlines, artwork and zone fills separately. For each region, verify that the filled polygons have area on the intended layers and zero overlap with forbidden areas. Check the physical gap between independent pours. A panel with a main `0V` board and an isolated `0V-1` daughterboard can use two distinct double-sided pours and leave a connector-only region bare when that is the agreed design.
