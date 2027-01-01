import { defineConfig } from 'vite';

/** `npm run api` answers these. Without it only the invitation works. */
const api = process.env.API ?? 'http://localhost:8001';

export default defineConfig(({ mode }) => ({
  // `npm run build:demo` is for GitHub Pages: below the name of the repository, and without a server to set up a game.
  base: mode === 'demo' ? '/eulenpost/' : '/',
  // MIT and the font license ask for their text in every copy.
  build: { license: { fileName: 'licenses.txt' }, rolldownOptions: { input: ['index.html', 'demo.html', ...(mode === 'demo' ? [] : ['setup.html'])] } },
  server: {
    proxy: { '/api/': api, '/owl/': api },
    // Vite's own list, plus the database with the personal links and the tips. The server is open to the whole WLAN.
    fs: { deny: ['.env', '.env.*', '*.{crt,pem}', '**/.git/**', '**/api/var/**'] },
  },
}));
