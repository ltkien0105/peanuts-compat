import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: 'tests',
  testMatch: '*.spec.ts',
  timeout: 240_000,
  use: { baseURL: 'http://localhost:4321/peanuts-compat/', ...devices['Desktop Chrome'] },
  webServer: { command: 'npm run preview -- --port 4321', url: 'http://localhost:4321/peanuts-compat/', reuseExistingServer: !process.env.CI },
});
