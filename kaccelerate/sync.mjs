#!/usr/bin/env node
// Pull the KAccelerate skills the approach names into this pack, adapted for GitHub Copilot (and Claude Code
// without the plugins). Re-run after every KAccelerate update; nothing here is edited by hand.
//
//   node kaccelerate/sync.mjs <KSquare-Delivery-Platform checkout>
//
// Writes (replacing what was there):
//   kaccelerate/skills/<name>/          the 24 skills, installed beside the pack's own (.github/skills, .claude/skills)
//   kaccelerate/support/<plugin>/       each plugin's references/ and scripts/, and every skill folder in full
//                                       (installed to tools/kaccelerate/<plugin>/)
//   kaccelerate/support/bin/ks-trace-lite   IDs and versions without the ks-trace CLI (installed to .ks/bin/)
//   kaccelerate/support/NOTICE          the plugins' third-party notices (several skills are adapted from BMAD)
//   kaccelerate/SOURCE.json             commit, date, skills and plugins pulled
//
// Adaptation (mechanical, so it survives updates):
//   ${CLAUDE_SKILL_DIR} is filled in by Claude Code's plugin loader only. Every use is rewritten to the repo path
//   tools/kaccelerate/<plugin>/skills/<name>, where the plugin layout is kept, so ../../references and
//   ../../scripts still resolve. In shared references (used by many skills) it becomes the plugin folder, or
//   "<the skill you are running>".
//   Each SKILL.md gets a short note after its front-matter pointing to tools/kaccelerate/COPILOT.md.

import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, extname, join, relative } from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

// The approach's steps 2-9: 20 KAccelerate skills and the 4 testing skills (ks-fde; KIT's own plugin, ks-kit,
// takes over where a repo is a KIT project).
export const SKILLS = {
  'ks-ba': ['map-data', 'catalogue-rules', 'map-states', 'write-decision-table', 'map-as-is-to-be', 'track-decisions',
    'extract-requirements', 'create-stories', 'plan-data-migration'],
  'ks-fde': ['design-api-contract', 'design-solution', 'write-adr', 'design-deployment', 'review-security', 'build-story',
    'review-code', 'audit-nfrs', 'set-up-test-framework', 'design-tests', 'automate-tests', 'trace-coverage'],
  'ks-product': ['plan-waves'],
  'ks-ops': ['set-up-pipeline', 'plan-release'],
};
export const KIT_TESTING = ['set-up-test-framework', 'design-tests', 'automate-tests', 'trace-coverage'];
const TEXT = new Set(['.md', '.html', '.json', '.yaml', '.yml', '.py', '.cjs', '.mjs', '.js', '.txt', '.css', '']);
const SKIP_DIRS = new Set(['evals', 'tests', '__pycache__', 'node_modules']);

const here = dirname(fileURLToPath(import.meta.url));

const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap(e =>
  e.isDirectory() ? (SKIP_DIRS.has(e.name) ? [] : walk(join(d, e.name))) : [join(d, e.name)]);

