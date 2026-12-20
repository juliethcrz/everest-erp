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
    // ECharts va en su propio archivo: solo se descarga al abrir una pantalla con gráficas y
    // queda en caché entre versiones. Con lo justo registrado pesa ~190 kB comprimido, por eso
    // el aviso sube de 500 a 600 kB sin comprimir (ADR 015)
    chunkSizeWarningLimit: 600,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [{ name: "graficas", test: /node_modules[\\/](echarts|zrender)[\\/]/ }],
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/pruebas/configuracion.ts"],
    css: false,
    restoreMocks: true,
  },
});
