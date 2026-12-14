# Installation and troubleshooting

Choose the host where you work with the board. The instructions and examples are identical for all three hosts.

| Task | Required locally |
| --- | --- |
| Try the saved DRC reports | Python 3 |
| Generate DRC, import an Altium board or export STEP | KiCad with `kicad-cli`. The documented commands were tested on KiCad 10.0.8. |
| Inspect or audit explicit plans; write a new board | Plugin v0.3.0 or later, Python with KiCad 10 `pcbnew`; for the writer, a destination filesystem supporting hard links. See [plan workflow](../plugin/skills/kicad-guided-routing/references/explicit-plans.md). |
| Compare two saved layouts | Python with the `pcbnew` bindings supplied for a compatible KiCad installation |
| Compare pad geometry, effective mask, keepouts and saved fills | Python with KiCad 10 `pcbnew` bindings. Both boards must be in KiCad format. |
| Inspect binary Altium board records | Python with the optional `olefile` package. The inspector runs independently of KiCad. |
| Create an editable Altium board | Access to a compatible binary writer or Altium Designer with its KiCad Importer. See [export methods](../plugin/skills/kicad-guided-routing/references/altium-export.md). |
| Edit a PCB live | An open KiCad PCB Editor with IPC enabled and a compatible bridge or client available to the assistant |
| Install in `dsh` | A working `dsh` profile with skill support, Node.js 22+ and pnpm available to the profile package manager |

On Windows, `py -3` can replace `python3` for the report helper. For the layout helper, select an interpreter where `import pcbnew` succeeds. KiCad's Python binding and a separately installed system Python may use different interpreters.

