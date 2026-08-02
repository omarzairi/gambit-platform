// Gambit's own baseline ESLint config, shipped with the engine.
//
// Deliberately NOT the target repository's config: running theirs would require
// `npm install` in an untrusted repo, executing arbitrary postinstall scripts
// inside our container. `--no-config-lookup` on the command line is what makes
// this file authoritative; without that flag eslint would still discover theirs.
//
// Rules are limited to correctness and security checks that need no plugins, so
// this config resolves with a bare eslint install and no dependency tree.
export default [
  {
    files: ["**/*.js", "**/*.jsx", "**/*.mjs", "**/*.cjs", "**/*.ts", "**/*.tsx"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "module",
    },
    rules: {
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
      "no-unsafe-finally": "error",
      "no-unsafe-negation": "error",
      "no-dupe-keys": "error",
      "no-dupe-args": "error",
      "no-unreachable": "error",
      "no-cond-assign": "error",
      "use-isnan": "error",
      "valid-typeof": "error",
      "no-empty": "warn",
      "no-unused-vars": "warn",
      "no-debugger": "error",
    },
  },
];
