#!/usr/bin/env node
// bt2node: instruments for migrating BizTalk interfaces to Node.js.
// Run `node tools/bt2node/bin/bt2node.mjs help` for usage.

import { readFileSync, writeFileSync, mkdirSync, existsSync, statSync, readdirSync, cpSync, rmSync } from 'node:fs';
import { join, dirname, resolve, basename, relative } from 'node:path';
import { buildInventory, inventoryMarkdown } from '../lib/inventory.mjs';
import { diffPayload, diffRuns, loadRules, formatReport } from '../lib/diff.mjs';
import { maskPayload, maskValue, scanText } from '../lib/mask.mjs';
import { startMock } from '../lib/mock.mjs';
import { replayCase, listCases } from '../lib/replay.mjs';
import { decodeBytes } from '../lib/xml.mjs';
import { casesFromCapture } from '../lib/cases.mjs';
import { writeApproval, verifyApproval } from '../lib/approval.mjs';
import { startRecordingProxy } from '../lib/record.mjs';
import { pairLive, pairReport } from '../lib/pair.mjs';
import { asyncApiFromInventory } from '../lib/asyncapi.mjs';

const HELP = `bt2node: instruments for BizTalk → Node.js migration (blueprint tooling; adapt to your project)

Understand
  inventory <path...> [--out DIR]
      Scan binding exports, .btproj, .odx, .btm, .xsd, .btp. Writes inventory.json and inventory.md
      (ports, filters, orchestrations, maps, scripting and custom functoids, things that make interfaces hard).

Capture
  record-proxy --target URL --port-name NAME --out DIR [--listen 8098] [--role backend|receive]
      Recording reverse proxy for HTTP/SOAP endpoints (payload capture). Writes index.json like Export-BtTracked.ps1.
  cases-from-capture <exportDir...> --interface DIR [--prefix X] [--limit N] [--allow-raw]
      Turn a capture export into cases: input, scripted back-end responses (faults kept as failures), and what
      production produced (cases/<id>/observed/). Port mapping comes from interface.json "capture". Several exports (e.g. a
      tracking export plus record-proxy recordings) are merged. Refuses exports marked raw unless --allow-raw (test data the
      client has exempted from masking).
  mask <in> <out> --rules masking.json [--key-env BT2NODE_MASK_KEY] [--terms FILE] [--allow-hits]
      Deterministic, format-keeping masking for production data, then a scan. Exit 3 if anything still looks personal.
  scan <path> [--terms FILE]
      Look for likely personal data (emails, card numbers, IBANs, phone numbers, listed terms). A backstop, not proof.

Replay and prove
  mock [--port 8099] [--tls-cert FILE --tls-key FILE]
      Scripted back-end mock with fault injection and a call journal. Runs until stopped: use a background terminal.
  replay --interface DIR --target NAME [--case ID] [--label LABEL]
      Replay the interface's cases against a target from DIR/interface.json.
  prove --interface DIR [--target biztalk] [--case ID] [--once]
      Replay on BizTalk twice (or once with --once), compare the runs and what production produced, propose
      noise rules (runs/proposed-rules.json). Report kept in reports/prove-<date>.md.
  promote --interface DIR --from LABEL --by WHO --reason TEXT [--case ID] [--decision DEC-nnn]
      Make a reviewed run the expected results and record the approval (expected/APPROVAL.json, with a hash).
  approve --interface DIR --by WHO --reason TEXT [--decision DEC-nnn]
      Re-approve after a reviewed change to expected/ or rules.json (e.g. a client decision to fix a bug).

Compare
  check --interface DIR --target NAME [--case ID] [--label LABEL] [--strict] [--require-error-cases] [--keep]
      Replay against the target and compare with expected/ using rules.json. Writes report.md and junit.xml.
      Exit 1 on any unexplained difference. --strict (use in CI) also fails on cases without expected results and
      on expected results or rules changed since approval. The report shows cases by path; --require-error-cases fails a
      suite with no error-path case; --keep copies the report to reports/ for sign-off.
  diff <expected> <actual> [--rules rules.json] [--json]
      Compare two payload files, or two run folders. Exit 1 if DIFFERENT.
  pair-live --left DIR --right DIR --key PATH [--channel NAME] [--rules rules.json] [--out report.md]
      Step 9: pair BizTalk's live outputs (left) with Node.js sink outputs (right) by a business key and compare.
      --channel applies rules scoped to outputs/<channel>. Exit 1 on differences, missing pairs or files without a key.
  asyncapi --inventory migration/inventory.json --app NAME [--out FILE]
      Draft an AsyncAPI 3 document from the inventory: channels per receive location and send port, routing filters.
`;

