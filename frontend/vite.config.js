import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the API runs on :8000; requests to /api are proxied there.
export default defineConfig({
  plugins: [react()],
  build: { assetsDir: "static", chunkSizeWarningLimit: 900 },  // not "assets": that is a React route
  server: { port: 5173, proxy: { "/api": "http://localhost:8000" } },
});
