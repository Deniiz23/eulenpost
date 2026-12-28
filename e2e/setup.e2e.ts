import { expect, open, PLAN, PLAYERS, send, test } from './app';

test('tips fix the questions of their evening', async ({ page, request }) => {
  const { questions } = PLAN.evenings[1]!;
  await send(request, 1, 'evenings/2/tips', Object.fromEntries(questions.map(({ id, options }) => [id, options[0]])));
  await open(page, 0, '2027-01-01T12:00');
  await page.goto('/setup');
  await expect(page.locator('#count')).toBeDisabled();
  await expect(page.locator('#evenings fieldset:disabled')).toHaveCount(1);
  const second = page.locator('#evenings details').nth(1);
  await second.locator('summary').click();
  await second.getByLabel('Beginn').fill('2027-01-02T20:00');
  await page.getByRole('button', { name: 'Änderungen speichern' }).click();
  await expect(page.locator('#links-title')).toBeFocused();
  const state = await request.get('/api/state', { headers: { Cookie: `key=${PLAYERS[1]}` } });
  expect((await state.json()).plan.evenings[1].start).toBe('2027-01-02T20:00');
});

test('a guess in the meantime costs only the questions of its evening', async ({ page, request }) => {
  await open(page, 0, '2027-01-01T12:00');
  await page.goto('/setup');
  await page.getByLabel('Anrede').fill('Liebe Person,');
  const second = page.locator('#evenings details').nth(1);
  await second.locator('summary').click();
  await second.getByLabel(/^Frage \d$/).first().fill('Etwas ganz anderes?');
  const { questions } = PLAN.evenings[1]!;
  await send(request, 1, 'evenings/2/tips', Object.fromEntries(questions.map(({ id, options }) => [id, options[0]])));
  const saveButton = page.getByRole('button', { name: 'Änderungen speichern' });
  await saveButton.click();
  await expect(page.getByRole('alert')).toHaveText('Für Abend 2 gibt es schon Tipps, seine Fragen stehen fest.');
  await expect(page.locator('#evenings fieldset:disabled')).toHaveCount(1);
  await expect(page.getByLabel('Anrede')).toHaveValue('Liebe Person,');
  await saveButton.click();
  await expect(page.locator('#links-title')).toBeFocused();
});

test('questions fixed in the meantime keep their language', async ({ page, request }) => {
  await open(page, 0, '2027-01-01T12:00');
  await page.goto('/setup');
  await expect(page.locator('#evenings details')).toHaveCount(7);
  const { questions } = PLAN.evenings[1]!;
  await send(request, 1, 'evenings/2/tips', Object.fromEntries(questions.map(({ id, options }) => [id, options[0]])));
  await page.getByRole('button', { name: 'English' }).click();
  await expect(page.locator('#evenings fieldset:disabled')).toHaveCount(1);
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.locator('#links-title')).toBeFocused();
  const { plan } = await (await request.get('/api/state', { headers: { Cookie: `key=${PLAYERS[1]}` } })).json();
  expect(plan.language).toBe('en');
  expect(plan.evenings[1].questions[0].text).toBe(questions[0]!.text);
  expect(plan.evenings[2].questions[0].text).not.toBe(PLAN.evenings[2]!.questions[0]!.text);
});

