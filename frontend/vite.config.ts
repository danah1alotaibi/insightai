import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The dev server forwards /api to FastAPI, so the browser sees one origin.
const proxy = { "/api": process.env.API_PROXY_TARGET ?? "http://localhost:8000" };

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
  server: { port: 5173, proxy },
  preview: { port: 5173, proxy },
});
