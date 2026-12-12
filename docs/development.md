# Development and verification

## Package layout

| Path | Purpose |
| --- | --- |
| `plugin/skills/kicad-guided-routing/` | Canonical instructions, supporting references, host metadata and read-only Python helpers |
| `.agents/plugins/marketplace.json`, `.claude-plugin/marketplace.json` | Codex and Claude Code marketplace entries pointing to `./plugin` |
| `plugin/.codex-plugin/`, `plugin/.claude-plugin/` | Host manifests for the installable plugin |
| `deepseek/index.js`, `cordis.patch.yml`, `package.json` | DeepSeek Harness provider, profile bundle and installation metadata |
| `marketplace/deepseek.json` | Public DeepSeek Discover index. Each release entry points to an immutable Git commit. |
| `examples/two-pads/`, `tests/` | Original native boards, matching footprint, real DRC snapshots and regression tests |

Edit the shared skill once. A DeepSeek catalog request reads its packaged YAML frontmatter. Loading it resolves the Markdown body and the absolute resource directory from the installed module. The provider registers at the bundled-skill priority, allowing project-specific skills of the same name to take precedence. Cordis owns registration cleanup. [Harness provider contract](https://github.com/deepseek-ai/deepseek-harness/blob/HEAD/docs/subsystems/skills.md)

## Run the tests

```sh
npm ci --ignore-scripts
npm test
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

The Node tests exercise skill discovery, loading, cancellation and resource paths. The Python tests exercise clean, open and filtered DRC reports. They also use the example boards for a native layout comparison when `pcbnew` is available, and rerun DRC when `kicad-cli` is on the path.

To run the extra test against a real DeepSeek installation, point `DSH_PACKAGE_JSON` at its launcher package. The following example uses an npm global installation. It mounts the plugin in a Cordis context, loads its skill through the actual Harness registry, then disposes the provider. No model call or API key is needed.

```sh
DSH_PACKAGE_JSON="$(npm root -g)/@deepseek-ai/dsh/package.json" npm test
```

To inspect what a DeepSeek package will contain, run `npm pack --dry-run`. To exercise profile installation, run the local-checkout instructions in an isolated `DSH_HOME` or a disposable profile. Check both the assembled configuration and the skill resource directory. For Claude Code, run `claude plugin validate ./plugin` and `claude plugin validate ./.claude-plugin/marketplace.json`. For Codex, add this checkout as a local marketplace and install the plugin. [Local installation instructions](installation.md)

## Compatibility and releases

Version 0.1.0 targets the DeepSeek Harness 0.2 skill-provider API beginning with 0.2.2-rc.5. The release checks used KiCad 10.0.8, Codex CLI 0.177.1, Claude Code 2.1.346, and DeepSeek Harness 0.2.2-rc.5. The included sample boards use KiCad 10's native format.

For a release, keep the npm package version and both plugin manifests in sync, update the tag in installation examples, run the tests, and verify the tagged GitHub archive in a fresh profile. Once the tag is published, add its full commit SHA to the Discover index on `main`. Keeping the index update in a subsequent commit allows it to point at the exact release it describes.

For a bug report, include the host and KiCad versions, the install method, the command and its exit code. A reduced example with the affected net or geometry usually makes a routing issue reproducible.
