#!/usr/bin/env node
// Install the BizTalk → Node.js skill pack into a repository, for both Claude Code and GitHub Copilot.
//
//   node install.mjs <target-repo> [--force] [--claude-only | --copilot-only] [--without-kaccelerate]
//
// Copies:
//   skills/*            -> <repo>/.github/skills/   (GitHub Copilot: VS Code agent mode, Copilot CLI, coding agent)
//                       -> <repo>/.claude/skills/   (Claude Code)
//   tools/bt2node/      -> <repo>/tools/bt2node/    (the toolkit; test/ included so it can self-check)
//   kaccelerate/skills/* -> beside the pack's skills: the 24 KAccelerate and KIT testing skills the approach names,
//                          adapted for Copilot (skip with --without-kaccelerate when the KAccelerate plugins are installed)
//   kaccelerate/support/ -> <repo>/tools/kaccelerate/ (their references, scripts, COPILOT.md, NOTICE);
//                          ks-trace-lite -> <repo>/.ks/bin/ (kept if the repo already has its own)
//   AGENTS.md           block added or refreshed between <!-- bt2node:start --> and <!-- bt2node:end -->
//   CLAUDE.md           created with "@AGENTS.md" if missing; the import is added if not there
//   migration/          created from templates if missing (existing files are never overwritten)
//   .gitignore          ignores migration/interfaces/*/runs/ (reports are copied to reports/ when kept)
// Safe to run again to upgrade: unchanged pack files are updated; files your team changed are kept (see --force);
// project files (migration/, AGENTS.md outside the bt2node block) are left alone.

import { cpSync, copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync, rmSync, readdirSync } from 'node:fs';
import { join, dirname, resolve, relative } from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const target = args.find(a => !a.startsWith('--'));
const force = args.includes('--force');
const claudeOnly = args.includes('--claude-only');
const copilotOnly = args.includes('--copilot-only');
const withKaccelerate = !args.includes('--without-kaccelerate') && existsSync(join(here, 'kaccelerate', 'skills'));

if (!target) {
  console.log('usage: node install.mjs <target-repo> [--force] [--claude-only | --copilot-only] [--without-kaccelerate]');
  process.exit(2);
}
const repo = resolve(target);
if (!existsSync(repo)) { console.error(`target ${repo} does not exist`); process.exit(2); }
if (!existsSync(join(repo, '.git')) && !force) {
  console.error(`${repo} is not a git repository root. Re-run with --force to install anyway.`);
  process.exit(2);
}

const skills = readdirSync(join(here, 'skills'));
const kSkills = withKaccelerate ? readdirSync(join(here, 'kaccelerate', 'skills')) : [];
const clash = kSkills.filter(s => skills.includes(s));
if (clash.length) { console.error(`skill names in both sets: ${clash.join(', ')}`); process.exit(2); }
const log = (m) => console.log(`  ${m}`);
console.log(`Installing bt2node skill pack into ${repo}`);

