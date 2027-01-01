import { expect, test, TEXT } from './app';

test.use({ players: null });

test('the demo plays without the server and leaves the device alone', async ({ page }) => {
  await page.route('**/api/**', (route) => route.abort());
  const calls: string[] = [];
  page.on('request', (request) => new URL(request.url()).pathname.startsWith('/api/') && calls.push(request.url()));
  const missing: string[] = [];
  // The repository has no music of its own, then the waltz plays.
  page.on('response', (response) => response.status() >= 400 && !response.url().endsWith('/audio/title.mp3') && missing.push(response.url()));
  await page.goto('demo');
  const app = page.frameLocator('#app');
  const scene = (name: string) => page.getByRole('navigation').getByRole('link', { name });
  const fillIn = async (choice: number) => {
    for (const step of [1, 2, 3, 4]) {
      await expect(app.locator('.tip-step')).toHaveText(`${step} von 4`);
      await app.locator('.option').nth(choice).click();
    }
    await app.locator('#tips .accept').click();
    await expect(app.locator('#tips')).toBeHidden({ timeout: 20_000 });
  };
  await expect(app.locator('#start')).toBeEnabled({ timeout: 40_000 });
  await expect(scene('Einladung')).toHaveAttribute('aria-current', 'true');

  await scene('Kerzen').click();
  await expect(app.locator('#countdown')).toHaveText('Heute Abend');
  await expect(app.locator('.hourglass-points')).toHaveText(['60', '60']);

  await scene('Tippspiel').click();
  await fillIn(0);
  await expect(app.locator('#tips-open')).toHaveText('Tipps auflösen');
  await page.reload();
  await app.getByRole('button', { name: 'Schließen' }).click();
  await expect(app.locator('#tips-open')).toHaveText('Tipps auflösen');
  // What happened in a scene is gone when it starts again.
  await scene('Tippspiel').click();
  await expect(app.locator('.tip-step')).toHaveText('1 von 4');

  await scene('Buch').click();
  await expect(app.locator('#book')).toContainText('Clara fragt dich');
  await app.getByRole('textbox', { name: /^Deine Geheimfrage/ }).fill('Tee oder Kakao?');
  await app.getByRole('button', { name: 'Weiter' }).click();
  await app.locator('#book-parchment').getByRole('button', { name: 'Zurück' }).click();
  await expect(app.locator('#book')).toContainText('Clara antwortet');

  await scene('Finale').click();
  await app.getByRole('button', { name: 'Jetzt auflösen' }).click();
  await fillIn(0);
  await expect(app.locator('#overview')).toHaveAttribute('data-ceremony', 'flight', { timeout: 45_000 });
  await expect(app.locator('body')).not.toHaveClass(/is-still/);
  await page.waitForTimeout(1200);
  await app.locator('#skip').click();
  await expect(app.locator('#countdown')).toHaveText(new RegExp(TEXT.cup.name));

  await page.goBack();
  await expect(scene('Buch')).toHaveAttribute('aria-current', 'true');
  await expect(app.locator('#book')).toBeVisible();
  expect(calls).toEqual([]);
  expect(missing).toEqual([]);
  expect(await page.evaluate(() => localStorage.length)).toBe(0);
});

test.describe('for a browser in another language', () => {
  test.use({ locale: 'fr-FR' });

  test('the demo is in English and can change to German', async ({ page }) => {
    await page.goto('demo#candles');
    const app = page.frameLocator('#app');
    await expect(app.locator('#countdown')).toHaveText('Tonight', { timeout: 40_000 });
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    await page.getByRole('button', { name: 'Deutsch' }).click();
    await expect(app.locator('#countdown')).toHaveText('Heute Abend', { timeout: 40_000 });
    await expect(page.getByRole('link', { name: 'Kerzen' })).toHaveAttribute('aria-current', 'true');
  });
});
