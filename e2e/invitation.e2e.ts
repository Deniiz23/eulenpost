import { expect, open, PLAYERS, test } from './app';

test('the owl brings the letter, and the answer opens the overview', async ({ page, request }) => {
  await open(page, 1, '2026-12-24T18:00');
  await page.locator('#start').click();
  await page.locator('#open').click({ timeout: 40_000 });
  await expect(page.locator('#letter')).toHaveClass(/is-visible/);
  // Fails if still pictures have replaced the 3D scene, because they bring the letter too.
  await expect(page.locator('body')).not.toHaveClass(/is-still/);
  await expect(page.locator('#greeting')).toHaveText('Hallo Moritz,');
  await expect(page.locator('#paragraphs')).toContainText('sieben Abende, acht Folgen');
  await expect(page.locator('#signature')).toHaveText('Clara');
  await page.locator('#turn').click({ timeout: 40_000 });
  await expect(page.locator('#plan li')).toHaveCount(7);
  await expect(page.locator('.stroke')).toHaveCount(0);
  await page.locator('#accept').click({ timeout: 40_000 });
  await expect(page.locator('#overview')).toBeVisible({ timeout: 20_000 });
  await expect(page.locator('#countdown')).toHaveText('Morgen Abend');

  const state = await request.get('/api/state', { headers: { Cookie: `key=${PLAYERS[1]}` } });
  expect((await state.json()).accepted).toBe(true);
  await page.reload();
  await expect(page.locator('#overview')).toBeVisible();
  await expect(page.locator('#start')).toBeHidden();

  // The same phone with the link of the other player must not accept for them.
  await page.goto(`/owl/${PLAYERS[0]}`);
  await page.waitForLoadState('networkidle');
  const other = await request.get('/api/state', { headers: { Cookie: `key=${PLAYERS[0]}` } });
  expect((await other.json()).accepted).toBe(false);
});

test('the letter crosses out the evenings behind us', async ({ page }) => {
  await open(page, 1, '2027-01-05T12:00');
  await page.locator('#start').click();
  await page.locator('#open').click({ timeout: 40_000 });
  await page.locator('#turn').click({ timeout: 40_000 });
  await expect(page.locator('#plan li').filter({ hasText: 'vorbei' })).toHaveCount(2);
  await expect(page.locator('.stroke').last()).toBeVisible({ timeout: 20_000 });
});

test('a letter opened before the server answers is corrected', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  let isAway = true;
  await page.route('**/api/state', (route) => (isAway ? route.abort() : route.continue()));
  await open(page, 1, '2026-12-24T18:00');
  await page.locator('#start').click({ timeout: 40_000 });
  await page.locator('#open').click();
  await expect(page.locator('#greeting')).toHaveText('Hallo du,');
  isAway = false;
  await expect(page.locator('#greeting')).toHaveText('Hallo Moritz,');
  await expect(page.locator('#letter-page')).toHaveClass(/is-written/);
});

test('without a personal link there is only the invitation', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('#start')).toBeEnabled({ timeout: 40_000 });
  await expect(page.locator('#overview')).toBeHidden();
});

test.describe('in a browser with another language', () => {
  test.use({ locale: 'en-GB' });

  test('a late server does not take the owl away', async ({ page }) => {
    let calls = 0;
    // The first answer gets lost, the next attempt follows seconds later.
    await page.route('**/api/state', (route) => (calls++ ? route.continue() : route.abort()));
    await open(page, 1, '2026-12-21T12:00');
    await page.locator('#start').click({ timeout: 40_000 });
    await expect.poll(() => page.evaluate(() => localStorage.getItem('language'))).toBe('de');
    await expect(page.locator('#start')).toBeHidden();
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('lang', 'de');
  });
});
