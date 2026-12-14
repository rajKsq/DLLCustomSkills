// Turn a capture export (Export-BtTracked.ps1 output, or anything in the same shape) into replay cases.
//
// export/index.json: { "messages": [ { "messageId", "timestamp", "direction": "Receive|Send", "port", "adapter", "url",
//                                      "interchangeId", "serviceInstance", "activityId", "fileName", "body": "msg/<id>.body",
//                                      "context": "msg/<id>.context.json" } ] }
//
// interface.json "capture" section says how ports map to the case:
// "capture": { "trigger": ["RP_Orders"],                  receive ports whose messages start an exchange
//              "backends": { "SP_SAP_Order": "sap" },     two-way send ports -> back-end name used by the mock
//              "outputs":  { "SP_Archive": "archive" },   one-way send ports -> output channel
//              "groupBy": "interchange" }                 interchange | service | activity | window:<seconds>

import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, copyFileSync } from 'node:fs';
import { join, basename } from 'node:path';
import { createHash } from 'node:crypto';
import { decodeBytes } from './xml.mjs';

export function casesFromCapture({ exportDir, exportDirs, ifaceDir, iface, prefix = 'X', limit = Infinity, allowRaw = false, log = () => {} }) {
  // Several exports can be merged, e.g. a tracking export (triggers, outputs) plus record-proxy recordings (back-end calls).
  const dirs = exportDirs || [exportDir];
  const idx = { messages: [] };
  for (const d of dirs) {
    const one = JSON.parse(readFileSync(join(d, 'index.json'), 'utf8').replace(/^\uFEFF/, ''));
    if (one.raw === true && !allowRaw) throw new Error(`${d} is marked raw (unmasked). Mask it first (bt2node mask), or pass --allow-raw for test data the client has exempted from masking.`);
    for (const m of one.messages || []) idx.messages.push({ ...m, _dir: d });
  }
  const exportDirOf = (m) => m._dir;
  const cap = iface.capture || {};
  const triggers = new Set(cap.trigger || []);
  const backends = cap.backends || {};
  const outputs = cap.outputs || {};
  const groupBy = cap.groupBy || 'interchange';
  if (!triggers.size) throw new Error('interface.json needs capture.trigger (receive port names that start an exchange)');

  const isRecv = (m) => /^r/i.test(String(m.direction)) || m.direction === 0 || m.direction === '0';
  const unreadable = idx.messages.filter(m => m.error).map(m => `${m.port}: ${m.error}`);
  const msgs = idx.messages.filter(m => !m.error).sort((a, b) => a.timestamp.localeCompare(b.timestamp));
  const starts = msgs.filter(m => isRecv(m) && triggers.has(m.port));
  const casesDir = join(ifaceDir, 'cases');
  mkdirSync(casesDir, { recursive: true });
  const existing = new Set(readdirSync(casesDir).flatMap(d => {
    try { return [JSON.parse(readFileSync(join(casesDir, d, 'case.json'), 'utf8')).inputHash]; } catch { return []; }
  }).filter(Boolean));
  let seq = readdirSync(casesDir).filter(d => d.startsWith(`${prefix}-`)).length;
  const made = [], skipped = [], unmapped = new Set();

  starts.forEach((start, si) => {
    if (made.length >= limit) return;
    const next = starts[si + 1];
    let group;
    if (groupBy === 'interchange' && start.interchangeId) group = msgs.filter(m => m.interchangeId === start.interchangeId);
    else if (groupBy === 'service' && start.serviceInstance) group = msgs.filter(m => m.serviceInstance === start.serviceInstance);
    else if (groupBy === 'activity' && start.activityId) group = msgs.filter(m => m.activityId === start.activityId);
    const secs = Number(/^window:(\d+)/.exec(groupBy)?.[1] || cap.windowSeconds || 30);
    const end = Math.min(Date.parse(start.timestamp) + secs * 1000, next ? Date.parse(next.timestamp) : Infinity);
    const inWindow = (m) => Date.parse(m.timestamp) >= Date.parse(start.timestamp) && Date.parse(m.timestamp) < end;
    if (!group) group = msgs.filter(inWindow);
    // merged exports (tracking + record-proxy recordings) don't share ids: add the other exports' messages by time window
    else if (dirs.length > 1) group = [...group, ...msgs.filter(m => m._dir !== start._dir && inWindow(m) && !group.includes(m))].sort((a, b) => a.timestamp.localeCompare(b.timestamp));
    const input = readFileSync(join(exportDirOf(start), start.body));
    const inputHash = createHash('sha256').update(input).digest('hex').slice(0, 16);
    if (existing.has(inputHash)) { skipped.push(start.messageId); return; }
    existing.add(inputHash);

    const id = `${prefix}-${String(++seq).padStart(4, '0')}`;
    const dir = join(casesDir, id);
    mkdirSync(join(dir, 'backend'), { recursive: true });
    mkdirSync(join(dir, 'observed', 'outputs'), { recursive: true });
    mkdirSync(join(dir, 'observed', 'calls'), { recursive: true });
    const ext = extFor(input);
    writeFileSync(join(dir, `input${ext}`), input);

    const kase = { id, source: 'capture', capturedAt: start.timestamp, inputHash, trigger: { file: `input${ext}`, port: start.port, fileName: start.fileName ? basename(String(start.fileName).replace(/\\/g, '/')) : undefined, context: start.context ? `context.json` : undefined }, backends: {}, path: 'unlabelled', tags: [] };
    if (start.context && existsSync(join(exportDirOf(start), start.context))) copyFileSync(join(exportDirOf(start), start.context), join(dir, 'context.json'));
    const observed = { outcome: { status: 'unknown' }, outputs: [], calls: [] };
    let nOut = 0, nCall = 0, faults = 0;
    const rest = group.filter(m => m !== start);
    for (let i = 0; i < rest.length; i++) {
      const m = rest[i];
      if (!m.body || !existsSync(join(exportDirOf(m), m.body))) continue;
      const body = readFileSync(join(exportDirOf(m), m.body));
      if (!isRecv(m) && backends[m.port]) {
        const b = backends[m.port];
        const req = `calls/${String(++nCall).padStart(3, '0')}-${b}.req`;
        writeFileSync(join(dir, 'observed', req), body);
        const sa = m.headers?.soapaction || m.headers?.SOAPAction;
        observed.calls.push({ backend: b, request: req, ...(sa ? { soapAction: String(sa).replace(/^"|"$/g, '') } : {}) });
        // the back end's answer is the next Receive on the same (solicit-response) port
        const resp = rest.slice(i + 1).find(x => isRecv(x) && x.port === m.port);
        if (resp) {
          const rb = readFileSync(join(exportDirOf(resp), resp.body));
          const rf = `backend/${b}-${(kase.backends[b] || []).length + 1}${extFor(rb)}`;
          writeFileSync(join(dir, rf), rb);
          // keep failures failing: a recorded status wins; a SOAP fault body means HTTP 500 (SOAP 1.1 over HTTP)
          const fault = isFault(rb);
          const status = Number(resp.status) || (fault ? 500 : 200);
          if (fault || status >= 400) faults++;
          (kase.backends[b] = kase.backends[b] || []).push({ ...(sa ? { match: { soapAction: String(sa).replace(/^"|"$/g, '') } } : {}), respond: { status, file: rf, headers: { 'Content-Type': contentType(rb) } }, ...(fault ? { note: 'back end answered with a fault' } : {}) });
        } else {
          (kase.backends[b] = kase.backends[b] || []).push({ respond: { status: 200, body: '' }, note: 'no response captured for this call' });
        }
      } else if (!isRecv(m) && outputs[m.port]) {
        const ch = outputs[m.port];
        const f = `outputs/${String(++nOut).padStart(2, '0')}-${ch}${extFor(body)}`;
        writeFileSync(join(dir, 'observed', f), body);
        observed.outputs.push({ channel: ch, file: f, meta: m.fileName ? { fileName: basename(String(m.fileName).replace(/\\/g, '/')) } : {} });
      } else if (!(isRecv(m) && backends[m.port]) && !triggers.has(m.port)) {
        unmapped.add(`${m.direction} ${m.port}`);
      }
    }
    observed.outcome = faults
      ? { status: 'unknown', detail: `${faults} back-end fault(s) in this exchange: confirm what BizTalk did (suspended, error message, retry) and set the status` }
      : (nCall || nOut) ? { status: 'completed', detail: 'from capture' } : { status: 'unknown', detail: 'no outputs or calls captured for this exchange' };
    if (faults) { kase.path = 'error'; kase.notes = 'contains back-end faults'; }
    writeFileSync(join(dir, 'case.json'), JSON.stringify(kase, null, 2));
    writeFileSync(join(dir, 'observed', 'result.json'), JSON.stringify(observed, null, 2));
    made.push(id);
    log(`${id}: ${nCall} back-end call(s), ${nOut} output(s)`);
  });
  return { made, skipped, unmapped: [...unmapped], unreadable };
}

function isFault(buf) {
  return /<([\w-]+:)?Fault[\s>]/.test(decodeBytes(buf).text.slice(0, 4000));
}

function extFor(buf) {
  const s = decodeBytes(buf).text.trimStart();
  return s.startsWith('<') ? '.xml' : s.startsWith('{') || s.startsWith('[') ? '.json' : '.txt';
}
function contentType(buf) {
  const e = extFor(buf);
  return e === '.xml' ? 'text/xml' : e === '.json' ? 'application/json' : 'text/plain';
}
