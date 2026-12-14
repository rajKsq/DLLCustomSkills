// Path patterns shared by diff and mask.
//
// A node's path is written with local names, without indexes:
//   XML element  /Order/Header/CreatedAt
//   XML attr     /Order/Lines/Line/@id
//   JSON         /order/lines/price        (array indexes are dropped)
//
// Patterns:
//   /a/b/c   exact path
//   //c      c at any depth            //Header/*   any child of any Header
//   *        any single step           @*           any attribute
//   $.a.b    JSON-style, same as /a/b  ($..x is //x)

const cache = new Map();

export function toSlashPattern(p) {
  if (p.startsWith('$')) {
    return p.replace(/^\$\.\./, '//').replace(/^\$\./, '/').replace(/^\$/, '').replace(/\[\*\]|\[\d+\]/g, '').replace(/\.\./g, '//').replace(/\./g, '/') || '/';
  }
  return p;
}

export function compilePattern(pattern) {
  if (cache.has(pattern)) return cache.get(pattern);
  const p = toSlashPattern(pattern);
  if (!p.startsWith('/')) throw new Error(`Path pattern must start with '/', '//' or '$': ${pattern}`);
  let re = '^';
  let k = 0;
  while (k < p.length) {
    if (p.startsWith('//', k)) { re += '(?:/[^/]+)*/'; k += 2; continue; }
    if (p[k] === '/') { re += '/'; k += 1; continue; }
    let j = p.indexOf('/', k);
    if (j < 0) j = p.length;
    const step = p.slice(k, j);
    re += step === '*' ? '[^/@][^/]*' : step === '@*' ? '@[^/]+' : step.split('*').map(escapeRe).join('[^/]*');
    k = j;
  }
  re += '$';
  const rx = new RegExp(re);
  cache.set(pattern, rx);
  return rx;
}

function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

export function matches(pattern, path) {
  return compilePattern(pattern).test(path);
}

/** True when the path, or any ancestor of it, matches the pattern (ignoring a node ignores its subtree). */
export function matchesSelfOrAncestor(pattern, path) {
  const rx = compilePattern(pattern);
  if (rx.test(path)) return true;
  let q = path;
  for (;;) {
    const i = q.lastIndexOf('/');
    if (i <= 0) return false;
    q = q.slice(0, i);
    if (rx.test(q)) return true;
  }
}

/** Strip indexes like [2] from a display path to get the matchable path. */
export function plainPath(displayPath) {
  return displayPath.replace(/\[\d+\]/g, '');
}
