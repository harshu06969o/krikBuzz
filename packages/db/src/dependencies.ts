import pg from 'pg';
import { createClient } from '@redis/client';
import type { Config } from './config.ts';

export function dependencies(cfg: Config) {
  const pool = new pg.Pool({
    connectionString: cfg.DATABASE_URL,
    max: 5,
    connectionTimeoutMillis: 1000,
    query_timeout: 1200,
    statement_timeout: 1000,
  });
  const cache = createClient({
    url: cfg.REDIS_URL,
    commandsQueueMaxLength: 16,
    disableOfflineQueue: true,
    socket: {
      connectTimeout: 1000,
      reconnectStrategy: (retries) => Math.min(250 * (retries + 1), 3000),
    },
  });
  const failure = (service: string) =>
    console.error(JSON.stringify({ level: 'error', event: 'dependency_error', service }));
  pool.on('error', () => failure('postgres'));
  cache.on('error', () => failure('redis'));
  void cache.connect().catch(() => failure('redis'));

  async function ping() {
    if (!cache.isReady) return false;
    // A command already sent to a stalled peer can outlive a queue abort.
    const deadline = AbortSignal.timeout(1200);
    try {
      const reply = await Promise.race([
        cache.withCommandOptions({ abortSignal: deadline }).ping(),
        new Promise<null>((resolve) =>
          deadline.addEventListener('abort', () => resolve(null), { once: true }),
        ),
      ]);
      return reply === 'PONG';
    } catch {
      return false;
    }
  }

  async function probe() {
    const [postgres, redis] = await Promise.all([
      pool.query('SELECT 1').then(
        () => true,
        () => false,
      ),
      ping(),
    ]);
    return { postgres, redis, simulatorAgeMs: null };
  }
  return {
    probe,
    async close() {
      if (cache.isOpen) cache.destroy();
      await pool.end();
    },
  };
}
export type Dependencies = ReturnType<typeof dependencies>;
