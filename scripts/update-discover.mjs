import assert from 'node:assert/strict';
import { readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

// Do not advertise a version until the registry confirms its identity and publish time.
export function addRelease(index, pkg, registry) {
  const { name, version } = pkg;
  const published = registry.versions?.[version];
  assert.equal(published?.name, name, 'Package not published under this name');
  assert.equal(published.version, version);
  assert.equal(published.engines?.dsh, pkg.engines.dsh);
  assert.equal(published.dsh?.bundle?.patch, pkg.dsh.bundle.patch);
  const publishTimestamp = Math.floor(Date.parse(registry.time?.[version]) / 1000);
  assert.ok(Number.isSafeInteger(publishTimestamp) && publishTimestamp > 0, 'Missing npm publish time');
  const release = { version, publishTimestamp, source: { type: 'npm' }, engines: { dsh: pkg.engines.dsh } };
  let entry = index.plugins.find(plugin => plugin.name === name);
  if (!entry) {
    entry = {
      name,
      title: { en: 'Guided PCB Routing in KiCad', zh: '使用 KiCad 引导布线' },
      description: { en: pkg.description, zh: '在 KiCad 中为已摆放的 PCB 布线，检查铺铜、连通性和导出的 Altium 板文件。' },
      author: pkg.author, homepage: pkg.homepage,
      repository: { url: pkg.repository.url.replace(/^git\+/, '').replace(/\.git$/, '') },
      versions: [],
    };
    index.plugins.unshift(entry);
  }
  const existing = entry.versions.find(item => item.version === version);
  if (existing) assert.deepEqual(existing, release, 'Refusing to change a published version');
  else entry.versions.unshift(release);
  return index;
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const load = async path => JSON.parse(await readFile(path, 'utf8'));
  const pkg = await load('package.json');
  const file = 'marketplace/dsh.json';
  const response = await fetch(`https://registry.npmjs.org/${encodeURIComponent(pkg.name)}`);
  if (!response.ok) throw new Error(`npm registry HTTP ${response.status}; index unchanged`);
  const index = addRelease(await load(file), pkg, await response.json());
  if (process.env.DSH_PACKAGE_JSON) {
    const fromDSH = createRequire(resolve(process.env.DSH_PACKAGE_JSON));
    const { parseMarketIndex } = await import(pathToFileURL(fromDSH.resolve('@deepseek-ai/dsh-plugin-market-index')).href);
    parseMarketIndex(index, 'https://raw.githubusercontent.com/Magica-Chen/kicad-guided-routing/main/marketplace/dsh.json');
  }
  await writeFile(file, JSON.stringify(index, null, 2) + '\n');
}
