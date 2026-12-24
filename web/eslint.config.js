import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "coverage", "src/api/schema.d.ts"] },
  ...tseslint.configs.recommended,
  // NODE-CPLX-001: every function, tests included, stays at cyclomatic complexity 8 or under.
  { files: ["**/*.{js,mjs,ts,tsx}"], rules: { complexity: ["error", 8] } },
  // A property test whose promise nobody waits for passes whatever it finds.
  {
    files: ["src/**/*.{ts,tsx}"],
    languageOptions: { parserOptions: { projectService: true } },
    rules: {
      "@typescript-eslint/no-floating-promises": [
        "error",
        {
          allowForKnownSafeCalls: [
            { from: "package", name: ["test", "it", "describe"], package: "node:test" },
          ],
        },
      ],
    },
  },
);
