# Live KiCad and handoffs

## Connect to the intended editor

Open the working `.kicad_pcb` in PCB Editor. Where the launcher is on the path, `pcbnew path/to/panel.kicad_pcb` opens it. Enable the IPC API in KiCad preferences if the user wants a live connection. Query available sessions or use the IPC endpoint reported by the running instance. Ping it and identify the open document by its full path or project identity before issuing edits. This matters when an original, a routed copy and a 3D copy share a basename. A live KiCad or EDA Agent connector can do the same checks. [KiCad IPC API](https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/)

For example, an EDA Agent bridge can expose `kicad_ping` and a board-info operation. A KiCad IPC client can list open PCB documents and ask the matched editor to open its 3D Viewer with the action `common.Control.show3DViewer`. Check the action response.

Use one writer per working board. For live edits, commit the edits and save before disk-based DRC. For offline edits made while an editor is open, work from a saved copy. Before publishing, check for unsaved GUI edits and external disk changes, then reload the verified result in its intended editor.

## Return an editable Altium board

Use a writer or Altium import workflow that supports the source version and target stackup. In Altium Designer with the KiCad Importer extension, choose **File → Import Wizard → KiCad Design Files** and save the converted board as a new `.PcbDoc`. For a board-specific native writer, retaining original library, footprint and layer records can reduce translation losses. [Altium KiCad import guide](https://www.altium.com/documentation/altium-designer/design-tools-interfacing/kicad-import)

Open or freshly re-import the delivered file in a separate directory. Compare positions, face and pin nets, pad shapes and plating, track geometry and widths, via spans and drills, keepouts and actual copper fills by region. Account for an origin or axis change before measuring deviations. Check that polygons remain editable if the user needs to repour them. Read the translated rule definitions and repeat electrical checks. If validation used KiCad re-import, identify that method. Report opening or DRC in Altium only when it was actually performed.

## Deliver a populated STEP assembly

1. Inventory the populated placements, DNPs, and mechanical items. Check source and library model links before sourcing parts. Agree on substitutes when exact mechanical fit matters or a complete visual assembly is requested. A model list by reference can distinguish manufacturer parts, standard packages and visual approximations.
2. Attach models in a dedicated board copy. Match pitch, pin count, pin 1 or polarity, pad centers and body dimensions. Inspect connectors for mating direction and underside parts for mirroring and standoff. Preserve board thickness, drilled holes and mechanical cutouts from the actual board. Use project-relative paths such as `${KIPRJMOD}/models` for included models, and record any standard-library dependencies.
3. Export a standalone STEP and open it in a second STEP reader. Count placed **instances**, including repeated models, and verify both board faces, connector positions, dimensions and holes relevant to the mechanical use. Check exporter warnings against the affected geometry. If a decorative layer produces invalid faces, a mechanical STEP can omit that layer and a KiCad preview can show the full artwork. State which geometry each deliverable contains.

For example, this KiCad 10 export includes pad and mask geometry and cuts via bores into the board body. Add tracks, copper zones or silkscreen when required and check the resulting STEP. Inspect the KiCad preview for backwards connectors and LED polarity errors. [KiCad STEP export options](https://docs.kicad.org/10.0/en/cli/cli.html#_pcb_export_step)

```sh
kicad-cli pcb export step --include-pads --include-soldermask --cut-vias-in-body --no-extra-pad-thickness -o assembly.step model/panel.kicad_pcb
```
