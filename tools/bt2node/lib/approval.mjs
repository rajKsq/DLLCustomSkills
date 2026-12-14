// Approval of expected results: who approved, why, from what, and a hash of what they approved.
// The hash covers every file under expected/ plus rules.json, so any later change to an expected
// result or a comparison rule shows up as "changed since approval" until someone approves again.

import { createHash } from 'node:crypto';
import { readdirSync, readFileSync, writeFileSync, existsSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';

const FILE = 'APPROVAL.json';

function files(dir, base = dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap(n => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? files(p, base) : [relative(base, p).replace(/\\/g, '/')];
  }).filter(f => f !== FILE).sort();
}

export function hashApproved(ifaceDir) {
  const h = createHash('sha256');
  const exp = join(ifaceDir, 'expected');
  for (const f of files(exp)) { h.update(`expected/${f}\u0000`); h.update(readFileSync(join(exp, f))); h.update('\u0000'); }
  const rules = join(ifaceDir, 'rules.json');
  h.update('rules.json\u0000');
  if (existsSync(rules)) h.update(readFileSync(rules));
  return h.digest('hex');
}

export function writeApproval(ifaceDir, { by, reason, from, decision, cases }) {
  if (!by || !String(by).trim()) throw new Error('say who approves: --by "<name or role>"');
  if (!reason || !String(reason).trim()) throw new Error('say why: --reason "<what was reviewed>"');
  const rec = { approvedBy: by, approvedAt: new Date().toISOString(), reason, ...(from ? { from } : {}), ...(decision ? { decision } : {}), ...(cases ? { cases } : {}), hash: hashApproved(ifaceDir) };
  const f = join(ifaceDir, 'expected', FILE);
  const history = existsSync(f) ? [...(JSON.parse(readFileSync(f, 'utf8')).history || []), stripHistory(JSON.parse(readFileSync(f, 'utf8')))] : [];
  writeFileSync(f, JSON.stringify({ ...rec, history }, null, 2));
  return rec;
}

function stripHistory(r) { const { history, ...rest } = r; return rest; }

/** @returns {{state:'approved'|'missing'|'changed', approval?:object}} */
export function verifyApproval(ifaceDir) {
  const f = join(ifaceDir, 'expected', FILE);
  if (!existsSync(f)) return { state: 'missing' };
  const a = JSON.parse(readFileSync(f, 'utf8'));
  return { state: a.hash === hashApproved(ifaceDir) ? 'approved' : 'changed', approval: a };
}
