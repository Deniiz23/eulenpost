import { rmSync } from 'node:fs';
import { type APIRequestContext, expect, type Page, test as base } from '@playwright/test';
import story from '../config/story.json' with { type: 'json' };
import { propose } from '../src/plan';

/** The keys of both players. Every test gets new ones. */
export let PLAYERS: readonly string[] = [];
type Player = 0 | 1;
/** Seven evenings: 25 December 2026, then every Monday from 4 January to 8 February 2027. */
export const PLAN = propose(new Date('2026-12-21T12:00'));

/** WebKit has no option to mute a page, so everything connected to the speakers goes through a gain of zero. */
const mute = () => {
  const connect = AudioNode.prototype.connect as (this: AudioNode, to: AudioNode | AudioParam, ...rest: number[]) => AudioNode;
  const silences = new WeakMap<AudioNode, GainNode>();
  AudioNode.prototype.connect = function (this: AudioNode, to: AudioNode | AudioParam, ...rest: number[]) {
    if (!(to instanceof AudioDestinationNode)) return connect.call(this, to, ...rest);
    let silence = silences.get(to);
    if (!silence) {
      silence = new GainNode(to.context, { gain: 0 });
      connect.call(silence, to);
      silences.set(to, silence);
    }
    connect.call(this, silence, ...rest);
    return to;
  } as typeof AudioNode.prototype.connect;
};

/** Every test starts with an empty game and fails on an uncaught error of the page. `players` null leaves the game without its setup. */
export const test = base.extend<{ players: readonly { name: string; house: string }[] | null }>({
  players: [[{ name: 'Clara', house: 'rubies' }, { name: 'Moritz', house: 'ambers' }], { option: true }],
  page: async ({ page, players, playwright, baseURL }, use) => {
    rmSync(`${import.meta.dirname}/.data/game.sqlite`, { force: true });
    if (players) {
      // Of its own, so that its cookie does not sign in the test.
      const stranger = await playwright.request.newContext({ baseURL });
      PLAYERS = (await (await stranger.post('/api/setup', { data: { players, plan: PLAN } })).json()).players.map(({ key }: { key: string }) => key);
      await stranger.dispose();
    }
    await page.addInitScript(mute);
    const errors: Error[] = [];
    page.on('pageerror', (error) => errors.push(error));
    await use(page);
    expect(errors).toEqual([]);
  },
});
export { expect, story };

export const send = async (request: APIRequestContext, player: Player, path: string, data: unknown) => {
  const answer = await request.post(`/api/${path}`, { data, headers: { Cookie: `schluessel=${PLAYERS[player]}` } });
  expect(answer.ok(), await answer.text()).toBe(true);
  return answer.json();
};

/** The first option for the first `hits` questions, the second option for the rest. */
export const answers = (evening: number, hits: number) => Object.fromEntries(PLAN.evenings[evening - 1]!.questions.map(({ id, options }, i) => [id, options[i < hits ? 0 : 1]!]));

/** Both have accepted. Six evenings are solved, 130 points each, and the tips for the last one are sealed. */
export const playUntilFinale = async (request: APIRequestContext) => {
  for (const player of [0, 1] as const) await send(request, player, 'acceptance', {});
  for (const [i, hits] of [[3, 1], [1, 3], [2, 2], [4, 2], [2, 4], [1, 1]].entries()) {
    for (const player of [0, 1] as const) await send(request, player, `evenings/${i + 1}/tips`, answers(i + 1, hits[player]!));
    await send(request, 0, `evenings/${i + 1}/solution`, answers(i + 1, 4));
  }
  await send(request, 0, 'evenings/7/tips', answers(7, 4));
  await send(request, 1, 'evenings/7/tips', answers(7, 0));
};

/** The average of red, green and blue on a part of the screen, from 0 to 255. */
export const colourOf = async (page: Page, clip: { x: number; y: number; width: number; height: number }) => {
  const picture = (await page.screenshot({ clip })).toString('base64');
  return page.evaluate(async (data) => {
    const image = new Image();
    image.src = `data:image/png;base64,${data}`;
    await image.decode();
    const canvas = document.createElement('canvas');
    [canvas.width, canvas.height] = [image.width, image.height];
    const context = canvas.getContext('2d')!;
    context.drawImage(image, 0, 0);
    const { data: bytes } = context.getImageData(0, 0, image.width, image.height);
    return [0, 1, 2].map((channel) => bytes.filter((_, i) => i % 4 === channel).reduce((sum, value) => sum + value / (bytes.length / 4), 0));
  }, picture);
};

/** Opens the app at a fixed date. Only `Date` is fixed, animations keep running. */
export const open = async (page: Page, player: Player, date: string) => {
  await page.clock.setFixedTime(new Date(date));
  await page.goto(`/ich/${PLAYERS[player]}`);
};

/** Chooses an option for each question, then seals the page. */
export const fillIn = async (page: Page, choices: readonly number[]) => {
  for (const [i, choice] of choices.entries()) {
    await expect(page.locator('.tip-step')).toHaveText(`${i + 1} von ${choices.length}`);
    await page.locator('.option').nth(choice).click();
  }
  await page.locator('#tips .accept').click();
  await expect(page.locator('#tips')).toBeHidden({ timeout: 20_000 });
};
