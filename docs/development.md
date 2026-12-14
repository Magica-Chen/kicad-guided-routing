# Development and verification

## Package layout

| Path | Purpose |
| --- | --- |
| `plugin/skills/kicad-guided-routing/` | Canonical instructions, references, host metadata, explicit KiCad writer and read-only helpers |
| `.agents/plugins/marketplace.json`, `.claude-plugin/marketplace.json` | Codex and Claude Code marketplace entries pointing to `./plugin` |
| `plugin/.codex-plugin/`, `plugin/.claude-plugin/` | Host manifests for the installable plugin |
| `dsh/index.js`, `cordis.patch.yml`, `package.json` | Native `dsh` provider, profile bundle and installation metadata |
| `marketplace/dsh.json` | Public `dsh` Discover index. New releases use exact npm versions. Legacy Git entries retain their original package name and commits. |
| `examples/two-pads/`, `examples/crossing/`, `tests/` | Original native boards, matching footprint, real DRC snapshots, replay controls and regression tests |

Edit the shared skill once. A `dsh` catalog request reads its packaged YAML frontmatter. Loading it resolves the Markdown body and the absolute resource directory from the installed module. The provider registers at the bundled-skill priority, allowing project-specific skills of the same name to take precedence. Cordis owns registration cleanup. [dsh provider contract](https://github.com/deepseek-ai/deepseek-harness/blob/HEAD/docs/subsystems/skills.md)

## Run the tests

```sh
npm ci --ignore-scripts
npm test
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

The Node tests exercise skill discovery, loading, cancellation and resource paths. The Python tests exercise clean, open and filtered DRC reports. They also use the example boards for a native layout comparison when `pcbnew` is available, and rerun DRC when `kicad-cli` is on the path.

The [crossing fixture](../examples/crossing/README.md) requires KiCad 10 to exercise actual geometry writes and DRC. Its two **fixed** plans are compared against both saved boards. A faithful write with clearance errors and a clean board paired with the wrong plan are intentional controls. Never auto-select a plan from these results. No host profile changes are needed.

The conversion tests build synthetic Altium stream records in memory and temporary variations of the public two-pad example. They cover malformed record lengths, rule scopes and assignments, chamfers, mask changes, tenting, footprint keepouts, missing fills and equal-area copper in different places. Run them with KiCad 10's Python interpreter for full geometry coverage. For an end-to-end check, use the [verification procedure](../plugin/skills/kicad-guided-routing/references/conversion-verification.md) with a local candidate. Keep real designs, binary exports and reports containing project details outside the repository.

To run the extra test against a real `dsh` installation, point `DSH_PACKAGE_JSON` at its launcher package. The following example uses an npm global installation. It mounts the plugin in a Cordis context, loads its skill through the actual `dsh` registry, then disposes the provider. No model call or API key is needed.

```sh
DSH_PACKAGE_JSON="$(npm root -g)/@deepseek-ai/dsh/package.json" npm test
```

To inspect what a `dsh` package will contain, run `npm pack --dry-run`. To exercise profile installation, run the local-checkout instructions in an isolated `DSH_HOME` or a disposable profile. Check both the assembled configuration and the skill resource directory. For Claude Code, run `claude plugin validate ./plugin` and `claude plugin validate ./.claude-plugin/marketplace.json`. For Codex, add this checkout as a local marketplace and install the plugin. [Local installation instructions](installation.md)

## Compatibility and releases

Source version 0.3.0 keeps the `dsh` 0.2 skill-provider API beginning with 0.2.2-rc.5. The previous 0.2.0 release checks used KiCad 10.0.8, Codex CLI 0.177.3, Claude Code 2.1.346, and `dsh` 0.2.2-rc.5. The included sample boards use KiCad 10's native format.

### First npm release (0.3.0)

The existing Git tag `v0.3.0` belongs to `@magica-chen`. Do not move it or publish its archive to npm. Build `@gauss_world/dsh-plugin-kicad-guided-routing` from the scope migration revision, record its commit separately (for example, `npm-v0.3.0`), and run the full local tests above. Set `PYTHONDONTWRITEBYTECODE=1` or use `python3 -B` to avoid Python caches. From a clean checkout:

```sh
npm pack --ignore-scripts
npm publish ./gauss_world-dsh-plugin-kicad-guided-routing-0.3.0.tgz --ignore-scripts --access public --dry-run
```

Check the tarball and the account with `npm whoami`. Only after approval, publish the **same tarball** by removing `--dry-run` and completing npm authentication. Verify the public `dist.integrity` against the tarball's SHA-512 and test a fresh installation before updating Discover.

### Subsequent releases

Configure [npm trusted publishing](https://docs.npmjs.com/trusted-publishers/) for GitHub Actions, owner `Magica-Chen`, repository `kicad-guided-routing`, workflow `publish.yml`, environment `npm`. Protect that environment with required reviewers and restrict release tags. No npm token is needed. Keep the package, lockfile and both plugin manifests in sync. Run the full local suite with KiCad 10 and DSH first: the hosted runner skips tests for unavailable native tools. Publishing a stable GitHub Release tagged `vX.Y.Z` runs the workflow; branch pushes and prereleases do not. Check the registry before retrying a failed verification; a published version cannot be overwritten.

### Discover after each npm publish

Run `DSH_PACKAGE_JSON="$(npm root -g)/@deepseek-ai/dsh/package.json" npm run discover:update` from the matching source checkout. This reads the public registry timestamp and validates the generated index with DSH. Review the diff and commit `marketplace/dsh.json` to `main` separately. Never relabel the historical Git versions as npm packages.

For a bug report, include the host and KiCad versions, the install method, the command and its exit code. A reduced example with the affected net or geometry usually makes a routing issue reproducible.
