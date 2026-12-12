---
name: kicad-guided-routing
description: "Route an already placed PCB in KiCad using explicit tracks and vias. Use for native KiCad or imported Altium boards, especially manual routing, DRC before copper pours, and separate ground domains."
---

# Guided PCB routing in KiCad

Start from the placed board and its netlist. Use the user's constraints for placement, trace width, clearance, layer use and copper pours. A request to use PCBWorld or PCBRouteAgent *ideas* can be fulfilled by planning channels and using local feedback. When autorouting is prohibited, choose each path explicitly. Limit EDA Agent or other integrations to inspection, explicit edits, verification and export.

## Establish a baseline

- Start from a recoverable source. When a backup is requested, make it before the first edit, include the original schematic, PCB, project and local libraries, and verify its contents against the originals. Import or edit in a separate working directory.
- Record the outline, cutouts, keepouts, layer stack, reference positions, sides, rotations and electrical pad locations. Resolve real ambiguities such as a possible mounting hole with no plating information, or two electrically separate returns on one panel. Existing source copper and net-ties are part of the design.
- Carry the matching `.kicad_pro`, `.kicad_dru`, footprint library table and referenced libraries with each KiCad checkpoint when present. Keep the project basename. Configure the specified clearance and net widths. If the user requires an exact width, enforce or measure it on the actual tracks as well as setting the net-class preference.

## Route in groups

Identify repeating local connections, buses, supplies and interface escapes. Reserve the tight passages first. Pick a net, endpoints, layer, bends and via locations. Write those explicit primitives in the editor or with a compatible board API. Check the group, keep the legal geometry and revisit the conflict coordinates. Use the worked two-layer example when planning a dense board. [Import and routing techniques](references/routing.md)

## Verify before and after filling

1. Run KiCad DRC on the saved routed board with the intended project rules. Check unconnected items separately from rule violations. For a fully wired pre-pour checkpoint, verify the connections with the proposed fills absent. For a design that intentionally relies on a plane, identify which nets still depend on it.
2. Save the pre-pour board and report. If the user asked for notification before filling, send the actual counts **at this point**. Continue with an already authorized pour. Pause if the user requested approval or if a region's net is unresolved.
3. Apply the agreed region, net and layer mapping, refill, save and reload. Check the **filled copper** on each layer against excluded regions, board edges and isolated domains. Rerun DRC. Report outstanding warnings, exclusions or opens and distinguish connectivity from schematic parity.

The routing reference includes the DRC commands and two read-only helpers for comparing snapshots and summarizing reports. For a live editor connection, an Altium return file or a populated STEP assembly, follow the relevant section of [Live KiCad and handoffs](references/handoffs.md).
