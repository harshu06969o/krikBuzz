import assert from 'node:assert/strict';
const origin = new URL(process.argv[2] ?? 'http://127.0.0.1:3000');
const timeout = setTimeout(() => {
  console.error('Smoke deadline exceeded');
  process.exit(1);
}, 10000);
try {
  for (const [path, status] of [
    ['/api/health', 'ok'],
    ['/api/ready', 'ready'],
  ] as const) {
    const res = await fetch(new URL(path, origin), { redirect: 'error' });
    assert.equal(res.status, 200);
    assert.ok(res.headers.get('x-request-id'));
    const data = await res.json();
    if (status === 'ok') assert.deepEqual(data, { status });
    else assert.deepEqual(data, { status, postgres: true, redis: true, simulatorAgeMs: null });
  }
  const page = await fetch(new URL('/connection', origin));
  assert.equal(page.status, 200);
  assert.match(await page.text(), /Krikbuzz Live/);
  const url = new URL('/ws/health', origin);
  url.protocol = origin.protocol === 'https:' ? 'wss:' : 'ws:';
  await new Promise<void>((resolve, reject) => {
    const ws = new WebSocket(url);
    let received = false;
    ws.onmessage = (event) => {
      received = event.data === '{"status":"ok"}';
    };
    ws.onerror = () => reject(new Error('Upgrade failed'));
    ws.onclose = (event) =>
      received && event.code === 1000
        ? resolve()
        : reject(new Error('Invalid probe frame or close'));
  });
  console.log('Health, readiness, SPA and socket probe passed');
} finally {
  clearTimeout(timeout);
}
