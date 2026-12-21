import tseslint from 'typescript-eslint';
export default [
  { ignores: ['**/dist/**', 'coverage/**'] },
  ...tseslint.configs.recommended,
  {
    files: ['**/*.{ts,tsx}'],
    rules: {
      'no-constant-condition': 'error',
      'no-debugger': 'error',
      'no-empty': 'error',
      '@typescript-eslint/consistent-type-imports': 'error',
    },
  },
];