The native record inspector can use a separate Python environment. If `import olefile` fails, use `python3 -m pip install olefile` in a virtual environment of your choice. The remaining commands need no OLE reader. None of the plugins installs a converter. See [the worked commands](walkthrough.md#check-an-altium-return).

## Codex

```sh
codex plugin marketplace add Magica-Chen/kicad-guided-routing
codex plugin add kicad-routing@kicad-guided-routing
```

Open a task in the board's working directory and invoke `$kicad-guided-routing`. For a local marketplace, pass the absolute checkout path to `codex plugin marketplace add` and use the same install command. To use only the standalone skill, copy the whole `plugin/skills/kicad-guided-routing/` folder into `~/.agents/skills/` or a project's `.agents/skills/`. Choose one installation method for a given workspace. [Codex plugins](https://developers.openai.com/plugins/build/plugins) · [Skills discovery](https://learn.chatgpt.com/docs/build-skills)

For updates, run `codex plugin marketplace upgrade kicad-guided-routing`, then `codex plugin add kicad-routing@kicad-guided-routing`. To uninstall, run `codex plugin remove kicad-routing@kicad-guided-routing`.

## Claude Code

```sh
claude plugin marketplace add Magica-Chen/kicad-guided-routing
claude plugin install kicad-routing@kicad-guided-routing
claude plugin details kicad-routing@kicad-guided-routing
```

The component inventory should show the skill `kicad-guided-routing`. Open a new session in your board directory and use `/kicad-routing:kicad-guided-routing`. The first name identifies the plugin and the second identifies its skill.

For a local trial, start `claude --plugin-dir /absolute/path/to/kicad-guided-routing/plugin`. For a standalone skill in one project, copy `plugin/skills/kicad-guided-routing/` into `.claude/skills/` and use `/kicad-guided-routing`. Update with `claude plugin marketplace update kicad-guided-routing` followed by `claude plugin update kicad-routing@kicad-guided-routing`. Remove with `claude plugin uninstall kicad-routing@kicad-guided-routing`. [Claude plugin documentation](https://code.claude.com/docs/en/plugins)

## dsh

This is a native Cordis plugin. Its bundle registers a provider with the `dsh` skills service. Opening the skill gives the assistant its Markdown instructions and the installed directory containing the references and scripts. The plugin uses the host's existing editor or shell capabilities for board operations. [dsh project](https://github.com/deepseek-ai/deepseek-harness) · [dsh skills subsystem](https://github.com/deepseek-ai/deepseek-harness/blob/HEAD/docs/subsystems/skills.md)

### Migrate from the old package

The GitHub `v0.3.0` archive and earlier releases use `@magica-chen`. The npm release uses `@gauss_world`, even at the same version number. Both register `kicad-guided-routing-provider`. **Do not install both in one profile.** Codex and Claude Code are unaffected.

If the old package is installed, first confirm that the new release is available, then remove the old package from the same profile:

```sh
npm view @gauss_world/dsh-plugin-kicad-guided-routing version --registry=https://registry.npmjs.org/
dsh plugin --profile web remove @magica-chen/dsh-plugin-kicad-guided-routing
```

Install the new package using one method below, then restart the profile. To roll back, remove the new package first and reinstall the [original GitHub archive](https://github.com/Magica-Chen/kicad-guided-routing/archive/refs/tags/v0.3.0.tar.gz) with `dsh plugin --profile web add <archive-url>`.

### Install in the web interface

1. Open **Plugins** and enable **Custom plugin indexes** under experimental plugins.
2. Choose **Discover → Add index source**. Paste the URL below.
3. Choose **Guided PCB Routing in KiCad** with the `@gauss_world` npm source and select **Install**. If only the legacy Git entry is listed, use the terminal instructions below instead. Historical versions remain pinned to their original commits. [dsh plugin index guide](https://github.com/deepseek-ai/deepseek-harness/blob/HEAD/docs/user/guide/plugin-market.md)

```text
https://raw.githubusercontent.com/Magica-Chen/kicad-guided-routing/main/marketplace/dsh.json
```

### Install in a terminal

Install the public npm package in the profile you use to start `dsh`:

```sh
dsh plugin --profile web add @gauss_world/dsh-plugin-kicad-guided-routing
dsh --profile web --dump-config
dsh web
```

Look for `kicad-guided-routing-provider` in the composed configuration. Then ask “Use the kicad-guided-routing skill and explain the checks to run before a copper pour.” The `dsh` skill tool loads the exact name `kicad-guided-routing`. Use `headless` in place of `web` in both commands for a headless profile.

For a checkout or downloaded source archive, run the following from the repository root. The local package path can also be supplied in Windows form, such as `file:C:/work/kicad-guided-routing`.

```sh
dsh plugin --profile web add "file:$PWD"
```

To update, run `dsh plugin --profile web add @gauss_world/dsh-plugin-kicad-guided-routing@latest`. To uninstall, run `dsh plugin --profile web remove @gauss_world/dsh-plugin-kicad-guided-routing`. Restart that profile after either change.

## When a command fails

| Symptom | Check |
| --- | --- |
| The skill is missing | Open a new session, check the selected profile or marketplace, and verify that the skill folder contains `SKILL.md`, `references/` and `scripts/`. For `dsh`, the profile needs its skill registry and skill tool. |
| `ModuleNotFoundError: pcbnew` | Run `python3 -c "import pcbnew; print(pcbnew.GetBuildVersion())"` with the KiCad-compatible interpreter. The DRC report helper works with standard Python. |
| A KiCad flag is unknown | Run `kicad-cli version` and the subcommand's `--help`. On an older release, perform the corresponding operation in the editor, save, and check the saved artifact. |
| A copied board gives new library or rule warnings | Check for the matching project, custom rules, model paths and footprint table alongside the board. Preserve their relative directory layout. |
| Geometry comparison exits 1 or 2 | Inspect the JSON for exact deltas or incomplete coverage. Check coordinate frames, unsupported pad types, unfilled zones, open board outlines and stderr before judging the export. |
| The inspector rejects a board | Check whether the input is a supported binary board with `Board6` stream pairs. For ASCII or other revisions, use a compatible reader or Altium Designer. |
| A live edit appears on a different board | Inspect the open document's full path and the editor instance before sending another edit. Compare the saved and live revisions before publishing. |
| The STEP file contains only a board body | Inspect footprint model links and actual model files. Ask how to represent missing parts, and verify the populated instance count in a STEP reader. |
