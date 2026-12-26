import WebSocket from 'ws';
import assert from 'node:assert/strict';
import process from 'node:process';
import { once } from 'node:events';
import { setTimeout as wait } from 'node:timers/promises';
const { fetch, console, AbortSignal, URL } = globalThis;
const base = new URL(process.env.BASE_URL ?? 'http://127.0.0.1:3000');
async function get(path) {
  const res = await fetch(new URL(path, base), { signal: AbortSignal.timeout(10000) });
  assert.equal(res.status, 200);
  return res;
}
assert.equal(await (await get('/api/health')).text(), '{"status":"ok"}');
assert.ok((await (await get('/api/ready')).json()).simulatorAgeMs <= 7500);
assert.match(await (await get('/match/centre')).text(), /<div id="root"/);
const cursor = (await (await get('/api/matches/demo')).json()).lastSeq;
async function ball(since) {
  const url = new URL('/ws?matchId=demo&since=' + since, base);
  url.protocol = base.protocol === 'https:' ? 'wss:' : 'ws:';
  const socket = new WebSocket(url);
  let node;
  socket.on('upgrade', (res) => {
    node = res.headers['x-node-id'];
  });
  try {
    const signal = AbortSignal.timeout(9000);
    for (;;) {
      const [data] = await once(socket, 'message', { signal });
      const b = JSON.parse(data);
      if (b.type !== 'ball') continue;
      assert.equal(b.seq, since + 1);
      return { node, seq: b.seq };
    }
  } finally {
    socket.close();
  }
}
const first = await ball(cursor);
await wait(2600);
const second = await ball(first.seq);
console.log(base.protocol, first, second);
if (process.env.TWO_NODES === '1')
  assert.ok(first.node && second.node && first.node !== second.node);