const [, , cmd, ...rest] = process.argv;
const { pos, opt } = parseArgs(rest);

try {
  switch (cmd) {
    case 'inventory': await cmdInventory(); break;
    case 'diff': cmdDiff(); break;
    case 'mock': await cmdMock(); break;
    case 'replay': await cmdReplay(); break;
    case 'prove': await cmdProve(); break;
    case 'check': await cmdCheck(); break;
    case 'promote': cmdPromote(); break;
    case 'cases-from-capture': cmdCasesFromCapture(); break;
    case 'approve': cmdApprove(); break;
    case 'record-proxy': cmdRecordProxy(); break;
    case 'pair-live': cmdPairLive(); break;
    case 'asyncapi': cmdAsyncApi(); break;
    case 'mask': cmdMask(); break;
    case 'scan': cmdScan(); break;
    case undefined: case 'help': case '--help': case '-h': console.log(HELP); break;
    default: console.error(`Unknown command '${cmd}'.\n`); console.log(HELP); process.exit(2);
  }
} catch (err) {
  console.error(`bt2node ${cmd}: ${err.message}`);
  process.exit(2);
}

function parseArgs(args) {
  const pos = [], opt = {};
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a.startsWith('--')) {
      const k = a.slice(2);
      if (i + 1 < args.length && !args[i + 1].startsWith('--')) opt[k] = args[++i]; else opt[k] = true;
    } else pos.push(a);
  }
  return { pos, opt };
}

function need(v, what) { if (!v) throw new Error(`missing ${what}`); return v; }
function stamp() { return new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19); }
function writeJson(f, o) { mkdirSync(dirname(f), { recursive: true }); writeFileSync(f, JSON.stringify(o, null, 2)); }

// ---------- inventory ----------
async function cmdInventory() {
  if (!pos.length) throw new Error('give at least one folder or file to scan');
  const out = resolve(opt.out || 'migration');
  const inv = buildInventory(pos.map(p => resolve(p)));
  writeJson(join(out, 'inventory.json'), inv);
  writeFileSync(join(out, 'inventory.md'), inventoryMarkdown(inv));
  const c = inv.signals.counts;
  console.log(`inventory: ${c.applications} apps, ${c.receivePorts} receive ports, ${c.sendPorts} send ports, ${c.orchestrations} orchestrations, ${c.maps} maps, ${c.schemas} schemas`);
  console.log(`scripting functoids: ${inv.signals.scriptingFunctoids}; warnings: ${inv.warnings.length}`);
  console.log(`wrote ${relative(process.cwd(), join(out, 'inventory.json'))} and inventory.md`);
}

// ---------- diff ----------
function cmdDiff() {
  const [e, a] = pos;
  need(e, '<expected>'); need(a, '<actual>');
  const rules = loadRules(opt.rules);
  const isDir = statSync(e).isDirectory();
  if (isDir && !existsSync(join(e, 'result.json'))) {
    // two run labels (runs/biztalk-a vs runs/biztalk-b): compare case by case
    const cases = readdirSync(e).filter(c => existsSync(join(e, c, 'result.json')));
    if (!cases.length) throw new Error(`${e} holds neither result.json nor case folders with result.json`);
    let different = 0;
    const out = [];
    for (const c of cases) {
      if (!existsSync(join(a, c, 'result.json'))) { out.push(`## ${c}: missing in ${basename(a)}`); different++; continue; }
      const r = diffRuns(join(e, c), join(a, c), rules);
      if (r.verdict === 'DIFFERENT') different++;
      out.push(opt.json ? JSON.stringify({ case: c, ...r }) : formatReport(c, r, [basename(e), basename(a)]));
    }
    console.log(out.join('\n\n'));
    process.exitCode = different ? 1 : 0;
    return;
  }
  const r = isDir ? diffRuns(e, a, rules) : diffPayload(readFileSync(e), readFileSync(a), rules);
  if (opt.json) console.log(JSON.stringify(r, null, 2));
  else console.log(formatReport(`${basename(e)} vs ${basename(a)}`, r, [basename(e), basename(a)]));
  process.exitCode = r.verdict === 'DIFFERENT' ? 1 : 0;
}

