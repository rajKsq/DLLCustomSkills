// Deterministic, format-keeping masking for production payloads, plus a personal-data scan.
// Same input value + same key => same pseudonym, so joins and lookups still line up.
// The key comes from an environment variable held by the client (never stored in files).
//
// rules file (JSON):
// { "rules": [ { "path": "//Customer/Name", "method": "token" },
//              { "path": "//Email",         "method": "email" },
//              { "path": "//CardNumber",    "method": "luhn" },
//              { "path": "//Country",       "method": "keep" },
//              { "path": "//Notes",         "method": "redact" } ],
//   "default": "keep" }
//
// methods: token (letters->letters, digits->digits, case and punctuation kept, same length)
//          luhn  (token digits, then fix the last digit so the Luhn check still passes)
//          email (token the local part and domain, keep the shape: abc.def@ghij.test)
//          redact (same length, all 'X' / '9')   keep (leave as is)

import { createHmac } from 'node:crypto';
import { parseXml, decodeBytes, serialize } from './xml.mjs';
import { matches, plainPath } from './paths.mjs';

const UP = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', LO = 'abcdefghijklmnopqrstuvwxyz', DI = '0123456789';

function stream(key, value, salt) {
  let counter = 0, buf = Buffer.alloc(0), pos = 0;
  return () => {
    if (pos >= buf.length) { buf = createHmac('sha256', key).update(`${salt}\u0000${value}\u0000${counter++}`).digest(); pos = 0; }
    return buf[pos++];
  };
}

export function token(value, key, salt = 'token') {
  const next = stream(key, value, salt);
  let out = '';
  for (const ch of value) {
    if (UP.includes(ch)) out += UP[next() % 26];
    else if (LO.includes(ch)) out += LO[next() % 26];
    else if (DI.includes(ch)) out += DI[next() % 10];
    else out += ch;
  }
  return out;
}

export function luhn(value, key) {
  // First digit forced to 0 (no card issuer uses it), so masked numbers still pass Luhn checks
  // in the flow but are never mistaken for real cards by `scan`.
  let t = token(value, key, 'luhn');
  const first = t.search(/\d/);
  if (first >= 0) t = t.slice(0, first) + '0' + t.slice(first + 1);
  const digits = t.replace(/\D/g, '');
  if (digits.length < 2) return t;
  const body = digits.slice(0, -1);
  let sum = 0;
  for (let i = 0; i < body.length; i++) {
    let d = Number(body[body.length - 1 - i]);
    if (i % 2 === 0) { d *= 2; if (d > 9) d -= 9; }
    sum += d;
  }
  const check = String((10 - (sum % 10)) % 10);
  const lastDigit = t.search(/\d(?=\D*$)/);
  return t.slice(0, lastDigit) + check + t.slice(lastDigit + 1);
}

export function email(value, key) {
  const at = value.lastIndexOf('@');
  if (at < 0) return token(value, key, 'email');
  const local = token(value.slice(0, at), key, 'email-local');
  const domain = value.slice(at + 1).split('.');
  const host = domain.slice(0, -1).map(p => token(p, key, 'email-domain')).join('.') || 'x';
  return `${local}@${host}.test`;
}

export function redact(value) {
  return value.replace(/[A-Za-z]/g, 'X').replace(/\d/g, '9');
}

export function maskValue(method, value, key) {
  switch (method) {
    case 'keep': return value;
    case 'token': return token(value, key);
    case 'luhn': return luhn(value, key);
    case 'email': return email(value, key);
    case 'redact': return redact(value);
    default: throw new Error(`Unknown masking method '${method}'`);
  }
}

function ruleFor(rules, path) {
  const p = plainPath(path);
  // most specific wins: the last matching rule in the file
  let hit;
  for (const r of rules.rules || []) if (matches(r.path, p)) hit = r;
  return hit ? hit.method : (rules.default || 'keep');
}

