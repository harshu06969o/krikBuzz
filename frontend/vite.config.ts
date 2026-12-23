import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

const target = 'http://127.0.0.1:8000';
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    strictPort: true,
    proxy: {
      '^/api(?:/|\\?|$)': { target },
      '^/ws(?:/|\\?|$)': { target, ws: true },
    },
  },
  test: {
    environment: 'jsdom',
    include: ['tests/**/*.test.tsx'],
    setupFiles: ['./tests/setup.ts'],
  },
});
