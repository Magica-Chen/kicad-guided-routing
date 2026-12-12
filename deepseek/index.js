import { readFile } from 'node:fs/promises';
import { dirname, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parse } from 'yaml';

export const name = 'kicad-guided-routing-provider';
export const inject = ['skills'];

const skillName = 'kicad-guided-routing';
const skillFile = fileURLToPath(new URL('../plugin/skills/kicad-guided-routing/SKILL.md', import.meta.url));
const resourceBase = { kind: 'directory', path: dirname(skillFile).split(sep).join('/') };
// The DeepSeek Harness 0.2 skill registry reserves rank 600 for packaged skills.
const bundledRank = 600;

async function readSkill(signal) {
  const markdown = await readFile(skillFile, { encoding: 'utf8', signal });
  const header = /^---\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n|$)/.exec(markdown);
  if (!header) throw new Error('The packaged routing skill has no frontmatter.');
  const metadata = parse(header[1]);
  if (metadata?.name !== skillName || typeof metadata.description !== 'string' || !metadata.description.trim()) {
    throw new Error('The packaged routing skill has an invalid name or description.');
  }
  return {
    summary: {
      name: skillName,
      description: metadata.description,
      invocation: { modelInvocable: true, userInvocable: true },
      provider: name,
      source: 'bundled',
      resourceBase,
    },
    content: markdown.slice(header[0].length).trimStart(),
  };
}

export function apply(ctx) {
  ctx.skills.registerProvider(() => ({
    name,
    async list({ signal } = {}) {
      const { summary } = await readSkill(signal);
      return [{ ...summary, rank: bundledRank, locator: skillFile }];
    },
    async get(candidate, { signal } = {}) {
      if (candidate.name !== skillName || candidate.locator !== skillFile) return undefined;
      const { summary, content } = await readSkill(signal);
      return { ...summary, content };
    },
  }));
}
