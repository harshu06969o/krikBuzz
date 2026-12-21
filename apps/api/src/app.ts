import { randomUUID } from 'node:crypto';
import { resolve } from 'node:path';
import express, { type ErrorRequestHandler, type Response } from 'express';
import { healthy } from '../../../packages/contracts/src/status.ts';
import type { Dependencies } from '../../../packages/db/src/dependencies.ts';

function fail(res: Response, status: number, code: string, message: string) {
  res.status(status).json({ error: { code, message, requestId: res.get('X-Request-Id') } });
}

export function appFor(db: Dependencies, role: 'web' | 'worker') {
  const app = express();
  app.disable('x-powered-by');
  app.use((req, res, next) => {
    const requestId = randomUUID();
    res.set({ 'X-Request-Id': requestId, 'Cache-Control': 'no-store' });
    const start = performance.now();
    // Only log fields we generate. Never serialize a request, URL, headers, body or exception.
    res.once('finish', () =>
      console.log(
        JSON.stringify({
          level: 'info',
          event: 'response',
          role,
          requestId,
          method: req.method,
          status: res.statusCode,
          durationMs: Math.round(performance.now() - start),
        }),
      ),
    );
    next();
  });
  app.get('/api/health', (_, res) => res.json(healthy));
  app.get('/api/ready', async (_, res) => {
    const checks = await db.probe();
    if (checks.postgres && checks.redis) res.json({ status: 'ready', ...checks });
    else fail(res, 503, 'NOT_READY', 'Dependencies unavailable');
  });
  app.use(['/api', '/ws'], (_, res) => fail(res, 404, 'NOT_FOUND', 'Route not found'));
  if (role === 'web') {
    const root = resolve('apps/web/dist');
    app.use(express.static(root, { index: false, redirect: false }));
    app.get(/.*/, (req, res, next) => {
      if (!req.accepts('html') || req.path.split('/').at(-1)?.includes('.')) return next();
      res.sendFile('index.html', { root });
    });
  }
  app.use((_, res) => fail(res, 404, 'NOT_FOUND', 'Route not found'));
  const errorHandler: ErrorRequestHandler = (_error, _req, res, next) => {
    if (res.headersSent) return next(_error);
    fail(res, 500, 'INTERNAL_ERROR', 'Request failed');
  };
  app.use(errorHandler);
  return app;
}
