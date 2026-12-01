import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { mockApi } from "./mock/plugin.ts";

// Build into the folder FastAPI serves; base /app/ so asset paths resolve absolutely.
export default defineConfig(({ mode }) => ({
  base: "/app/",
  plugins: [react(), tailwindcss(), ...(mode === "mock" ? [mockApi()] : [])],
  build: { outDir: "../../src/firesmoke/server/static/app", emptyOutDir: true },
  server: {
    port: 5173,
    proxy: mode === "mock" ? undefined : { "/api": "http://127.0.0.1:8000" },
  },
  test: { globals: true, environment: "jsdom", setupFiles: ["./src/test-setup.ts"] },
}));