// ---------- mock ----------
async function cmdMock() {
  const port = Number(opt.port || 8099);
  const tls = opt['tls-cert'] ? { cert: readFileSync(opt['tls-cert']), key: readFileSync(need(opt['tls-key'], '--tls-key FILE')) } : undefined;
  await startMock({ port, tls, log: (m) => console.log(`[mock] ${m}`) });
  console.log(`bt2node mock listening on ${tls ? 'https' : 'http'}://localhost:${port}  (back ends at /<backend>/..., admin at /__mock/*). Runs until stopped (Ctrl+C); start it in a background terminal.`);
}

// ---------- replay / prove / check ----------
function loadIface() {
  const dir = resolve(need(opt.interface, '--interface DIR'));
  const f = join(dir, 'interface.json');
  if (!existsSync(f)) throw new Error(`${f} not found`);
  return { dir, iface: JSON.parse(readFileSync(f, 'utf8')) };
}

function casesOf(dir) {
  const all = listCases(join(dir, 'cases'));
  const sel = opt.case ? all.filter(c => basename(c) === opt.case) : all;
  if (!sel.length) throw new Error(opt.case ? `case '${opt.case}' not found` : `no cases in ${join(dir, 'cases')}`);
  return sel;
}

async function runAll(dir, iface, target, label) {
  const runRoot = join(dir, 'runs', label);
  const results = [];
  for (const c of casesOf(dir)) {
    const runDir = join(runRoot, basename(c));
    rmSync(runDir, { recursive: true, force: true });
    mkdirSync(runDir, { recursive: true });
    const r = await replayCase({ iface, ifaceDir: dir, target, caseDir: c, runDir, log: (m) => console.log(`  ${m}`) });
    console.log(`  ${basename(c)}: ${r.outcome.status}, ${r.outputs.length} output(s), ${r.calls.length} back-end call(s)${r.calls.some(x => x.mismatch) ? ' — some calls did not match the script' : ''}`);
    results.push({ case: basename(c), runDir, result: r });
  }
  return { runRoot, results };
}

async function cmdReplay() {
  const { dir, iface } = loadIface();
  const target = need(opt.target, '--target NAME');
  const label = opt.label || `${target}-${stamp()}`;
  console.log(`replay ${iface.slug || basename(dir)} → ${target} (${label})`);
  await runAll(dir, iface, target, label);
}