// Pack-owned files are tracked in .bt2node-install.json (path -> hash as installed). On upgrade, a file the team
// has changed since install is kept (reported), unless --force. Files the new version no longer ships are removed
// only if unchanged. Teams are expected to adapt skills and tools: their edits survive upgrades.
const manifestPath = join(repo, '.bt2node-install.json');
const prev = existsSync(manifestPath) ? JSON.parse(readFileSync(manifestPath, 'utf8')).files || {} : {};
const next = {};
const kept = [], removed = [];
const sha = (p) => createHash('sha256').update(readFileSync(p)).digest('hex');
const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]);
function installTree(fromDir, toRel, only) {
  for (const src of only ? [join(fromDir, only)] : walk(fromDir)) {
    const rel = join(toRel, relative(fromDir, src)).replace(/\\/g, '/');
    const dest = join(repo, rel);
    const incoming = sha(src);
    if (existsSync(dest)) {
      const cur = sha(dest);
      const modified = prev[rel] ? cur !== prev[rel] : cur !== incoming;
      if (modified && cur !== incoming && !force) { kept.push(rel); next[rel] = prev[rel] || incoming; continue; }
    }
    mkdirSync(dirname(dest), { recursive: true });
    copyFileSync(src, dest);
    next[rel] = incoming;
  }
}
for (const dest of [!claudeOnly && '.github/skills', !copilotOnly && '.claude/skills'].filter(Boolean)) {
  for (const s of skills) installTree(join(here, 'skills', s), `${dest}/${s}`);
  for (const s of kSkills) installTree(join(here, 'kaccelerate', 'skills', s), `${dest}/${s}`);
  log(`${skills.length} migration skills${kSkills.length ? ` + ${kSkills.length} KAccelerate/KIT skills` : ''} -> ${dest}/`);
}
installTree(join(here, 'tools', 'bt2node'), 'tools/bt2node');
log('toolkit -> tools/bt2node/');
if (withKaccelerate) {
  const sup = join(here, 'kaccelerate', 'support');
  for (const e of readdirSync(sup, { withFileTypes: true })) {
    if (e.name === 'bin') continue;
    if (e.isDirectory()) installTree(join(sup, e.name), `tools/kaccelerate/${e.name}`);
    else installTree(sup, 'tools/kaccelerate', e.name);
  }
  if (existsSync(join(sup, 'bin'))) installTree(join(sup, 'bin'), '.ks/bin');
  log('KAccelerate references and scripts -> tools/kaccelerate/ (read tools/kaccelerate/COPILOT.md); ks-trace-lite -> .ks/bin/');
}
for (const [rel, h] of Object.entries(prev)) {
  if (next[rel]) continue;
  const p = join(repo, rel);
  if (existsSync(p) && sha(p) === h) {
    rmSync(p); removed.push(rel);
    // remove folders left empty (an empty skill folder would still be listed by some assistants)
    for (let d = dirname(p); d.length > repo.length && existsSync(d) && readdirSync(d).length === 0; d = dirname(d)) rmSync(d, { recursive: true });
  } else if (existsSync(p)) kept.push(`${rel} (no longer shipped; changed locally, left in place)`);
}
writeFileSync(manifestPath, JSON.stringify({ installedAt: new Date().toISOString(), files: next }, null, 2));
if (removed.length) log(`removed ${removed.length} file(s) no longer in the pack`);
if (kept.length) { log(`kept ${kept.length} locally changed file(s) (re-run with --force to overwrite):`); kept.slice(0, 30).forEach(k => log(`  ${k}`)); }
// AGENTS.md (read by Copilot; imported by CLAUDE.md for Claude Code)
const block = readFileSync(join(here, 'templates', 'AGENTS.block.md'), 'utf8').trim();
const agentsPath = join(repo, 'AGENTS.md');
let agents = existsSync(agentsPath) ? readFileSync(agentsPath, 'utf8').replace(/^\uFEFF/, '') : '# Agent instructions\n';
if (/<!-- bt2node:start -->[\s\S]*<!-- bt2node:end -->/.test(agents)) agents = agents.replace(/<!-- bt2node:start -->[\s\S]*<!-- bt2node:end -->/, block);
else agents = agents.trimEnd() + '\n\n' + block + '\n';
writeFileSync(agentsPath, agents);
log('AGENTS.md updated');

if (!copilotOnly) {
  const claudePath = join(repo, 'CLAUDE.md');
  if (!existsSync(claudePath)) { writeFileSync(claudePath, '@AGENTS.md\n'); log('CLAUDE.md created (imports AGENTS.md)'); }
  else if (!/^@AGENTS\.md\s*$/m.test(readFileSync(claudePath, 'utf8'))) {
    writeFileSync(claudePath, '@AGENTS.md\n\n' + readFileSync(claudePath, 'utf8').replace(/^\uFEFF/, ''));
    log('CLAUDE.md: added @AGENTS.md import');
  }
}

// migration/ workspace: never overwrite
const copyIfMissing = (from, to) => {
  for (const name of readdirSync(from, { withFileTypes: true })) {
    const f = join(from, name.name), t = join(to, name.name);
    if (name.isDirectory()) { mkdirSync(t, { recursive: true }); copyIfMissing(f, t); }
    else if (!existsSync(t)) { mkdirSync(dirname(t), { recursive: true }); cpSync(f, t); }
  }
};
copyIfMissing(join(here, 'templates', 'migration'), join(repo, 'migration'));
mkdirSync(join(repo, 'migration', 'ci-templates'), { recursive: true });
for (const f of readdirSync(join(here, 'templates', 'ci'))) cpSync(join(here, 'templates', 'ci', f), join(repo, 'migration', 'ci-templates', f));
log('migration/ workspace ready (existing files kept); CI templates in migration/ci-templates/');

const gi = join(repo, '.gitignore');
const lines = ['migration/interfaces/*/runs/', 'migration/export/raw*/', '**/.bt2node-raw/'];
const cur = existsSync(gi) ? readFileSync(gi, 'utf8') : '';
const add = lines.filter(l => !cur.split(/\r?\n/).includes(l));
if (add.length) { writeFileSync(gi, cur.trimEnd() + (cur ? '\n' : '') + '# bt2node\n' + add.join('\n') + '\n'); log('.gitignore updated'); }

console.log(`Done. Next:
  1. node tools/bt2node/bin/bt2node.mjs help        (needs Node.js 20+)
  2. npm test --prefix tools/bt2node                 (toolkit self-check)
  3. In Claude Code or Copilot (agent mode), ask:   "set up the BizTalk migration"`);
