import { z } from 'zod';
import type { components } from './api';

const base = z.literal('/api').parse(import.meta.env.VITE_API_BASE ?? '/api');
const readiness: z.ZodType<components['schemas']['Readiness']> = z.object({
  status: z.literal('ready'),
  postgres: z.literal(true),
  redis: z.literal(true),
  simulatorAgeMs: z.number().int().nonnegative().nullable(),
});

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly requestId: string | null,
  ) {
    super('Service unavailable');
  }
}

async function get<T>(path: string, schema: z.ZodType<T>, signal: AbortSignal): Promise<T> {
  const response = await fetch(base + path, {
    cache: 'no-store',
    signal: AbortSignal.any([signal, AbortSignal.timeout(4000)]),
  });
  if (!response.ok) throw new ApiError(response.status, response.headers.get('X-Request-Id'));
  return schema.parse(await response.json());
}

export const checkReady = ({ signal }: { signal: AbortSignal }) => get('/ready', readiness, signal);
