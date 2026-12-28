import { expect, open, PLAYERS, test } from './app';

test('the owl brings the letter, and the answer opens the overview', async ({ page, request }) => {
  await open(page, 1, '2026-12-24T18:00:00+01:00');
  await page.locator('#start').click();
  await page.locator('#open').click({ timeout: 40_000 });
  await expect(page.locator('#letter')).toHaveClass(/is-visible/);
  // Fails if still pictures have replaced the 3D scene, because they bring the letter too.
  await expect(page.locator('body')).not.toHaveClass(/is-still/);
  await page.locator('#turn').click({ timeout: 40_000 });
  await expect(page.locator('#plan li')).toHaveCount(7);
  await page.locator('#accept').click({ timeout: 40_000 });
  await expect(page.locator('#overview')).toBeVisible({ timeout: 20_000 });
  await expect(page.locator('#countdown')).toHaveText('Morgen Abend');

  const state = await request.get('/api/state', { headers: { Cookie: `schluessel=${PLAYERS[1]}` } });
  expect((await state.json()).accepted).toBe(true);
  await page.reload();
  await expect(page.locator('#overview')).toBeVisible();
  await expect(page.locator('#start')).toBeHidden();

  // The same phone with the link of the other player must not accept for them.
  await page.goto(`/ich/${PLAYERS[0]}`);
  await page.waitForLoadState('networkidle');
  const other = await request.get('/api/state', { headers: { Cookie: `schluessel=${PLAYERS[0]}` } });
  expect((await other.json()).accepted).toBe(false);
});

test('without a personal link there is only the invitation', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('#start')).toBeEnabled({ timeout: 40_000 });
  await expect(page.locator('#overview')).toBeHidden();
});
