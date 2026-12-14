// Tests for the review fixes: reasons on rules, faults kept as failures, approval records and the strict gate,
// the recording proxy, live pairing, and installer upgrades that keep team edits.
import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, readdirSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFile } from 'node:child_process';
import { normalizeRules } from '../lib/diff.mjs';
import { casesFromCapture } from '../lib/cases.mjs';
import { writeApproval, verifyApproval } from '../lib/approval.mjs';
import { startRecordingProxy } from '../lib/record.mjs';
import { pairLive } from '../lib/pair.mjs';
import { startMock } from '../lib/mock.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const cli = join(here, '..', 'bin', 'bt2node.mjs');
const tmp = (p) => mkdtempSync(join(tmpdir(), `bt2node-${p}-`));
const servers = [];
after(() => servers.forEach(s => s.close()));
const run = (args, opts = {}) => new Promise((ok) => execFile(process.execPath, args, { encoding: 'utf8', timeout: 60000, ...opts }, (err, o, e) => ok({ code: err ? (err.code ?? 1) : 0, out: String(o) + String(e) })));

test('rules without a reason are refused', () => {
  assert.throws(() => normalizeRules({ ignore: [{ path: '//Created' }] }), /without a "why"/);
  assert.doesNotThrow(() => normalizeRules({ ignore: [{ path: '//Created', why: 'send time' }] }));
});

test('captured back-end faults stay failures; unreadable messages are reported', () => {
  const exp = tmp('cap');
  mkdirSync(join(exp, 'msg'));
  const w = (id, body) => { writeFileSync(join(exp, 'msg', `${id}.body`), body); return `msg/${id}.body`; };
  const messages = [
    { messageId: 'a', timestamp: '2026-12-14T10:00:00Z', direction: 'Receive', port: 'RP', interchangeId: 'I', body: w('a', '<Order><Id>7</Id></Order>') },
    { messageId: 'b', timestamp: '2026-12-14T10:00:01Z', direction: 'Send', port: 'SP_SAP', interchangeId: 'I', body: w('b', '<Create/>') },
    { messageId: 'c', timestamp: '2026-12-14T10:00:02Z', direction: 'Receive', port: 'SP_SAP', interchangeId: 'I', body: w('c', '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><s:Fault><faultstring>down</faultstring></s:Fault></s:Body></s:Envelope>') },
    { messageId: 'd', timestamp: '2026-12-14T10:00:03Z', direction: 'Send', port: 'SP_X', interchangeId: 'I', error: 'body not readable: too large' },
  ];
  writeFileSync(join(exp, 'index.json'), JSON.stringify({ messages }));
  const ifaceDir = tmp('if');
  const r = casesFromCapture({ exportDir: exp, ifaceDir, iface: { capture: { trigger: ['RP'], backends: { SP_SAP: 'sap' } } } });
  assert.equal(r.unreadable.length, 1);
  const c = JSON.parse(readFileSync(join(ifaceDir, 'cases', r.made[0], 'case.json'), 'utf8'));
  assert.equal(c.backends.sap[0].respond.status, 500);
  assert.equal(c.path, 'error');
  const o = JSON.parse(readFileSync(join(ifaceDir, 'cases', r.made[0], 'observed', 'result.json'), 'utf8'));
  assert.equal(o.outcome.status, 'unknown');
  assert.match(o.outcome.detail, /fault/);
});

test('approval: recorded with a hash; changing rules.json is detected; re-approval clears it', () => {
  const d = tmp('appr');
  mkdirSync(join(d, 'expected', 'C-1'), { recursive: true });
  writeFileSync(join(d, 'expected', 'C-1', 'result.json'), '{"outcome":{"status":"completed"},"outputs":[],"calls":[]}');
  writeFileSync(join(d, 'rules.json'), '{}');
  assert.equal(verifyApproval(d).state, 'missing');
  assert.throws(() => writeApproval(d, { by: 'lead' }), /why/);
  writeApproval(d, { by: 'lead', reason: 'reviewed prove report' });
  assert.equal(verifyApproval(d).state, 'approved');
  writeFileSync(join(d, 'rules.json'), '{"ignore":[{"path":"//At","why":"time"}]}');
  assert.equal(verifyApproval(d).state, 'changed');
  writeApproval(d, { by: 'lead', reason: 'accepted //At as send-time noise', decision: 'DEC-004' });
  const v = verifyApproval(d);
  assert.equal(v.state, 'approved');
  assert.equal(v.approval.history.length, 1);
});

