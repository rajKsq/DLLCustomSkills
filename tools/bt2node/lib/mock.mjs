// Scripted back-end mock for HTTP/SOAP calls, with fault injection and a call journal.
//
// Point a send port (BizTalk) or an outbound client (Node) at  http://<host>:<port>/<backend>/<anything>
// The first path segment names the back end; the case script says how it answers.
//
// case.json (excerpt):
// "backends": {
//   "sap": [ { "respond": { "status": 200, "file": "backend/sap-1.resp.xml", "headers": {"Content-Type": "text/xml"} },
//              "match": { "soapAction": "urn:CreateOrder", "contains": "SO-123" } } ]
// },
// "faults": [ { "backend": "sap", "mode": "fail-first:2" } ]      modes: fail-first:N | status:CODE | delay:MS | drop
//
// Admin:  POST /__mock/load {caseDir, runDir}   POST /__mock/reset   GET /__mock/journal   GET /__mock/health

import { createServer } from 'node:http';
import { createServer as createTlsServer } from 'node:https';
import { readFileSync, mkdirSync, writeFileSync, existsSync } from 'node:fs';
import { join, isAbsolute, resolve } from 'node:path';

export function startMock({ port = 8099, host = '0.0.0.0', tls, log = () => {} } = {}) {
  // tls: { key, cert } (PEM) for send ports that require HTTPS; the BizTalk host must trust the certificate.
  let state = fresh();

  function fresh(caseDir, runDir) {
    let script = { backends: {}, faults: [] };
    if (caseDir) script = JSON.parse(readFileSync(join(caseDir, 'case.json'), 'utf8'));
    return { caseDir, runDir, script, step: {}, failed: {}, journal: [], seq: 0 };
  }

  const handler = async (req, res) => {
    const body = await readBody(req);
    const url = new URL(req.url, 'http://mock');
    try {
      if (url.pathname === '/__mock/health') return json(res, 200, { ok: true, case: state.caseDir || null });
      if (url.pathname === '/__mock/load' && req.method === 'POST') {
        const { caseDir, runDir } = JSON.parse(body.toString('utf8') || '{}');
        state = fresh(abs(caseDir), runDir ? abs(runDir) : undefined);
        log(`loaded case ${state.caseDir}`);
        return json(res, 200, { ok: true });
      }
      if (url.pathname === '/__mock/reset' && req.method === 'POST') { state = fresh(); return json(res, 200, { ok: true }); }
      if (url.pathname === '/__mock/journal') return json(res, 200, state.journal);
      return await handle(req, res, url, body);
    } catch (err) {
      log(`error: ${err.message}`);
      return json(res, 500, { error: err.message });
    }
  };
  const server = tls ? createTlsServer(tls, handler) : createServer(handler);

  async function handle(req, res, url, body) {
    const backend = decodeURIComponent(url.pathname.split('/')[1] || '');
    const seq = ++state.seq;
    const soapAction = (req.headers['soapaction'] || '').replace(/^"|"$/g, '') || (/action="([^"]+)"/.exec(req.headers['content-type'] || '') || [])[1] || undefined;
    const entry = { seq, at: new Date().toISOString(), backend, method: req.method, path: url.pathname.slice(backend.length + 1) || '/', soapAction, contentType: req.headers['content-type'] };
    if (state.runDir) {
      mkdirSync(join(state.runDir, 'calls'), { recursive: true });
      entry.request = `calls/${String(seq).padStart(3, '0')}-${safe(backend)}.req`;
      writeFileSync(join(state.runDir, entry.request), body);
    }
    state.journal.push(entry);

    const steps = state.script.backends?.[backend];
    if (!steps || !steps.length) {
      entry.status = 502; entry.note = 'no script for this back end';
      return send(res, 502, { 'Content-Type': 'text/plain' }, `bt2node mock: no scripted response for back end '${backend}'`);
    }

    for (const f of (state.script.faults || []).filter(x => x.backend === backend)) {
      const [mode, arg] = String(f.mode).split(':');
      if (mode === 'fail-first') {
        state.failed[backend] = state.failed[backend] || 0;
        if (state.failed[backend] < Number(arg)) {
          state.failed[backend]++;
          entry.status = Number(f.status || 503); entry.fault = f.mode;
          return send(res, entry.status, { 'Content-Type': 'text/plain' }, 'bt2node mock: injected failure');
        }
      } else if (mode === 'status') {
        entry.status = Number(arg); entry.fault = f.mode;
        return send(res, entry.status, { 'Content-Type': 'text/plain' }, 'bt2node mock: injected status');
      } else if (mode === 'delay') {
        entry.fault = f.mode;
        await new Promise(r => setTimeout(r, Number(arg)));
      } else if (mode === 'drop') {
        entry.fault = f.mode; entry.status = 0;
        req.socket.destroy();
        return;
      }
    }

    const i = state.step[backend] || 0;
    const step = steps[Math.min(i, steps.length - 1)];
    state.step[backend] = i + 1;
    entry.step = Math.min(i, steps.length - 1) + 1;
    if (i >= steps.length) entry.note = 'script exhausted; repeated last response';
    if (step.match) {
      const text = body.toString('utf8');
      const bad = [];
      if (step.match.soapAction && step.match.soapAction !== soapAction) bad.push(`soapAction ${soapAction} != ${step.match.soapAction}`);
      if (step.match.path && !entry.path.includes(step.match.path)) bad.push(`path ${entry.path} lacks ${step.match.path}`);
      if (step.match.contains && !text.includes(step.match.contains)) bad.push(`body lacks '${step.match.contains}'`);
      if (bad.length) entry.mismatch = bad;
    }
    const r = step.respond || {};
    const payload = r.file ? readFileSync(join(state.caseDir, r.file)) : Buffer.from(r.body ?? '');
    entry.status = r.status || 200;
    if (r.delayMs) await new Promise(x => setTimeout(x, r.delayMs));
    return send(res, entry.status, r.headers || {}, payload);
  }

  return new Promise((ok) => server.listen(port, host, () => ok(server)));
}

function abs(p) { return isAbsolute(p) ? p : resolve(process.cwd(), p); }
function safe(s) { return s.replace(/[^\w.-]/g, '_') || 'root'; }
function json(res, status, obj) { return send(res, status, { 'Content-Type': 'application/json' }, JSON.stringify(obj, null, 2)); }
function send(res, status, headers, body) { res.writeHead(status, headers); res.end(body); }
function readBody(req) {
  return new Promise((ok, fail) => { const chunks = []; req.on('data', c => chunks.push(c)); req.on('end', () => ok(Buffer.concat(chunks))); req.on('error', fail); });
}

