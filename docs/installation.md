# Installation and troubleshooting

Choose the host where you work with the board. The instructions and examples are identical for all three hosts.

| Task | Required locally |
| --- | --- |
| Try the saved DRC reports | Python 3 |
| Generate DRC, import an Altium board or export STEP | KiCad with `kicad-cli`. The documented commands were tested on KiCad 10.0.8. |
| Compare two saved layouts | Python with the `pcbnew` bindings supplied for a compatible KiCad installation |
| Edit a PCB live | An open KiCad PCB Editor with IPC enabled and a compatible bridge or client available to the assistant |
| Install in DeepSeek Harness | A working `dsh` profile with skill support, Node.js 22+ and pnpm available to the profile package manager |

On Windows, `py -3` can replace `python3` for the report helper. For the layout helper, select an interpreter where `import pcbnew` succeeds. KiCad's Python binding and a separately installed system Python may use different interpreters.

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

## DeepSeek Harness

This is a native Cordis plugin. Its bundle registers a provider with the Harness `skills` service. Opening the skill gives the assistant its Markdown instructions and the installed directory containing the references and scripts. The plugin uses the host's existing editor or shell capabilities for board operations. [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) · [Harness skills subsystem](https://github.com/deepseek-ai/deepseek-harness/blob/HEAD/docs/subsystems/skills.md)

### Install in the web interface

1. Open **Plugins** and enable **Custom plugin indexes** under experimental plugins.
2. Choose **Discover → Add index source**. Paste the URL below.
3. Open **Guided PCB Routing in KiCad**, check the version and source shown on the card, then select **Install**. The index points to the exact Git commit for each release. [Harness plugin index guide](https://github.com/deepseek-ai/deepseek-harness/blob/HEAD/docs/user/guide/plugin-market.md)

```text
https://raw.githubusercontent.com/Magica-Chen/kicad-guided-routing/main/marketplace/deepseek.json
```

### Install in a terminal

```sh
dsh plugin --profile web add https://github.com/Magica-Chen/kicad-guided-routing/archive/refs/tags/v0.1.0.tar.gz
dsh --profile web --dump-config
dsh web
```

Look for `kicad-guided-routing-provider` in the composed configuration. Then ask “Use the kicad-guided-routing skill and explain the checks to run before a copper pour.” The Harness skill tool loads the exact name `kicad-guided-routing`. Use `headless` in place of `web` in both commands for a headless profile.

For a checkout or downloaded source archive, run the following from the repository root. The local package path can also be supplied in Windows form, such as `file:C:/work/kicad-guided-routing`.

```sh
dsh plugin --profile web add "file:$PWD"
```

To update, repeat the add command with the desired release URL. To uninstall, run `dsh plugin --profile web remove @magica-chen/dsh-plugin-kicad-guided-routing` and restart that profile. The GitHub archive and local checkout are both installation sources.

## When a command fails

| Symptom | Check |
| --- | --- |
| The skill is missing | Open a new session, check the selected profile or marketplace, and verify that the skill folder contains `SKILL.md`, `references/` and `scripts/`. For DeepSeek, the profile needs its skill registry and skill tool. |
| `ModuleNotFoundError: pcbnew` | Run `python3 -c "import pcbnew; print(pcbnew.GetBuildVersion())"` with the KiCad-compatible interpreter. The DRC report helper works with standard Python. |
| A KiCad flag is unknown | Run `kicad-cli version` and the subcommand's `--help`. On an older release, perform the corresponding operation in the editor, save, and check the saved artifact. |
| A copied board gives new library or rule warnings | Check for the matching project, custom rules, model paths and footprint table alongside the board. Preserve their relative directory layout. |
| A live edit appears on a different board | Inspect the open document's full path and the editor instance before sending another edit. Compare the saved and live revisions before publishing. |
| The STEP file contains only a board body | Inspect footprint model links and actual model files. Ask how to represent missing parts, and verify the populated instance count in a STEP reader. |
