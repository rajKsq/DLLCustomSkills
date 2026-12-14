// Replay a case against a target (BizTalk or Node.js) and record what happened.
//
// interface.json:
// { "slug": "order-to-sap",
//   "targets": {
//     "biztalk": { "entry":   { "kind": "file", "folder": "\\\\btsnp\\in\\orders", "fileName": "{case}.xml" },
//                  "outputs": [ { "channel": "archive", "kind": "folder", "folder": "\\\\btsnp\\out\\archive", "pattern": "*.xml" } ] },
//     "node":    { "entry":   { "kind": "http", "url": "http://localhost:7071/api/orders", "method": "POST" },
//                  "outputs": [ { "channel": "response", "kind": "http-response" },
//                               { "channel": "archive",  "kind": "folder", "folder": "./.local/archive" } ] } },
//   "mock": { "admin": "http://localhost:8099" },
//   "settleMs": 3000, "timeoutMs": 60000 }
//
// entry kinds:   http (POST/PUT the input; SOAP: set soapAction in case.json) | file (drop with temp name, then rename)
//                command (run any command; placeholders {input} {case} {caseDir} {run})
// output kinds:  http-response | folder (new files that appear) | command (a command that writes files into {out})
//
// case.json:  { "id": "C-001", "trigger": { "file": "input.xml", "headers": {}, "soapAction": "...", "fileName": "orders_1.xml" },
//               "backends": {...}, "faults": [...], "path": "happy", "tags": ["@REQ-021"] }

import { readFileSync, writeFileSync, mkdirSync, readdirSync, statSync, copyFileSync, renameSync, existsSync } from 'node:fs';
import { join, basename, extname, resolve, isAbsolute } from 'node:path';
import { execSync } from 'node:child_process';

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

