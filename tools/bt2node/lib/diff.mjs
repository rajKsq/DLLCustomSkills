// Semantic comparison of payloads (XML, JSON, text) and of whole replay results.
// Verdicts: IDENTICAL (no differences), EQUIVALENT (differences only where a named rule allows them),
// DIFFERENT (anything else). Every rule carries a "why".

import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { parseXml, decodeBytes } from './xml.mjs';
import { matches, matchesSelfOrAncestor, plainPath } from './paths.mjs';

// ---------- rules ----------

export function loadRules(file) {
  if (!file || !existsSync(file)) return normalizeRules({});
  return normalizeRules(JSON.parse(readFileSync(file, 'utf8')));
}

export function normalizeRules(r) {
  // Every rule must say why it is allowed: no silent weakening of the comparison.
  const missing = [];
  for (const k of ['ignore', 'unordered', 'numeric', 'trim', 'caseInsensitive', 'pattern', 'ignoreMeta', 'ignoreChannels']) {
    (r[k] || []).forEach((x, i) => { if (!x.why || !String(x.why).trim()) missing.push(`${k}[${i}] ${x.path || x.field || ''}`.trim()); });
  }
  if (missing.length) throw new Error(`rules without a "why" (every rule needs a reason): ${missing.join('; ')}`);
  const list = (k) => (r[k] || []).map((x, i) => ({ ...x, id: x.id || `${k}#${i + 1}` }));
  return {
    ignore: list('ignore'),
    unordered: list('unordered'),
    numeric: list('numeric'),
    trim: list('trim'),
    caseInsensitive: list('caseInsensitive'),
    pattern: list('pattern'),
    ignoreChannels: list('ignoreChannels'),
    ignoreMeta: list('ignoreMeta'),
    outputs: r.outputs || {},
    calls: r.calls || {},
  };
}

