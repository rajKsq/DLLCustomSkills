// Inventory of a BizTalk estate from files: binding exports, .btproj, .odx, .btm, .xsd, .btp.
// Produces facts (with the file each came from). Judgement (interface boundaries, final score) is the agent's.

import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, extname, basename, relative } from 'node:path';
import { parseXml, decodeBytes, descendants, firstChild, childElements, textOf, attr } from './xml.mjs';

const FILTER_OPS = { 0: '==', 1: '<', 2: '<=', 3: '>', 4: '>=', 5: '!=', 6: 'exists' };
// Functoid IDs worth flagging (BizTalk base functoid IDs; confirm on site: Microsoft.BizTalk.BaseFunctoids).
const SCRIPTING_FUNCTOID = 260;
// Custom functoids use IDs above 6000 by Microsoft's guidance (confirm on site).
const isCustomFunctoid = (id) => Number(id) > 6000;

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    if (name === 'node_modules' || name === '.git' || name === 'bin' || name === 'obj') continue;
    const p = join(dir, name);
    const st = statSync(p);
    if (st.isDirectory()) walk(p, out); else out.push(p);
  }
  return out;
}

function readXml(file) {
  return parseXml(decodeBytes(readFileSync(file)).text);
}

export function buildInventory(roots) {
  const files = roots.flatMap(r => statSync(r).isDirectory() ? walk(r) : [r]);
  const rel = (f) => relative(process.cwd(), f).replace(/\\/g, '/');
  const inv = {
    generatedAt: new Date().toISOString(),
    roots: roots.map(rel),
    applications: [], receivePorts: [], sendPorts: [], sendPortGroups: [], orchestrations: [], maps: [], schemas: [], pipelines: [], projects: [],
    warnings: [],
  };

  for (const f of files) {
    const ext = extname(f).toLowerCase();
    try {
      if (ext === '.xml') {
        const head = decodeBytes(readFileSync(f)).text.slice(0, 4000);
        if (/<BindingInfo[\s>]/.test(head)) readBindings(f, inv, rel);
      } else if (ext === '.btm') readMap(f, inv, rel);
      else if (ext === '.odx') readOrchestration(f, inv, rel);
      else if (ext === '.xsd') readSchema(f, inv, rel);
      else if (ext === '.btp') readPipeline(f, inv, rel);
      else if (ext === '.btproj') inv.projects.push({ name: basename(f, ext), file: rel(f) });
    } catch (err) {
      inv.warnings.push(`${rel(f)}: ${err.message}`);
    }
  }
  link(inv);
  inv.signals = signals(inv);
  return inv;
}

// ---------- bindings ----------

