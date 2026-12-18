import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The browser talks to /api on the same origin; Vite forwards it to the FastAPI
// backend, so no CORS problems and no hard-coded backend URL in the source.
const backend = process.env.VITE_BACKEND_URL || 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: { '/api': { target: backend, changeOrigin: true } },
  },
  preview: {
    host: '127.0.0.1',
    port: 4173,
    strictPort: true,
    proxy: { '/api': { target: backend, changeOrigin: true } },
  },
});