test.describe('a new game', () => {
  test.use({ players: null });

  test('sets up the game without touching a file', async ({ page, request }) => {
    await page.clock.setFixedTime(new Date('2027-01-02T12:00'));
    await page.goto('/setup');
    const [mine, theirs] = [page.getByRole('group', { name: 'Du' }), page.getByRole('group', { name: 'Dein Gast' })];
    await mine.getByLabel('Name').fill('Clara');
    await theirs.getByLabel('Name').fill('Moritz');
    await mine.getByText('Slytherin').click();
    // Taking the house of the other one swaps both.
    await theirs.getByText('Slytherin').click();
    await expect(mine.getByRole('radio', { name: 'Hufflepuff' })).toBeChecked();
    await page.getByLabel('Text').fill('Bald ist es so weit, {gast}.\nUns erwarten {abende}.');
    await expect(page.locator('#preview')).toHaveText('Hallo Moritz,Bald ist es so weit, Moritz.Uns erwarten sieben Abende.Clara');
    // Fewer evenings and back again keep a question of one's own.
    const sixth = page.locator('#evenings details').nth(5);
    await sixth.locator('summary').click();
    await sixth.getByLabel(/^Frage \d$/).first().fill('Wer holt die Kekse?');
    await page.getByLabel('Wie viele Abende?').selectOption('4');
    await page.getByLabel('Wie viele Abende?').selectOption('7');
    await expect(sixth.getByLabel(/^Frage \d$/).first()).toHaveValue('Wer holt die Kekse?');
    await page.getByLabel('Wie viele Abende?').selectOption('3');
    await expect(page.locator('#preview')).toContainText('drei Abende');

    const evenings = page.locator('#evenings details');
    await expect(evenings).toHaveCount(3);
    await page.getByLabel('Wie viele Abende?').selectOption('7');
    // The season has begun, so the evenings do not start on Christmas Day.
    await expect(evenings.first().locator('summary')).toContainText('11. Januar');
    await evenings.first().locator('summary').click();
    const start = evenings.first().getByLabel('Beginn');
    await start.fill('2027-01-01T20:00');
    expect(await start.evaluate((field: HTMLInputElement) => field.validity.rangeUnderflow)).toBe(true);
    await page.getByRole('button', { name: 'Ab Montag, 11. Januar neu planen' }).click();
    // Even on the day an episode comes out, a date of one's own stays.
    await evenings.first().locator('summary').click();
    await start.fill('2027-01-04T20:00');
    await page.getByLabel('Wie viele Abende?').selectOption('3');
    await page.getByLabel('Wie viele Abende?').selectOption('7');
    await expect(evenings.first().locator('summary')).toContainText('4. Januar');
    await evenings.first().locator('summary').click();
    await start.fill('2027-01-11T20:00');
    await expect(evenings.first().locator('summary')).toContainText('11. Januar');
    await expect(page.locator('#past')).toBeHidden();
    await page.getByLabel('Wie viele Abende?').selectOption('3');
    const first = evenings.first();
    await first.locator('summary').click();
    await first.getByLabel('Beginn').fill('2027-03-26T19:30');
    // The others move along, across the change to summer time.
    await expect(evenings.last().locator('summary')).toContainText('9. April');
    await first.getByRole('button', { name: 'Frage hinzufügen' }).click();
    await first.getByLabel(/^Frage \d$/).last().fill('Schläft {gast} ein?');
    await first.getByLabel('Antworten').last().fill('Ja\nJa');
    const saveButton = page.getByRole('button', { name: 'Spiel anlegen' });
    await saveButton.click();
    await expect(page.getByRole('alert')).toHaveText('Abend 1, Frage 5 hat zweimal dieselbe Antwort.');
    await first.getByLabel('Antworten').last().fill('Ja\nNein');
    await saveButton.click();
    const links = page.locator('#link-list dd');
    await expect(links).toHaveCount(2);

    expect((await request.get('/api/setup')).status()).toBe(403);
    await page.reload();
    await expect(mine.getByLabel('Name')).toHaveValue('Clara');
    await expect(theirs.getByRole('radio', { name: 'Slytherin' })).toBeChecked();
    await expect(evenings).toHaveCount(3);
    await first.locator('summary').click();
    await expect(first.getByLabel('Beginn')).toHaveValue('2027-03-26T19:30');
    await expect(first.getByLabel(/^Frage \d$/)).toHaveCount(5);

    await expect(links.last().getByRole('link')).toHaveCount(0);
    await page.goto((await links.last().textContent())!);
    await expect(page.locator('#start')).toBeEnabled({ timeout: 40_000 });
    await page.goto('/setup');
    await expect(page.locator('#lead')).toContainText('schon eingerichtet');
    await expect(page.locator('#setup')).toBeHidden();
  });

  test('changes the language of the page and of the invitation', async ({ page }) => {
    await page.clock.setFixedTime(new Date('2026-12-21T12:00'));
    await page.goto('/setup');
    await page.getByRole('group', { name: 'Du' }).getByLabel('Name').fill('Clara');
    await page.getByRole('group', { name: 'Dein Gast' }).getByLabel('Name').fill('Moritz');
    await page.getByLabel('Unterschrift').fill('Deine {ich}');
    await page.getByRole('button', { name: 'English' }).click();

    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Your invitation');
    await expect(page.locator('#preview')).toContainText('Dear Moritz,');
    await expect(page.locator('#preview')).toContainText('seven evenings, eight episodes');
    await expect(page.locator('#preview')).toContainText('Deine Clara');
    const first = page.locator('#evenings details').first();
    await first.locator('summary').click();
    await expect(first.getByLabel(/^Question \d$/).first()).toHaveValue('Who speaks the very first line of the series?');
    await page.getByLabel('Greeting').fill(' ');
    await page.getByRole('button', { name: 'Create the game' }).click();
    await expect(page.getByRole('alert')).toHaveText('The greeting needs 1 to 60 characters.');
    await page.getByLabel('Greeting').fill('Hello {guest},');
    await page.getByRole('button', { name: 'Create the game' }).click();
    const links = page.locator('#link-list dd');
    await expect(links).toHaveCount(2);

    // The guest reads it in the language of the game, whatever the browser prefers.
    await page.evaluate(() => localStorage.clear());
    await page.goto((await links.last().textContent())!);
    await expect(page.locator('#start')).toContainText('Tap to begin', { timeout: 40_000 });
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  });
});