function readBindings(file, inv, rel) {
  const root = readXml(file);
  const app = (firstChild(root, 'ModuleRefCollection') && descendants(root, 'ModuleRef').map(m => attr(m, 'Name')).filter(Boolean)) || [];
  const source = rel(file);
  const firstApp = descendants(root, 'ApplicationName').map(textOf).map(s => s.trim()).find(Boolean);
  const appName = attr(root, 'ApplicationName') || firstApp || basename(file).replace(/\.?BindingInfo.*$|\.bindings.*$|\.xml$/i, '');
  if (!inv.applications.find(a => a.name === appName)) inv.applications.push({ name: appName, bindings: source, modules: app });

  for (const rp of descendants(root, 'ReceivePort')) {
    if (!attr(rp, 'Name')) continue;
    inv.receivePorts.push({
      name: attr(rp, 'Name'), application: text(rp, 'ApplicationName') || appName, twoWay: attr(rp, 'IsTwoWay') === 'true', source,
      locations: descendants(rp, 'ReceiveLocation').map(rl => ({
        name: attr(rl, 'Name'),
        address: text(rl, 'Address'),
        adapter: attr(firstChild(rl, 'ReceiveLocationTransportType'), 'Name'),
        pipeline: attr(firstChild(rl, 'ReceivePipeline'), 'Name'),
        enabled: text(rl, 'Enable') !== 'false',
        schedule: text(rl, 'ScheduleTimeZone') ? 'yes' : undefined,
      })),
      maps: ['Transforms', 'InboundTransforms', 'OutboundTransforms'].flatMap(k => descendants(firstChild(rp, k) || { children: [] }, 'Transform').map(t => attr(t, 'FullName'))),
    });
  }

  for (const sp of descendants(root, 'SendPort')) {
    if (!attr(sp, 'Name')) continue;
    const pt = firstChild(sp, 'PrimaryTransport');
    const st = firstChild(sp, 'SecondaryTransport');
    inv.sendPorts.push({
      name: attr(sp, 'Name'), application: text(sp, 'ApplicationName') || appName, source,
      static: attr(sp, 'IsStatic') !== 'false',
      twoWay: attr(sp, 'IsTwoWay') === 'true',
      adapter: pt && attr(firstChild(pt, 'TransportType'), 'Name'),
      address: pt && text(pt, 'Address'),
      retryCount: pt && num(text(pt, 'RetryCount')),
      retryIntervalMin: pt && num(text(pt, 'RetryInterval')),
      orderedDelivery: pt && text(pt, 'OrderedDelivery') === 'true',
      backupTransport: st && attr(firstChild(st, 'TransportType'), 'Name') ? { adapter: attr(firstChild(st, 'TransportType'), 'Name'), address: text(st, 'Address') } : undefined,
      pipeline: attr(firstChild(sp, 'TransmitPipeline'), 'Name'),
      filter: decodeFilter(text(sp, 'Filter')),
      maps: ['Transforms', 'InboundTransforms', 'OutboundTransforms'].flatMap(k => descendants(firstChild(sp, k) || { children: [] }, 'Transform').map(t => attr(t, 'FullName'))),
    });
  }

  for (const g of descendants(root, 'SendPortGroup')) {
    if (!attr(g, 'Name')) continue;
    inv.sendPortGroups.push({ name: attr(g, 'Name'), application: appName, source, filter: decodeFilter(text(g, 'Filter')), sendPorts: descendants(g, 'SendPortRef').map(r => attr(r, 'Name')) });
  }

  for (const svc of descendants(root, 'Service')) {
    const name = attr(svc, 'Name');
    if (!name) continue;
    const ports = descendants(svc, 'Port').map(p => ({
      name: attr(p, 'Name'),
      binding: { '0': 'direct', '1': 'specified', '2': 'dynamic' }[attr(p, 'BindingOption')] || attr(p, 'BindingOption'),
      receivePort: attr(firstChild(p, 'ReceivePortRef'), 'Name') || undefined,
      sendPort: attr(firstChild(p, 'SendPortRef'), 'Name') || undefined,
      sendPortGroup: attr(firstChild(p, 'SendPortGroupRef'), 'Name') || undefined,
    }));
    const existing = inv.orchestrations.find(o => o.fullName === name);
    const entry = { fullName: name, application: appName, state: attr(svc, 'State'), host: attr(firstChild(svc, 'Host'), 'Name'), ports, bindingsSource: source };
    if (existing) Object.assign(existing, entry); else inv.orchestrations.push(entry);
  }
}

function text(el, local) {
  const c = firstChild(el, local);
  return c ? textOf(c).trim() : undefined;
}

function num(s) { return s === undefined || s === '' ? undefined : Number(s); }

export function decodeFilter(raw) {
  if (!raw || !raw.trim()) return undefined;
  try {
    const f = parseXml(raw);
    const groups = childElements(f, 'Group').map(g => childElements(g, 'Statement').map(s => {
      const op = FILTER_OPS[attr(s, 'Operator')] ?? `op${attr(s, 'Operator')}`;
      return op === 'exists' ? `${attr(s, 'Property')} exists` : `${attr(s, 'Property')} ${op} '${attr(s, 'Value') ?? ''}'`;
    }).join(' AND '));
    return { text: groups.map(g => groups.length > 1 ? `(${g})` : g).join(' OR '), groups };
  } catch (err) {
    return { text: raw.slice(0, 500), error: err.message };
  }
}

// ---------- maps ----------