async function cmdProve() {
  const { dir, iface } = loadIface();
  const target = opt.target || 'biztalk';
  const rules = loadRules(join(dir, 'rules.json'));
  const once = !!opt.once;
  console.log(`prove ${iface.slug || basename(dir)} on ${target}: run A`);
  const a = await runAll(dir, iface, target, `${target}-a`);
  let b = null;
  if (!once) { console.log(`run B`); b = await runAll(dir, iface, target, `${target}-b`); }
  const lines = [`# Baseline proof on ${target}: ${iface.slug || basename(dir)}`, '', `Generated ${new Date().toISOString()}.${once ? ' Single run (--once): no run-to-run noise was measured.' : ''}`, ''];
  const proposed = new Map();
  for (const ra of a.results) {
    const rb = b && b.results.find(x => x.case === ra.case);
    const ab = rb ? diffRuns(ra.runDir, rb.runDir, rules) : { findings: [] };
    if (rb) lines.push(formatReport(`${ra.case}: run A vs run B`, ab, ['Run A', 'Run B']), '');
    for (const f of ab.findings.filter(x => !x.allowedBy)) {
      if ((f.kind === 'value' || f.kind === 'meta') && f.path && !f.path.startsWith('#status')) {
        // scope each proposal to the back end or output channel it was seen on (calls/sap, outputs/archive)
        const scope = f.item ? f.item.replace(/\[\d+\]$/, '') : undefined;
        const p = f.path.startsWith('#') ? null : f.path.replace(/\[[^\]]*\]/g, '');
        if (p) proposed.set(`${scope}|${p}`, { path: p, ...(scope ? { scope } : {}), why: `differs between two BizTalk runs of the same input (${ra.case}); review before accepting (a format check, "pattern", may be better than ignoring)` });
        else proposed.set(`meta|${scope}|${f.path}`, { meta: f.path.slice(1), scope, why: `differs between two BizTalk runs (${ra.case})` });
      }
    }
    const observed = join(dir, 'cases', ra.case, 'observed');
    if (existsSync(join(observed, 'result.json'))) {
      const ap = diffRuns(observed, ra.runDir, rules, { production: true });
      lines.push(formatReport(`${ra.case}: production (observed) vs run A`, ap, ['Production', 'Run A']), '');
    } else {
      lines.push(`_${ra.case}: no observed production result to compare with._`, '');
    }
  }
  const prop = { ignore: [...proposed.values()].filter(x => x.path), ignoreMeta: [...proposed.values()].filter(x => x.meta).map(x => ({ field: x.meta, ...(x.scope ? { scope: x.scope } : {}), why: x.why })) };
  writeJson(join(dir, 'runs', 'proposed-rules.json'), prop);
  writeFileSync(join(dir, 'runs', 'prove-report.md'), lines.join('\n'));
  mkdirSync(join(dir, 'reports'), { recursive: true });
  const kept = `reports/prove-${stamp().slice(0, 10)}.md`;
  writeFileSync(join(dir, kept), lines.join('\n'));
  console.log(`wrote ${kept} (kept for sign-off), runs/prove-report.md and runs/proposed-rules.json (${prop.ignore.length + prop.ignoreMeta.length} proposed rule(s))`);
}

