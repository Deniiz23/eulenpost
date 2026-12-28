import { answers, expect, fillIn, open, send, test } from './app';

test('an evening from the tips to the points', async ({ page, request }) => {
  await send(request, 0, 'acceptance', {});
  await open(page, 0, '2027-01-04T19:00:00+01:00');
  await expect(page.locator('#countdown')).toHaveText('Heute Abend');

  await page.locator('#tips-open').click();
  await fillIn(page, [0, 0, 1, 1]);
  await expect(page.locator('#tips-open')).toHaveText('Meine Tipps ansehen');

  await send(request, 1, 'evenings/2/tips', answers(2, 0));
  await page.reload();
  await page.locator('#tips-open').click();
  await page.getByRole('button', { name: 'Jetzt auflösen' }).click();
  await fillIn(page, [0, 0, 0, 0]);
  await expect(page.locator('.hourglass-points')).toHaveText(['20', '']);
});

test('the book keeps a sentence', async ({ page, request }) => {
  await send(request, 0, 'acceptance', {});
  await open(page, 0, '2027-01-04T23:00:00+01:00');
  await page.locator('#book-open').click();
  const sentence = page.getByRole('textbox', { name: 'Dein Satz zu diesem Abend' });
  // The book opens at its cover as long as it is empty.
  while (!(await sentence.isVisible())) await page.locator('#book .tip-actions button').last().click();
  await sentence.fill('Regen draußen, Tee für zwei.');
  await sentence.blur();
  await expect(page.getByText('Steht im Buch.')).toBeVisible();
});
