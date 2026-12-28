import type { Page } from '@playwright/test';
import { colourOf, expect, fillIn, open, playUntilFinale, story, test } from './app';

const NIGHT = '2027-02-08T22:30:00+01:00';
const solve = async (page: Page, choices: readonly number[]) => {
  await page.locator('#tips-open').click();
  await page.getByRole('button', { name: 'Jetzt auflösen' }).click();
  await fillIn(page, choices);
};
const heading = (page: Page) => page.locator('#countdown');
const overview = (page: Page) => page.locator('#overview');
/** Fails if still pictures have replaced the 3D scene. They play the same ceremony, so the other checks would still pass. */
const expectScene = (page: Page) => expect(page.locator('body')).not.toHaveClass(/is-still/);
const WINNER = story.cup.winner.replace('{name}', 'Clara');

test.beforeEach(async ({ request, page }) => {
  await playUntilFinale(request);
  // Counts how often the roar of the dragon is played, recognised by its length of 2.7 seconds.
  await page.addInitScript(() => {
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...times) {
      if (this.buffer && !this.loop && Math.abs(this.buffer.duration - 2.7) < 0.1) document.documentElement.dataset.roars = `${Number(document.documentElement.dataset.roars ?? 0) + 1}`;
      start.apply(this, times);
    };
  });
});

test('the whole ceremony, from the flight to the wish', async ({ page }) => {
  await open(page, 0, NIGHT);
  await expect(page.locator('body')).toHaveClass(/has-stage/);
  await page.locator('#sound').click();
  await solve(page, [0, 0, 0, 0]);
  await expect(overview(page)).toHaveAttribute('data-ceremony', 'flight', { timeout: 45_000 });
  await expect(overview(page)).toHaveAttribute('data-ceremony', 'hall', { timeout: 45_000 });
  await expect(heading(page)).not.toHaveText(WINNER);
  await expect(overview(page)).toHaveAttribute('data-ceremony', 'feast', { timeout: 45_000 });
  await expect(heading(page)).toHaveText(WINNER);
  await expect(page.locator('html')).toHaveAttribute('data-roars', '2');
  await expect(page.locator('#ceremony-again')).toBeVisible({ timeout: 45_000 });
  await expect(page.locator('.hourglass-points')).toHaveText(['210', '130']);
  await expectScene(page);
  // The stone around the plinth is candlelit. It would be black if its texture had not reached the GPU.
  const [red, green, blue] = await colourOf(page, { x: 0, y: 385, width: 393, height: 145 });
  expect(red).toBeGreaterThan(25);
  expect(red).toBeGreaterThan(green! * 1.2);
  expect(green).toBeGreaterThan(blue!);
});

test('a tap skips it, and a tie has two winners', async ({ page }) => {
  await open(page, 1, NIGHT);
  await solve(page, [0, 0, 1, 1]);
  await expect(overview(page)).toHaveAttribute('data-ceremony', 'flight', { timeout: 45_000 });
  await expectScene(page);
  // The app ignores a tap in the first second, it could be the second half of a double tap.
  await page.waitForTimeout(1200);
  await page.locator('#skip').click();
  await expect(heading(page)).toHaveText(story.cup.tie);
  await expect(page.locator('.hourglass-points')).toHaveText(['170', '170']);
});

test('a reload during the ceremony reveals nothing, and it can be started again', async ({ page }) => {
  await open(page, 0, NIGHT);
  await solve(page, [0, 0, 0, 0]);
  await expect(overview(page)).toHaveAttribute('data-ceremony', 'flight', { timeout: 45_000 });
  await page.reload();
  await expect(heading(page)).toHaveText(story.cup.open);
  await expect(page.locator('.hourglass-points')).toHaveText(['130', '130']);
  await expect(page.locator('#book-open')).toBeHidden();
  await expect(overview(page)).not.toHaveAttribute('data-houses');
  await page.getByRole('button', { name: 'Zur Siegerehrung' }).click();
  await expect(overview(page)).toHaveAttribute('data-ceremony', 'flight', { timeout: 45_000 });
  await expectScene(page);
});

test.describe('still pictures replace the scene', () => {
  test.afterEach(async ({ page }) => {
    await expect(heading(page)).toHaveText(WINNER, { timeout: 60_000 });
    await expect(page.locator('body')).toHaveClass(/is-still/);
    await expect(page.locator('#ceremony-again')).toBeVisible({ timeout: 20_000 });
  });

  test('if the hall does not load', async ({ page }) => {
    await page.route('**/hall.glb', (route) => route.abort());
    await open(page, 0, NIGHT);
    await solve(page, [0, 0, 0, 0]);
  });

  test('if the WebGL context is lost during the flight', async ({ page }) => {
    await open(page, 0, NIGHT);
    await solve(page, [0, 0, 0, 0]);
    await expect(overview(page)).toHaveAttribute('data-ceremony', 'flight', { timeout: 45_000 });
    await page.locator('#stage').evaluate((stage: HTMLCanvasElement) => stage.getContext('webgl2')!.getExtension('WEBGL_lose_context')!.loseContext());
  });

  test('without WebGL', async ({ page }) => {
    await page.addInitScript(() => (HTMLCanvasElement.prototype.getContext = () => null));
    await open(page, 0, NIGHT);
    await solve(page, [0, 0, 0, 0]);
  });

  test('for people who want less motion', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await open(page, 0, NIGHT);
    await solve(page, [0, 0, 0, 0]);
  });
});
