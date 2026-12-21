import { defineConfig, loadEnv } from 'vite';
import { resolve } from 'node:path';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, resolve(import.meta.dirname, '../..'), 'PORT');
  const target = 'http://127.0.0.1:' + (env.PORT ?? 3000);
  return {
    server: {
      host: '127.0.0.1',
      strictPort: true,
      port: 5173,
      proxy: {
        '^/api(?:/|\\?|$)': { target },
        '^/ws(?:/|\\?|$)': { target, ws: true },
      },
    },
  };
});
