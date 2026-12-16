// Draft an AsyncAPI 3.0 document for one BizTalk application from inventory.json.
// It records what BizTalk does today (channels, directions, routing filters); people refine names,
// payload schemas (from the contracts folder, docs/api/) and the target messaging design.

const q = (s) => JSON.stringify(String(s ?? ''));
const id = (s) => String(s).replace(/[^A-Za-z0-9_]/g, '_');

export function asyncApiFromInventory(inv, app) {
  const rps = inv.receivePorts.filter(p => p.application === app);
  const sps = inv.sendPorts.filter(p => p.application === app);
  if (!rps.length && !sps.length) throw new Error(`no ports for application '${app}' in the inventory (applications: ${inv.applications.map(a => a.name).join(', ')})`);
  const L = ['asyncapi: 3.0.0', 'info:', `  title: ${q(`${app} (as built in BizTalk)`)}`, '  version: 0.1.0-draft',
    `  description: ${q('Drafted by bt2node from BizTalk bindings. Describes current BizTalk channels and routing; review before use.')}`, 'channels:'];
  const ops = [];
  for (const rp of rps) for (const loc of rp.locations) {
    const c = id(`${rp.name}_${loc.name}`);
    L.push(`  ${c}:`, `    address: ${q(loc.address)}`, `    description: ${q(`Receive location ${loc.name} on receive port ${rp.name} (${loc.adapter}, pipeline ${loc.pipeline || 'n/a'})${rp.twoWay ? ', request-response' : ''}`)}`,
      `    x-biztalk: { adapter: ${q(loc.adapter)}, receivePort: ${q(rp.name)}, maps: [${(rp.maps || []).map(q).join(', ')}] }`);
    ops.push([`receive_${c}`, 'receive', c, `Message arrives at ${rp.name}`]);
  }
  for (const sp of sps) {
    const c = id(sp.name);
    L.push(`  ${c}:`, `    address: ${q(sp.static ? sp.address : '(set at run time: dynamic send port)')}`,
      `    description: ${q(`Send port ${sp.name} (${sp.adapter || 'dynamic'})${sp.twoWay ? ', solicit-response' : ''}${sp.orderedDelivery ? ', ordered delivery' : ''}`)}`,
      `    x-biztalk: { adapter: ${q(sp.adapter || '')}, retry: ${q(sp.retryCount != null ? `${sp.retryCount}x${sp.retryIntervalMin}min` : '')}, filter: ${q(sp.filter?.text || '')}, maps: [${(sp.maps || []).map(q).join(', ')}] }`);
    ops.push([`send_${c}`, 'send', c, sp.filter?.text ? `Routed when ${sp.filter.text}` : 'Sent by an orchestration (port binding)']);
  }
  L.push('operations:');
  for (const [name, action, ch, summary] of ops) L.push(`  ${name}:`, `    action: ${action}`, `    channel: { $ref: '#/channels/${ch}' }`, `    summary: ${q(summary)}`);
  return L.join('\n') + '\n';
}
