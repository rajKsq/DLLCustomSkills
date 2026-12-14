import { test } from 'node:test';
import assert from 'node:assert/strict';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseXml, decodeBytes } from '../lib/xml.mjs';
import { diffPayload, normalizeRules } from '../lib/diff.mjs';
import { token, luhn, email, maskPayload, scanText } from '../lib/mask.mjs';
import { buildInventory, decodeFilter } from '../lib/inventory.mjs';
import { matches } from '../lib/paths.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const B = (s) => Buffer.from(s, 'utf8');

test('xml: namespaces, entities, CDATA', () => {
  const el = parseXml('<a:Order xmlns:a="urn:o" id="1"><a:Note><![CDATA[<x>&]]></a:Note><b>&lt;&#65;</b></a:Order>');
  assert.equal(el.local, 'Order');
  assert.equal(el.ns, 'urn:o');
  assert.equal(el.children[0].children[0].value, '<x>&');
  assert.equal(el.children[1].children[0].value, '<A');
});

test('xml: refuses DOCTYPE and bare &', () => {
  assert.throws(() => parseXml('<!DOCTYPE x [<!ENTITY e "boom">]><x>&e;</x>'));
  assert.throws(() => parseXml('<x>a & b</x>'));
});

test('xml: UTF-16 with BOM decodes', () => {
  const buf = Buffer.concat([Buffer.from([0xff, 0xfe]), Buffer.from('<x>é</x>', 'utf16le')]);
  const d = decodeBytes(buf);
  assert.equal(d.encoding, 'utf-16le');
  assert.equal(d.bom, true);
  assert.equal(parseXml(d.text).children[0].value, 'é');
});

test('paths: patterns', () => {
  assert.ok(matches('//CreatedAt', '/Order/Header/CreatedAt'));
  assert.ok(matches('/Order/*/CreatedAt', '/Order/Header/CreatedAt'));
  assert.ok(matches('//@id', '/Order/Line/@id'));
  assert.ok(!matches('/Order/CreatedAt', '/Order/Header/CreatedAt'));
  assert.ok(matches('$.meta.id', '/meta/id'));
  assert.ok(matches('$..ts', '/a/b/ts'));
});

test('diff: same document with different prefixes is IDENTICAL', () => {
  const r = diffPayload(B('<a:O xmlns:a="urn:x"><a:V>1</a:V></a:O>'), B('<O xmlns="urn:x">\n  <V>1</V>\n</O>'));
  assert.equal(r.verdict, 'IDENTICAL');
});

test('diff: value difference is DIFFERENT; an ignore rule makes it EQUIVALENT', () => {
  const e = B('<O><Id>1</Id><At>2026-01-01</At></O>'), a = B('<O><Id>1</Id><At>2026-02-02</At></O>');
  assert.equal(diffPayload(e, a).verdict, 'DIFFERENT');
  const r = diffPayload(e, a, normalizeRules({ ignore: [{ path: '//At', why: 'send time' }] }));
  assert.equal(r.verdict, 'EQUIVALENT');
  assert.deepEqual(r.rulesApplied, ['ignore#1']);
});

test('diff: unordered by key, numeric equivalence, order of siblings', () => {
  const e = B('<O><L><N>1</N><P>1.50</P></L><L><N>2</N><P>2</P></L></O>');
  const a = B('<O><L><N>2</N><P>2.0</P></L><L><N>1</N><P>1.5</P></L></O>');
  assert.equal(diffPayload(e, a).verdict, 'DIFFERENT');
  const r = diffPayload(e, a, normalizeRules({ unordered: [{ path: '/O/L', key: 'N', why: 'receiver sorts' }], numeric: [{ path: '//P', why: 'decimal' }] }));
  assert.equal(r.verdict, 'EQUIVALENT');
  const o = diffPayload(B('<O><A/><B/></O>'), B('<O><B/><A/></O>'));
  assert.equal(o.verdict, 'DIFFERENT');
  assert.equal(o.differences[0].kind, 'order');
});

