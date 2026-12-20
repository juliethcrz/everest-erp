/// <reference types="vitest/config" />
import path from "node:path";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": path.resolve(import.meta.dirname, "src") },
  },
  server: {
    port: 5173,
    // En desarrollo la API corre aparte; el proxy la deja en el mismo origen, igual que
    // en producción (ADR 004), así la cookie de sesión funciona sin CORS
    proxy: { "/api": "http://localhost:8000" },
  },
  build: {
    target: "es2022",
    sourcemap: false,
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/pruebas/configuracion.ts"],
    css: false,
    restoreMocks: true,
  },
});