test('strict check fails without approved expected results; passes once approved', async () => {
  const mock = await startMock({ port: 0, host: '127.0.0.1' }); servers.push(mock);
  const sut = createServer((req, res) => { res.writeHead(200, { 'Content-Type': 'application/xml' }); res.end('<Ack>ok</Ack>'); });
  await new Promise(ok => sut.listen(0, '127.0.0.1', ok)); servers.push(sut);
  const iface = tmp('strict');
  mkdirSync(join(iface, 'cases', 'C-1'), { recursive: true });
  writeFileSync(join(iface, 'cases', 'C-1', 'input.xml'), '<Order/>');
  writeFileSync(join(iface, 'cases', 'C-1', 'case.json'), JSON.stringify({ id: 'C-1', trigger: { file: 'input.xml' }, backends: {} }));
  writeFileSync(join(iface, 'rules.json'), '{}');
  writeFileSync(join(iface, 'interface.json'), JSON.stringify({ slug: 's', mock: { admin: `http://127.0.0.1:${mock.address().port}` }, targets: { node: { entry: { kind: 'http', url: `http://127.0.0.1:${sut.address().port}/` }, outputs: [{ channel: 'response', kind: 'http-response' }] } } }));
  let r = await run([cli, 'check', '--interface', iface, '--target', 'node', '--label', 'a']);
  assert.equal(r.code, 0, 'non-strict: missing expected results only warn\n' + r.out);
  r = await run([cli, 'check', '--interface', iface, '--target', 'node', '--label', 'b', '--strict']);
  assert.equal(r.code, 1, 'strict: missing expected results fail\n' + r.out);
  r = await run([cli, 'promote', '--interface', iface, '--from', 'a']);
  assert.notEqual(r.code, 0, 'promote without --by/--reason is refused');
  r = await run([cli, 'promote', '--interface', iface, '--from', 'a', '--by', 'lead', '--reason', 'first look']);
  assert.equal(r.code, 0, r.out);
  r = await run([cli, 'check', '--interface', iface, '--target', 'node', '--label', 'c', '--strict']);
  assert.equal(r.code, 0, r.out);
  writeFileSync(join(iface, 'rules.json'), '{"ignore":[{"path":"//X","why":"test"}]}');
  r = await run([cli, 'check', '--interface', iface, '--target', 'node', '--label', 'd', '--strict']);
  assert.equal(r.code, 1, 'strict: rules changed since approval fail\n' + r.out);
  assert.match(r.out, /changed since the last approval/);
});

test('record-proxy forwards and records request, response and status', async () => {
  const backend = createServer(async (req, res) => { for await (const _ of req); res.writeHead(500, { 'Content-Type': 'text/xml' }); res.end('<Fault>boom</Fault>'); });
  await new Promise(ok => backend.listen(0, '127.0.0.1', ok)); servers.push(backend);
  const out = tmp('rec');
  const proxy = await startRecordingProxy({ port: 0, host: '127.0.0.1', target: `http://127.0.0.1:${backend.address().port}`, portName: 'SP_SAP', role: 'backend', out }); servers.push(proxy);
  const r = await fetch(`http://127.0.0.1:${proxy.address().port}/orders/create`, { method: 'POST', headers: { 'Content-Type': 'text/xml', SOAPAction: 'urn:x' }, body: '<Create/>' });
  assert.equal(r.status, 500);
  assert.equal(await r.text(), '<Fault>boom</Fault>');
  const idx = JSON.parse(readFileSync(join(out, 'index.json'), 'utf8'));
  assert.equal(idx.messages.length, 2);
  assert.equal(idx.messages[0].direction, 'Send');
  assert.equal(idx.messages[1].direction, 'Receive');
  assert.equal(idx.messages[1].status, 500);
  assert.equal(readFileSync(join(out, idx.messages[0].body), 'utf8'), '<Create/>');
});

test('pair-live pairs by business key and reports differences and missing outputs', () => {
  const L = tmp('left'), R = tmp('right');
  writeFileSync(join(L, 'a.xml'), '<Order><Id>1</Id><Total>10</Total></Order>');
  writeFileSync(join(L, 'b.xml'), '<Order><Id>2</Id><Total>20</Total></Order>');
  writeFileSync(join(L, 'c.xml'), '<Order><Id>3</Id><Total>30</Total></Order>');
  writeFileSync(join(R, 'x.xml'), '<Order><Total>10</Total><Id>1</Id></Order>');
  writeFileSync(join(R, 'y.xml'), '<Order><Id>2</Id><Total>21</Total></Order>');
  const r = pairLive({ left: L, right: R, key: '//Order/Id', rules: normalizeRules({ unordered: [{ path: '/Order/*', why: 'element order not significant for this receiver (test)' }] }) });
  assert.equal(r.pairs.length, 2);
  assert.equal(r.summary.EQUIVALENT, 1);
  assert.equal(r.onlyLeft.length, 1);
  assert.equal(r.summary.DIFFERENT, 2);
});

test('installer keeps files the team changed, updates the rest', async (t) => {
  const pack = join(here, '..', '..', '..');
  if (!existsSync(join(pack, 'install.mjs'))) return t.skip('install.mjs is only in the pack source, not in an installed project');
  const repo = tmp('repo');
  mkdirSync(join(repo, '.git'));
  let r = await run([join(pack, 'install.mjs'), repo]);
  assert.equal(r.code, 0, r.out);
  const skill = readdirFirst(join(repo, '.github', 'skills'));
  const f = join(repo, '.github', 'skills', skill, 'SKILL.md');
  writeFileSync(f, readFileSync(f, 'utf8') + '\nTeam note: our own rule.\n');
  const other = join(repo, 'tools', 'bt2node', 'docs', 'formats.md');
  writeFileSync(other, 'stale');
  // simulate an older install of `other` by recording the stale hash in the manifest
  const man = JSON.parse(readFileSync(join(repo, '.bt2node-install.json'), 'utf8'));
  const { createHash } = await import('node:crypto');
  man.files['tools/bt2node/docs/formats.md'] = createHash('sha256').update('stale').digest('hex');
  writeFileSync(join(repo, '.bt2node-install.json'), JSON.stringify(man));
  r = await run([join(pack, 'install.mjs'), repo]);
  assert.equal(r.code, 0, r.out);
  assert.match(readFileSync(f, 'utf8'), /Team note/, 'team edit kept');
  assert.notEqual(readFileSync(other, 'utf8'), 'stale', 'unchanged-by-team file upgraded');
  assert.match(r.out, /kept 1 locally changed/);
});

function readdirFirst(d) { return readdirSync(d).sort()[0]; }