test('diff: JSON and encoding meta', () => {
  assert.equal(diffPayload(B('{"a":1,"b":[1,2]}'), B('{"b":[1,2],"a":1}')).verdict, 'IDENTICAL');
  assert.equal(diffPayload(B('{"a":1}'), B('{"a":null}')).verdict, 'DIFFERENT');
  const u16 = Buffer.concat([Buffer.from([0xff, 0xfe]), Buffer.from('<x>1</x>', 'utf16le')]);
  const r = diffPayload(u16, B('<x>1</x>'));
  assert.equal(r.verdict, 'DIFFERENT');
  assert.equal(r.differences[0].path, '#encoding');
  assert.equal(diffPayload(u16, B('<x>1</x>'), normalizeRules({ ignoreMeta: [{ field: 'encoding', why: 'receiver accepts both' }] })).verdict, 'EQUIVALENT');
});

test('mask: deterministic and format-keeping', () => {
  assert.equal(token('Ab-12', 'k'), token('Ab-12', 'k'));
  assert.notEqual(token('Ab-12', 'k'), token('Ab-12', 'other'));
  assert.match(token('Ab-12', 'k'), /^[A-Z][a-z]-\d\d$/);
  const card = luhn('4111 1111 1111 1111', 'k');
  assert.match(card, /^\d{4} \d{4} \d{4} \d{4}$/);
  const d = card.replace(/\D/g, '');
  let sum = 0; for (let i = 0; i < d.length; i++) { let x = Number(d[d.length - 1 - i]); if (i % 2) { x *= 2; if (x > 9) x -= 9; } sum += x; }
  assert.equal(sum % 10, 0, 'masked card still passes the Luhn check');
  assert.equal(scanText(card).filter(h => h.kind === 'card').length, 0, 'masked card is not mistaken for a real one');
  assert.equal(scanText('4111 1111 1111 1111').filter(h => h.kind === 'card').length, 1, 'a real-looking card is still found');
  assert.match(email('jane.doe@contoso.com', 'k'), /^[a-z]{4}\.[a-z]{3}@[a-z]{7}\.test$/);
});

test('mask: XML payload by rules, scan clean afterwards', () => {
  const src = B('<?xml version="1.0"?><Order><Customer><Name>Jane Doe</Name><Email>jane@contoso.com</Email></Customer><Country>NL</Country><Id>SO-123</Id></Order>');
  const rules = { rules: [{ path: '//Customer/*', method: 'token' }, { path: '//Email', method: 'email' }] };
  const { output, masked } = maskPayload(src, rules, 'k');
  const t = output.toString('utf8');
  assert.ok(t.startsWith('<?xml'));
  assert.ok(!t.includes('Jane'));
  assert.ok(t.includes('<Country>NL</Country>') && t.includes('<Id>SO-123</Id>'));
  assert.equal(masked.length, 2);
  assert.equal(scanText(t).length, 0);
  assert.equal(scanText(src.toString()).length, 1);
});

test('inventory: reads the sample estate', () => {
  const inv = buildInventory([join(here, 'fixtures', 'estate')]);
  assert.equal(inv.receivePorts.length, 1);
  assert.equal(inv.sendPorts.length, 3);
  const archive = inv.sendPorts.find(s => s.name === 'SP_Archive');
  assert.match(archive.filter.text, /BTS.ReceivePortName == 'RP_Orders'/);
  assert.match(archive.filter.text, /BTS.MessageType exists/);
  assert.deepEqual(archive.subscribesToReceivePorts, ['RP_Orders']);
  assert.equal(inv.signals.scriptingFunctoids, 2);
  assert.equal(inv.signals.customFunctoids, 1);
  assert.equal(inv.signals.externalAssemblyCalls, 1);
  assert.deepEqual(inv.signals.dynamicSendPorts, ['SP_Notify_Dynamic']);
  assert.deepEqual(inv.signals.orderedSendPorts, ['SP_Archive']);
  const o = inv.orchestrations.find(x => x.fullName === 'Contoso.Orders.Orchestrations.ProcessOrder');
  assert.ok(o, 'orchestration from bindings and .odx merged');
  assert.deepEqual(o.receivePorts, ['RP_Orders']);
  assert.equal(o.shapes.Listen, 1);
  assert.deepEqual(o.correlationSets, ['corrOrderId']);
  assert.ok(o.transactions.longRunning);
  assert.ok(o.callsRules && o.timeSensitive);
  assert.deepEqual(inv.signals.customPipelineComponents, ['Contoso.Pipelines.Components.ArchiveAndUnzip']);
  assert.deepEqual(inv.schemas[0].promotedProperties, ['ns0:Region']);
  assert.equal(inv.warnings.length, 0, inv.warnings.join('; '));
});