function readMap(file, inv, rel) {
  const raw = decodeBytes(readFileSync(file)).text;
  const root = parseXml(raw);
  const functoids = descendants(root, 'Functoid');
  // In .btm files, Functoid-FID is the functoid TYPE (260 = scripting; custom functoids > 6000);
  // FunctoidID is only the instance number on the map page.
  const byId = {}, byName = {};
  for (const fn of functoids) {
    const id = attr(fn, 'Functoid-FID') ?? 'unknown';
    byId[id] = (byId[id] || 0) + 1;
    const nm = attr(fn, 'Functoid-Name');
    if (nm) byName[nm] = (byName[nm] || 0) + 1;
  }
  const scripts = descendants(root, 'Script').map(s => ({ language: attr(s, 'Language'), assembly: attr(s, 'Assembly'), class: attr(s, 'Class'), function: attr(s, 'Function'), assemblyPath: attr(s, 'AssemblyPath') || undefined, inline: textOf(s).trim().length > 0 }));
  const usesNow = /DateTime\.(Now|UtcNow|Today)|DateCurrent/i.test(raw);
  const usesDb = /ValueExtractor|DBLookup|DatabaseLookup|ADODB|SqlConnection|SqlCommand/i.test(raw);
  const usesXref = /CrossReference|GetCommonValue|GetAppValue|xref/i.test(raw);
  const cx = descendants(root, 'CustomXSLT')[0];
  const custom = cx && (attr(cx, 'XsltPath') || '').trim() ? attr(cx, 'XsltPath') : undefined;
  const src = descendants(root, 'SrcTree')[0], trg = descendants(root, 'TrgTree')[0];
  inv.maps.push({
    name: basename(file, '.btm'), file: rel(file),
    source: src && (attr(firstChild(src, 'Reference') || src, 'Location') || attr(src, 'RootNode_Name')),
    target: trg && (attr(firstChild(trg, 'Reference') || trg, 'Location') || attr(trg, 'RootNode_Name')),
    links: descendants(root, 'Link').length,
    functoids: functoids.length,
    functoidsByType: byId,
    functoidsByName: Object.keys(byName).length ? byName : undefined,
    scriptingFunctoids: byId[SCRIPTING_FUNCTOID] || 0,
    customFunctoids: Object.entries(byId).filter(([id]) => isCustomFunctoid(id)).reduce((n, [, c]) => n + c, 0),
    scripts,
    scriptLanguages: [...new Set(scripts.map(s => s.language).filter(Boolean))],
    externalAssemblyCalls: scripts.filter(s => s.assembly).length,
    customXslt: custom,
    customExtensionObjects: cx && (attr(cx, 'ExtObjXmlPath') || '').trim() ? attr(cx, 'ExtObjXmlPath') : undefined,
    timeSensitive: usesNow || undefined,
    databaseLookups: usesDb || undefined,
    crossReference: usesXref || undefined,
    kind: custom ? 'custom-xslt' : scripts.some(s => s.assembly) ? 'external-assembly' : scripts.length ? 'inline-script' : Object.keys(byId).some(isCustomFunctoid) ? 'custom-functoids' : functoids.length ? 'functoids' : 'direct',
  });
}
// ---------- orchestrations ----------

const SHAPES = ['Receive', 'Send', 'Construct', 'Transform', 'MessageAssignment', 'VariableAssignment', 'Decision', 'DecisionBranch', 'While', 'Loop', 'Listen', 'ListenBranch', 'Parallel', 'ParallelBranch', 'Scope', 'Compensate', 'Compensation', 'Throw', 'Catch', 'Call', 'Exec', 'Delay', 'Suspend', 'Terminate', 'CallRules', 'Expression', 'Group'];

// Read the value of an om:Property directly inside an om:Element (not from nested shapes).
function ownProp(el, name) {
  const p = childElements(el, 'Property').find(x => attr(x, 'Name') === name);
  return p ? attr(p, 'Value') : undefined;
}

