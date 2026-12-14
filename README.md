# Guided PCB routing in KiCad

[简体中文](README.zh-CN.md)

Give your coding assistant a placed PCB and a set of routing rules. This plugin guides it through choosing tracks and vias, checking connectivity in KiCad, and verifying the copper pour. It works with native KiCad boards and Altium boards imported into KiCad.

Codex, Claude Code and `dsh` (DeepSeek Harness) load the same instructions. In strict mode the assistant specifies each bend and via. The writer adds those coordinates to a **new** board; it never searches for a path or resolves a collision. Compare the result to the plan and run native KiCad DRC separately. Neither check proves how the plan was produced. The skill is not a sandbox.

**Source checkout (0.3.0):** try the [two-layer crossing](examples/crossing/README.md) and [plan API](plugin/skills/kicad-guided-routing/references/explicit-plans.md). The tagged `dsh` installer below is for the previous release (0.2.0); use the [local checkout](docs/installation.md#dsh) for these new tools.

## Install

| Assistant | Run in your terminal | Invoke in a session |
| --- | --- | --- |
| Codex | `codex plugin marketplace add Magica-Chen/kicad-guided-routing`<br>`codex plugin add kicad-routing@kicad-guided-routing` | `$kicad-guided-routing` |
| Claude Code | `claude plugin marketplace add Magica-Chen/kicad-guided-routing`<br>`claude plugin install kicad-routing@kicad-guided-routing` | `/kicad-routing:kicad-guided-routing` |
| `dsh` | `dsh plugin --profile web add https://github.com/Magica-Chen/kicad-guided-routing/archive/refs/tags/v0.2.0.tar.gz` | Start the installed profile and ask it to use `kicad-guided-routing`. |

Start a new session after installing. In `dsh`, you can also install from the **Discover** tab using the public plugin index. The installation guide covers the web interface, local checkouts, updates, and removal. [Installation guide](docs/installation.md#dsh) · [dsh plugin index](https://raw.githubusercontent.com/Magica-Chen/kicad-guided-routing/main/marketplace/dsh.json)

## Try it on two test points

The example has two plated test points on one net. The placed board has one open connection. The routed board connects the same pads with a 0.254 mm track. You can read the saved KiCad reports with Python 3, even before installing KiCad or choosing an assistant.

```sh
git clone https://github.com/Magica-Chen/kicad-guided-routing.git
cd kicad-guided-routing
python3 plugin/skills/kicad-guided-routing/scripts/drc_summary.py --require-all examples/two-pads/placed.json
python3 plugin/skills/kicad-guided-routing/scripts/drc_summary.py --require-all examples/two-pads/routed.json
```

The first command that reads a report exits **1** for the open connection. The second exits **0**. To regenerate the reports or check the actual board geometry, follow the [two-pad walkthrough](docs/walkthrough.md).

## Use it on your board

> Back up this placed board and route a KiCad copy. Keep the component locations. Use explicit tracks and vias. For this board use 0.254 mm signals, 0.508 mm power tracks and 0.254 mm clearance. Tell me the pre-pour DRC findings and unconnected count. Then fill both faces of the main board with GND and leave the isolated connector area clear. Save the post-pour report.

Supply the widths, return nets and pour regions for **your** board. Name any nets that should connect through a plane. If you want to approve a pour before it happens, say “wait for my approval after pre-pour DRC.”

- For placement preservation, connector pad repairs, manual channel planning and DRC interpretation, see [Import and routing](plugin/skills/kicad-guided-routing/references/routing.md).
- For a live editor or a populated STEP assembly, see [Live KiCad and handoffs](plugin/skills/kicad-guided-routing/references/handoffs.md).
- For the `dsh` provider, package layout and test commands, see [Development](docs/development.md).

## Return a board to Altium

> Return the routed KiCad board as a new editable `.PcbDoc`. Preserve the original Altium components and libraries where possible. Verify pad corners, via tenting, solder mask, keepouts and actual fills. Report the native rules and DRC results with saved copper and after a test refill.

The [export guide](plugin/skills/kicad-guided-routing/references/altium-export.md) helps the assistant choose a compatible writer, update a copy of a matching original, or use Altium Designer. For Altium, the plugin supplies instructions and **read-only verification tools**. Creating the binary file requires a separate writer or Altium Designer. You can check an existing candidate without installing pcbferry or Fenolite.

| Question | Tool | Requirements |
| --- | --- | --- |
| Which rules, classes, polygon assignments and tenting flags are stored in the file? | [inspect_altium_records.py](plugin/skills/kicad-guided-routing/scripts/inspect_altium_records.py) | Python with `olefile` for supported V6 streams |
| Did the pad shapes, effective mask, routing, keepouts or saved pours change? | [compare_geometry.py](plugin/skills/kicad-guided-routing/scripts/compare_geometry.py) | KiCad 10 Python bindings and an independently reimported board |

Start with the [example](docs/walkthrough.md#check-an-altium-return), then follow the [full verification procedure](plugin/skills/kicad-guided-routing/references/conversion-verification.md). A KiCad readback cannot prove that Altium opens, saves and repours the file correctly.

The planning approach draws on PCBWorld and PCBRouteAgent. Routing jobs that prohibit autorouting use explicit, chosen geometry. [PCBWorld](https://github.com/LGAI-Research/PCBWorld) · [PCBRouteAgent](https://github.com/chip-ai-agent/PCBRouteAgent)

Released under the [MIT License](LICENSE).
