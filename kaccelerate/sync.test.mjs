// Checks the KAccelerate adaptation: run with `node --test kaccelerate/sync.test.mjs` from the pack root.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { adaptText, adaptSkillMd, SKILLS } from './sync.mjs';

const here = dirname(fileURLToPath(import.meta.url));

test('skill paths are rewritten to the plugin layout under tools/kaccelerate', () => {
  const t = 'Read ${CLAUDE_SKILL_DIR}/../../references/x.md, run ${CLAUDE_SKILL_DIR}/check.py and ${CLAUDE_SKILL_DIR}/../audit-security/SKILL.md';
  assert.equal(adaptText(t, 'ks-fde', 'review-security'),
    'Read tools/kaccelerate/ks-fde/references/x.md, run tools/kaccelerate/ks-fde/skills/review-security/check.py and tools/kaccelerate/ks-fde/skills/audit-security/SKILL.md');
  assert.match(adaptText('--skill-dir ${CLAUDE_SKILL_DIR}', 'ks-ba', null), /skills\/<the skill you are running>/);
});

test('SKILL.md keeps name and description only, and gets the Copilot note', () => {
  const md = '---\nname: map-data\ndescription: Map fields.\nallowed-tools: Bash\n---\n\n# Body ${CLAUDE_SKILL_DIR}/a.md\n';
  const out = adaptSkillMd(md, 'ks-ba', 'map-data', 'abc1234');
  assert.match(out, /^---\nname: map-data\ndescription: Map fields\.\n---\n/);
  assert.doesNotMatch(out, /allowed-tools|CLAUDE_SKILL_DIR/);
  assert.match(out, /tools\/kaccelerate\/COPILOT\.md/);
  assert.match(out, /tools\/kaccelerate\/ks-ba\/skills\/map-data\/a\.md/);
});

test('the synced pack has all 24 skills, valid and adapted, with the files they point to', () => {
  const dir = join(here, 'skills');
  if (!existsSync(dir)) return; // not synced yet
  const want = Object.values(SKILLS).flat().sort();
  assert.deepEqual(readdirSync(dir).sort(), want);
  const pack = join(here, '..');
  for (const name of want) {
    const md = readFileSync(join(dir, name, 'SKILL.md'), 'utf8');
    assert.match(md, new RegExp(`^---\\nname: ${name}\\ndescription: \\S`), name);
    assert.ok(!md.includes('${CLAUDE_SKILL_DIR}'), `${name} still has CLAUDE_SKILL_DIR`);
    // every tools/kaccelerate path it names exists in support/
    for (const [, p] of md.matchAll(/tools\/kaccelerate\/([A-Za-z0-9_./-]+\.(?:md|py|css|json|html))/g)) {
      if (p.includes('<')) continue;
      assert.ok(existsSync(join(here, 'support', p)), `${name}: tools/kaccelerate/${p} missing`);
    }
  }
  assert.ok(existsSync(join(here, 'support', 'NOTICE')), 'NOTICE missing');
  assert.ok(existsSync(join(here, 'support', 'bin', 'ks-trace-lite')), 'ks-trace-lite missing');
  // no clash with the pack's own skills
  const own = readdirSync(join(pack, 'skills'));
  assert.deepEqual(want.filter(s => own.includes(s)), []);
});
