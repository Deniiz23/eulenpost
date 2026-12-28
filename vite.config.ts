import { defineConfig } from 'vite';
import story from './config/story.json' with { type: 'json' };

/** `npm run api` answers these. Without it only the invitation works. */
const api = process.env.API ?? 'http://localhost:8001';

const escaped: Record<string, string> = { '&': '&amp;', '<': '&lt;', '"': '&quot;' };
/** `{{cup.name}}` in the page is a text from the story. */
const tell = (page: string) =>
  page.replace(/\{\{([\w.]+)\}\}/g, (_, path: string) => {
    const text = path.split('.').reduce<unknown>((part, key) => (part as Record<string, unknown> | undefined)?.[key], story);
    if (typeof text !== 'string') throw new Error(`config/story.json has no text ${path}.`);
    return text.replace(/[&<"]/g, (letter) => escaped[letter]!);
  });

export default defineConfig({
  plugins: [{ name: 'story', transformIndexHtml: tell }],
  // MIT and the font license ask for their text in every copy.
  build: { license: { fileName: 'licenses.txt' }, rolldownOptions: { input: ['index.html', 'einrichten.html', 'demo.html'] } },
  server: {
    proxy: { '/api/': api, '/ich/': api },
    // Vite's own list, plus the database with the personal links and the tips. The server is open to the whole WLAN.
    fs: { deny: ['.env', '.env.*', '*.{crt,pem}', '**/.git/**', '**/api/var/**'] },
  },
});