function readOrchestration(file, inv, rel) {
  const raw = decodeBytes(readFileSync(file)).text;
  // designer XML sits between "#if __DESIGNER_DATA" / "#error ..." and "#endif"; XLANG/s code follows
  const dStart = raw.indexOf('<?xml'), dEnd = raw.indexOf('#endif');
  let elements = [];
  if (dStart >= 0 && dEnd > dStart) {
    try { elements = descendants(parseXml(raw.slice(dStart, dEnd)), 'Element'); } catch { /* fall back to regex counts */ }
  }
  const shapes = {};
  if (elements.length) for (const el of elements) { const ty = attr(el, 'Type'); shapes[ty] = (shapes[ty] || 0) + 1; }
  else for (const m of raw.matchAll(/<om:Element\s+Type="([A-Za-z]+)"/g)) shapes[m[1]] = (shapes[m[1]] || 0) + 1;
  const counted = Object.fromEntries(Object.entries(shapes).filter(([k]) => SHAPES.includes(k) || k === 'CorrelationDeclaration' || k === 'CorrelationType'));
  const of = (type) => elements.filter(e => attr(e, 'Type') === type);
  const mapsUsed = [...new Set(of('Transform').map(e => ownProp(e, 'ClassName')).filter(Boolean))];
  const calls = [...new Set(of('Call').map(e => ownProp(e, 'Invokee')).filter(Boolean))];
  const starts = [...new Set(of('Exec').map(e => ownProp(e, 'Invokee')).filter(Boolean))];
  const policies = [...new Set(of('CallRules').map(e => ownProp(e, 'PolicyName')).filter(Boolean))];
  const receiveFilters = of('Receive').map(e => ownProp(e, 'Filter')).filter(Boolean);
  const activates = elements.length ? of('Receive').filter(e => ownProp(e, 'Activate') === 'True').length : (raw.match(/activate\s+receive/g) || []).length;
  const portBindings = { logical: of('LogicalBindingAttribute').length, direct: of('DirectBindingAttribute').length, physical: of('PhysicalBindingAttribute').length };
  const ns = /module\s+([\w.]+)|namespace\s+([\w.]+)/.exec(raw);
  const svcName = /(?:internal|public)\s+service\s+(?:longrunning\s+transaction\s+|atomic\s+transaction\s+)?(\w+)/.exec(raw);
  const fullName = ns && svcName ? `${ns[1] || ns[2]}.${svcName[1]}` : basename(file, '.odx');
  const transactions = {
    longRunning: /transaction\s+longrunning|longrunning\s+transaction|Name="Transaction"\s+Value="LongRunning"/i.test(raw) || undefined,
    atomic: /atomic\s+transaction|Name="Transaction"\s+Value="Atomic"/i.test(raw) || undefined,
  };
  const correlationSets = [...raw.matchAll(/correlation\s+([\w.]+)\s+(\w+)\s*;/g)].map(m => m[2]);
  const callsRules = policies.length > 0 || /CallRules|Policy\.Execute|Microsoft\.RuleEngine/i.test(raw) || undefined;
  const timeSensitive = /DateTime\.(Now|UtcNow|Today)/.test(raw) || undefined;
  const existing = inv.orchestrations.find(o => o.fullName === fullName || o.fullName?.endsWith(`.${basename(file, '.odx')}`));
  const entry = {
    file: rel(file), shapes: counted, activatingReceives: activates || undefined, correlationSets, transactions,
    mapsUsed, callsOrchestrations: calls, startsOrchestrations: starts, rulePolicies: policies.length ? policies : undefined,
    receiveFilters: receiveFilters.length ? receiveFilters : undefined,
    portBindingAttributes: portBindings.logical + portBindings.direct + portBindings.physical ? portBindings : undefined,
    callsRules, timeSensitive,
  };
  if (existing) Object.assign(existing, entry); else inv.orchestrations.push({ fullName, ...entry });
}
// ---------- schemas ----------

function readSchema(file, inv, rel) {
  const raw = decodeBytes(readFileSync(file)).text;
  const root = parseXml(raw);
  const roots = childElements(root, 'element').map(e => attr(e, 'name'));
  inv.schemas.push({
    name: basename(file, '.xsd'), file: rel(file),
    targetNamespace: attr(root, 'targetNamespace'),
    roots,
    flatFile: /schemaInfo[^>]*standard="Flat File"|b:recordInfo|recordInfo\s/.test(raw) || undefined,
    envelope: /is_envelope="yes"/.test(raw) || undefined,
    promotedProperties: descendants(root, 'property').filter(p => attr(p, 'name')).map(p => attr(p, 'name')),
    distinguishedFields: descendants(root, 'property').filter(p => attr(p, 'distinguished') === 'true').map(p => attr(p, 'xpath')),
    flatFileRecord: (() => { const r = descendants(root, 'recordInfo')[0]; return r ? { structure: attr(r, 'structure'), childDelimiter: attr(r, 'child_delimiter'), tagIdentifier: attr(r, 'tag_identifier') } : undefined; })(),
    propertySchema: /schema_type="property"/.test(raw) || undefined,
    imports: descendants(root, 'import').map(i => attr(i, 'namespace')).filter(Boolean),
  });
}

// ---------- pipelines ----------

// Stage category GUIDs (suffix -4cce-4536-83fa-4a5040674ad6); confirm on site.
const STAGES = { '9d0e4103': 'Decode', '9d0e4105': 'Disassemble', '9d0e410d': 'Validate', '9d0e410e': 'ResolveParty', '9d0e4101': 'PreAssemble', '9d0e4107': 'Assemble', '9d0e4108': 'Encode' };

