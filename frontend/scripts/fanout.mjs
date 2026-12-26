// Local Node 24 black-box harness. No credentials or model calls.
import process from 'node:process';
import { performance } from 'node:perf_hooks';
import WebSocket from 'ws';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { setTimeout as wait } from 'node:timers/promises';
import { writeFile } from 'node:fs/promises';
const { fetch, console } = globalThis;
const base = process.env.BASE_URL ?? 'http://127.0.0.1:3000';
const url = base.replace(/^http/, 'ws') + '/ws?matchId=demo&since=';
const read = async (path = '') => {
  const r = await fetch(base + '/api/matches/demo' + path);
  assert.equal(r.status, 200);
  return r.json();
};
const { lastSeq: head, gameId } = await read();
assert.ok(head > 0, 'Warm the worker first');
const rejected = new WebSocket(url + '-1');
const [, response] = await once(rejected, 'unexpected-response');
assert.equal(response.statusCode, 400);
response.resume();
rejected.on('error', () => {});
rejected.terminate();
function connect(since, paused = false) {
  const ws = new WebSocket(url + since);
  const rows = [];
  const started = performance.now();
  ws.on('message', (data) => {
    const b = JSON.parse(data.toString());
    if (b.type === 'ball') rows.push({ b, at: Date.now(), elapsed: performance.now() - started });
  });
  const ready = once(ws, 'open').then(() => {
    if (paused) ws.pause();
  });
  return { ws, ready, rows, since };
}
async function until(test, ms = 20000) {
  const end = performance.now() + ms;
  while (!test()) {
    assert.ok(performance.now() < end, 'Timed out');
    await wait(50);
  }
}
const fans = Array.from({ length: 50 }, () => connect(head));
await Promise.all(fans.map((f) => f.ready));
const started = performance.now();
const slow = connect(0, true);
const replay = connect(0, true);
const lost = connect(head);
await Promise.all([lost.ready, slow.ready, replay.ready]);
await until(() => lost.rows.length > 0);
lost.ws.close();
const last = lost.rows.at(-1).b.seq;
replay.ws.resume();
await until(() => fans[0].rows.at(-1)?.b.seq >= last + 3);
const resumed = connect(last);
await resumed.ready;
await wait(Math.max(0, 60000 - (performance.now() - started)));
await until(() => fans[0].rows.some((r) => r.b.gameId !== gameId), 200000);
const { lastSeq: end } = await read();
slow.ws.terminate();
const all = [...fans, replay, resumed];
await until(() => all.every((f) => f.rows.at(-1)?.b.seq >= end));
for (const f of all) f.ws.close();
await Promise.all(all.map((f) => once(f.ws, 'close')));
const { balls } = await read('/balls?since=0');
let holes = 0,
  duplicates = 0,
  mismatch = 0;
const timings = all.map(({ rows, since }) => {
  let prev = since;
  return rows.map(({ b, at, elapsed }) => {
    if (b.seq <= prev) duplicates++;
    if (b.seq > prev + 1) holes += b.seq - prev - 1;
    prev = b.seq;
    try {
      assert.deepEqual(b, balls[b.seq - 1]);
    } catch {
      mismatch++;
    }
    return { seq: b.seq, at, elapsed, delay: at - Date.parse(b.createdAt) };
  });
});
const delays = timings
  .slice(0, 50)
  .flat()
  .filter((r) => r.seq > last)
  .map((r) => r.delay)
  .sort((a, b) => a - b);
const report = {
  head,
  end,
  holes,
  duplicates,
  mismatch,
  liveCount: delays.length,
  p95Ms: delays[Math.floor(0.95 * delays.length)],
  maxMs: delays.at(-1),
  replayMs: timings[50][head - 1].elapsed,
  elapsedMs: performance.now() - started,
};
await writeFile('fanout.log', JSON.stringify({ report, timings }));
console.log(report);
assert.equal(holes + duplicates + mismatch, 0);
assert.ok(delays.length > 0 && delays.at(-1) < 1000);
