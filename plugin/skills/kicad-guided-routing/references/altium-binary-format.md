# Inspect a binary Altium board

Use this when a matching Altium source exists, a native writer is being evaluated, or a board-specific adapter is justified. The examples describe a common V6 stream layout inside a compound document. Other revisions and ASCII boards need a reader that understands their format.

## Identify the file format

Some older `.PCB` files already contain binary Altium data. Check for the OLE compound file signature `D0 CF 11 E0 A1 B1 1A E1` and board-specific storages. The signature alone also identifies many other file types. Use the read-only [inspector](../scripts/inspect_altium_records.py) with Python and the optional `olefile` module. Set `routing_skill_dir` to the folder containing `SKILL.md`. Write local reports outside the source directory.

```sh
python3 "$routing_skill_dir/scripts/inspect_altium_records.py" original/panel.PCB > original-records.json
python3 "$routing_skill_dir/scripts/inspect_altium_records.py" candidate/panel.PcbDoc > candidate-records.json
```

Exit 0 means the selected records could be inventoried. Exit 2 identifies missing dependencies, unreadable files or unsupported record framing. Check `missing` before interpreting empty arrays. The inspector reads a subset of native fields. It does not evaluate rule expressions, identify all pad-stack extensions or validate a file for fabrication. It decodes property bytes as Latin-1 for reversibility. Resolve non-ASCII names and wide strings with a compatible reader before mapping by name.

## Read the records

In the supported layout, each storage has a four-byte little-endian `Header` record count and a `Data` stream. Each block has a little-endian 32-bit length excluding that length field. Check the record type, block count and size, and require complete consumption of the stream. An unexpected layout needs investigation before writing. The offsets below are zero-based bytes in the payload after its length field, for the inspected V6 fields only.

| Storage | What to check |
| --- | --- |
| `Board6`, `Components6`, `Nets6` | Length-prefixed property lists. Preserve board stack and origin, component ownership and net order. Cross-reference indices are local to a document. |
| `Classes6`, `Rules6` | The rules table puts a two-byte prefix before each property block. Compare `RULEKIND`, `SCOPE1EXPRESSION`, `SCOPE2EXPRESSION`, priority, enabled state, `GAP`, `MINLIMIT`, `PREFEREDWIDTH`, `MAXLIMIT` and `EXPANSION` where present. Resolve the named class members too. |
| `Tracks6`, `Arcs6` | Type byte 4 or 1, then one block. Legacy layer byte at 0, net index at 3, component index at 7. Track endpoints begin at 13 and width at 29. Arc width is at 41. Inspect ownership and flags before treating an item as a routed trace. |
| `Vias6` | Type 3, then one block. The flags byte at 1 uses bits `0x20` and `0x40` for front and back tenting. Check nominal diameter at 21, drill at 25 and start/end layers at 29/30 when present. Check extended per-layer sizes and mask overrides separately. |
| `Pads6` | Type 2 with six blocks. In block five, top/middle/bottom shape codes are at 49–51 and plating at 60. A legacy octagon has code 3. Block six can change the effective shape or corner radius. The inspector groups plated multilayer codes and extension sizes, without guessing the final geometry. |
| `Polygons6`, `Regions6`, `ShapeBasedRegions6` | Map polygon net indices to names in this file. Validate parent references, layers, holes and any saved fill geometry separately. The inspector lists polygon assignments. The readback checker measures the copper. |

Read `layer_fields` in the board inventory. Follow `LAYER1NEXT` and the subsequent links through the active stack. The storage can also list unused layers. Compare `COPTHICK`, `DIELHEIGHT`, `DIELMATERIAL` and `DIELCONST` with the reference stackup and check alternative stack definitions in the editor. A dielectric height is only one part of the total board thickness.

Signed geometry fields in this layout use 10,000 units per mil. One unit is 2.54 nm. For example, a width of 100,000 represents 0.254 mm. Preserve precision through the transform and round once at the destination. Check layer tables independently of coordinate inversion. Legacy copper codes 1 through 32 can include graphical objects. The width histogram counts every such primitive. It cannot establish per-net compliance.

## When implementing a selective writer

1. Compare a known-good file and a controlled one-object edit for the same revision. Confirm field widths, versions and any companion streams. The [KiCad Altium parser](https://github.com/KiCad/kicad-source-mirror/blob/10.0.8/pcbnew/pcb_io/altium/altium_parser_pcb.cpp) and [record definitions](https://github.com/KiCad/kicad-source-mirror/blob/10.0.8/pcbnew/pcb_io/altium/altium_parser_pcb.h) are useful cross-checks.
2. Prove an unchanged round trip on a copy. Inventory stream paths and hash the logical contents of all streams expected to survive. Container timestamps and sector placement can vary without changing a logical stream.
3. Create a replacement set from the approved edit list. Resolve references to components, nets, polygons, classes and extended records in the destination. Where record order changes, remap dependent indices and IDs. Update counts, lengths, parent links, affected caches and rule priorities together. Preserve opaque records only when their dependencies are still valid.
4. Use a compound-file writer that supports resized and new streams. A same-length patch API cannot safely grow a stream. Build a separate candidate, reopen it, check every replacement and compare untouched logical streams. Never patch offsets in the original file.
5. If an unknown extension controls pad geometry, ownership, stackup or a rule, use a compatible writer or native editor. Record the gap explicitly. Finish with [independent verification](conversion-verification.md).