function inScope(rule, scope) {
  if (!rule.scope) return true;
  if (!scope) return false;
  const rx = new RegExp('^' + rule.scope.split('*').map(s => s.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
  return rx.test(scope);
}

// ---------- payload diff ----------

/**
 * Compare two payloads.
 * @returns {{kind, verdict, differences:[{path,kind,expected,actual,allowedBy?}], rulesApplied:string[]}}
 */
export function diffPayload(expectedBuf, actualBuf, rules = normalizeRules({}), scope) {
  const ctx = { rules, scope, raw: [], applied: new Set() };
  const e = decodeBytes(Buffer.from(expectedBuf));
  const a = decodeBytes(Buffer.from(actualBuf));
  if (e.encoding !== a.encoding || e.bom !== a.bom) {
    meta(ctx, 'encoding', `${e.encoding}${e.bom ? '+BOM' : ''}`, `${a.encoding}${a.bom ? '+BOM' : ''}`);
  }
  const kind = sniff(e.text) === sniff(a.text) ? sniff(e.text) : 'text';
  if (kind === 'xml') {
    let ex, ac;
    try { ex = parseXml(e.text); ac = parseXml(a.text); } catch (err) { return diffText(e.text, a.text, ctx, `xml parse failed: ${err.message}`); }
    compareXml(ex, ac, `/${ex.local}`, ctx);
  } else if (kind === 'json') {
    compareJson(JSON.parse(e.text), JSON.parse(a.text), '', ctx);
  } else {
    return diffText(e.text, a.text, ctx);
  }
  return finish(ctx, kind);
}

function sniff(t) {
  const s = t.trimStart();
  if (s.startsWith('<')) return 'xml';
  if (s.startsWith('{') || s.startsWith('[')) { try { JSON.parse(s); return 'json'; } catch { return 'text'; } }
  return 'text';
}

function finish(ctx, kind, note) {
  const differences = ctx.raw;
  const blocking = differences.filter(d => !d.allowedBy);
  const verdict = differences.length === 0 ? 'IDENTICAL' : blocking.length === 0 ? 'EQUIVALENT' : 'DIFFERENT';
  return { kind, verdict, differences, rulesApplied: [...ctx.applied], ...(note ? { note } : {}) };
}

function meta(ctx, field, expected, actual) {
  const rule = ctx.rules.ignoreMeta.find(r => r.field === field && inScope(r, ctx.scope));
  const d = { path: `#${field}`, kind: 'meta', expected, actual };
  if (rule) { d.allowedBy = rule.id; ctx.applied.add(rule.id); }
  ctx.raw.push(d);
}

function record(ctx, d) {
  const p = plainPath(d.path);
  const ig = ctx.rules.ignore.find(r => inScope(r, ctx.scope) && matchesSelfOrAncestor(r.path, p));
  if (ig) { d.allowedBy = ig.id; ctx.applied.add(ig.id); }
  else if (d.kind === 'value' && d.expected != null && d.actual != null) {
    const tryRule = (name, eq) => {
      const r = ctx.rules[name].find(x => inScope(x, ctx.scope) && matches(x.path, p));
      if (r && eq(String(d.expected), String(d.actual))) { d.allowedBy = r.id; ctx.applied.add(r.id); return true; }
      return false;
    };
    tryRule('numeric', (x, y) => x.trim() !== '' && !isNaN(Number(x)) && !isNaN(Number(y)) && Number(x) === Number(y))
      || tryRule('trim', (x, y) => x.trim() === y.trim())
      || tryRule('caseInsensitive', (x, y) => x.toLowerCase() === y.toLowerCase())
      // pattern: the value may differ, but both sides must have the same shape (e.g. an ISO timestamp)
      || tryPattern();
    function tryPattern() {
      const r = ctx.rules.pattern.find(x => inScope(x, ctx.scope) && matches(x.path, p));
      if (!r) return false;
      const rx = new RegExp(r.regex);
      if (rx.test(String(d.expected)) && rx.test(String(d.actual))) { d.allowedBy = r.id; ctx.applied.add(r.id); return true; }
      return false;
    }
  }
  ctx.raw.push(d);
}

function isIgnored(ctx, path) {
  const p = plainPath(path);
  return ctx.rules.ignore.some(r => inScope(r, ctx.scope) && matchesSelfOrAncestor(r.path, p));
}

// ---------- XML ----------

const elems = (el) => el.children.filter(c => c.type === 'element');
const qn = (el) => `{${el.ns}}${el.local}`;

function ownText(el) {
  const kids = elems(el);
  const texts = el.children.filter(c => c.type === 'text').map(c => c.value);
  if (kids.length) return texts.filter(t => t.trim() !== '').join('');
  return texts.join('');
}

function canon(el) {
  const attrs = el.attrs.map(a => `{${a.ns}}${a.local}=${a.value}`).sort().join(' ');
  return `<${qn(el)} ${attrs}>${ownText(el)}${elems(el).map(canon).join('')}</>`;
}

function keyOf(el, key) {
  if (!key) return canon(el);
  if (key.startsWith('@')) { const a = el.attrs.find(x => x.local === key.slice(1)); return a ? a.value : undefined; }
  const c = elems(el).find(x => x.local === key);
  return c ? ownText(c) : undefined;
}

function compareXml(e, a, path, ctx) {
  if (qn(e) !== qn(a)) { record(ctx, { path, kind: 'name', expected: qn(e), actual: qn(a) }); return; }
  // attributes
  const ea = new Map(e.attrs.map(x => [`{${x.ns}}${x.local}`, x]));
  const aa = new Map(a.attrs.map(x => [`{${x.ns}}${x.local}`, x]));
  for (const [k, x] of ea) {
    const p = `${path}/@${x.local}`;
    if (!aa.has(k)) record(ctx, { path: p, kind: 'missing', expected: x.value, actual: null });
    else if (aa.get(k).value !== x.value) record(ctx, { path: p, kind: 'value', expected: x.value, actual: aa.get(k).value });
  }
  for (const [k, x] of aa) if (!ea.has(k)) record(ctx, { path: `${path}/@${x.local}`, kind: 'extra', expected: null, actual: x.value });
  // text
  const et = ownText(e), at = ownText(a);
  if (et !== at) record(ctx, { path, kind: 'value', expected: et, actual: at });
  // children, grouped by qualified name
  const ek = elems(e), ak = elems(a);
  const names = [...new Set([...ek, ...ak].map(qn))];
  for (const n of names) {
    const le = ek.filter(c => qn(c) === n), la = ak.filter(c => qn(c) === n);
    const local = (le[0] || la[0]).local;
    const base = `${path}/${local}`;
    const multi = Math.max(le.length, la.length) > 1;
    const un = ctx.rules.unordered.find(r => inScope(r, ctx.scope) && matches(r.path, plainPath(base)));
    if (un && multi) {
      const used = new Set();
      let moved = false;
      le.forEach((x, i) => {
        const k = keyOf(x, un.key);
        const j = la.findIndex((y, jj) => !used.has(jj) && keyOf(y, un.key) === k);
        const label = un.key ? `[${un.key}=${k}]` : `[${i + 1}]`;
        if (j < 0) { record(ctx, { path: `${base}${label}`, kind: 'missing', expected: canon(x).slice(0, 200), actual: null }); return; }
        used.add(j); if (j !== i) moved = true;
        compareXml(x, la[j], `${base}${label}`, ctx);
      });
      la.forEach((y, j) => { if (!used.has(j)) record(ctx, { path: `${base}[${j + 1}]`, kind: 'extra', expected: null, actual: canon(y).slice(0, 200) }); });
      if (moved) ctx.applied.add(un.id);
      continue;
    }
    const m = Math.max(le.length, la.length);
    for (let i = 0; i < m; i++) {
      const p = multi ? `${base}[${i + 1}]` : base;
      if (i >= la.length) record(ctx, { path: p, kind: 'missing', expected: canon(le[i]).slice(0, 200), actual: null });
      else if (i >= le.length) record(ctx, { path: p, kind: 'extra', expected: null, actual: canon(la[i]).slice(0, 200) });
      else compareXml(le[i], la[i], p, ctx);
    }
  }
  // sibling order of different names (matters for xs:sequence)
  const seq = (list) => list.filter(c => !isIgnored(ctx, `${path}/${c.local}`)).map(qn).filter((v, i, arr) => i === 0 || arr[i - 1] !== v);
  const se = seq(ek), sa = seq(ak);
  if (se.join('|') !== sa.join('|') && [...se].sort().join('|') === [...sa].sort().join('|')) {
    const un = ctx.rules.unordered.find(r => inScope(r, ctx.scope) && matches(r.path, plainPath(`${path}/*`)));
    const d = { path: `${path}/*`, kind: 'order', expected: se.map(x => x.replace(/^\{[^}]*\}/, '')).join(','), actual: sa.map(x => x.replace(/^\{[^}]*\}/, '')).join(',') };
    if (un) { d.allowedBy = un.id; ctx.applied.add(un.id); }
    ctx.raw.push(d);
  }
}

