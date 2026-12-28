import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

// The build goes inside the Python package, where `evalid label` serves it (DR-0017).
const outDir = fileURLToPath(
  new URL("../src/evalid/adapters/labelling_web", import.meta.url),
);

export default defineConfig({
  plugins: [react()],
  build: { outDir, emptyOutDir: true },
  server: {
    host: "127.0.0.1",
    proxy: { "/api": { target: "http://127.0.0.1:8765", changeOrigin: true } },
  },
});