/** Mask a payload. Returns { output: Buffer, masked: [{path, method}] }. Keeps the original encoding and BOM. */
export function maskPayload(buf, rules, key) {
  if (!key) throw new Error('Masking key missing (set it in the environment variable named by --key-env)');
  const { text, encoding, bom } = decodeBytes(Buffer.from(buf));
  const masked = [];
  const s = text.trimStart();
  let out;
  if (s.startsWith('<')) {
    const root = parseXml(text);
    walkXml(root, `/${root.local}`);
    const decl = /^\s*<\?xml[^?]*\?>/.exec(text);
    out = (decl ? decl[0] : '') + serialize(root);
  } else if (s.startsWith('{') || s.startsWith('[')) {
    out = JSON.stringify(walkJson(JSON.parse(text), ''), null, /\n\s+"/.test(text) ? 2 : 0);
  } else {
    // text / flat file: only whole-file rule "/" applies
    const m = ruleFor(rules, '/');
    out = m === 'keep' ? text : maskValue(m, text, key);
    if (m !== 'keep') masked.push({ path: '/', method: m });
  }
  return { output: encode(out, encoding, bom), masked };

  function walkXml(el, path) {
    for (const a of el.attrs) {
      const p = `${path}/@${a.local}`;
      const m = ruleFor(rules, p);
      if (m !== 'keep' && a.value) { a.value = maskValue(m, a.value, key); masked.push({ path: p, method: m }); }
    }
    const kids = el.children.filter(c => c.type === 'element');
    if (!kids.length) {
      const m = ruleFor(rules, path);
      if (m !== 'keep') {
        for (const t of el.children) if (t.type === 'text' && t.value.trim()) { t.value = maskValue(m, t.value, key); }
        if (el.children.some(t => t.type === 'text' && t.value.trim())) masked.push({ path, method: m });
      }
      // embedded XML inside CDATA/text is walked too
      for (const t of el.children) if (t.type === 'text' && t.value.trimStart().startsWith('<') && m === 'keep') {
        try { const inner = parseXml(t.value); walkXml(inner, `${path}/${inner.local}`); t.value = serialize(inner); } catch { /* not XML */ }
      }
    }
    for (const c of kids) walkXml(c, `${path}/${c.local}`);
  }

  function walkJson(v, path) {
    if (Array.isArray(v)) return v.map(x => walkJson(x, path));
    if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walkJson(x, `${path}/${k}`)]));
    if (typeof v === 'string' || typeof v === 'number') {
      const m = ruleFor(rules, path || '/');
      if (m === 'keep') return v;
      masked.push({ path: path || '/', method: m });
      const r = maskValue(m, String(v), key);
      return typeof v === 'number' && /^-?\d+(\.\d+)?$/.test(r) ? Number(r) : r;
    }
    return v;
  }
}

function encode(text, encoding, bom) {
  if (encoding === 'utf-16le') { const b = Buffer.from(text, 'utf16le'); return bom ? Buffer.concat([Buffer.from([0xff, 0xfe]), b]) : b; }
  if (encoding === 'utf-16be') { const b = Buffer.from(text, 'utf16le').swap16(); return bom ? Buffer.concat([Buffer.from([0xfe, 0xff]), b]) : b; }
  const b = Buffer.from(text, 'utf8');
  return bom ? Buffer.concat([Buffer.from([0xef, 0xbb, 0xbf]), b]) : b;
}

// ---------- personal data scan ----------

const DETECTORS = [
  { kind: 'email', re: /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g, ok: (m) => !/\.test$/i.test(m) && !/@(example|tempuri|schemas)\./i.test(m) },
  { kind: 'card', re: /\b(?:\d[ -]?){13,19}\b/g, ok: (m) => !m.startsWith('0') && luhnValid(m.replace(/\D/g, '')) },
  { kind: 'iban', re: /\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b/g, ok: (m) => ibanValid(m) },
  { kind: 'phone', re: /(?<![\w.])\+\d{1,3}[ -]?\(?\d{1,4}\)?(?:[ -]?\d{2,4}){2,4}(?![\w.])/g, ok: () => true },
];

function luhnValid(d) {
  if (d.length < 13) return false;
  let sum = 0;
  for (let i = 0; i < d.length; i++) { let x = Number(d[d.length - 1 - i]); if (i % 2) { x *= 2; if (x > 9) x -= 9; } sum += x; }
  return sum % 10 === 0;
}

function ibanValid(s) {
  const r = (s.slice(4) + s.slice(0, 4)).replace(/[A-Z]/g, c => String(c.charCodeAt(0) - 55));
  let rem = 0;
  for (const ch of r) rem = (rem * 10 + Number(ch)) % 97;
  return rem === 1;
}

/** Scan text for likely personal data. Returns [{kind, preview}] with values partly hidden. */
export function scanText(text, extraTerms = []) {
  const hits = [];
  for (const d of DETECTORS) for (const m of text.matchAll(d.re)) if (d.ok(m[0])) hits.push({ kind: d.kind, preview: hide(m[0]), index: m.index });
  for (const t of extraTerms) if (t && text.includes(t)) hits.push({ kind: 'listed-term', preview: hide(t) });
  return hits;
}

function hide(s) { return s.length <= 4 ? '****' : s.slice(0, 2) + '*'.repeat(Math.min(s.length - 4, 12)) + s.slice(-2); }