// ---------- JSON ----------

function typeOf(v) { return v === null ? 'null' : Array.isArray(v) ? 'array' : typeof v; }

function compareJson(e, a, path, ctx) {
  const te = typeOf(e), ta = typeOf(a);
  const p = path || '/';
  if (te !== ta) { record(ctx, { path: p, kind: 'type', expected: te === 'object' || te === 'array' ? te : e, actual: ta === 'object' || ta === 'array' ? ta : a }); return; }
  if (te === 'object') {
    for (const k of Object.keys(e)) {
      const cp = `${path}/${k}`;
      if (!(k in a)) record(ctx, { path: cp, kind: 'missing', expected: JSON.stringify(e[k]).slice(0, 200), actual: null });
      else compareJson(e[k], a[k], cp, ctx);
    }
    for (const k of Object.keys(a)) if (!(k in e)) record(ctx, { path: `${path}/${k}`, kind: 'extra', expected: null, actual: JSON.stringify(a[k]).slice(0, 200) });
  } else if (te === 'array') {
    const un = ctx.rules.unordered.find(r => inScope(r, ctx.scope) && matches(r.path, plainPath(p)));
    if (un) {
      const key = (v) => un.key && v && typeof v === 'object' ? String(v[un.key]) : JSON.stringify(sortKeys(v));
      const used = new Set(); let moved = false;
      e.forEach((x, i) => {
        const j = a.findIndex((y, jj) => !used.has(jj) && key(y) === key(x));
        const label = un.key ? `[${un.key}=${key(x)}]` : `[${i + 1}]`;
        if (j < 0) { record(ctx, { path: `${path}${label}`, kind: 'missing', expected: JSON.stringify(x).slice(0, 200), actual: null }); return; }
        used.add(j); if (j !== i) moved = true;
        compareJson(x, a[j], `${path}${label}`, ctx);
      });
      a.forEach((y, j) => { if (!used.has(j)) record(ctx, { path: `${path}[${j + 1}]`, kind: 'extra', expected: null, actual: JSON.stringify(y).slice(0, 200) }); });
      if (moved) ctx.applied.add(un.id);
    } else {
      const m = Math.max(e.length, a.length);
      for (let i = 0; i < m; i++) {
        const cp = `${path}[${i + 1}]`;
        if (i >= a.length) record(ctx, { path: cp, kind: 'missing', expected: JSON.stringify(e[i]).slice(0, 200), actual: null });
        else if (i >= e.length) record(ctx, { path: cp, kind: 'extra', expected: null, actual: JSON.stringify(a[i]).slice(0, 200) });
        else compareJson(e[i], a[i], cp, ctx);
      }
    }
  } else if (e !== a) {
    record(ctx, { path: p, kind: 'value', expected: e, actual: a });
  }
}

