# KiCad Routing

This plugin helps an assistant route a placed PCB in KiCad and verify connectivity before and after pouring copper. It includes four read-only Python helpers and guidance for live KiCad, Altium and STEP deliverables.

For an editable Altium return, use the [export guide](skills/kicad-guided-routing/references/altium-export.md) and [independent checks](skills/kicad-guided-routing/references/conversion-verification.md). Creating a new `.PcbDoc` requires a compatible writer or Altium Designer. Checking an existing export requires neither a converter installation nor any routing edits.

In Claude Code, run `/plugin marketplace add Magica-Chen/kicad-guided-routing`, then `/plugin install kicad-routing@kicad-guided-routing`. Invoke `/kicad-routing:kicad-guided-routing` from the PCB project's working directory. In Codex, invoke `$kicad-guided-routing` after installing the plugin. [Installation and examples](https://github.com/Magica-Chen/kicad-guided-routing)
