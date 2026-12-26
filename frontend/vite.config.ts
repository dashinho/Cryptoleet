/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// In development the SPA runs on Vite (http://localhost:5173) and talks to the services
// directly; in production the nginx proxy serves dist/ and routes /api and /ws.
// For development the API and game server need ALLOWED_ORIGINS to include
// http://localhost:5173, and the API needs COOKIE_SECURE=false (see README.md).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: process.env.API_URL ?? 'http://localhost:3000' },
      '/ws': { target: process.env.GAME_URL ?? 'ws://localhost:8080', ws: true },
    },
  },
  build: { sourcemap: false },
  test: { include: ['src/**/*.test.ts'], environment: 'node' },
});