function sortKeys(v) {
  if (Array.isArray(v)) return v.map(sortKeys);
  if (v && typeof v === 'object') return Object.fromEntries(Object.keys(v).sort().map(k => [k, sortKeys(v[k])]));
  return v;
}

// ---------- text / flat file ----------

function diffText(et, at, ctx, note) {
  const eCRLF = /\r\n/.test(et), aCRLF = /\r\n/.test(at);
  if (eCRLF !== aCRLF) meta(ctx, 'lineEndings', eCRLF ? 'CRLF' : 'LF', aCRLF ? 'CRLF' : 'LF');
  const el = et.split(/\r?\n/), al = at.split(/\r?\n/);
  const m = Math.max(el.length, al.length);
  for (let i = 0; i < m; i++) {
    const p = `/line[${i + 1}]`;
    if (i >= al.length) record(ctx, { path: p, kind: 'missing', expected: el[i], actual: null });
    else if (i >= el.length) record(ctx, { path: p, kind: 'extra', expected: null, actual: al[i] });
    else if (el[i] !== al[i]) record(ctx, { path: p, kind: 'value', expected: el[i], actual: al[i] });
  }
  return finish(ctx, 'text', note);
}

// ---------- whole replay results ----------
//
// A run folder holds result.json:
// { "outcome": {"status": "completed|error|timeout|suspended|unknown", "detail": "..."},
//   "outputs": [ {"channel": "archive", "file": "outputs/1.xml", "meta": {"fileName": "..."}} ],
//   "calls":   [ {"backend": "sap", "method": "POST", "path": "/x", "soapAction": "...", "request": "calls/1-sap.req"} ] }