export async function replayCase({ iface, ifaceDir, target, caseDir, runDir, log = () => {} }) {
  const t = iface.targets?.[target];
  if (!t) throw new Error(`interface.json has no target '${target}' (has: ${Object.keys(iface.targets || {}).join(', ')})`);
  const kase = JSON.parse(readFileSync(join(caseDir, 'case.json'), 'utf8'));
  const timeoutMs = kase.timeoutMs ?? t.timeoutMs ?? iface.timeoutMs ?? 60000;
  const caseId = kase.id || basename(caseDir);
  mkdirSync(join(runDir, 'outputs'), { recursive: true });
  const settleMs = t.settleMs ?? iface.settleMs ?? 3000;
  const mockAdmin = t.mock?.admin ?? iface.mock?.admin;
  const result = { case: caseId, target, startedAt: new Date().toISOString(), outcome: { status: 'unknown' }, outputs: [], calls: [] };

  if (mockAdmin) await post(`${mockAdmin}/__mock/load`, { caseDir: resolve(caseDir), runDir: resolve(runDir) });

  // snapshot output folders so we only collect what this run produced
  const folders = (t.outputs || []).filter(o => o.kind === 'folder').map(o => ({ ...o, dir: absFrom(ifaceDir, o.folder) }));
  const before = new Map(folders.map(f => [f.channel, new Set(list(f.dir, f.pattern))]));

  const inputFile = join(caseDir, kase.trigger?.file || 'input.xml');
  const input = readFileSync(inputFile);
  const vars = { input: inputFile, case: caseId, caseDir: resolve(caseDir), run: resolve(runDir) };
  const e = t.entry || {};
  let httpResponse;
  log(`${caseId} → ${target} (${e.kind})`);

  if (e.kind === 'http') {
    const headers = { ...(e.headers || {}), ...(kase.trigger?.headers || {}) };
    if (kase.trigger?.soapAction) headers.SOAPAction = `"${kase.trigger.soapAction}"`;
    if (!Object.keys(headers).some(h => h.toLowerCase() === 'content-type')) headers['Content-Type'] = guessType(inputFile);
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), timeoutMs);
    try {
      const r = await fetch(fill(e.url, vars), { method: e.method || 'POST', headers, body: input, signal: ctl.signal });
      httpResponse = { status: r.status, headers: Object.fromEntries(r.headers), body: Buffer.from(await r.arrayBuffer()) };
    } catch (err) {
      result.outcome = { status: err.name === 'AbortError' ? 'timeout' : 'error', detail: err.message };
    } finally { clearTimeout(timer); }
  } else if (e.kind === 'file') {
    const dir = absFrom(ifaceDir, fill(e.folder, vars));
    const name = fill(kase.trigger?.fileName || e.fileName || `{case}${extname(inputFile)}`, vars);
    const tmp = join(dir, `${name}.bt2node.tmp`);
    writeFileSync(tmp, input);
    renameSync(tmp, join(dir, name));
  } else if (e.kind === 'command') {
    try { execSync(fill(e.run, vars), { stdio: 'pipe', timeout: timeoutMs, cwd: ifaceDir }); }
    catch (err) { result.outcome = { status: 'error', detail: `entry command failed: ${String(err.stderr || err.message).slice(0, 500)}` }; }
  } else {
    throw new Error(`Unknown entry kind '${e.kind}'`);
  }

  // collect outputs
  let n = 0;
  const addOutput = (channel, buf, meta) => {
    n++;
    const ext = meta.fileName ? extname(meta.fileName) || '.dat' : guessExt(buf);
    const rel = `outputs/${String(n).padStart(2, '0')}-${safeName(channel)}${ext}`;
    writeFileSync(join(runDir, rel), buf);
    result.outputs.push({ channel, file: rel, meta });
  };
  for (const o of t.outputs || []) {
    if (o.kind === 'http-response' && httpResponse) {
      const meta = { status: httpResponse.status, contentType: httpResponse.headers['content-type'] };
      addOutput(o.channel || 'response', httpResponse.body, meta);
    }
  }
  if (folders.length) {
    const started = Date.now();
    let lastChange = Date.now(), seen = 0;
    while (Date.now() - started < timeoutMs) {
      const count = folders.reduce((s, f) => s + list(f.dir, f.pattern).filter(x => !before.get(f.channel).has(x)).length, 0);
      if (count !== seen) { seen = count; lastChange = Date.now(); }
      if (seen > 0 && Date.now() - lastChange >= settleMs) break;
      await sleep(250);
    }
    for (const f of folders) {
      for (const name of list(f.dir, f.pattern).filter(x => !before.get(f.channel).has(x)).sort()) {
        addOutput(f.channel, readFileSync(join(f.dir, name)), { fileName: name });
      }
    }
  }
  for (const o of (t.outputs || []).filter(x => x.kind === 'command')) {
    const out = join(runDir, 'tmp-' + safeName(o.channel));
    mkdirSync(out, { recursive: true });
    try { execSync(fill(o.run, { ...vars, out }), { stdio: 'pipe', timeout: timeoutMs, cwd: ifaceDir }); } catch (err) { result.notes = [...(result.notes || []), `output command for ${o.channel} failed: ${String(err.stderr || err.message).slice(0, 300)}`]; }
    for (const name of readdirSync(out).sort()) addOutput(o.channel, readFileSync(join(out, name)), { fileName: name });
  }

  if (mockAdmin) {
    const journal = await (await fetch(`${mockAdmin}/__mock/journal`)).json();
    result.calls = journal.map(j => ({ backend: j.backend, method: j.method, path: j.path, soapAction: j.soapAction, request: j.request, status: j.status, fault: j.fault, mismatch: j.mismatch, note: j.note }));
  }

  // optional: ask the target what really happened (e.g. BizTalk suspended the instance)
  // While BizTalk is still retrying (status "running"), ask again until the case's time is up.
  // Error cases need timeoutMs longer than RetryCount x RetryInterval (lower the interval for replay).
  if (t.outcomeCommand) {
    const deadline = Date.parse(result.startedAt) + timeoutMs;
    for (;;) {
      try {
        const out = execSync(fill(t.outcomeCommand, { ...vars, since: result.startedAt }), { stdio: 'pipe', timeout: 120000, cwd: ifaceDir }).toString('utf8').trim();
        const o = JSON.parse(out.slice(out.indexOf('{')));
        if (o.status) result.outcome = { status: o.status, detail: o.detail };
      } catch (err) { result.notes = [...(result.notes || []), `outcome command failed: ${String(err.stderr || err.message).slice(0, 300)}`]; break; }
      if (result.outcome.status !== 'running' || Date.now() >= deadline) break;
      await sleep(Math.min(15000, Math.max(1000, deadline - Date.now())));
    }
  }

  if (result.outcome.status === 'unknown') {
    if (httpResponse && httpResponse.status >= 400) result.outcome = { status: 'error', detail: `HTTP ${httpResponse.status}` };
    else if (httpResponse || result.outputs.length) result.outcome = { status: 'completed' };
    else result.outcome = { status: 'timeout', detail: `no output within ${timeoutMs} ms` };
  }
  result.finishedAt = new Date().toISOString();
  writeFileSync(join(runDir, 'result.json'), JSON.stringify(result, null, 2));
  return result;
}

export function listCases(casesDir) {
  return readdirSync(casesDir).map(d => join(casesDir, d)).filter(d => statSync(d).isDirectory() && existsSync(join(d, 'case.json'))).sort();
}

function list(dir, pattern) {
  if (!existsSync(dir)) return [];
  const rx = pattern ? new RegExp('^' + pattern.split('*').map(s => s.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$', 'i') : null;
  return readdirSync(dir).filter(n => !n.endsWith('.bt2node.tmp') && (!rx || rx.test(n)) && statSync(join(dir, n)).isFile());
}

function absFrom(base, p) { return isAbsolute(p) || /^\\\\/.test(p) ? p : resolve(base, p); }
function fill(s, vars) { return String(s).replace(/\{(\w+)\}/g, (m, k) => vars[k] ?? m); }
function safeName(s) { return String(s).replace(/[^\w.-]/g, '_'); }
function guessType(f) { const x = extname(f).toLowerCase(); return x === '.json' ? 'application/json' : x === '.xml' ? 'application/xml' : 'application/octet-stream'; }
function guessExt(buf) { const s = buf.subarray(0, 64).toString('utf8').replace(/^﻿/, '').trimStart(); return s.startsWith('<') ? '.xml' : s.startsWith('{') || s.startsWith('[') ? '.json' : '.txt'; }
async function post(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`mock admin ${url} answered ${r.status}: ${await r.text()}`);
}