async function cmdCheck() {
  const { dir, iface } = loadIface();
  const target = need(opt.target, '--target NAME');
  const label = opt.label || `check-${target}-${stamp()}`;
  const rules = loadRules(join(dir, 'rules.json'));
  console.log(`check ${iface.slug || basename(dir)} → ${target} against expected/`);
  const { runRoot, results } = await runAll(dir, iface, target, label);
  const lines = [`# Parity check: ${iface.slug || basename(dir)} on ${target}`, '', `Generated ${new Date().toISOString()}.`, ''];
  const summary = { IDENTICAL: 0, EQUIVALENT: 0, DIFFERENT: 0, NO_EXPECTED: 0 };
  const junit = [];
  const strict = !!opt.strict;
  const appr = verifyApproval(dir);
  const apprLine = appr.state === 'approved' ? `Expected results approved by ${appr.approval.approvedBy} on ${appr.approval.approvedAt.slice(0, 10)}: ${appr.approval.reason}`
    : appr.state === 'changed' ? `**Expected results or rules.json changed since the last approval** (${appr.approval.approvedBy}, ${appr.approval.approvedAt.slice(0, 10)}). Review the change and run \`approve\`.`
    : '**Expected results have no approval record.** Promote them with `promote --by --reason`.';
  for (const r of results) {
    const exp = join(dir, 'expected', r.case);
    if (!existsSync(join(exp, 'result.json'))) {
      summary.NO_EXPECTED++; lines.push(`## ${r.case}: no expected result yet`, '');
      junit.push(strict ? { name: r.case, failure: 'no approved expected result' } : { name: r.case, skipped: 'no expected result' });
      continue;
    }
    const d = diffRuns(exp, r.runDir, rules);
    summary[d.verdict]++;
    lines.push(formatReport(r.case, d), '');
    writeJson(join(r.runDir, 'diff.json'), d);
    junit.push({ name: r.case, failure: d.verdict === 'DIFFERENT' ? `${d.findings.filter(f => !f.allowedBy).length} unexplained difference(s)` : null, tags: readTags(dir, r.case) });
  }
  const paths = {};
  for (const r of results) { const p = readCase(dir, r.case).path || 'unlabelled'; paths[p] = (paths[p] || 0) + 1; }
  const errorCases = Object.entries(paths).filter(([p]) => /error|fault|fail|timeout|reject|suspend/i.test(p)).reduce((n, [, c]) => n + c, 0);
  const pathLine = `Cases by path: ${Object.entries(paths).map(([p, c]) => `${p} ${c}`).join(' · ')}${errorCases ? '' : ' — **no error-path cases: "errors included" is not shown yet**'}`;
  lines.splice(3, 0, `**${summary.IDENTICAL} identical · ${summary.EQUIVALENT} equivalent · ${summary.DIFFERENT} different · ${summary.NO_EXPECTED} without expected result**`, '', pathLine, '', apprLine, '');
  if (opt['require-error-cases'] && !errorCases) junit.push({ name: 'error-cases', failure: 'no error-path cases in the suite' });
  if (strict && appr.state !== 'approved') junit.push({ name: 'approval', failure: appr.state === 'changed' ? 'expected results or rules changed since approval' : 'no approval record for expected results' });
  writeFileSync(join(runRoot, 'report.md'), lines.join('\n'));
  writeFileSync(join(runRoot, 'junit.xml'), toJunit(iface.slug || basename(dir), junit));
  console.log(`${summary.IDENTICAL} identical, ${summary.EQUIVALENT} equivalent, ${summary.DIFFERENT} different, ${summary.NO_EXPECTED} without expected result`);
  console.log(apprLine.replace(/\*\*|`/g, ''));
  console.log(`report: ${relative(process.cwd(), join(runRoot, 'report.md'))}`);
  console.log(pathLine.replace(/\*\*/g, ''));
  if (opt.keep) { mkdirSync(join(dir, 'reports'), { recursive: true }); writeFileSync(join(dir, 'reports', `check-${target}-${stamp().slice(0, 10)}.md`), lines.join('\n')); }
  const fail = summary.DIFFERENT > 0 || (strict && (summary.NO_EXPECTED > 0 || appr.state !== 'approved')) || (opt['require-error-cases'] && !errorCases);
  process.exitCode = fail ? 1 : 0;
}

function readCase(dir, c) {
  try { return JSON.parse(readFileSync(join(dir, 'cases', c, 'case.json'), 'utf8')); } catch { return {}; }
}

function readTags(dir, c) {
  try { return JSON.parse(readFileSync(join(dir, 'cases', c, 'case.json'), 'utf8')).tags || []; } catch { return []; }
}

function toJunit(suite, cases) {
  const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
  const fails = cases.filter(c => c.failure).length, skips = cases.filter(c => c.skipped).length;
  const body = cases.map(c => {
    const name = esc(`replay ${suite} ${c.name}${c.tags?.length ? ' ' + c.tags.join(' ') : ''}`);
    if (c.failure) return `  <testcase classname="${esc(suite)}" name="${name}"><failure message="${esc(c.failure)}"/></testcase>`;
    if (c.skipped) return `  <testcase classname="${esc(suite)}" name="${name}"><skipped message="${esc(c.skipped)}"/></testcase>`;
    return `  <testcase classname="${esc(suite)}" name="${name}"/>`;
  }).join('\n');
  return `<?xml version="1.0" encoding="UTF-8"?>\n<testsuite name="${esc(suite)}" tests="${cases.length}" failures="${fails}" skipped="${skips}">\n${body}\n</testsuite>\n`;
}

function cmdPromote() {
  const { dir } = loadIface();
  need(opt.by, '--by "<who approves>"'); need(opt.reason, '--reason "<what was reviewed>"');
  loadRules(join(dir, 'rules.json'));
  const from = join(dir, 'runs', need(opt.from, '--from LABEL'));
  const cases = readdirSync(from).filter(c => existsSync(join(from, c, 'result.json')) && (!opt.case || c === opt.case));
  if (!cases.length) throw new Error(`nothing to promote in ${from}`);
  for (const c of cases) {
    const to = join(dir, 'expected', c);
    rmSync(to, { recursive: true, force: true });
    cpSync(join(from, c), to, { recursive: true });
    console.log(`expected/${c} ← runs/${opt.from}/${c}`);
  }
  const a = writeApproval(dir, { by: opt.by, reason: opt.reason, from: `runs/${opt.from}`, decision: opt.decision, cases });
  console.log(`approved by ${a.approvedBy}; recorded in expected/APPROVAL.json (hash ${a.hash.slice(0, 12)}…)`);
}

function cmdApprove() {
  // Re-approve after a reviewed change to expected/ or rules.json (e.g. a client decision to fix a bug,
  // or accepting a proposed noise rule). Always names who, why and, where relevant, the decision.
  const { dir } = loadIface();
  loadRules(join(dir, 'rules.json')); // refuses rules without a reason before anything is approved
  const before = verifyApproval(dir);
  const a = writeApproval(dir, { by: opt.by, reason: opt.reason, decision: opt.decision });
  console.log(`${before.state === 'changed' ? 'changes since the last approval are now ' : ''}approved by ${a.approvedBy} (hash ${a.hash.slice(0, 12)}…)${a.decision ? `, decision ${a.decision}` : ''}`);
}

function cmdRecordProxy() {
  const port = Number(opt.listen || 8098);
  const role = opt.role || 'backend';
  if (!['backend', 'receive'].includes(role)) throw new Error('--role must be backend (between a send port and its back end) or receive (in front of a receive location)');
  startRecordingProxy({ port, target: need(opt.target, '--target URL'), portName: need(opt['port-name'], '--port-name NAME'), role, out: resolve(need(opt.out, '--out DIR')), log: (m) => console.log(`[record] ${m}`) })
    .then(() => console.log(`recording proxy on http://localhost:${port} → ${opt.target} (${role}, port ${opt['port-name']}); writing ${opt.out}/index.json`));
}

function cmdPairLive() {
  const r = pairLive({ left: resolve(need(opt.left, '--left DIR (BizTalk outputs)')), right: resolve(need(opt.right, '--right DIR (Node.js outputs)')), key: need(opt.key, '--key PATH (business key, e.g. //Order/Id or $..Id)'), rules: loadRules(opt.rules), channel: opt.channel || 'live' });
  const md = pairReport(r, opt.key);
  if (opt.out) { mkdirSync(dirname(resolve(opt.out)), { recursive: true }); writeFileSync(opt.out, md); }
  console.log(md.split('\n').slice(0, 6).join('\n'));
  if (opt.out) console.log(`report: ${opt.out}`);
  const noKey = r.noKey.left.length + r.noKey.right.length;
  if (!r.pairs.length) console.log('No outputs paired: check the --key path (in Git Bash, write $..Id instead of //Id, or set MSYS_NO_PATHCONV=1).');
  else if (noKey) console.log(`${noKey} file(s) had no key: check the --key path.`);
  process.exitCode = r.summary.DIFFERENT > 0 || !r.pairs.length || noKey ? 1 : 0;
}

// ---------- mask / scan ----------
function filesUnder(p) {
  if (statSync(p).isFile()) return [p];
  return readdirSync(p, { withFileTypes: true }).flatMap(d => d.isDirectory() ? filesUnder(join(p, d.name)) : [join(p, d.name)]);
}

function cmdMask() {
  const [inp, out] = pos;
  need(inp, '<in>'); need(out, '<out>');
  const rules = JSON.parse(readFileSync(need(opt.rules, '--rules masking.json'), 'utf8'));
  const keyEnv = opt['key-env'] || 'BT2NODE_MASK_KEY';
  const key = process.env[keyEnv];
  if (!key) throw new Error(`set the masking key in environment variable ${keyEnv} (the client holds it; never commit it)`);
  const terms = opt.terms ? readFileSync(opt.terms, 'utf8').split(/\r?\n/).filter(Boolean) : [];
  const single = statSync(inp).isFile();
  let files = 0, hits = 0;
  for (const f of filesUnder(inp)) {
    const target = single ? out : join(out, relative(inp, f));
    mkdirSync(dirname(target), { recursive: true });
    if (basename(f) === 'index.json') {
      // capture export index: keep structure, mask file names and URLs, mark the copy as masked
      const idx = JSON.parse(readFileSync(f, 'utf8').replace(/^\uFEFF/, ''));
      const m = rules.default && rules.default !== 'keep' ? rules.default : 'token';
      for (const x of idx.messages || []) for (const k of ['fileName', 'url']) if (x[k]) x[k] = maskValue(m, String(x[k]), key);
      idx.raw = false; idx.masked = true; idx.maskedAt = new Date().toISOString();
      writeFileSync(target, JSON.stringify(idx, null, 2));
      continue;
    }
    if (/\.context\.json$/i.test(f) || basename(f) === 'context.json') {
      // context properties: keep names and system routing values, mask values that can carry personal data
      const ctx = JSON.parse(readFileSync(f, 'utf8').replace(/^\uFEFF/, ''));
      const keepNames = /^(InterchangeID|MessageID|MessageType|ReceivePortName|ReceivePortID|SPName|SPID|InboundTransportType|OutboundTransportType|ActivityID|PortName|Operation|SchemaStrongName|MessageExchangePattern)$/i;
      const m = rules.default && rules.default !== 'keep' ? rules.default : 'token';
      writeFileSync(target, JSON.stringify((Array.isArray(ctx) ? ctx : []).map(p => ({ ...p, value: keepNames.test(p.name) || p.value == null ? p.value : maskValue(m, String(p.value), key) })), null, 2));
      files++;
      continue;
    }
    const isPayload = /\.(xml|json|txt|csv|dat|req|resp|body|edi|ff)$/i.test(f);
    if (!isPayload) { writeFileSync(target, readFileSync(f)); continue; }
    const { output } = maskPayload(readFileSync(f), rules, key);
    writeFileSync(target, output);
    files++;
    const found = scanText(decodeBytes(output).text, terms);
    if (found.length) { hits += found.length; console.log(`  still looks personal: ${relative(process.cwd(), target)}: ${found.map(h => `${h.kind} ${h.preview}`).join(', ')}`); }
  }
  console.log(`masked ${files} file(s) into ${out}; ${hits} possible personal-data hit(s) after masking`);
  if (hits && !opt['allow-hits']) { console.log('Masking rules need another field. Do not export until this is clean.'); process.exitCode = 3; }
}

function cmdScan() {
  const [p] = pos;
  need(p, '<path>');
  const terms = opt.terms ? readFileSync(opt.terms, 'utf8').split(/\r?\n/).filter(Boolean) : [];
  let total = 0;
  for (const f of filesUnder(p)) {
    const found = scanText(decodeBytes(readFileSync(f)).text, terms);
    if (found.length) { total += found.length; console.log(`${relative(process.cwd(), f)}: ${found.map(h => `${h.kind} ${h.preview}`).join(', ')}`); }
  }
  console.log(`${total} possible personal-data hit(s)`);
  process.exitCode = total ? 3 : 0;
}

function cmdCasesFromCapture() {
  need(pos[0], '<exportDir>');
  const { dir, iface } = loadIface();
  const r = casesFromCapture({ exportDirs: pos.map(p => resolve(p)), allowRaw: !!opt['allow-raw'], ifaceDir: dir, iface, prefix: opt.prefix || 'X', limit: opt.limit ? Number(opt.limit) : Infinity, log: (m) => console.log(`  ${m}`) });
  console.log(`made ${r.made.length} case(s); skipped ${r.skipped.length} duplicate input(s)`);
  if (r.unmapped.length) console.log(`ports seen but not mapped in interface.json capture section: ${r.unmapped.join(', ')}`);
  if (r.unreadable.length) console.log(`${r.unreadable.length} message(s) in the export had unreadable bodies and were left out:
  ${r.unreadable.slice(0, 20).join('\n  ')}`);
}
function cmdAsyncApi() {
  const inv = JSON.parse(readFileSync(resolve(need(opt.inventory, '--inventory migration/inventory.json')), 'utf8'));
  const yaml = asyncApiFromInventory(inv, need(opt.app, '--app APPLICATION'));
  if (opt.out) { mkdirSync(dirname(resolve(opt.out)), { recursive: true }); writeFileSync(opt.out, yaml); console.log(`wrote ${opt.out} (a draft: review names, payload schemas and the client's Service Bus design)`); }
  else console.log(yaml);
}