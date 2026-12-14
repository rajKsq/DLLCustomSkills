// Minimal, dependency-free XML parser for bt2node.
// Namespace-aware, keeps element order, refuses DOCTYPE/ENTITY declarations (untrusted input).
// Node shape: { type:'element', name, prefix, local, ns, attrs:[{name,prefix,local,ns,value}], children:[] }
//             { type:'text', value, cdata?:true }

const XMLNS = 'http://www.w3.org/2000/xmlns/';
const XML_NS = 'http://www.w3.org/XML/1998/namespace';

export class XmlError extends Error {}

function decodeEntities(s, pos) {
  if (s.indexOf('&') < 0) return s;
  const bad = /&(?!(#x[0-9a-fA-F]+|#[0-9]+|lt|gt|amp|quot|apos);)/.exec(s);
  if (bad) throw new XmlError(`Unknown or bare '&' entity near position ${pos + bad.index}`);
  return s.replace(/&(#x[0-9a-fA-F]+|#[0-9]+|lt|gt|amp|quot|apos);/g, (m, e) => {
    if (e === 'lt') return '<';
    if (e === 'gt') return '>';
    if (e === 'amp') return '&';
    if (e === 'quot') return '"';
    if (e === 'apos') return "'";
    if (e[1] === 'x' || e[1] === 'X') return String.fromCodePoint(parseInt(e.slice(2), 16));
    return String.fromCodePoint(parseInt(e.slice(1), 10));
  });
}

function splitName(name) {
  const i = name.indexOf(':');
  return i < 0 ? { prefix: '', local: name } : { prefix: name.slice(0, i), local: name.slice(i + 1) };
}

export function parseXml(input) {
  let s = input;
  if (s.charCodeAt(0) === 0xfeff) s = s.slice(1);
  let i = 0;
  const root = { type: 'document', children: [] };
  const stack = [root];
  const nsStack = [{ xml: XML_NS, xmlns: XMLNS }];

  const top = () => stack[stack.length - 1];

  while (i < s.length) {
    const lt = s.indexOf('<', i);
    if (lt < 0) { pushText(s.slice(i), i); break; }
    if (lt > i) pushText(s.slice(i, lt), i);
    i = lt;
    if (s.startsWith('<!--', i)) {
      const end = s.indexOf('-->', i + 4);
      if (end < 0) throw new XmlError('Unclosed comment');
      i = end + 3;
    } else if (s.startsWith('<![CDATA[', i)) {
      const end = s.indexOf(']]>', i + 9);
      if (end < 0) throw new XmlError('Unclosed CDATA');
      if (stack.length > 1) top().children.push({ type: 'text', value: s.slice(i + 9, end), cdata: true });
      i = end + 3;
    } else if (s.startsWith('<?', i)) {
      const end = s.indexOf('?>', i + 2);
      if (end < 0) throw new XmlError('Unclosed processing instruction');
      const body = s.slice(i + 2, end);
      if (body.startsWith('xml ') || body === 'xml') {
        const enc = /encoding\s*=\s*["']([^"']+)["']/.exec(body);
        if (enc) root.declaredEncoding = enc[1];
      }
      i = end + 2;
    } else if (s.startsWith('<!', i)) {
      throw new XmlError('DOCTYPE/ENTITY declarations are not allowed (untrusted input)');
    } else if (s[i + 1] === '/') {
      const end = s.indexOf('>', i);
      if (end < 0) throw new XmlError('Unclosed end tag');
      const name = s.slice(i + 2, end).trim();
      const el = stack.pop();
      nsStack.pop();
      if (!el || el.type !== 'element' || el.name !== name) throw new XmlError(`Mismatched end tag </${name}> at ${i}`);
      i = end + 1;
    } else {
      i = parseStartTag(i);
    }
  }
  if (stack.length !== 1) throw new XmlError(`Unclosed element <${top().name}>`);
  const docEl = root.children.find(c => c.type === 'element');
  if (!docEl) throw new XmlError('No root element');
  docEl.declaredEncoding = root.declaredEncoding;
  return docEl;

  function pushText(text, pos) {
    if (stack.length === 1) {
      if (text.trim()) throw new XmlError(`Text outside root element at ${pos}`);
      return;
    }
    top().children.push({ type: 'text', value: decodeEntities(text, pos) });
  }

  function parseStartTag(start) {
    let j = start + 1;
    const nameMatch = /^[^\s/>]+/.exec(s.slice(j, j + 512));
    if (!nameMatch) throw new XmlError(`Bad start tag at ${start}`);
    const name = nameMatch[0];
    j += name.length;
    const rawAttrs = [];
    const attrRe = /\s*([^\s=/>]+)\s*=\s*("([^"]*)"|'([^']*)')/y;
    for (;;) {
      attrRe.lastIndex = j;
      const m = attrRe.exec(s);
      if (!m) break;
      rawAttrs.push({ name: m[1], value: decodeEntities(m[3] ?? m[4], j) });
      j = attrRe.lastIndex;
    }
    while (/\s/.test(s[j])) j++;
    let selfClose = false;
    if (s[j] === '/') { selfClose = true; j++; }
    if (s[j] !== '>') throw new XmlError(`Malformed tag <${name}> at ${start}`);
    j++;

    const scope = Object.create(nsStack[nsStack.length - 1]);
    for (const a of rawAttrs) {
      if (a.name === 'xmlns') scope[''] = a.value;
      else if (a.name.startsWith('xmlns:')) scope[a.name.slice(6)] = a.value;
    }
    const { prefix, local } = splitName(name);
    const ns = prefix ? scope[prefix] : (scope[''] || '');
    if (prefix && ns === undefined) throw new XmlError(`Unbound prefix '${prefix}' on <${name}>`);
    const attrs = rawAttrs
      .filter(a => a.name !== 'xmlns' && !a.name.startsWith('xmlns:'))
      .map(a => {
        const p = splitName(a.name);
        const ans = p.prefix ? scope[p.prefix] : '';
        if (p.prefix && ans === undefined) throw new XmlError(`Unbound prefix '${p.prefix}' on attribute ${a.name}`);
        return { name: a.name, prefix: p.prefix, local: p.local, ns: ans || '', value: a.value };
      });
    const el = { type: 'element', name, prefix, local, ns: ns || '', attrs, children: [] };
    top().children.push(el);
    if (!selfClose) { stack.push(el); nsStack.push(scope); }
    return j;
  }
}

/** Decode bytes to string, honouring BOM / declared encoding. Returns { text, encoding, bom }. */
export function decodeBytes(buf) {
  if (buf.length >= 2 && buf[0] === 0xff && buf[1] === 0xfe) return { text: new TextDecoder('utf-16le').decode(buf.subarray(2)), encoding: 'utf-16le', bom: true };
  if (buf.length >= 2 && buf[0] === 0xfe && buf[1] === 0xff) return { text: new TextDecoder('utf-16be').decode(buf.subarray(2)), encoding: 'utf-16be', bom: true };
  if (buf.length >= 3 && buf[0] === 0xef && buf[1] === 0xbb && buf[2] === 0xbf) return { text: new TextDecoder('utf-8').decode(buf.subarray(3)), encoding: 'utf-8', bom: true };
  // UTF-16 without BOM: '<' followed by NUL
  if (buf.length >= 2 && buf[0] === 0x3c && buf[1] === 0x00) return { text: new TextDecoder('utf-16le').decode(buf), encoding: 'utf-16le', bom: false };
  return { text: new TextDecoder('utf-8').decode(buf), encoding: 'utf-8', bom: false };
}

export function textOf(el) {
  return el.children.filter(c => c.type === 'text').map(c => c.value).join('');
}

export function childElements(el, local) {
  return el.children.filter(c => c.type === 'element' && (local === undefined || c.local === local));
}

export function firstChild(el, local) {
  return el && el.children.find(c => c.type === 'element' && c.local === local);
}

/** Find descendants by local name (depth-first, document order). */
export function descendants(el, local, out = []) {
  for (const c of el.children) {
    if (c.type !== 'element') continue;
    if (local === undefined || c.local === local) out.push(c);
    descendants(c, local, out);
  }
  return out;
}

export function attr(el, local) {
  const a = el && el.attrs.find(x => x.local === local);
  return a ? a.value : undefined;
}

function esc(s, isAttr) {
  let r = s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  if (isAttr) r = r.replace(/"/g, '&quot;');
  return r;
}

/** Serialize a tree back to XML (keeps original prefixes; re-declares namespaces on root). */
export function serialize(el, depth = 0, declared = {}) {
  const decls = { ...declared };
  const extra = [];
  const want = [[el.prefix, el.ns], ...el.attrs.filter(a => a.prefix).map(a => [a.prefix, a.ns])];
  for (const [p, ns] of want) {
    if (p === 'xml') continue;
    if (decls[p] !== ns && !(p === '' && !ns && decls[''] === undefined)) {
      decls[p] = ns;
      extra.push(p ? ` xmlns:${p}="${esc(ns, true)}"` : ` xmlns="${esc(ns, true)}"`);
    }
  }
  const attrs = el.attrs.map(a => ` ${a.name}="${esc(a.value, true)}"`).join('');
  if (!el.children.length) return `<${el.name}${extra.join('')}${attrs}/>`;
  const inner = el.children.map(c => c.type === 'text' ? (c.cdata ? `<![CDATA[${c.value}]]>` : esc(c.value)) : serialize(c, depth + 1, decls)).join('');
  return `<${el.name}${extra.join('')}${attrs}>${inner}</${el.name}>`;
}
