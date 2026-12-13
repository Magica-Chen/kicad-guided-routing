# Return a routed KiCad board to Altium

Use this workflow when the user wants an editable Altium PCB. If they already supplied a candidate to check, go directly to [verification](conversion-verification.md). Keep the routed KiCad board intact. An export request alone gives no reason to reroute, replace footprints, change the schematic or refill the source.

## Identify the inputs and the intended change

1. Choose the requested saved revision, such as the approved post-pour checkpoint. Record its hash, KiCad version, project, custom rules, libraries, external models and any placement or pad repairs. Keep the original basename in its own directory.
2. If a matching Altium source exists, compare its first unedited KiCad import with the routed revision. Record which objects were meant to change. When the initial import is missing, recreate it separately with a known importer and layer map. Document differences already present at import.
3. Make a small mapping table in the work area. For each edited object record its source owner and ID, reference, pin, net, layer or span, coordinates, geometry, intended change and how to check it. Keep duplicate pins and standalone primitives distinct. Use three non-collinear landmarks to verify origin, orientation, scale and handedness. Check the coordinate transform on additional unchanged pads.
4. Write a new candidate in a fresh folder. Save the writer version, options, warnings and loss report beside it. Keep separate candidates for comparison. The requested output may be just a board. Produce a project, schematic, libraries or embedded models only when the task includes them.

## Choose the export method

| Available resources | Practical approach |
| --- | --- |
| Original Altium board of this revision and a writer that can preserve its records | Start from a copy of that board. Replace only the approved changes and dependent records. This can retain library links, component IDs, stackup, drawings and other native content. |
| KiCad source without a reliable matching Altium original | Use a writer supporting this KiCad version, number of layers, pad stacks, rules, zones and target file version. Construct fresh Altium objects from the mapped design. Check that footprints, pads and nets are editable, and inspect conversion losses. |
| Altium Designer with a compatible KiCad Importer extension | Use **File → Import Wizard → KiCad Design Files** in a new project. Inspect the layer mapping and import log, then save a new binary PCB document. Native validation is valuable for candidates from any method. [Altium Import Wizard](https://www.altium.com/documentation/altium-designer/design-tools-interfacing/kicad-import) |

Respect the user's choice of tools. These procedures require no particular third-party converter. If writing a board-specific adapter, first prove its record handling on the target revision using [the binary guide](altium-binary-format.md). If no route can produce a trustworthy editable file, preserve the verified KiCad project and state exactly what remains, including the applicable native import steps. Renaming a KiCad board or delivering only fabrication plots cannot satisfy an editable-board request.

## Apply changes without losing the source design

- **Identity.** Match footprints by stable IDs and confirm unique reference, position, orientation, side and pin mapping. A conversion can generate new UUIDs. Disambiguate repeated pad numbers by position and layer. Resolve renamed, split or merged nets from the circuit and approved edits. Never assign them by enumeration order.
- **Routing.** Translate only the affected copper tracks, arcs, via spans, sizes and drill values. Validate arc sweep and back-side mirroring. Preserve non-routing items held in the same streams, including board graphics, footprint strokes, mask apertures and keepouts. Account for tracks deleted or split during routing. Check for duplicate copper after replacement.
- **Pads and mask.** Preserve chamfer positions and ratios, corner radii, copper on each layer, drill shape, offset, plating and paste or mask openings. Distinguish a mask-only aperture from a free copper pad. Resolve per-side via tenting and effective pad expansion with board defaults applied. Preserve explicit zero overrides. A hole repair may require replacing two superimposed records with one plated pad and removing the obsolete drill.
- **Zones.** Map editable polygons by net, layer, region and priority. Carry cutouts, islands, reliefs, direct connections and applicable restrictions on both the board and the footprints. Preserve saved fills where supported. Mark a recomputed fill or an unpoured outline explicitly. Keep exclusion areas, slots and actual board cutouts distinct.
- **Constraints.** Translate scopes, class membership, priorities and enabled states as well as values. For an exact track width set minimum, preferred and maximum to that width for the intended nets. A preferred width alone allows future edits to break the requirement. Preserve a range when the source permits one. Check copper clearance, edge clearance, drills, via styles, mask expansion and polygon connection rules separately. Inspect custom KiCad rules even when the project has matching net classes.

For each class of objects, log what was preserved, rewritten, omitted or left unverified, with counts, affected IDs and reasons. A missed electrical constraint or changed pad is material even if the count of pins or tracks matches. Use [independent conversion checks](conversion-verification.md) on the actual output before calling it verified.

## Design references

The [pcbferry writer notes](https://github.com/MrCloudy2/pcbferry/blob/v0.3.1/k2a/README.md) explain native records and readback. [Fenolite's conversion guide](https://github.com/lgili/Fenolite/blob/v0.7.0/docs/conversion.md) illustrates reporting losses by item and comparing the result. Their supported features vary with version. Neither project is installed or invoked by this skill.
