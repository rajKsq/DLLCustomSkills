// Tests for the second review round and the end-to-end trial: real .btm functoid types, orchestration facts,
// approve/diff/pair-live fixes, pattern and ignoreChannels rules, merged captures, the raw-data guard,
// masking of export indexes, and the AsyncAPI draft.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFile } from 'node:child_process';
import { buildInventory } from '../lib/inventory.mjs';
import { diffPayload, normalizeRules } from '../lib/diff.mjs';
import { casesFromCapture } from '../lib/cases.mjs';
import { asyncApiFromInventory } from '../lib/asyncapi.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const cli = join(here, '..', 'bin', 'bt2node.mjs');
const tmp = (p) => mkdtempSync(join(tmpdir(), `bt2node-${p}-`));
const run = (args, env) => new Promise((ok) => execFile(process.execPath, [cli, ...args], { encoding: 'utf8', timeout: 60000, env: { ...process.env, ...env } }, (err, o, e) => ok({ code: err ? (err.code ?? 1) : 0, out: String(o) + String(e) })));
const B = (s) => Buffer.from(s, 'utf8');

test('inventory reads functoid type from Functoid-FID and orchestration facts from the designer XML', () => {
  const inv = buildInventory([join(here, 'fixtures', 'estate')]);
  const m = inv.maps[0];
  assert.equal(m.scriptingFunctoids, 2);
  assert.equal(m.customFunctoids, 1);
  assert.equal(m.functoidsByName.Scripting, 2);
  const o = inv.orchestrations.find(x => x.fullName.endsWith('ProcessOrder'));
  assert.equal(o.activatingReceives, 1, 'designer Activate and XLANG "activate receive" are not double counted');
  assert.deepEqual(o.mapsUsed, ['Contoso.Orders.Maps.OrderToSap']);
  assert.deepEqual(o.callsOrchestrations, ['Contoso.Orders.Orchestrations.NotifyCustomer']);
  assert.deepEqual(o.rulePolicies, ['Contoso.CreditPolicy']);
  assert.equal(o.portBindingAttributes.logical, 1);
  const p = inv.pipelines[0];
  assert.equal(p.direction, 'receive');
  assert.deepEqual(p.stages.map(s => s.stage), ['Decode', 'Disassemble']);
});

test('pattern rule allows a different value of the same shape; ignoreChannels skips an unobservable channel', () => {
  const e = B('<A><Created>2026-11-02T10:00:00</Created></A>');
  const iso = normalizeRules({ pattern: [{ path: '//Created', regex: '^\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\d$', why: 'stamped at run time; format must match' }] });
  assert.equal(diffPayload(e, B('<A><Created>2026-12-10T13:51:50</Created></A>'), iso).verdict, 'EQUIVALENT');
  assert.equal(diffPayload(e, B('<A><Created>2026-12-10T13:51:50.201Z</Created></A>'), iso).verdict, 'DIFFERENT', 'format change is still caught');
  assert.throws(() => normalizeRules({ ignoreChannels: [{ channel: 'response' }] }), /why/);
});

test('approve refuses rules without a reason; diff compares run labels case by case', async () => {
  const d = tmp('appr2');
  mkdirSync(join(d, 'expected', 'C-1'), { recursive: true });
  writeFileSync(join(d, 'expected', 'C-1', 'result.json'), '{"outcome":{"status":"completed"},"outputs":[],"calls":[]}');
  writeFileSync(join(d, 'interface.json'), '{"slug":"x","targets":{}}');
  writeFileSync(join(d, 'rules.json'), '{"ignore":[{"path":"//X"}]}');
  let r = await run(['approve', '--interface', d, '--by', 'R', '--reason', 'test']);
  assert.notEqual(r.code, 0, r.out);
  assert.match(r.out, /why/);
  const a = join(d, 'runs', 'a', 'C-1'), b = join(d, 'runs', 'b', 'C-1');
  for (const [dir, status] of [[a, 'completed'], [b, 'error']]) { mkdirSync(dir, { recursive: true }); writeFileSync(join(dir, 'result.json'), JSON.stringify({ outcome: { status }, outputs: [], calls: [] })); }
  r = await run(['diff', join(d, 'runs', 'a'), join(d, 'runs', 'b')]);
  assert.equal(r.code, 1, r.out);
  assert.match(r.out, /C-1: DIFFERENT/);
});

test('pair-live fails when nothing pairs, and applies rules scoped to its channel', async () => {
  const L = tmp('pl'), R = tmp('pr');
  writeFileSync(join(L, 'a.xml'), '<O><Id>1</Id><At>x</At></O>');
  writeFileSync(join(R, 'b.xml'), '<O><Id>1</Id><At>y</At></O>');
  let r = await run(['pair-live', '--left', L, '--right', R, '--key', '//Nope']);
  assert.equal(r.code, 1, 'no pairs is a failure\n' + r.out);
  const rules = join(L, '..', `rules-${Date.now()}.json`);
  writeFileSync(rules, JSON.stringify({ ignore: [{ path: '//At', scope: 'outputs/archive', why: 'time' }] }));
  r = await run(['pair-live', '--left', L, '--right', R, '--key', '$..Id', '--rules', rules, '--channel', 'archive']);
  assert.equal(r.code, 0, r.out);
});