function readPipeline(file, inv, rel) {
  const raw = decodeBytes(readFileSync(file)).text;
  const builtIn = /^Microsoft\.BizTalk\.Component\./;
  let policy, stages = [];
  try {
    const root = parseXml(raw);
    policy = attr(root, 'PolicyFilePath');
    stages = descendants(root, 'Stage').map(s => ({
      stage: STAGES[(attr(s, 'CategoryId') || '').slice(0, 8).toLowerCase()] || attr(s, 'CategoryId'),
      components: descendants(s, 'Component').map(c => ({ name: text(c, 'Name'), label: text(c, 'ComponentName') })).filter(c => c.name),
    })).filter(s => s.components.length);
  } catch { /* fall back to regex */ }
  const components = stages.length ? stages.flatMap(s => s.components.map(c => c.name)) : [...raw.matchAll(/<Component>\s*<Name>([^<]+)<\/Name>/g)].map(m => m[1].trim());
  inv.pipelines.push({ name: basename(file, '.btp'), file: rel(file), direction: /Receive/i.test(policy || '') ? 'receive' : /Transmit|Send/i.test(policy || '') ? 'send' : undefined, stages, components, customComponents: components.filter(c => !builtIn.test(c)) });
}
// ---------- links and signals ----------

function link(inv) {
  // which send ports subscribe to which receive ports (directly, by BTS.ReceivePortName)
  for (const sp of inv.sendPorts) {
    const t = sp.filter?.text || '';
    sp.subscribesToReceivePorts = inv.receivePorts.filter(rp => t.includes(`BTS.ReceivePortName == '${rp.name}'`)).map(rp => rp.name);
  }
  for (const o of inv.orchestrations) {
    o.receivePorts = (o.ports || []).map(p => p.receivePort).filter(Boolean);
    o.sendPorts = (o.ports || []).map(p => p.sendPort).filter(Boolean);
    o.directBound = (o.ports || []).some(p => p.binding === 'direct') || undefined;
    o.dynamicPorts = (o.ports || []).some(p => p.binding === 'dynamic') || undefined;
  }
}

function signals(inv) {
  const adapters = {};
  for (const rp of inv.receivePorts) for (const l of rp.locations) adapters[l.adapter] = (adapters[l.adapter] || 0) + 1;
  for (const sp of inv.sendPorts) if (sp.adapter) adapters[sp.adapter] = (adapters[sp.adapter] || 0) + 1;
  return {
    counts: {
      applications: inv.applications.length, receivePorts: inv.receivePorts.length, sendPorts: inv.sendPorts.length,
      orchestrations: inv.orchestrations.length, maps: inv.maps.length, schemas: inv.schemas.length, pipelines: inv.pipelines.length,
    },
    adapters,
    scriptingFunctoids: inv.maps.reduce((n, m) => n + m.scriptingFunctoids, 0),
    customFunctoids: inv.maps.reduce((n, m) => n + m.customFunctoids, 0),
    externalAssemblyCalls: inv.maps.reduce((n, m) => n + m.externalAssemblyCalls, 0),
    mapsWithLogic: inv.maps.filter(m => m.kind !== 'direct' && m.kind !== 'functoids').map(m => m.name),
    timeSensitive: [...inv.maps.filter(m => m.timeSensitive).map(m => m.name), ...inv.orchestrations.filter(o => o.timeSensitive).map(o => o.fullName)],
    dynamicSendPorts: inv.sendPorts.filter(s => !s.static).map(s => s.name),
    orderedSendPorts: inv.sendPorts.filter(s => s.orderedDelivery).map(s => s.name),
    correlation: inv.orchestrations.filter(o => o.correlationSets?.length).map(o => o.fullName),
    longRunningOrAtomic: inv.orchestrations.filter(o => o.transactions?.longRunning || o.transactions?.atomic).map(o => o.fullName),
    customPipelineComponents: [...new Set(inv.pipelines.flatMap(p => p.customComponents))],
    flatFileSchemas: inv.schemas.filter(s => s.flatFile).map(s => s.name),
    envelopes: inv.schemas.filter(s => s.envelope).map(s => s.name),
    rulesCalls: inv.orchestrations.filter(o => o.callsRules).map(o => o.fullName),
    orchestrationCalls: inv.orchestrations.flatMap(o => [...(o.callsOrchestrations || []), ...(o.startsOrchestrations || [])].map(c => ` -> `)),
  };
}

