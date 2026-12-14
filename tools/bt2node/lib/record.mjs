// Recording reverse proxy: endpoint capture for HTTP/SOAP flows that tracking can't see well
// (headers, faults, exact wire bodies). Put it between a BizTalk send port and its back end
// (--role backend), or in front of an HTTP/SOAP receive location (--role receive).
// It forwards everything unchanged and writes the same index.json layout as Export-BtTracked.ps1,
// so `cases-from-capture` can turn the recording into cases.
//
// Keep the request path: point the port at http://<proxy>:<listen>/<same path>, and give the
// back end's scheme+host as --target. Recordings are RAW: run this inside the client network and
// mask before anything leaves it if the traffic is production.

import { createServer } from 'node:http';
import { randomUUID } from 'node:crypto';
import { mkdirSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';

const HOP = new Set(['host', 'connection', 'content-length', 'transfer-encoding', 'keep-alive', 'proxy-connection', 'upgrade']);

export function startRecordingProxy({ port = 8098, host = '0.0.0.0', target, portName, role = 'backend', out, log = () => {} }) {
  mkdirSync(join(out, 'msg'), { recursive: true });
  const idxFile = join(out, 'index.json');
  const index = existsSync(idxFile) ? JSON.parse(readFileSync(idxFile, 'utf8').replace(/^﻿/, '')) : { recordedBy: 'bt2node record-proxy', raw: true, messages: [] };
  const save = () => writeFileSync(idxFile, JSON.stringify(index, null, 2));
  const inDir = role === 'backend' ? 'Send' : 'Receive';
  const outDir = role === 'backend' ? 'Receive' : 'Send';

  const server = createServer(async (req, res) => {
    const chunks = []; for await (const c of req) chunks.push(c);
    const body = Buffer.concat(chunks);
    const pair = randomUUID();
    const reqId = randomUUID();
    writeFileSync(join(out, 'msg', `${reqId}.body`), body);
    const headers = Object.fromEntries(Object.entries(req.headers).filter(([k]) => !HOP.has(k)));
    index.messages.push({ messageId: reqId, timestamp: new Date().toISOString(), direction: inDir, port: portName, adapter: 'HTTP (recorded)', url: req.url, interchangeId: pair, body: `msg/${reqId}.body`, headers: pick(headers) });
    save();
    try {
      const url = new URL(req.url, target).href;
      const r = await fetch(url, { method: req.method, headers, body: ['GET', 'HEAD'].includes(req.method) ? undefined : body, redirect: 'manual' });
      const rb = Buffer.from(await r.arrayBuffer());
      const respId = randomUUID();
      writeFileSync(join(out, 'msg', `${respId}.body`), rb);
      const rh = Object.fromEntries([...r.headers].filter(([k]) => !HOP.has(k) && k !== 'content-encoding'));
      index.messages.push({ messageId: respId, timestamp: new Date().toISOString(), direction: outDir, port: portName, adapter: 'HTTP (recorded)', interchangeId: pair, status: r.status, body: `msg/${respId}.body`, headers: pick(rh) });
      save();
      log(`${req.method} ${req.url} → ${r.status} (${body.length} → ${rb.length} bytes)`);
      res.writeHead(r.status, rh);
      res.end(rb);
    } catch (err) {
      index.messages.push({ messageId: randomUUID(), timestamp: new Date().toISOString(), direction: outDir, port: portName, interchangeId: pair, error: `upstream failed: ${err.message}` });
      save();
      log(`${req.method} ${req.url} → upstream error: ${err.message}`);
      res.writeHead(502, { 'Content-Type': 'text/plain' });
      res.end(`bt2node record-proxy: upstream failed: ${err.message}`);
    }
  });
  return new Promise((ok) => server.listen(port, host, () => ok(server)));
}

function pick(h) {
  const keep = ['content-type', 'soapaction', 'x-correlation-id', 'x-ms-client-tracking-id'];
  return Object.fromEntries(Object.entries(h).filter(([k]) => keep.includes(k.toLowerCase())));
}