test('cases-from-capture refuses raw exports, merges a proxy recording with a tracking export, keeps SOAP actions', () => {
  const trk = tmp('trk'), prx = tmp('prx');
  mkdirSync(join(trk, 'msg')); mkdirSync(join(prx, 'msg'));
  writeFileSync(join(trk, 'msg', 'in.body'), '<Order><Id>9</Id></Order>');
  writeFileSync(join(trk, 'msg', 'out.body'), '<Archived/>');
  writeFileSync(join(trk, 'index.json'), JSON.stringify({ raw: true, messages: [
    { messageId: 'in', timestamp: '2026-12-14T10:00:00Z', direction: 'Receive', port: 'RP', interchangeId: 'T1', body: 'msg/in.body' },
    { messageId: 'out', timestamp: '2026-12-14T10:00:05Z', direction: 'Send', port: 'SP_Archive', interchangeId: 'T1', body: 'msg/out.body' }] }));
  writeFileSync(join(prx, 'msg', 'req.body'), '<Create/>');
  writeFileSync(join(prx, 'msg', 'resp.body'), '<Created/>');
  writeFileSync(join(prx, 'index.json'), JSON.stringify({ raw: true, messages: [
    { messageId: 'req', timestamp: '2026-12-14T10:00:01Z', direction: 'Send', port: 'SP_SAP', interchangeId: 'P1', headers: { soapaction: '"urn:Create"' }, body: 'msg/req.body' },
    { messageId: 'resp', timestamp: '2026-12-14T10:00:02Z', direction: 'Receive', port: 'SP_SAP', interchangeId: 'P1', status: 200, body: 'msg/resp.body' }] }));
  const iface = { capture: { trigger: ['RP'], backends: { SP_SAP: 'sap' }, outputs: { SP_Archive: 'archive' } } };
  assert.throws(() => casesFromCapture({ exportDirs: [trk, prx], ifaceDir: tmp('if1'), iface }), /raw/);
  const ifaceDir = tmp('if2');
  const r = casesFromCapture({ exportDirs: [trk, prx], ifaceDir, iface, allowRaw: true });
  assert.equal(r.made.length, 1);
  const c = JSON.parse(readFileSync(join(ifaceDir, 'cases', r.made[0], 'case.json'), 'utf8'));
  assert.equal(c.backends.sap[0].match.soapAction, 'urn:Create');
  const o = JSON.parse(readFileSync(join(ifaceDir, 'cases', r.made[0], 'observed', 'result.json'), 'utf8'));
  assert.equal(o.calls.length, 1);
  assert.equal(o.outputs.length, 1);
});

test('mask marks an export index as masked so cases-from-capture accepts it', async () => {
  const src = tmp('msrc'), out = join(tmp('mout'), 'masked');
  mkdirSync(join(src, 'msg'));
  writeFileSync(join(src, 'msg', 'a.body'), '<Order><Name>Jane Doe</Name></Order>');
  writeFileSync(join(src, 'msg', 'a.context.json'), JSON.stringify([{ name: 'ReceivePortName', ns: 'x', value: 'RP' }, { name: 'ReceivedFileName', ns: 'x', value: 'C:\\in\\jane-doe.xml' }]));
  writeFileSync(join(src, 'index.json'), JSON.stringify({ raw: true, messages: [{ messageId: 'a', timestamp: '2026-12-14T10:00:00Z', direction: 'Receive', port: 'RP', fileName: 'C:\\in\\jane-doe.xml', body: 'msg/a.body', context: 'msg/a.context.json' }] }));
  const rules = join(src, '..', `mask-${Date.now()}.json`);
  writeFileSync(rules, JSON.stringify({ default: 'token', rules: [] }));
  const r = await run(['mask', src, out, '--rules', rules], { BT2NODE_MASK_KEY: 'k' });
  assert.equal(r.code, 0, r.out);
  const idx = JSON.parse(readFileSync(join(out, 'index.json'), 'utf8'));
  assert.equal(idx.raw, false);
  assert.equal(idx.masked, true);
  assert.ok(!idx.messages[0].fileName.includes('jane'));
  const ctx = JSON.parse(readFileSync(join(out, 'msg', 'a.context.json'), 'utf8'));
  assert.equal(ctx[0].value, 'RP', 'routing properties kept');
  assert.ok(!ctx[1].value.includes('jane'), 'file name in context masked');
  assert.ok(!readFileSync(join(out, 'msg', 'a.body'), 'utf8').includes('Jane'));
});

test('asyncapi drafts channels and routing from the inventory', () => {
  const inv = buildInventory([join(here, 'fixtures', 'estate')]);
  const y = asyncApiFromInventory(inv, inv.applications[0].name);
  assert.match(y, /^asyncapi: 3\.0\.0/);
  assert.match(y, /RP_Orders_RL_Orders_File:/);
  assert.match(y, /BTS\.ReceivePortName == 'RP_Orders'/);
  assert.match(y, /dynamic send port/);
});

test('ignoreChannels with when:production applies only to the production cross-check', async () => {
  const { diffRuns } = await import('../lib/diff.mjs');
  const mk = (outs) => { const d = tmp('run'); mkdirSync(join(d, 'outputs')); outs.forEach((o, i) => writeFileSync(join(d, 'outputs', `${i}.xml`), o.body)); writeFileSync(join(d, 'result.json'), JSON.stringify({ outcome: { status: 'completed' }, outputs: outs.map((o, i) => ({ channel: o.channel, file: `outputs/${i}.xml` })), calls: [] })); return d; };
  const exp = mk([{ channel: 'archive', body: '<a>1</a>' }]);
  const act = mk([{ channel: 'archive', body: '<a>1</a>' }, { channel: 'response', body: '<r/>' }]);
  const rules = normalizeRules({ ignoreChannels: [{ channel: 'response', when: 'production', why: 'tracking did not record the response' }] });
  assert.equal(diffRuns(exp, act, rules, { production: true }).verdict, 'IDENTICAL');
  assert.equal(diffRuns(exp, act, rules).verdict, 'DIFFERENT');
});