export function inventoryMarkdown(inv) {
  const s = inv.signals;
  const L = [];
  L.push('# BizTalk inventory', '', `Generated ${inv.generatedAt} from ${inv.roots.join(', ')}.`, '');
  L.push('## Counts', '', Object.entries(s.counts).map(([k, v]) => `- ${k}: ${v}`).join('\n'), '');
  L.push('## Adapters in use', '', Object.entries(s.adapters).sort((a, b) => b[1] - a[1]).map(([k, v]) => `- ${k || '(unknown)'}: ${v}`).join('\n') || '- none found', '');
  L.push('## Things that make interfaces harder', '');
  const flag = (label, arr) => L.push(`- **${label}:** ${Array.isArray(arr) ? (arr.length ? arr.join(', ') : 'none') : arr}`);
  flag('Scripting functoids (each is rewritten by hand)', String(s.scriptingFunctoids));
  flag('Custom functoids (ID > 6000; each is rewritten by hand)', String(s.customFunctoids));
  flag('External assembly calls from maps', String(s.externalAssemblyCalls));
  flag('Maps with logic (scripts, external calls, custom XSLT)', s.mapsWithLogic);
  flag('Time-sensitive maps/orchestrations', s.timeSensitive);
  flag('Correlation / convoys', s.correlation);
  flag('Long-running or atomic transactions', s.longRunningOrAtomic);
  flag('Dynamic send ports', s.dynamicSendPorts);
  flag('Ordered delivery send ports', s.orderedSendPorts);
  flag('Custom pipeline components', s.customPipelineComponents);
  flag('Flat-file schemas', s.flatFileSchemas);
  flag('Envelope schemas (debatching)', s.envelopes);
  flag('Orchestrations calling business rules', s.rulesCalls);
  L.push('');
  L.push('## Receive ports', '', '| Application | Receive port | Locations (adapter: address) |', '|---|---|---|');
  for (const rp of inv.receivePorts) L.push(`| ${rp.application} | ${rp.name} | ${rp.locations.map(l => `${l.adapter}: \`${l.address}\``).join('<br>')} |`);
  L.push('', '## Send ports', '', '| Application | Send port | Adapter | Address | Retry | Filter |', '|---|---|---|---|---|---|');
  for (const sp of inv.sendPorts) {
    const addr = sp.static ? (sp.address ? '`' + sp.address + '`' : '') : '(set at run time)';
    const retry = sp.retryCount != null ? `${sp.retryCount}×${sp.retryIntervalMin ?? '?'}min` : '';
    L.push(`| ${sp.application} | ${sp.name}${sp.static ? '' : ' (dynamic)'} | ${sp.adapter || ''} | ${addr} | ${retry} | ${sp.filter?.text ? '`' + sp.filter.text.replace(/\|/g, '\\|') + '`' : ''} |`);
  }
  L.push('', '## Orchestrations', '', '| Orchestration | Receive ports | Send ports | Maps used | Calls / starts | Notable shapes |', '|---|---|---|---|---|---|');
  for (const o of inv.orchestrations) {
    const notable = ['Listen', 'Parallel', 'Loop', 'While', 'Scope', 'Compensate', 'Delay', 'CallRules', 'Suspend', 'Terminate'].filter(k => o.shapes?.[k]).map(k => `${k}×${o.shapes[k]}`).join(', ');
    const calls = [...(o.callsOrchestrations || []).map(c => `call ${c}`), ...(o.startsOrchestrations || []).map(c => `start ${c}`)].join('<br>');
    L.push(`| ${o.fullName} | ${(o.receivePorts || []).join(', ')} | ${(o.sendPorts || []).join(', ')} | ${(o.mapsUsed || []).join('<br>')} | ${calls} | ${notable}${o.rulePolicies ? `; rules: ${o.rulePolicies.join(', ')}` : ''} |`);
  }
  L.push('', '## Pipelines', '', '| Pipeline | Direction | Stages and components |', '|---|---|---|');
  for (const p of inv.pipelines) L.push(`| ${p.name} | ${p.direction || ''} | ${(p.stages?.length ? p.stages.map(s => `${s.stage}: ${s.components.map(c => c.name).join(', ')}`) : p.components).join('<br>')} |`);
  L.push('', '## Maps', '', '| Map | Kind | Functoids | Scripting | Custom | Flags |', '|---|---|---|---|---|---|');
  for (const m of inv.maps) L.push(`| ${m.name} | ${m.kind} | ${m.functoids} | ${m.scriptingFunctoids} | ${m.customFunctoids} | ${[m.timeSensitive && 'time', m.databaseLookups && 'db-lookup', m.crossReference && 'xref', m.externalAssemblyCalls && 'ext-assembly'].filter(Boolean).join(', ')} |`);
  if (inv.warnings.length) L.push('', '## Files that could not be read', '', ...inv.warnings.map(w => `- ${w}`));
  return L.join('\n') + '\n';
}