export function diffRuns(expectedDir, actualDir, rules = normalizeRules({}), { production = false } = {}) {
  const ex = JSON.parse(readFileSync(join(expectedDir, 'result.json'), 'utf8'));
  const ac = JSON.parse(readFileSync(join(actualDir, 'result.json'), 'utf8'));
  const findings = [];
  const applied = new Set();
  const add = (f) => { findings.push(f); };

  // 1. outcome
  const es = ex.outcome?.status || 'unknown', as = ac.outcome?.status || 'unknown';
  if (es !== as) add({ area: 'outcome', path: '#status', kind: 'value', expected: es, actual: as });

  // 2. back-end calls
  const byBackend = (calls) => calls.reduce((m, c) => (m[c.backend] = m[c.backend] || []).push(c) && m, {});
  const ec = byBackend(ex.calls || []), acl = byBackend(ac.calls || []);
  for (const b of new Set([...Object.keys(ec), ...Object.keys(acl)])) {
    const le = ec[b] || [], la = acl[b] || [];
    if (le.length !== la.length) add({ area: 'calls', path: `calls/${b}`, kind: 'count', expected: le.length, actual: la.length });
    for (let i = 0; i < Math.min(le.length, la.length); i++) {
      if (le[i].request && la[i].request) {
        const r = diffPayload(readFileSync(join(expectedDir, le[i].request)), readFileSync(join(actualDir, la[i].request)), rules, `calls/${b}`);
        r.rulesApplied.forEach(x => applied.add(x));
        for (const d of r.differences) add({ area: 'calls', item: `calls/${b}[${i + 1}]`, ...d });
      }
    }
  }
  if (!rules.calls.ignoreCrossBackendOrder) {
    const seq = (calls) => (calls || []).map(c => c.backend).filter((v, i, arr) => i === 0 || arr[i - 1] !== v).join(',');
    if (seq(ex.calls) !== seq(ac.calls) && Object.keys(ec).sort().join() === Object.keys(acl).sort().join()) {
      add({ area: 'calls', path: 'calls/*', kind: 'order', expected: seq(ex.calls), actual: seq(ac.calls) });
    }
  }

  // 3. outputs
  const byChannel = (outs) => outs.reduce((m, o) => (m[o.channel || 'default'] = m[o.channel || 'default'] || []).push(o) && m, {});
  const eo = byChannel(ex.outputs || []), ao = byChannel(ac.outputs || []);
  for (const ch of new Set([...Object.keys(eo), ...Object.keys(ao)])) {
    // when: 'production' limits a rule to the production-vs-run-A cross-check in prove
    const skip = rules.ignoreChannels.find(r => r.channel === ch && (r.when !== 'production' || production));
    if (skip) { applied.add(skip.id); continue; }
    const le = eo[ch] || [], la = [...(ao[ch] || [])];
    if (le.length !== la.length) add({ area: 'outputs', path: `outputs/${ch}`, kind: 'count', expected: le.length, actual: la.length });
    const pairs = [];
    if (rules.outputs.unordered && le.length > 1) {
      // pair each expected output with the actual output it differs least from
      const free = la.map((_, j) => j);
      for (const x of le) {
        let best = -1, bestN = Infinity;
        for (const j of free) {
          const r = diffPayload(readFileSync(join(expectedDir, x.file)), readFileSync(join(actualDir, la[j].file)), rules, `outputs/${ch}`);
          const n = r.differences.filter(d => !d.allowedBy).length;
          if (n < bestN) { bestN = n; best = j; }
        }
        if (best >= 0) { pairs.push([x, la[best]]); free.splice(free.indexOf(best), 1); }
      }
      if (pairs.length) applied.add('outputs.unordered');
    } else {
      for (let i = 0; i < Math.min(le.length, la.length); i++) pairs.push([le[i], la[i]]);
    }
    pairs.forEach(([x, y], i) => {
      const r = diffPayload(readFileSync(join(expectedDir, x.file)), readFileSync(join(actualDir, y.file)), rules, `outputs/${ch}`);
      r.rulesApplied.forEach(z => applied.add(z));
      for (const d of r.differences) add({ area: 'outputs', item: `outputs/${ch}[${i + 1}]`, ...d });
      for (const k of new Set([...Object.keys(x.meta || {}), ...Object.keys(y.meta || {})])) {
        const ev = x.meta?.[k], av = y.meta?.[k];
        if (ev === av) continue;
        const rule = rules.ignoreMeta.find(r2 => r2.field === k && inScope(r2, `outputs/${ch}`));
        const d = { area: 'outputs', item: `outputs/${ch}[${i + 1}]`, path: `#${k}`, kind: 'meta', expected: ev ?? null, actual: av ?? null };
        if (rule) { d.allowedBy = rule.id; applied.add(rule.id); }
        add(d);
      }
    });
  }

  const blocking = findings.filter(f => !f.allowedBy);
  const verdict = findings.length === 0 ? 'IDENTICAL' : blocking.length === 0 ? 'EQUIVALENT' : 'DIFFERENT';
  return { verdict, findings, rulesApplied: [...applied] };
}

export function formatReport(title, result, labels = ['Expected', 'Actual']) {
  const lines = [`## ${title}: ${result.verdict}`];
  if (result.rulesApplied?.length) lines.push(`Rules applied: ${result.rulesApplied.join(', ')}`);
  const items = result.findings || result.differences || [];
  const blocking = items.filter(f => !f.allowedBy);
  const allowed = items.filter(f => f.allowedBy);
  if (blocking.length) {
    lines.push('', `| Where | Path | Kind | ${labels[0]} | ${labels[1]} |`, '|---|---|---|---|---|');
    for (const f of blocking.slice(0, 200)) lines.push(`| ${f.area ? (f.item || f.area) : ''} | \`${f.path}\` | ${f.kind} | ${cell(f.expected)} | ${cell(f.actual)} |`);
    if (blocking.length > 200) lines.push(`| … | ${blocking.length - 200} more | | | |`);
  }
  if (allowed.length) lines.push('', `${allowed.length} difference(s) allowed by rules.`);
  return lines.join('\n');
}

function cell(v) {
  if (v === null || v === undefined) return '—';
  const s = String(v).replace(/\|/g, '\\|').replace(/\r?\n/g, ' ');
  return s.length > 80 ? '`' + s.slice(0, 77) + '…`' : '`' + s + '`';
}
