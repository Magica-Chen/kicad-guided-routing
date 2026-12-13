---
name: kicad-guided-routing
description: "Route a placed KiCad or imported Altium PCB using explicit tracks and vias. Use for manual routing, DRC before and after pours, isolated ground regions, or returning a routed KiCad board to Altium and checking the editable .PcbDoc."
---

# Guided PCB routing in KiCad

For Altium export or verification of a returned `.PcbDoc`, start at [Return to Altium](#return-to-altium) with the saved board. For routing, start from the placed board and its netlist. Use the user's constraints for placement, trace width, clearance, layer use and copper pours. A request to use PCBWorld or PCBRouteAgent *ideas* can be fulfilled by planning channels and using local feedback. When autorouting is prohibited, choose each path explicitly. Limit EDA Agent or other integrations to inspection, explicit edits, verification and export.

## Establish a baseline

- Start from a recoverable source. When a backup is requested, make it before the first edit, include the original schematic, PCB, project and local libraries, and verify its contents against the originals. Import or edit in a separate working directory.
- Record the outline, cutouts, keepouts, layer stack, reference positions, sides, rotations and electrical pad locations. Resolve real ambiguities such as a possible mounting hole with no plating information, or two electrically separate returns on one panel. Existing source copper and net-ties are part of the design.
- Carry the matching `.kicad_pro`, `.kicad_dru`, footprint library table and referenced libraries with each KiCad checkpoint when present. Keep the project basename. Configure the specified clearance and net widths. If the user requires an exact width, enforce or measure it on the actual tracks as well as setting the net-class preference.
- If a return to Altium is planned, retain the untouched Altium source, the first KiCad import, layer map, importer diagnostics and a record of approved changes. These distinguish import losses from routing edits.

## Route in groups

Identify repeating local connections, buses, supplies and interface escapes. Reserve the tight passages first. Pick a net, endpoints, layer, bends and via locations. Write those explicit primitives in the editor or with a compatible board API. Check the group, keep the legal geometry and revisit the conflict coordinates. Use the worked two-layer example when planning a dense board. [Import and routing techniques](references/routing.md)

## Verify before and after filling

1. Run KiCad DRC on the saved routed board with the intended project rules. Check unconnected items separately from rule violations. For a fully wired pre-pour checkpoint, verify the connections with the proposed fills absent. For a design that intentionally relies on a plane, identify which nets still depend on it.
2. Save the pre-pour board and report. If the user asked for notification before filling, send the actual counts **at this point**. Continue with an already authorized pour. Pause if the user requested approval or if a region's net is unresolved.
3. Apply the agreed region, net and layer mapping, refill, save and reload. Check the **filled copper** on each layer against excluded regions, board edges and isolated domains. Rerun DRC. Report outstanding warnings, exclusions or opens and distinguish connectivity from schematic parity.

The routing reference includes the DRC commands and helpers for comparing snapshots and summarizing reports. For a live editor connection or a populated STEP assembly, follow [Live KiCad and handoffs](references/handoffs.md).

## Return to Altium

Only export when requested. Follow [Altium export](references/altium-export.md) to choose a compatible writer, a source-preserving update or the Altium Import Wizard. For native binary records, see [Altium binary format](references/altium-binary-format.md). The included scripts are read-only.

For an existing candidate or after writing a new file, follow [conversion verification](references/conversion-verification.md). Check the actual saved file against the routed source, including pad corners, solder mask, keepouts, stored rules and the DRC results before and after a test refill. Report losses and distinguish KiCad readback from testing in Altium Designer.
