import { createHash } from 'node:crypto';
import { readdir, readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import pg from 'pg';
import { readDatabase } from './config.ts';

export async function migrate(
  connectionString: string,
  directory = resolve('packages/db/migrations'),
) {
  const client = new pg.Client({
    connectionString,
    connectionTimeoutMillis: 3000,
    statement_timeout: 30000,
  });
  await client.connect();
  try {
    await client.query('BEGIN');
    await client.query('SELECT pg_advisory_xact_lock(1801341291)');
    await client.query(
      'CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, checksum text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())',
    );
    const history = await client.query<{ name: string; checksum: string }>(
      'SELECT name,checksum FROM schema_migrations ORDER BY name',
    );
    const files = (await readdir(directory)).filter((f) => f.endsWith('.sql')).sort();
    if (files.length < history.rows.length) throw new Error('Missing migration');
    let applied = 0;
    for (const [index, file] of files.entries()) {
      if (
        !/^\d{4}_[a-z0-9_]+\.sql$/.test(file) ||
        file.slice(0, 4) === files[index - 1]?.slice(0, 4)
      )
        throw new Error('Invalid migration order');
      const sql = await readFile(resolve(directory, file), 'utf8');
      const checksum = createHash('sha256').update(sql).digest('hex');
      const previous = history.rows[index];
      if (previous) {
        if (previous.name !== file || previous.checksum !== checksum)
          throw new Error('Migration history changed');
        continue;
      }
      await client.query(sql);
      await client.query('INSERT INTO schema_migrations(name,checksum) VALUES($1,$2)', [
        file,
        checksum,
      ]);
      applied++;
    }
    await client.query('COMMIT');
    return applied;
  } catch (error) {
    await client.query('ROLLBACK');
    throw error;
  } finally {
    await client.end();
  }
}
if (import.meta.main) {
  try {
    console.log(
      JSON.stringify({ event: 'migrated', applied: await migrate(readDatabase(process.env)) }),
    );
  } catch {
    console.error(
      JSON.stringify({
        level: 'error',
        event: 'migration_failed',
        hint: 'Check NODE_ENV, DATABASE_URL, SQL order and database access',
      }),
    );
    process.exitCode = 1;
  }
}
