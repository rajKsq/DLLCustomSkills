// End to end: a small "system under test" (stands in for BizTalk or a Node service) receives an order over HTTP,
// calls a back end (the bt2node mock), writes an archive file and answers. We replay a case, promote the result
// as expected, check again (IDENTICAL), then inject a back-end failure and confirm the check reports DIFFERENT.

import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFile } from 'node:child_process';
import { startMock } from '../lib/mock.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const cli = join(here, '..', 'bin', 'bt2node.mjs');
let mock, sut, root, mockPort, sutPort;

before(async () => {
  root = mkdtempSync(join(tmpdir(), 'bt2node-e2e-'));
  mock = await startMock({ port: 0, host: '127.0.0.1' });
  mockPort = mock.address().port;
  const archive = join(root, 'archive');
  mkdirSync(archive);
  let n = 0;
  sut = createServer(async (req, res) => {
    const chunks = []; for await (const c of req) chunks.push(c);
    const order = Buffer.concat(chunks).toString('utf8');
    const id = /<Id>([^<]+)<\/Id>/.exec(order)[1];
    let attempt = 0, r;
    do { attempt++; r = await fetch(`http://127.0.0.1:${mockPort}/sap/orders`, { method: 'POST', headers: { 'Content-Type': 'text/xml', SOAPAction: '"urn:CreateOrder"' }, body: `<Create><OrderNo>${id}</OrderNo><Stamp>${Date.now()}</Stamp></Create>` }); }
    while (r.status >= 500 && attempt < 3);
    if (r.status >= 500) { res.writeHead(502); return res.end(`<Error>backend failed after ${attempt}</Error>`); }
    const sapNo = /<SapNo>([^<]+)<\/SapNo>/.exec(await r.text())[1];
    writeFileSync(join(archive, `order-${id}-${++n}.xml`), `<Archived><Id>${id}</Id><SapNo>${sapNo}</SapNo></Archived>`);
    res.writeHead(200, { 'Content-Type': 'application/xml' });
    res.end(`<Ack><Id>${id}</Id><SapNo>${sapNo}</SapNo><At>${new Date().toISOString()}</At></Ack>`);
  });
  await new Promise(ok => sut.listen(0, '127.0.0.1', ok));
  sutPort = sut.address().port;

  const iface = join(root, 'order-to-sap');
  const c = join(iface, 'cases', 'C-001');
  mkdirSync(join(c, 'backend'), { recursive: true });
  writeFileSync(join(c, 'input.xml'), '<Order><Id>SO-1</Id><Amount>10.50</Amount></Order>');
  writeFileSync(join(c, 'backend', 'sap-1.resp.xml'), '<CreateResponse><SapNo>4711</SapNo></CreateResponse>');
  writeFileSync(join(c, 'case.json'), JSON.stringify({ id: 'C-001', path: 'happy', tags: ['@ORD-1', '@REQ-001'], trigger: { file: 'input.xml' },
    backends: { sap: [{ match: { soapAction: 'urn:CreateOrder', contains: 'SO-1' }, respond: { status: 200, file: 'backend/sap-1.resp.xml', headers: { 'Content-Type': 'text/xml' } } }] } }, null, 2));
  writeFileSync(join(iface, 'interface.json'), JSON.stringify({ slug: 'order-to-sap', mock: { admin: `http://127.0.0.1:${mockPort}` }, settleMs: 300, timeoutMs: 5000,
    targets: { node: { entry: { kind: 'http', url: `http://127.0.0.1:${sutPort}/orders` },
      outputs: [{ channel: 'response', kind: 'http-response' }, { channel: 'archive', kind: 'folder', folder: archive, pattern: '*.xml' }] } } }, null, 2));
  writeFileSync(join(iface, 'rules.json'), JSON.stringify({ ignore: [{ path: '//At', why: 'response time stamp' }, { path: '//Stamp', why: 'send time', scope: 'calls/*' }], ignoreMeta: [{ field: 'fileName', why: 'file name carries a counter' }] }, null, 2));
});

after(() => { mock?.close(); sut?.close(); });

const run = (...args) => new Promise((ok) => {
  execFile(process.execPath, [cli, ...args], { encoding: 'utf8', timeout: 60000 }, (err, stdout, stderr) => ok({ code: err ? (err.code ?? 1) : 0, out: String(stdout) + String(stderr) }));
});

