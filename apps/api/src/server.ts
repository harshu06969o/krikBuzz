import { createServer } from 'node:http';
import { randomUUID } from 'node:crypto';
import { WebSocketServer } from 'ws';
import { readConfig } from '../../../packages/db/src/config.ts';
import { dependencies } from '../../../packages/db/src/dependencies.ts';
import { healthy } from '../../../packages/contracts/src/status.ts';
import { appFor } from './app.ts';

export function boot(role: 'web' | 'worker') {
  const cfg = readConfig(process.env);
  const db = dependencies(cfg);
  const server = createServer(appFor(db, role));
  const sockets = new WebSocketServer({ noServer: true, maxPayload: 256 });
  sockets.on('headers', (headers) => headers.push('X-Request-Id: ' + randomUUID()));
  const log = (event: string) => console.log(JSON.stringify({ level: 'info', event, role }));
  let stopping = false;
  server.on('upgrade', (req, socket, head) => {
    const requestId = randomUUID();
    if (
      stopping ||
      role !== 'web' ||
      req.url !== '/ws/health' ||
      (req.headers.origin && req.headers.origin !== cfg.PUBLIC_ORIGIN)
    ) {
      const body = JSON.stringify({
        error: { code: 'UPGRADE_REJECTED', message: 'Upgrade rejected', requestId },
      });
      socket.end(
        `HTTP/1.1 400 Bad Request\r\nX-Request-Id: ${requestId}\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n${body}`,
      );
      return;
    }
    sockets.handleUpgrade(req, socket, head, (ws) => {
      ws.on('error', () => ws.terminate());
      ws.send(JSON.stringify(healthy));
      ws.close(1000);
      const limit = setTimeout(() => ws.terminate(), 2000);
      ws.once('close', () => clearTimeout(limit));
    });
  });
  function stop() {
    if (stopping) return;
    stopping = true;
    log('draining');
    const deadline = setTimeout(() => process.exit(1), 8000);
    for (const socket of sockets.clients) socket.close(1001);
    sockets.close();
    server.close(async () => {
      try {
        await db.close();
        log('stopped');
      } catch {
        process.exitCode = 1;
      } finally {
        clearTimeout(deadline);
      }
    });
  }
  server.on('error', () => {
    process.exitCode = 1;
    log('listen_failed');
    stop();
  });
  process.once('SIGINT', stop);
  process.once('SIGTERM', stop);
  server.listen(cfg.PORT, () => log('listening'));
}

export function start(role: 'web' | 'worker') {
  try {
    boot(role);
  } catch {
    console.error(
      JSON.stringify({
        level: 'error',
        event: 'startup_failed',
        role,
        hint: 'Check NODE_ENV, PORT, PUBLIC_ORIGIN, DATABASE_URL and REDIS_URL',
      }),
    );
    process.exitCode = 1;
  }
}
