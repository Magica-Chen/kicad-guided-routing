# KiCad Routing

This plugin helps an assistant route a placed PCB in KiCad and verify connectivity before and after pouring copper. The [explicit plan workflow](skills/kicad-guided-routing/references/explicit-plans.md) separates route decisions, writing a new board, checking geometry and reading KiCad DRC feedback. Only the explicit geometry writer creates a board; the other Python tools are read-only.

For an editable Altium return, use the [export guide](skills/kicad-guided-routing/references/altium-export.md) and [independent checks](skills/kicad-guided-routing/references/conversion-verification.md). Creating a new `.PcbDoc` requires a compatible writer or Altium Designer. Checking an existing export requires neither a converter installation nor any routing edits.

In Claude Code, run `/plugin marketplace add Magica-Chen/kicad-guided-routing`, then `/plugin install kicad-routing@kicad-guided-routing`. Invoke `/kicad-routing:kicad-guided-routing` from the PCB project's working directory. In Codex, invoke `$kicad-guided-routing` after installing the plugin. [Installation and examples](https://github.com/Magica-Chen/kicad-guided-routing)