/** Rewrite ${CLAUDE_SKILL_DIR} for a file. skill = null for a shared (plugin-level) file. */
export function adaptText(text, plugin, skill) {
  const pluginDir = `tools/kaccelerate/${plugin}`;
  return text
    .replace(/\$\{CLAUDE_SKILL_DIR\}\/\.\.\/\.\.\//g, `${pluginDir}/`)
    .replace(/\$\{CLAUDE_SKILL_DIR\}\/\.\.\//g, `${pluginDir}/skills/`)
    .replace(/\$\{CLAUDE_SKILL_DIR\}/g, skill ? `${pluginDir}/skills/${skill}` : `${pluginDir}/skills/<the skill you are running>`);
}

export function skillNote(plugin, name, commit) {
  const kit = KIT_TESTING.includes(name)
    ? ' This is one of the four testing skills the approach lists under KIT. If the KIT team has set the repo up as a KIT project (`kit.project.yaml`), use their `ks-kit` skills instead.'
    : '';
  return `> **From KAccelerate** (\`${plugin}/${name}\`, commit \`${commit}\`), adapted to run in GitHub Copilot and in Claude Code without the plugins. Its own files are in \`tools/kaccelerate/${plugin}/\`. Before the first run in a session, read \`tools/kaccelerate/COPILOT.md\`: it says how the Claude-specific steps below map to your assistant, and how this skill fits the BizTalk migration.${kit}\n`;
}

/** Insert the note after the front-matter; keep only the keys Copilot and Claude Code both read. */
export function adaptSkillMd(text, plugin, name, commit) {
  const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n/.exec(text);
  if (!m) throw new Error(`${plugin}/${name}/SKILL.md has no front-matter`);
  const keep = m[1].split(/\r?\n/).filter((l, i, all) => {
    // keep name/description (and their continuation lines), license
    const key = /^([a-zA-Z_-]+):/.exec(l)?.[1];
    if (key) return ['name', 'description', 'license'].includes(key);
    for (let j = i - 1; j >= 0; j--) { const k = /^([a-zA-Z_-]+):/.exec(all[j])?.[1]; if (k) return ['name', 'description', 'license'].includes(k); }
    return false;
  });
  const fm = keep.join('\n');
  if (!/^name:\s*\S/m.test(fm) || !/^description:\s*\S/m.test(fm)) throw new Error(`${plugin}/${name}: name or description missing`);
  const body = adaptText(text.slice(m[0].length), plugin, name);
  return `---\n${fm}\n---\n\n${skillNote(plugin, name, commit)}\n${body.replace(/^\s*\n/, '')}`;
}

function copyAdapted(from, to, plugin, skill) {
  for (const src of walk(from)) {
    const dest = join(to, relative(from, src));
    mkdirSync(dirname(dest), { recursive: true });
    if (TEXT.has(extname(src).toLowerCase()) && statSync(src).size < 2_000_000) {
      const t = readFileSync(src, 'utf8');
      writeFileSync(dest, t.includes('${CLAUDE_SKILL_DIR}') ? adaptText(t, plugin, skill) : t);
    } else cpSync(src, dest);
  }
}

function main() {
  const kdp = process.argv[2];
  if (!kdp || !existsSync(join(kdp, 'plugins'))) {
    console.error('usage: node kaccelerate/sync.mjs <KSquare-Delivery-Platform checkout>');
    process.exit(2);
  }
  let commit = 'unknown', date = '';
  try {
    [commit, date] = execFileSync('git', ['-C', kdp, 'log', '-1', '--format=%h %ad', '--date=short'], { encoding: 'utf8' }).trim().split(' ');
  } catch { /* not a git checkout */ }

  const outSkills = join(here, 'skills'), outSupport = join(here, 'support');
  rmSync(outSkills, { recursive: true, force: true });
  rmSync(outSupport, { recursive: true, force: true });

  const pulled = [], supportOnly = new Set(), missing = [];
  for (const [plugin, names] of Object.entries(SKILLS)) {
    const pdir = join(kdp, 'plugins', plugin);
    for (const sub of ['references', 'scripts']) {
      if (existsSync(join(pdir, sub))) copyAdapted(join(pdir, sub), join(outSupport, plugin, sub), plugin, null);
    }
    for (const name of names) {
      const sdir = join(pdir, 'skills', name);
      if (!existsSync(join(sdir, 'SKILL.md'))) { missing.push(`${plugin}/${name}`); continue; }
      copyAdapted(sdir, join(outSupport, plugin, 'skills', name), plugin, name);
      const md = readFileSync(join(sdir, 'SKILL.md'), 'utf8');
      mkdirSync(join(outSkills, name), { recursive: true });
      writeFileSync(join(outSkills, name, 'SKILL.md'), adaptSkillMd(md, plugin, name, commit));
      pulled.push(`${plugin}/${name}`);
      // other skills this one points into (e.g. review-security reads audit-security's guides)
      for (const [, other] of md.matchAll(/\$\{CLAUDE_SKILL_DIR\}\/\.\.\/([a-z0-9-]+)\//g)) if (!names.includes(other)) supportOnly.add(`${plugin}/${other}`);
    }
  }
  for (const ref of supportOnly) {
    const [plugin, name] = ref.split('/');
    const sdir = join(kdp, 'plugins', plugin, 'skills', name);
    if (existsSync(sdir)) copyAdapted(sdir, join(outSupport, plugin, 'skills', name), plugin, name);
  }
  const lite = join(kdp, 'templates', 'master-repo', '.ks', 'bin', 'ks-trace-lite');
  if (existsSync(lite)) { mkdirSync(join(outSupport, 'bin'), { recursive: true }); cpSync(lite, join(outSupport, 'bin', 'ks-trace-lite')); }
  if (existsSync(join(kdp, 'plugins', 'NOTICE'))) cpSync(join(kdp, 'plugins', 'NOTICE'), join(outSupport, 'NOTICE'));
  cpSync(join(here, 'COPILOT.md'), join(outSupport, 'COPILOT.md'));

  // nothing Claude-plugin-specific may survive in what the assistant reads
  const left = walk(here).filter(f => !/(sync\.mjs|\.test\.mjs|COPILOT\.md)$/.test(f) && TEXT.has(extname(f).toLowerCase()))
    .filter(f => readFileSync(f, 'utf8').includes('${CLAUDE_SKILL_DIR}'));
  writeFileSync(join(here, 'SOURCE.json'), JSON.stringify({
    repo: 'Ksquare-Solutions-And-Accelerators/KSquare-Delivery-Platform', commit, date, syncedAt: new Date().toISOString(),
    skills: pulled, supportOnly: [...supportOnly], missing,
  }, null, 2) + '\n');
  console.log(`KAccelerate ${commit} (${date}): ${pulled.length} skills adapted, ${supportOnly.size} support-only skill folder(s)`);
  if (missing.length) console.log(`  missing upstream: ${missing.join(', ')}`);
  if (left.length) { console.error(`  CLAUDE_SKILL_DIR left in: ${left.map(f => relative(here, f)).join(', ')}`); process.exit(1); }
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) main();