test('replay → promote → check is IDENTICAL/EQUIVALENT; a back-end failure makes it DIFFERENT', async () => {
  const iface = join(root, 'order-to-sap');
  let r = await run('replay', '--interface', iface, '--target', 'node', '--label', 'first');
  assert.equal(r.code, 0, r.out);
  const res = JSON.parse(readFileSync(join(iface, 'runs', 'first', 'C-001', 'result.json'), 'utf8'));
  assert.equal(res.outcome.status, 'completed');
  assert.equal(res.outputs.length, 2);
  assert.equal(res.calls.length, 1);
  assert.equal(res.calls[0].mismatch, undefined, 'request matched the script');

  r = await run('promote', '--interface', iface, '--from', 'first', '--by', 'test lead', '--reason', 'reviewed first run');
  assert.equal(r.code, 0, r.out);
  assert.ok(existsSync(join(iface, 'expected', 'C-001', 'result.json')));

  r = await run('check', '--interface', iface, '--target', 'node', '--label', 'second');
  assert.equal(r.code, 0, r.out);
  assert.match(r.out, /0 different/);
  assert.ok(existsSync(join(iface, 'runs', 'second', 'junit.xml')));

  // inject: back end fails twice, then answers -> same outputs but 3 calls instead of 1
  const casePath = join(iface, 'cases', 'C-001', 'case.json');
  const kase = JSON.parse(readFileSync(casePath, 'utf8'));
  kase.faults = [{ backend: 'sap', mode: 'fail-first:2' }];
  writeFileSync(casePath, JSON.stringify(kase, null, 2));
  r = await run('check', '--interface', iface, '--target', 'node', '--label', 'third');
  assert.equal(r.code, 1, r.out);
  const report = readFileSync(join(iface, 'runs', 'third', 'report.md'), 'utf8');
  assert.match(report, /calls\/sap/);
  assert.match(report, /count/);
});

test('diff command on two files', async () => {
  const a = join(root, 'a.xml'), b = join(root, 'b.xml');
  writeFileSync(a, '<x><v>1</v></x>'); writeFileSync(b, '<x><v>2</v></x>');
  const r = await run('diff', a, b);
  assert.equal(r.code, 1);
  assert.match(r.out, /DIFFERENT/);
});

test('inventory command writes files', async () => {
  const out = join(root, 'inv');
  const r = await run('inventory', join(here, 'fixtures', 'estate'), '--out', out);
  assert.equal(r.code, 0, r.out);
  assert.match(readFileSync(join(out, 'inventory.md'), 'utf8'), /Scripting functoids \(each is rewritten by hand\):\*\* 2/);
});

test('prove: two runs disagree only on volatile fields, and those become proposed rules', async () => {
  const iface = join(root, 'order-to-sap');
  // prove against the stand-in system as if it were BizTalk; remove the injected fault first
  const casePath = join(iface, 'cases', 'C-001', 'case.json');
  const kase = JSON.parse(readFileSync(casePath, 'utf8')); delete kase.faults; writeFileSync(casePath, JSON.stringify(kase, null, 2));
  const cfg = JSON.parse(readFileSync(join(iface, 'interface.json'), 'utf8'));
  cfg.targets.biztalk = cfg.targets.node; writeFileSync(join(iface, 'interface.json'), JSON.stringify(cfg, null, 2));
  writeFileSync(join(iface, 'rules.json'), '{}');
  await new Promise(r => setTimeout(r, 5));
  const r = await run('prove', '--interface', iface);
  assert.equal(r.code, 0, r.out);
  const prop = JSON.parse(readFileSync(join(iface, 'runs', 'proposed-rules.json'), 'utf8'));
  const paths = prop.ignore.map(x => x.path);
  assert.ok(paths.includes('/Ack/At'), JSON.stringify(prop));
  assert.ok(paths.includes('/Create/Stamp'), JSON.stringify(prop));
  assert.ok(prop.ignoreMeta.some(m => m.field === 'fileName'), JSON.stringify(prop));
  assert.match(readFileSync(join(iface, 'runs', 'prove-report.md'), 'utf8'), /run A vs run B/);
});

test('mask command: folder in, masked folder out, clean scan', async () => {
  const src = join(root, 'raw'), dst = join(root, 'masked');
  mkdirSync(src, { recursive: true });
  writeFileSync(join(src, 'in.xml'), '<Order><Customer><Name>Jane Doe</Name><Email>jane@contoso.com</Email></Customer></Order>');
  writeFileSync(join(root, 'masking.json'), JSON.stringify({ rules: [{ path: '//Customer/*', method: 'token' }, { path: '//Email', method: 'email' }] }));
  const r = await new Promise((ok) => execFile(process.execPath, [cli, 'mask', src, dst, '--rules', join(root, 'masking.json')], { encoding: 'utf8', env: { ...process.env, BT2NODE_MASK_KEY: 'test-key' } }, (err, o, e) => ok({ code: err ? err.code : 0, out: o + e })));
  assert.equal(r.code, 0, r.out);
  const out = readFileSync(join(dst, 'in.xml'), 'utf8');
  assert.ok(!out.includes('Jane') && !out.includes('contoso.com'), out);
});
