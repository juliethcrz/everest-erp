import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  // El cliente de la API se genera desde el contrato: no se revisa a mano
  { ignores: ["dist", "src/api/generado"] },
  {
    extends: [js.configs.recommended, ...tseslint.configs.strictTypeChecked],
    files: ["**/*.{ts,tsx}"],
    languageOptions: {
      ecmaVersion: 2023,
      globals: globals.browser,
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    plugins: {
      "react-hooks": reactHooks,
      "react-refresh": reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": ["warn", { allowConstantExport: true }],
      "@typescript-eslint/restrict-template-expressions": ["error", { allowNumber: true }],
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
    },
  },
  {
    // TanStack Router corta la navegación lanzando `redirect()`, que no es un Error
    files: ["src/rutas.tsx"],
    rules: { "@typescript-eslint/only-throw-error": "off" },
  },
  {
    // Los componentes de shadcn/ui exportan también sus variantes de estilo
    files: ["src/componentes/ui/**"],
    rules: { "react-refresh/only-export-components": "off" },
  },
);
