// Live pairing for step 9: match BizTalk's real outputs with Node.js's sink outputs by a business key,
// then compare each pair with the interface's rules. Unpaired outputs on either side are differences too.

import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { parseXml, decodeBytes } from './xml.mjs';
import { matches, toSlashPattern } from './paths.mjs';
import { diffPayload } from './diff.mjs';

function files(dir, base = dir) {
  return readdirSync(dir).flatMap(n => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? files(p, base) : [p];
  }).sort();
}

/** First value at a path pattern in an XML or JSON payload, or undefined. */
export function keyOf(buf, pattern) {
  const text = decodeBytes(buf).text;
  const p = toSlashPattern(pattern);
  const s = text.trimStart();
  try {
    if (s.startsWith('<')) {
      const root = parseXml(text);
      let found;
      const walk = (el, path) => {
        if (found !== undefined) return;
        for (const a of el.attrs) if (matches(p, `${path}/@${a.local}`)) { found = a.value; return; }
        if (matches(p, path)) { found = el.children.filter(c => c.type === 'text').map(c => c.value).join('').trim(); return; }
        for (const c of el.children) if (c.type === 'element') walk(c, `${path}/${c.local}`);
      };
      walk(root, `/${root.local}`);
      return found;
    }
    if (s.startsWith('{') || s.startsWith('[')) {
      let found;
      const walk = (v, path) => {
        if (found !== undefined) return;
        if (Array.isArray(v)) { v.forEach(x => walk(x, path)); return; }
        if (v && typeof v === 'object') { for (const [k, x] of Object.entries(v)) walk(x, `${path}/${k}`); return; }
        if (matches(p, path || '/')) found = String(v);
      };
      walk(JSON.parse(text), '');
      return found;
    }
  } catch { /* unparseable: no key */ }
  return undefined;
}

export function pairLive({ left, right, key, rules, channel = 'live' }) {
  const index = (dir) => {
    const m = new Map(), nokey = [];
    for (const f of files(dir)) {
      const k = keyOf(readFileSync(f), key);
      if (k === undefined || k === '') nokey.push(relative(dir, f)); else (m.get(k) || m.set(k, []).get(k)).push(f);
    }
    return { m, nokey };
  };
  const L = index(left), R = index(right);
  const pairs = [], onlyLeft = [], onlyRight = [];
  const duplicates = [...L.m, ...R.m].filter(([, fs]) => fs.length > 1).map(([k]) => k);
  const summary = { IDENTICAL: 0, EQUIVALENT: 0, DIFFERENT: 0 };
  for (const [k, lf] of L.m) {
    const rf = R.m.get(k) || [];
    lf.forEach((f, i) => {
      if (!rf[i]) { onlyLeft.push({ key: k, file: relative(left, f) }); return; }
      const d = diffPayload(readFileSync(f), readFileSync(rf[i]), rules, `outputs/${channel}`);
      summary[d.verdict]++;
      pairs.push({ key: k, left: relative(left, f), right: relative(right, rf[i]), ...d });
    });
    rf.slice(lf.length).forEach(f => onlyRight.push({ key: k, file: relative(right, f) }));
  }
  for (const [k, rf] of R.m) if (!L.m.has(k)) rf.forEach(f => onlyRight.push({ key: k, file: relative(right, f) }));
  summary.DIFFERENT += onlyLeft.length + onlyRight.length;
  return { summary, pairs, onlyLeft, onlyRight, duplicates: [...new Set(duplicates)], noKey: { left: L.nokey, right: R.nokey } };
}

export function pairReport(r, key) {
  const s = r.summary;
  const L = [`# Live comparison by ${key}`, '', `${r.pairs.length} pair(s): ${s.IDENTICAL} identical · ${s.EQUIVALENT} equivalent · ${s.DIFFERENT - r.onlyLeft.length - r.onlyRight.length} different · ${r.onlyLeft.length} only in BizTalk · ${r.onlyRight.length} only in Node.js`, ''];
  for (const p of r.pairs.filter(x => x.verdict === 'DIFFERENT')) {
    L.push(`## ${key} = ${p.key}: DIFFERENT (${p.left} vs ${p.right})`, '', '| Path | Kind | BizTalk | Node.js |', '|---|---|---|---|');
    for (const d of p.differences.filter(x => !x.allowedBy).slice(0, 50)) L.push(`| \`${d.path}\` | ${d.kind} | ${cell(d.expected)} | ${cell(d.actual)} |`);
    L.push('');
  }
  if (r.onlyLeft.length) L.push('## Only in BizTalk (Node.js produced nothing for these keys)', '', ...r.onlyLeft.map(x => `- ${x.key}: ${x.file}`), '');
  if (r.onlyRight.length) L.push('## Only in Node.js', '', ...r.onlyRight.map(x => `- ${x.key}: ${x.file}`), '');
  if (r.duplicates.length) L.push('## Keys seen more than once (paired in file order; check they are the same exchange)', '', ...r.duplicates.map(k => `- ${k}`), '');
  if (r.noKey.left.length || r.noKey.right.length) L.push('## Files with no key (check the --key path)', '', ...r.noKey.left.map(f => `- BizTalk: ${f}`), ...r.noKey.right.map(f => `- Node.js: ${f}`), '');
  return L.join('\n');
}

function cell(v) {
  if (v === null || v === undefined) return '—';
  const s = String(v).replace(/\|/g, '\\|').replace(/\r?\n/g, ' ');
  return '`' + (s.length > 60 ? s.slice(0, 57) + '…' : s) + '`';
}
