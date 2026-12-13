# Verify the delivered Altium board

Keep the saved routed KiCad project as the reference. A clean import, matching object counts and a converter's own success message can coexist with a changed pad corner or an exposed via. Evaluate the delivered file independently.

## Reopen the candidate

1. Hash the candidate and the source revision. Record writer, reader and KiCad versions. Review [the stored Altium rules](altium-binary-format.md) before supplying any KiCad project settings to a readback.
2. Use a fresh, separate import folder per candidate. Keep CLI stderr and the import report. Reusing a footprint cache with a reset library table can change warnings. In this example `routed/` contains the reference project, `candidate/` contains the exported board and `routing_skill_dir` points to the directory containing `SKILL.md`. Select a new `check/` path on repeat runs.
3. Check layer assignments and logs before using the imported board. Preserve any project and library files created by the importer. Make a separate test copy with the same basename, matching source `.kicad_pro`, `.kicad_dru` if present, footprint table, libraries and relative dependencies. Merge any importer-specific library links required to resolve the readback. Compare effective settings, ignored checks, exclusions and net-class assignments. Copied project rules test geometry under the source constraints. Only native records or the native rule editor show which rules were delivered.

```sh
mkdir check && mkdir check/import
kicad-cli pcb import --format altium --report-format json --report-file check/import.json \
  -o check/import/panel.kicad_pcb candidate/panel.PcbDoc 2>check/import.log
```

For the test copy, duplicate the reference project into `check/test/` without editor lock files or backups. Replace **only that copy's** board with the imported file. Verify copied rules against the reference by hash. These commands assume the same coordinate frame and one project named `panel`.

```sh
python3 "$routing_skill_dir/scripts/compare_geometry.py" \
  routed/panel.kicad_pcb check/test/panel.kicad_pcb > check/geometry.json
```

## Read the geometry report

[compare_geometry.py](../scripts/compare_geometry.py) uses KiCad 10's `pcbnew` bindings. It reads saved boards without changing or refilling them. Exit 0 means no difference in the compared fields, 1 means differences and 2 means incomplete coverage or an input error. For status 2 inspect stderr and any `incomplete` entries before drawing conclusions. A changed comparison is a finding to investigate. Continue the remaining checks.

- **Objects.** The helper includes the [layout checks](routing.md#check-the-saved-stages) with routing. It counts complete pad records, including duplicate pins and unnumbered holes. Check net, layer set, plating type, primary drill, pad rotation and per-layer size, offset, shape, corner ratio and chamfer mask. Pad examples begin with reference, pin, net and position in mm. Physical sizes and margins in the additional pad checks use nm. `null` mask or paste entries mean no aperture on that face.
- **Positions.** Exact coordinate changes appear as removed and added records, including position-keyed mask and via entries. Use `tenting_counts` to see aggregate coverage. For a suspected rounding change, pair objects one-to-one within the same net, layer, width, span and drill group. Report the largest positional error separately. For different origins, verify the transform on unchanged landmarks and compare an aligned disposable copy. Never shift the delivered PCB to make a check pass.
- **Copper.** Read `regions` by layer and net. The helper unions saved fill polygons separately from zone outlines, and board and footprint keepouts by restricted item type. `xor_mm2` measures area present on exactly one board, so equal areas in different places are detected. Inspect differences locally, even tiny ones near a clearance limit. Check actual fill overlap with forbidden regions and unintended joins across independent return nets. Missing or stale fills require investigation.
- **Stackup.** Check the reported total board thickness in nm and the copper layer order. Review dielectric thickness, material, permittivity and copper thickness separately in the source stack and native layer records.
- **Limits.** Review custom primitives, complex drill stacks, text, library identity, mechanical layers, 3D models, zone priorities, editable polygon ownership, thermal settings and disabled rules separately. Native tent flags and effective openings can differ. The inspector and the comparator cover complementary fields. Neither performs DRC.

## Check saved copper and a test refill

Run the same inspection on the reference and readback. KiCad 10 supports the following [DRC options](https://docs.kicad.org/10.0/en/cli/cli.html#_pcb_drc). Keep separate reports. The second run refills in memory and omits `--save-board`.

```sh
kicad-cli pcb drc --severity-all --all-track-errors --format json \
  -o check/source.json routed/panel.kicad_pcb
kicad-cli pcb drc --severity-all --all-track-errors --format json --refill-zones \
  -o check/source-refill.json routed/panel.kicad_pcb
kicad-cli pcb drc --severity-all --all-track-errors --format json \
  -o check/saved.json check/test/panel.kicad_pcb
kicad-cli pcb drc --severity-all --all-track-errors --format json --refill-zones \
  -o check/refill.json check/test/panel.kicad_pcb
python3 "$routing_skill_dir/scripts/drc_summary.py" --require-all \
  check/source.json check/source-refill.json check/saved.json check/refill.json
```

Compare opens, rule errors, warnings and exclusions independently. Match a violation by type, affected nets, unordered item pair and location. Importers can regenerate UUIDs or report the two objects in reverse order. Investigate errors that vanish on refill as well as errors that remain. In particular, a refill can clear pad-to-zone conflicts while a rounded replacement for a chamfered pad still violates pad-to-track clearance.

**Verify the refilled geometry when pours matter.** A missing keepout can leave the saved fill intact and let a later refill put copper in a forbidden area without any DRC error. Duplicate the entire test project into a fresh `check/repour/` folder. The command below saves only the disposable copy.

```sh
kicad-cli pcb drc --severity-all --all-track-errors --format json --refill-zones --save-board \
  -o check/repour.json check/repour/panel.kicad_pcb
python3 "$routing_skill_dir/scripts/compare_geometry.py" \
  routed/panel.kicad_pcb check/repour/panel.kicad_pcb > check/repour-geometry.json
```

For each fill, compare `before_in_source_keepouts_mm2` and `after_in_source_keepouts_mm2` in both geometry reports. Both values use the original board and footprint pour restrictions. Examine increases at their actual locations, accounting for roundoff at shared edges. A region excluded by user instruction alone must also be checked against the agreed boundaries.

When investigating a suspected loss, save and reload a control and a copy with just one feature restored. Use identical rules and fills. An improvement in that copy identifies a likely cause. Correct the export process and rerun on a fresh candidate before reporting a fix.

## State the evidence

When Altium Designer is available, open the exact file, check rule precedence and layer stack, run DRC with stored fills, repour a separate copy, rerun DRC and verify save/reopen. Check schematic links or parity only with a matching schematic. If only KiCad readback was possible, state that native Altium validation remains outstanding.

Deliver the candidate path and revision, source and reader versions, counts before and after refill, unexplained differences, accepted losses, untested features and report paths. Label candidates with unresolved electrical or fabrication changes as experimental. Keep the last verified source and any previous acceptable export available.
