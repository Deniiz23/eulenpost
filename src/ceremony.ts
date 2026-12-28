import type { createNightSounds } from './audio/night-sounds';
import { element } from './element';
import { query } from './query';
import { CALM, CEREMONY, ceremonyAt, DOORS_TAKE, WAVE } from './scene/finale';
import type { Stage } from './scene/stage';
import { STORY } from './story';

const KEY = 'ceremony-seen';
let seenNow = false;

/** Whether this device has shown who wins. Until then nothing on the page may give it away. */
export const verdict = {
  get seen() {
    if (seenNow) return true;
    try {
      return localStorage.getItem(KEY) !== null;
    } catch {
      return false;
    }
  },
  see() {
    seenNow = true;
    try {
      localStorage.setItem(KEY, new Date().toISOString());
    } catch (error) {
      console.warn(error);
    }
  },
  /** The last evening is open again, after a test for example. */
  forget() {
    seenNow = false;
    try {
      localStorage.removeItem(KEY);
    } catch (error) {
      console.warn(error);
    }
  },
};

/** What `game-table.ts` passes to the award ceremony. */
export interface Ceremony {
  /** The place the page keeps for the cup. */
  cup: Element;
  /** The standing after each evening before the last one, then after each question of the last one. */
  steps: readonly (readonly number[])[];
  /** The winning players, both after a tie. */
  houses: readonly number[];
  /** The heading that names them. */
  winner: string;
  /** Where the light of the wish flies at the end. Without it no light leaves the cup. */
  wish?: Element;
  /** Shows a standing in the hourglasses. */
  paint(points: readonly number[]): void;
  /** Changes the heading. */
  say(text: string): void;
  /** From now on the page may tell who won. */
  reveal(): void;
  /** Calls everything off, for example when another evening is chosen. */
  signal: AbortSignal;
}

/** Longest step at once, so a tab that was hidden goes on where it stopped. */
const MAX_STEP = 0.1;
/** What a finished ceremony leaves in the scene: the hall behind the page, in the colours of the winner. */
export const AFTERWARDS = { seconds: 1000, ...ceremonyAt(1000, 0, 0) };

/**
 * The award ceremony: we follow an owl of light over the lake into the great hall. There the evenings are counted
 * once more, the candles go out, and the flame in the cup decides. A tap skips to the end. Times in `scene/finale.ts`.
 * @param calm without the flight, and the evenings are counted at once: for people who want less motion, and for pictures instead of the scene
 * @param stage with the hall ready
 * @returns once it is over or called off
 */
export function holdCeremony(
  { cup, steps, houses, winner, wish, paint, say, reveal, signal }: Ceremony,
  stage: Stage,
  sounds: ReturnType<typeof createNightSounds> | undefined,
  calm: boolean,
) {
  const page = query('#overview');
  const heading = query('#countdown');
  const skip = query<HTMLButtonElement>('#skip');
  const candles = [...page.querySelectorAll('.candle')];
  const plan = calm ? CALM : CEREMONY;
  const evenings = candles.length - 1;
  const at = (seconds: number) => ceremonyAt(seconds, evenings, steps.length - evenings, plan);
  const place = () => cup.getBoundingClientRect();

  return new Promise<void>((done) => {
    let seconds = 0;
    let last = performance.now();
    let frame = 0;
    /** After a skip everything happens at once, and in silence. */
    let hurried = false;
    const voice = () => (hurried ? undefined : sounds);
    let light: HTMLElement | undefined;

    const title = (text: string) => {
      say(text);
      heading.animate({ opacity: [0, 1] }, 900);
    };

    const advance = (before: number, now: number) => {
      const passed = (moment: number) => before < moment && now >= moment;
      const [was, is] = [at(before), at(now)];
      if (is.steps !== was.steps) {
        paint(steps[is.steps - 1]!);
        candles.forEach((candle, i) => candle.classList.toggle('is-counted', i < is.steps));
        voice()?.count(is.steps - 1, is.steps > evenings);
      }
      if (passed(plan.owl) && !calm) voice()?.award(plan.arrive - plan.owl);
      if (passed(plan.doors) && !calm) voice()?.doors(DOORS_TAKE);
      if (passed(plan.arrive)) {
        page.dataset.ceremony = 'hall';
        title(STORY.ceremony.evenings);
      }
      if (passed(plan.breath)) {
        page.dataset.ceremony = 'breath';
        title(STORY.ceremony.finale);
        voice()?.snuff(WAVE);
      }
      if (passed(plan.breath + WAVE)) voice()?.heartbeat();
      if (passed(plan.reveal)) {
        page.dataset.ceremony = 'feast';
        for (const candle of candles) candle.classList.add('is-counted');
        reveal();
        title(winner);
        voice()?.cheer();
        if (stage.bangs.length) voice()?.fireworks(stage.bangs);
      }
      page.classList.toggle('has-dragon', stage.bangs.length > 0 && now >= plan.dragon && now < plan.burst);
      if (passed(plan.home)) page.dataset.ceremony = 'home';
      if (passed(plan.wish) && wish) {
        voice()?.wish();
        page.classList.add('has-call');
        const [from, to] = [place(), wish.getBoundingClientRect()];
        if (!hurried && !calm) {
          light = element('span', 'wish-light');
          page.append(light);
          const centre = ({ x, y, width, height }: DOMRect) => `${x + width / 2}px ${y + height / 2}px`;
          light.animate({ translate: [centre(from), centre(to)], opacity: [0, 1, 1, 0], scale: [0.4, 1, 1, 2.4] }, { duration: (plan.end - plan.wish) * 1000, easing: 'ease-in-out', fill: 'both' });
        }
      }
      stage.celebrate({ place, houses, seconds: now, ...is });
    };

    const end = () => {
      cancelAnimationFrame(frame);
      signal.removeEventListener('abort', end);
      skip.removeEventListener('click', hurry);
      const focused = document.activeElement === skip;
      skip.hidden = true;
      light?.remove();
      delete page.dataset.ceremony;
      page.classList.remove('has-dragon');
      // During the flight the heading is hidden and cannot take the focus. It becomes visible one frame after its fade-in starts.
      if (focused) requestAnimationFrame(() => requestAnimationFrame(() => document.activeElement === document.body && heading.focus({ preventScroll: true })));
      for (const candle of candles) candle.classList.remove('is-counted');
      done();
    };
    const hurry = () => {
      // Ignores the second half of a double tap on the button that started the ceremony.
      if (seconds < 1) return;
      hurried = true;
      sounds?.hush();
      stage.hideLetter();
      advance(seconds, plan.end);
      end();
    };
    const tick = (now: number) => {
      const before = seconds;
      seconds += Math.min((now - last) / 1000, MAX_STEP);
      last = now;
      advance(before, seconds);
      if (seconds >= plan.end) end();
      else frame = requestAnimationFrame(tick);
    };

    page.classList.remove('has-call');
    page.dataset.ceremony = 'flight';
    skip.hidden = false;
    skip.focus({ preventScroll: true });
    skip.addEventListener('click', hurry);
    signal.addEventListener('abort', end);
    paint([0, 0]);
    sounds?.dim(plan.reveal);
    frame = requestAnimationFrame(tick);
  });
}
