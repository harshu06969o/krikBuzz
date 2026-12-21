import { mkdtemp, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createServer } from 'node:net';
import { once } from 'node:events';
import { spawn } from 'node:child_process';
import { promisify } from 'node:util';
import { execFile } from 'node:child_process';
import { afterAll, beforeAll, expect, it, vi } from 'vitest';
import request from 'supertest';
import { readConfig } from '../packages/db/src/config.ts';
import { dependencies } from '../packages/db/src/dependencies.ts';
import { migrate } from '../packages/db/src/migrate.ts';
import { appFor } from '../apps/api/src/app.ts';

const pg = process.env.TEST_DATABASE_URL ?? '';
const redis = process.env.TEST_REDIS_URL ?? '';
if (
  !/^postgresql:\/\/krikbuzz:test-only@(postgres|127\.0\.0\.1):\d+\/krikbuzz_test$/.test(pg) ||
  !/^redis:\/\/(redis|127\.0\.0\.1):\d+\/15$/.test(redis)
) {
  throw new Error('Run npm run verify or bash ops/verify-wsl.sh for isolated test services');
}
const env = {
  NODE_ENV: 'test',
  DATABASE_URL: pg,
  REDIS_URL: redis,
  PORT: '3000',
  PUBLIC_ORIGIN: 'http://127.0.0.1:3000',
};
const cfg = readConfig(env);
const db = dependencies(cfg);
const app = appFor(db, 'web');
const ready = { postgres: true, redis: true, simulatorAgeMs: null };
beforeAll(async () => {
  await vi.waitFor(async () => expect(await db.probe()).toEqual(ready), { timeout: 5000 });
});
afterAll(async () => {
  await db.close();
});

it('returns exact liveness, readiness and fresh request IDs', async () => {
  const response = await request(app).get('/api/health').expect(200);
  expect(response.text).toBe('{"status":"ok"}');
  expect(response.headers['x-request-id']).toMatch(/^[0-9a-f-]{36}$/);
  const check = await request(app).get('/api/ready').expect(200);
  expect(check.body).toEqual({ status: 'ready', ...ready });
  expect(check.headers['x-request-id']).not.toBe(response.headers['x-request-id']);
});

it('serves built HTML only on frontend routes', async () => {
  await request(app)
    .get('/deep/link')
    .expect(200, /Krikbuzz Live/);
  for (const path of [
    '/api',
    '/api/unknown',
    '/ws?matchId=demo',
    '/ws/other',
    '/assets/missing.js',
  ]) {
    const res = await request(app).get(path).set('Accept', 'text/html').expect(404);
    expect(res.body).toEqual({
      error: {
        code: 'NOT_FOUND',
        message: 'Route not found',
        requestId: res.headers['x-request-id'],
      },
    });
  }
});
it('keeps sensitive data out of structured logs', async () => {
  const log = vi.spyOn(console, 'log').mockImplementation(() => {});
  try {
    await request(app)
      .post('/api/secret-marker?token=secret-marker')
      .set('Authorization', 'Bearer secret-marker')
      .set('Cookie', 'secret-marker')
      .set('X-Request-ID', 'secret-marker')
      .send({ password: 'secret-marker' })
      .expect(404);
    expect(log).toHaveBeenCalledOnce();
    expect(JSON.stringify(log.mock.calls)).not.toContain('secret-marker');
    expect(JSON.parse(log.mock.calls[0]?.[0] as string)).toMatchObject({
      event: 'response',
      status: 404,
    });
  } finally {
    log.mockRestore();
  }
});

it.each(['DATABASE_URL', 'REDIS_URL'] as const)(
  'stays live and reports 503 for unavailable %s',
  async (key) => {
    const broken = dependencies({
      ...cfg,
      [key]: key === 'DATABASE_URL' ? 'postgresql://127.0.0.1:1/broken' : 'redis://127.0.0.1:1',
    });
    try {
      const api = appFor(broken, 'web');
      await request(api).get('/api/health').expect(200, { status: 'ok' });
      const response = await request(api).get('/api/ready').expect(503);
      expect(response.body.error).toEqual({
        code: 'NOT_READY',
        message: 'Dependencies unavailable',
        requestId: response.headers['x-request-id'],
      });
    } finally {
      await broken.close();
    }
  },
);

it('serializes concurrent migrations and detects changed SQL', async () => {
  const directory = await mkdtemp(join(tmpdir(), 'krik-sql-'));
  try {
    expect(await migrate(pg)).toBe(0);
    const file = join(directory, '0001_test.sql');
    await writeFile(file, 'CREATE TABLE migration_test(id int PRIMARY KEY)');
    expect((await Promise.all([migrate(pg, directory), migrate(pg, directory)])).sort()).toEqual([
      0, 1,
    ]);
    await writeFile(file, 'SELECT 1');
    await expect(migrate(pg, directory)).rejects.toThrow('history changed');
  } finally {
    await rm(directory, { recursive: true, force: true });
  }
});

async function freePort() {
  const listener = createServer().listen(0, '127.0.0.1');
  await once(listener, 'listening');
  const address = listener.address();
  listener.close();
  if (!address || typeof address === 'string') throw new Error('No test port');
  return address.port;
}

it.each(['api', 'worker'])(
  'boots compiled %s and drains on SIGTERM',
  async (role) => {
    const port = await freePort();
    const origin = 'http://127.0.0.1:' + port;
    const child = spawn(process.execPath, [`dist/apps/${role}/src/main.js`], {
      env: { ...env, PORT: String(port), PUBLIC_ORIGIN: origin },
    });
    const exited = once(child, 'exit');
    let logs = '';
    child.stdout.on('data', (data) => {
      logs += data;
    });
    child.stderr.on('data', (data) => {
      logs += data;
    });
    try {
      await vi.waitFor(
        async () => {
          expect((await fetch(origin + '/api/ready')).status).toBe(200);
        },
        { timeout: 6000, interval: 100 },
      );
      if (role === 'api') {
        await promisify(execFile)(process.execPath, ['ops/smoke.ts', origin], { timeout: 12000 });
        const proxyPort = await freePort();
        const vite = spawn(
          process.execPath,
          ['node_modules/vite/bin/vite.js', 'apps/web', '--port', String(proxyPort)],
          { env: { ...env, PORT: String(port) }, stdio: 'ignore' },
        );
        const proxyOrigin = 'http://127.0.0.1:' + proxyPort;
        try {
          await vi.waitFor(
            async () => expect((await fetch(proxyOrigin + '/api/health')).status).toBe(200),
            { timeout: 5000, interval: 100 },
          );
          await promisify(execFile)(process.execPath, ['ops/smoke.ts', proxyOrigin], {
            timeout: 12000,
          });
        } finally {
          vite.kill('SIGTERM');
        }
      } else expect((await fetch(origin + '/')).status).toBe(404);
      child.kill('SIGTERM');
      expect((await exited)[0]).toBe(0);
      expect(logs).toContain('"stopped"');
      expect(logs).not.toContain('test-only');
    } finally {
      if (child.exitCode === null) child.kill('SIGKILL');
    }
  },
  20000,
);
