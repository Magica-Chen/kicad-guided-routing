import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import test from 'node:test';
import { parse } from 'yaml';
import { addRelease } from '../scripts/update-discover.mjs';
import * as plugin from '@gauss_world/dsh-plugin-kicad-guided-routing';

test('Cordis loads this package under the exported provider id', async () => {
  const read = path => readFile(new URL('../' + path, import.meta.url), 'utf8');
  const pkg = JSON.parse(await read('package.json'));
  const lock = JSON.parse(await read('package-lock.json'));
  assert.equal(lock.name, pkg.name);
  assert.equal(lock.packages[''].name, pkg.name);
  assert.equal(lock.packages[''].version, pkg.version);
  assert.deepEqual(parse(await read(pkg.dsh.bundle.patch)), [
    { insert: [{ id: plugin.name, name: pkg.name }] },
  ]);
});

test('Discover keeps historical Git builds separate from verified npm releases', async () => {
  const read = async path => JSON.parse(await readFile(new URL('../' + path, import.meta.url), 'utf8'));
  const pkg = await read('package.json');
  const index = await read('marketplace/dsh.json');
  const legacy = index.plugins.find(p => p.name.startsWith('@magica-chen/'));
  const snapshot = structuredClone(legacy);
  assert.ok(legacy.versions.every(v => v.source.type === 'git'));
  assert.throws(() => addRelease(index, pkg, {}), /not published/);
  const version = '99.0.0'; // synthetic release, never written to the checked-in index
  const candidate = { ...pkg, version };
  const metadata = { versions: { [version]: candidate }, time: { [version]: '2026-01-01T00:00:00Z' } };
  addRelease(index, candidate, metadata);
  addRelease(index, candidate, metadata);
  const current = index.plugins.find(p => p.name === pkg.name);
  assert.equal(current.versions.filter(v => v.version === version).length, 1);
  assert.equal(current.versions[0].publishTimestamp, 1767225600);
  assert.deepEqual(current.versions[0].source, { type: 'npm' });
  assert.deepEqual(index.plugins.find(p => p.name === legacy.name), snapshot);
  if (process.env.DSH_PACKAGE_JSON) {
    const fromDSH = createRequire(resolve(process.env.DSH_PACKAGE_JSON));
    const api = await import(pathToFileURL(fromDSH.resolve('@deepseek-ai/dsh-plugin-market-index')).href);
    const parsed = api.parseMarketIndex(index, 'https://example.org/dsh.json');
    const entry = parsed.plugins.find(p => p.name === pkg.name);
    assert.equal(api.marketInstallTarget(entry.name, entry.versions[0]).spec, `${pkg.name}@${version}`);
  }
});

function getProvider() {
  let provider;
  plugin.apply({ skills: { registerProvider: factory => { provider = factory(); } } });
  return provider;
}

test('catalog entry loads the packaged guide, references and helper scripts', async () => {
  const provider = getProvider();
  const [candidate] = await provider.list();
  const skill = await provider.get(candidate);
  assert.equal(candidate.name, 'kicad-guided-routing');
  assert.equal(candidate.source, 'bundled');
  assert.deepEqual(candidate.invocation, { modelInvocable: true, userInvocable: true });
  const file = await readFile(join(skill.resourceBase.path, 'SKILL.md'), 'utf8');
  assert.ok(file.includes(skill.description));
  assert.ok(file.trimEnd().endsWith(skill.content.trimEnd()));
  assert.ok(skill.content.startsWith('# Guided PCB routing'));
  for (const file of [
    'references/routing.md', 'references/handoffs.md', 'references/altium-export.md',
    'references/altium-binary-format.md', 'references/conversion-verification.md',
    'scripts/drc_summary.py', 'scripts/compare_layout.py', 'scripts/compare_geometry.py',
    'scripts/inspect_altium_records.py', 'references/explicit-plans.md',
    'scripts/explicit_geometry.py', 'scripts/board_inspector.py',
    'scripts/audit_plan.py', 'scripts/conflict_report.py',
  ]) {
    assert.ok((await readFile(join(skill.resourceBase.path, file))).length > 0);
  }
  assert.equal(await provider.get({ ...candidate, locator: 'elsewhere' }), undefined);
});

test('host manifests and package have the same release version', async () => {
  const versions = await Promise.all([
    'package.json', 'package-lock.json', 'plugin/.codex-plugin/plugin.json',
    'plugin/.claude-plugin/plugin.json',
  ].map(async path => JSON.parse(await readFile(new URL('../' + path, import.meta.url), 'utf8')).version));
  assert.equal(new Set(versions).size, 1);
});

test('cancelled lookups do not poison subsequent reads', async () => {
  const provider = getProvider();
  const [candidate] = await provider.list();
  const options = { signal: AbortSignal.abort() };
  await assert.rejects(provider.list(options), { name: 'AbortError' });
  await assert.rejects(provider.get(candidate, options), { name: 'AbortError' });
  assert.equal((await provider.get(candidate)).name, candidate.name);
});

test('real dsh registry lists, loads and disposes the plugin', {
  skip: !process.env.DSH_PACKAGE_JSON && 'set DSH_PACKAGE_JSON to run the native integration',
}, async () => {
  const fromHarness = createRequire(resolve(process.env.DSH_PACKAGE_JSON));
  const load = name => import(pathToFileURL(fromHarness.resolve(name)).href);
  const { Context } = await load('@deepseek-ai/cordis');
  const { SkillRegistry, BUNDLED_SKILL_RANK } = await load('@deepseek-ai/dsh-skill');
  assert.equal((await getProvider().list())[0].rank, BUNDLED_SKILL_RANK);
  const ctx = new Context();
  const registry = ctx.plugin(SkillRegistry);
  await registry;
  try {
    const provider = ctx.plugin(plugin);
    try {
      await provider;
      const names = (await ctx.skills.list()).map(entry => entry.name);
      assert.deepEqual(names, ['kicad-guided-routing']);
      const loaded = await ctx.skills.get(names[0]);
      assert.equal(loaded.provider, plugin.name);
      assert.equal(loaded.resourceBase.kind, 'directory');
      assert.ok(loaded.content.includes('Verify before and after filling'));
    } finally {
      await provider.dispose();
    }
    assert.equal(await ctx.skills.get('kicad-guided-routing'), undefined);
  } finally {
    await registry.dispose();
  }
});
