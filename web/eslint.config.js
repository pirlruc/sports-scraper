import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "coverage", "src/api/schema.d.ts"] },
  ...tseslint.configs.recommended,
  // NODE-CPLX-001: every function, tests included, stays at cyclomatic complexity 8 or under.
  { files: ["**/*.{js,mjs,ts,tsx}"], rules: { complexity: ["error", 8] } },
);