test('inventory: filter decoding', () => {
  const f = decodeFilter('<Filter><Group><Statement Property="A" Operator="5" Value="x" /></Group></Filter>');
  assert.equal(f.text, "A != 'x'");
});

test('cases-from-capture: builds input, back-end script and observed result', async () => {
  const { casesFromCapture } = await import('../lib/cases.mjs');
  const { mkdtempSync, mkdirSync, writeFileSync, readFileSync, existsSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const exp = mkdtempSync(join(tmpdir(), 'bt2node-cap-'));
  mkdirSync(join(exp, 'msg'));
  const w = (id, body) => { writeFileSync(join(exp, 'msg', `${id}.body`), body); return `msg/${id}.body`; };
  const messages = [
    { messageId: 'm1', timestamp: '2026-12-14T10:00:00.000Z', direction: 'Receive', port: 'RP_Orders', interchangeId: 'I1', fileName: 'C:\\in\\orders_1.xml', body: w('m1', '<Order><Id>1</Id></Order>') },
    { messageId: 'm2', timestamp: '2026-12-14T10:00:01.000Z', direction: 'Send', port: 'SP_SAP_Order', interchangeId: 'I1', body: w('m2', '<Create><OrderNo>1</OrderNo></Create>') },
    { messageId: 'm3', timestamp: '2026-12-14T10:00:02.000Z', direction: 'Receive', port: 'SP_SAP_Order', interchangeId: 'I1', body: w('m3', '<CreateResponse><SapNo>9</SapNo></CreateResponse>') },
    { messageId: 'm4', timestamp: '2026-12-14T10:00:03.000Z', direction: 'Send', port: 'SP_Archive', interchangeId: 'I1', fileName: 'SO-1.xml', body: w('m4', '<Archived><Id>1</Id></Archived>') },
    { messageId: 'm5', timestamp: '2026-12-14T10:00:04.000Z', direction: 'Send', port: 'SP_Audit', interchangeId: 'I1', body: w('m5', '<Audit/>') },
    { messageId: 'm6', timestamp: '2026-12-14T10:05:00.000Z', direction: 'Receive', port: 'RP_Orders', interchangeId: 'I2', body: w('m6', '<Order><Id>1</Id></Order>') },
  ];
  writeFileSync(join(exp, 'index.json'), JSON.stringify({ messages }));
  const ifaceDir = mkdtempSync(join(tmpdir(), 'bt2node-if-'));
  const iface = { capture: { trigger: ['RP_Orders'], backends: { SP_SAP_Order: 'sap' }, outputs: { SP_Archive: 'archive' }, groupBy: 'interchange' } };
  const r = casesFromCapture({ exportDir: exp, ifaceDir, iface });
  assert.deepEqual(r.made, ['X-0001']);
  assert.equal(r.skipped.length, 1, 'second identical input is skipped');
  assert.deepEqual(r.unmapped, ['Send SP_Audit']);
  const c = JSON.parse(readFileSync(join(ifaceDir, 'cases', 'X-0001', 'case.json'), 'utf8'));
  assert.equal(c.trigger.fileName, 'orders_1.xml');
  assert.equal(c.backends.sap.length, 1);
  assert.ok(existsSync(join(ifaceDir, 'cases', 'X-0001', c.backends.sap[0].respond.file)));
  const o = JSON.parse(readFileSync(join(ifaceDir, 'cases', 'X-0001', 'observed', 'result.json'), 'utf8'));
  assert.equal(o.calls.length, 1);
  assert.equal(o.outputs[0].channel, 'archive');
  assert.equal(o.outputs[0].meta.fileName, 'SO-1.xml');
});
