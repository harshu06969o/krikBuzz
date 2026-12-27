import { expect, it } from 'vitest';
import { endpoints } from '../src/services/endpoints';

it('routes HTTP and cursor replay to the same Render service', () => {
  const api = endpoints('https://cricket.example/api');
  expect(api.http('/api/auth/login')).toBe('https://cricket.example/api/auth/login');
  expect(api.http('/api/ready')).toBe('https://cricket.example/api/ready');
  expect(api.socket(42).href).toBe('wss://cricket.example/ws?matchId=demo&since=42');
});

it('preserves local relative paths and live updates', () => {
  const api = endpoints('/api');
  expect(api.http('/api/matches/demo')).toBe('/api/matches/demo');
  expect(api.socket(0).host).toBe(location.host);
  expect(api.socket(0).protocol).toBe('ws:');
});

it.each(['https://example.org', 'https://example.org/', ' https://example.org/api/\n'])(
  'normalizes the Vercel backend URL %s',
  (base) => {
    const api = endpoints(base);
    expect(api.http('/api/ready')).toBe('https://example.org/api/ready');
    expect(api.socket(12).href).toBe('wss://example.org/ws?matchId=demo&since=12');
  },
);

it.each(['http://example.org/api', 'https://example.org/other', 'https://example.org/api/api', ''])(
  'rejects a misconfigured hosted API %s',
  (base) => expect(() => endpoints(base)).toThrow(),
);
