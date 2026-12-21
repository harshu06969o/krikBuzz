import { z } from 'zod';

const endpoint = (protocol: RegExp) =>
  z.url({ protocol }).refine((value) => Boolean(new URL(value).hostname));
const connections = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']),
  DATABASE_URL: endpoint(/^postgres(ql)?$/).refine((value) => new URL(value).pathname.length > 1),
  REDIS_URL: endpoint(/^rediss?$/),
});
const server = connections.extend({
  PORT: z
    .string()
    .regex(/^[1-9]\d{0,4}$/)
    .transform(Number)
    .pipe(z.number().max(65535)),
  PUBLIC_ORIGIN: endpoint(/^https?$/).refine((value) => new URL(value).origin === value),
});

function settings(env: NodeJS.ProcessEnv) {
  if (env.NODE_ENV !== 'development') return env;
  return {
    PORT: '3000',
    PUBLIC_ORIGIN: 'http://127.0.0.1:5173',
    DATABASE_URL: 'postgresql://krikbuzz:dev-only@127.0.0.1:55432/krikbuzz',
    REDIS_URL: 'redis://127.0.0.1:56379',
    ...env,
  };
}

function parse<T>(schema: z.ZodType<T>, env: NodeJS.ProcessEnv): T {
  const result = schema.safeParse(settings(env));
  if (!result.success)
    throw new Error(
      'Invalid configuration for ' +
        [...new Set(result.error.issues.map((i) => i.path[0]))].join(', '),
    );
  return result.data;
}

function productionUrl(value: string) {
  const url = new URL(value);
  return url.password.length > 0 && decodeURIComponent(url.password) !== 'dev-only';
}
export function readDatabase(env: NodeJS.ProcessEnv) {
  const cfg = parse(connections.pick({ NODE_ENV: true, DATABASE_URL: true }), env);
  if (cfg.NODE_ENV === 'production' && !productionUrl(cfg.DATABASE_URL))
    throw new Error('Invalid production DATABASE_URL');
  return cfg.DATABASE_URL;
}
export function readConfig(env: NodeJS.ProcessEnv) {
  const cfg = parse(server, env);
  if (cfg.NODE_ENV === 'production') {
    readDatabase(env);
    if (!productionUrl(cfg.REDIS_URL)) throw new Error('Invalid production REDIS_URL');
    if (!cfg.PUBLIC_ORIGIN.startsWith('https://'))
      throw new Error('Invalid production PUBLIC_ORIGIN');
  }
  return cfg;
}
export type Config = ReturnType<typeof readConfig>;
