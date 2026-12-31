import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dashboard API runs as its own compose service; the dev server proxies
// /api to it so the browser only ever talks to one origin.
// The HTML entry currently lives at src/backend/index.html in this mixed
// Wix/Vite repository; keep the Vite project root at the repository root so
// its /src/main.jsx entry resolves to the React dashboard.
const apiTarget = process.env.VITE_API_TARGET || "http://127.0.0.1:8001";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 3000,
    strictPort: true,
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true },
    },
  },
  build: {
    rollupOptions: {
      input: "src/backend/index.html",
    },
  },
});
