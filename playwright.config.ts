import { defineConfig, devices } from '@playwright/test';

// Not the ports of `npm run dev`, so both can run.
const [SITE, API] = [4180, 8002];
const data = `${import.meta.dirname}/e2e/.data`;

export default defineConfig({
  testDir: 'e2e',
  testMatch: '*.e2e.ts',
  outputDir: 'e2e/.results',
  // All tests share one server. The award alone takes a minute, and it needs the GPU for itself.
  workers: 1,
  timeout: 150_000,
  expect: { timeout: 15_000 },
  use: {
    ...devices['iPhone 15'],
    // The app on the home screen has the whole screen.
    viewport: { width: 393, height: 852 },
    deviceScaleFactor: 1,
    baseURL: `http://localhost:${SITE}`,
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command: `mkdir -p ${data} && cp config/evenings.json ${data}/ && cp config/players.example.json ${data}/players.json && php -S localhost:${API} api/public/index.php`,
      env: { CONFIG_DIR: data, DATA_DIR: data, SITE_DIR: `${import.meta.dirname}/dist` },
      url: `http://localhost:${API}/ich/`,
      // One line for every request.
      stderr: 'ignore',
    },
    { command: `npx vite preview --port ${SITE} --strictPort`, env: { API: `http://localhost:${API}` }, port: SITE },
  ],
});
