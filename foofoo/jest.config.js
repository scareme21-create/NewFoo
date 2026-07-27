/**
 * Jest config for the Ghar frontend. Uses the jest-expo preset (transforms Expo/RN via
 * babel-preset-expo) and maps the `@/` path alias from tsconfig so tests import the same
 * way the app does. Test files: *.test.ts(x) anywhere under src/.
 */
module.exports = {
  preset: 'jest-expo',
  moduleNameMapper: {
    '^@/(.*)$': '<rootDir>/src/$1',
  },
  testMatch: ['<rootDir>/src/**/*.test.ts?(x)'],
};
