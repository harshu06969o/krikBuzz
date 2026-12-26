// Closed-interval benchmark. Use only a clock-synchronised, authorised target.
import process from 'node:process';
import { execFileSync } from 'node:child_process';
import { writeFile } from 'node:fs/promises';
import { once } from 'node:events';
import { setTimeout as wait } from 'node:timers/promises';
import assert from 'node:assert/strict';
import WebSocket from 'ws';
const { fetch, console, performance, AbortSignal, URL } = globalThis;
const base = process.env.BASE_URL ?? 'http://127.0.0.1:3000';
const count = Number(process.env.CLIENTS ?? 50),
  seconds = Number(process.env.DURATION ?? 180);
const output = process.env.OUTPUT ?? 'audit.log';
assert.ok(Number.isInteger(count) && count >= 50 && seconds >= 180);
const get = async (path = '') => {
  const r = await fetch(base + '/api/matches/demo' + path, { signal: AbortSignal.timeout(15000) });
  assert.equal(r.status, 200);
  return r.json();
};
async function sync() {
  const samples = [];
  for (let i = 0; i < 7; i++) {
    const a = Date.now(),
      s = await get(),
      b = Date.now();
    samples.push({ offset: (a + b) / 2 - Date.parse(s.serverTime), error: (b - a) / 2 + 1 });
  }
  return samples.sort((a, b) => a.error - b.error)[0];
}
const archived = '$Format:%H$';
const commit = /^[a-f0-9]{40}$/.test(archived)
  ? archived
  : execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
const clock = await sync();
const { lastSeq: head } = await get();
const peers = [];
function open(since) {
  const ws = new WebSocket(base.replace(/^http/, 'ws') + '/ws?matchId=demo&since=' + since);
  const p = { ws, rows: [], ready: once(ws, 'open'), node: '' };
  ws.on('upgrade', (r) => {
    p.node = r.headers['x-node-id'];
  });
  ws.on('message', (raw) => {
    const at = Date.now(),
      ball = JSON.parse(raw.toString());
    if (ball.type === 'ball') p.rows.push({ at, ball });
  });
  ws.on('error', () => {
    p.failed = true;
  });
  peers.push(p);
  return p;
}
const stats = (values) => {
  const a = [...values].sort((a, b) => a - b),
    q = (p) => a[Math.max(0, Math.ceil(p * a.length) - 1)];
  return { min: a[0], median: q(0.5), p95: q(0.95), p99: q(0.99), max: a.at(-1) };
};
try {
  const fans = Array.from({ length: count }, () => open(head));
  await Promise.all(fans.map((p) => p.ready));
  const { lastSeq: start } = await get();
  const begin = performance.now();
  const first = open(start);
  await first.ready;
  await wait(5500);
  first.ws.close();
  const lost = first.rows.at(-1)?.ball.seq ?? start;
  await wait(8300);
  const before = (await get()).lastSeq,
    t = performance.now(),
    replay = open(lost);
  await replay.ready;
  while (performance.now() - t < 12000 && !(replay.rows.at(-1)?.ball.seq >= before)) await wait(10);
  const replayMs = performance.now() - t;
  await wait(Math.max(0, seconds * 1000 - (performance.now() - begin)));
  const { lastSeq: end } = await get();
  const closed = Date.now();
  await wait(3500);
  const endClock = await sync();
  const uncertainty =
    Math.max(clock.error, endClock.error) + Math.abs(clock.offset - endClock.offset);
  const balls = (await get('/balls?since=' + start + '&through=' + end)).balls;
  const delays = [];
  function compare(a, b) {
    const fixed = ({ commentary, commentaryStatus, ...facts }) => {
      void commentary;
      void commentaryStatus;
      return facts;
    };
    try {
      assert.deepEqual(fixed(a), fixed(b));
      return true;
    } catch {
      return false;
    }
  }
  const perClient = fans.map((p, client) => {
    const seen = new Set(),
      samples = [];
    let duplicates = 0,
      reordered = 0,
      wrong = 0,
      late = 0,
      prev = start;
    for (const { at, ball } of p.rows) {
      if (ball.seq <= start || ball.seq > end) continue;
      if (seen.has(ball.seq)) duplicates++;
      if (ball.seq < prev) reordered++;
      prev = ball.seq;
      seen.add(prev);
      if (at > closed) late++;
      const stored = balls[prev - start - 1];
      if (!stored || !compare(ball, stored)) {
        wrong++;
        continue;
      }
      const ms = at - Date.parse(stored.createdAt) - clock.offset;
      samples.push(ms);
      delays.push({ client, seq: prev, ms, at });
    }
    return {
      client,
      node: p.node,
      count: seen.size,
      missing: end - start - seen.size,
      duplicates,
      reordered,
      wrong,
      late,
      failed: p.failed ?? false,
      ...stats(samples),
    };
  });
  const gaps = balls
    .slice(1)
    .map((b, i) => Date.parse(b.createdAt) - Date.parse(balls[i].createdAt));
  const worst = delays.reduce((a, b) => (a.ms > b.ms ? a : b), { ms: -Infinity });
  const reconnect = (await get('/balls?since=' + lost + '&through=' + before)).balls;
  const replayOk =
    reconnect.length > 0 &&
    reconnect.every((b, i) => replay.rows[i] && compare(b, replay.rows[i].ball));
  const report = {
    commit,
    environment: process.platform + ' ' + process.version,
    host: new URL(base).hostname,
    beginSeq: start,
    endSeq: end,
    count,
    seconds,
    clock,
    endClock,
    uncertainty,
    rollover: new Set(balls.map((b) => b.gameId)).size > 1,
    worst,
    latency: stats(delays.map((d) => d.ms)),
    maxGap: Math.max(...gaps),
    replayMs,
    replayOk,
  };
  const passed =
    replayOk &&
    balls.length === end - start &&
    balls.length > 1 &&
    report.maxGap <= 3000 &&
    worst.ms + uncertainty < 1000 &&
    report.latency.min >= -uncertainty &&
    perClient.every((c) => !c.missing && !c.duplicates && !c.reordered && !c.wrong && !c.failed);
  await writeFile(output, JSON.stringify({ report, passed, perClient, delays }));
  console.log({ report, passed });
  assert.ok(passed);
} finally {
  for (const p of peers) p.ws.terminate();
}
