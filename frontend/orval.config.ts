import { defineConfig } from "orval";

// El cliente de la API se genera del contrato OpenAPI del backend (ADR 011).
// Para actualizarlo: exportar el contrato desde backend y correr `npm run api`.
export default defineConfig({
  everest: {
    input: { target: "./openapi.json" },
    output: {
      mode: "tags-split",
      target: "./src/api/generado/everest.ts",
      schemas: "./src/api/generado/modelos",
      client: "react-query",
      httpClient: "fetch",
      clean: true,
      override: {
        mutator: { path: "./src/api/cliente.ts", name: "pedir" },
        fetch: { includeHttpResponseReturnType: false },
        query: { signal: true },
      },
    },
  },
  validaciones: {
    input: { target: "./openapi.json" },
    output: {
      mode: "tags-split",
      target: "./src/api/generado/validaciones.ts",
      client: "zod",
      fileExtension: ".zod.ts",
      clean: false,
    },
  },
});
