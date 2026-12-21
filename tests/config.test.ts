import { spawnSync } from 'node:child_process';
import { describe, it, expect } from 'vitest';
import { readConfig } from '../packages/db/src/config.ts';
import { summarize, projection } from '../ops/preflight.ts';

const production = {
  NODE_ENV: 'production',
  PORT: '3000',
  PUBLIC_ORIGIN: 'https://test.invalid',
  DATABASE_URL: 'postgresql://user:synthetic@postgres/app',
  REDIS_URL: 'redis://:synthetic@redis:6379',
};
describe('runtime configuration', () => {
  it('has development defaults only when explicitly selected', () => {
    expect(readConfig({ NODE_ENV: 'development' }).PORT).toBe(3000);
    expect(() => readConfig({})).toThrow();
    expect(() => readConfig({ NODE_ENV: 'test' })).toThrow();
    expect(readConfig(production).PORT).toBe(3000);
  });
  it.each(Object.keys(production))('rejects missing %s', (key) => {
    expect(() => readConfig({ ...production, [key]: undefined })).toThrow(key);
  });
  it.each([
    { PORT: '65536' },
    { PORT: '0' },
    { PORT: '1.5' },
    { PUBLIC_ORIGIN: 'http://test.invalid' },
    { DATABASE_URL: 'https://bad.invalid' },
    { DATABASE_URL: 'postgresql://me:dev-only@localhost/test' },
    { REDIS_URL: 'redis://localhost' },
    { REDIS_URL: 'file:///bad' },
  ])('rejects invalid endpoints and dev credentials %j', (override) => {
    expect(() => readConfig({ ...production, ...override })).toThrow();
  });
  it.each(['apps/api/src/main', 'apps/worker/src/main', 'packages/db/src/migrate'])(
    'fails closed at startup for %s',
    (entry) => {
      const child = spawnSync(process.execPath, ['dist/' + entry + '.js'], {
        encoding: 'utf8',
        timeout: 5000,
        env: { NODE_ENV: 'production', REDIS_URL: 'redis://:private-marker@redis' },
      });
      expect(child.status).toBe(1);
      expect(child.stderr).not.toContain('private-marker');
      expect(JSON.parse(child.stderr).level).toBe('error');
    },
  );
});

describe('AI preflight', () => {
  it('does not infer an actual model when no key is supplied', () => {
    const child = spawnSync(process.execPath, ['dist/ops/preflight.js'], {
      encoding: 'utf8',
      timeout: 5000,
      env: { GEMINI_MODEL: 'gemini-test' },
    });
    expect(child.status).toBe(1);
    expect(JSON.parse(child.stderr)).toMatchObject({
      attempts: 0,
      requestedModel: 'gemini-test',
      actualModel: null,
    });
  });
  it('does not call out or print a secret without a model', () => {
    const child = spawnSync(process.execPath, ['dist/ops/preflight.js'], {
      encoding: 'utf8',
      timeout: 5000,
      env: { GEMINI_API_KEY: 'secret-marker' },
    });
    expect(child.status).toBe(1);
    expect(child.stdout + child.stderr).not.toContain('secret-marker');
    expect(JSON.parse(child.stderr)).toMatchObject({ attempts: 0, actualModel: null, quota: null });
  });
  it('checks the synthetic result exactly and only exposes selected metadata', () => {
    const report = summarize({
      text: '{"runs":4}',
      modelVersion: 'gemini-test',
      sdkHttpResponse: { headers: { 'x-ratelimit-limit-requests': '17', cookie: 'secret-marker' } },
    });
    expect(report).toMatchObject({
      status: 'ok',
      actualModel: 'gemini-test',
      quota: { requestLimit: 17, tokensRemaining: null },
    });
    expect(JSON.stringify(report)).not.toContain('secret-marker');
    expect(projection.fourPerBatch.perDay).toBe(8640);
  });
  it.each(['{"runs":6}', '{"runs":4,"extra":1}', '[4]', 'not json'])('rejects %s', (text) =>
    expect(summarize({ text }).status).toBe('invalid_output'),
  );
});
