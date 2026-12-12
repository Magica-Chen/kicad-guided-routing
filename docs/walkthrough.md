# Verify a two-pad board

The example is a 24 × 10 mm two-layer board with two plated test points. Both pads belong to the net `SIGNAL`. TP1 is at (10, 10) mm and TP2 is at (24, 10) mm. The routed snapshot adds a single 14 mm front-copper segment. The matching footprint was drawn for this example and ships with it. [Example files](../examples/two-pads)

## Reproduce the reports

Run from the repository root. The commands generate new reports in the current directory, so the distributed examples stay available for comparison.

```sh
kicad-cli pcb drc --severity-all --format json -o placed-check.json examples/two-pads/placed.kicad_pcb
kicad-cli pcb drc --severity-all --format json -o routed-check.json examples/two-pads/routed.kicad_pcb
python3 plugin/skills/kicad-guided-routing/scripts/drc_summary.py --require-all placed-check.json
python3 plugin/skills/kicad-guided-routing/scripts/drc_summary.py --require-all routed-check.json
```

| Native board | Active rule violations | Unconnected entries | Report helper exit |
| --- | ---: | ---: | ---: |
| Placed | 0 | 1 | 1 |
| Routed | 0 | 0 | 0 |

Both native boards have zero rule violations. The separate unconnected section identifies the unfinished route. The report also lists the checks ignored by the current KiCad configuration. `--require-all` verifies that the report included errors, warnings and exclusions. The helper exits 2 when it cannot read the report or confirm requested coverage.

## Compare geometry

```sh
python3 plugin/skills/kicad-guided-routing/scripts/compare_layout.py examples/two-pads/placed.kicad_pcb examples/two-pads/routed.kicad_pcb
python3 plugin/skills/kicad-guided-routing/scripts/compare_layout.py --same-routing examples/two-pads/placed.kicad_pcb examples/two-pads/routed.kicad_pcb
```

The first comparison exits 0 because the footprints and pin locations match. The second exits 1 and identifies the added track. Use this stricter check between pre-pour and post-pour checkpoints when the only intended change is the copper fill. The comparison covers tracks, arcs and vias. Inspect actual zone polygons, pad shapes, plating, mask and outline separately.

## Try the routing task

Copy the entire `examples/two-pads/` directory to a working directory. Open the placed board there or give the assistant the copy's path. Try this prompt with your chosen host.

> Use the guided routing skill. Connect TP1 pad 1 to TP2 pad 1 on F.Cu with a 0.254 mm track. Preserve both test point locations. Save a routed copy, run KiCad DRC and tell me the rule violation and unconnected counts.

For a real panel, list the ground nets and outline of each region before filling. A ground island can lie on the wrong side of a panel boundary even when DRC reports zero violations. [Routing and zone verification](../plugin/skills/kicad-guided-routing/references/routing.md)
