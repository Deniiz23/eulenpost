import { element } from './element';
import { daysUntil, type Evening, EVENINGS, formatCountdown, formatEpisodes, formatLongDay, formatNumericDay, formatTime, nextEvening, totals } from './evenings';
import { query } from './query';
import { fill, TEXT } from './text';

/** What the overview needs from the game, if there is one. */
interface Game {
  select(index: number): void;
  /** The evenings somebody has tipped but nobody has solved. */
  pending(): readonly number[];
  solved(): readonly number[];
  /** The overview is out of sight. */
  leave(): void;
  /** The players who got the most out of a solved evening. */
  winners(index: number): readonly number[];
}

/** The page after the invitation: one floating candle for every evening. The game may join later. */
export function createOverview(game: () => Game | undefined) {
  const page = query('#overview');
  const countdown = query('#countdown');
  const episodes = query('#episodes');
  const day = query('#day');
  const template = query<HTMLTemplateElement>('#candle');

  /** Setting the same text again would make screen readers repeat it. */
  const say = (line: Element, text: string) => {
    if (line.textContent !== text) line.textContent = text;
  };

  /** Until the page has shown one of these evenings. */
  let selected: number | undefined;
  const show = (index: number) => {
    selected = index;
    const evening = EVENINGS[index]!;
    // Nobody knows when the two really watch, so a tipped evening waits until it is solved.
    const waits = game()?.pending().includes(index) && daysUntil(evening, new Date()) < 0;
    const seen = game()?.solved().includes(index);
    say(countdown, seen ? TEXT.evening.seen : waits ? TEXT.evening.open : formatCountdown(evening, new Date()));
    say(episodes, index === EVENINGS.length - 1 ? fill(TEXT.evening.finale, { episodes: formatEpisodes(evening) }) : formatEpisodes(evening));
    say(day, `${formatLongDay(evening)}, ${formatTime(evening)}`.replaceAll(' ', '\xa0').replaceAll(',\xa0', ', '));
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
    game()?.select(index);
  };

  const createCandle = (evening: Evening, i: number) => {
    const button = (template.content.cloneNode(true) as DocumentFragment).querySelector('button')!;
    button.style.setProperty('--index', String(i));
    button.querySelector('.candle-day')!.textContent = formatNumericDay(evening);
    button.setAttribute('aria-label', `${formatLongDay(evening)}, ${formatEpisodes(evening)}`);
    button.addEventListener('click', () => show(i));
    return button;
  };
  let buttons: HTMLButtonElement[] = [];
  /** One candle for each evening. */
  const arrange = () => {
    buttons = EVENINGS.map(createCandle);
    const candles = query('#candles');
    candles.setAttribute('aria-label', fill(TEXT.evening.all, totals()));
    candles.replaceChildren(...buttons.map((button) => element('li', '', button)));
    selected = undefined;
  };
  arrange();

  /** @returns the evening that comes next */
  const drawCandles = () => {
    const solved = game()?.solved() ?? [];
    const next = nextEvening(new Date(), EVENINGS, solved, game()?.pending());
    const over = next === -1 ? EVENINGS.length : next;
    buttons.forEach((button, i) => {
      const isOver = i < over || solved.includes(i);
      button.classList.toggle('is-over', isOver);
      if (solved.includes(i)) button.dataset.house = game()!.winners(i).join(' ');
      else delete button.dataset.house;
      button.querySelector('img')!.src = `${import.meta.env.BASE_URL}textures/${isOver ? 'candle-stub' : 'candle'}.webp`;
      button.classList.toggle('is-next', i === over);
    });
    return Math.min(over, EVENINGS.length - 1);
  };
  // The page may stay open for days, so it selects the next evening again, unless a dialog is open.
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && !page.hidden && !document.querySelector('dialog[open]')) show(drawCandles());
  });

  return {
    /** The evenings have changed. */
    arrange,
    /** The candles light up one after the other, times in seconds. */
    light({ wait, each }: { wait: number; each: number }) {
      buttons.forEach((button, i) => button.style.setProperty('--lit', `${wait + i * each}s`));
      page.classList.add('is-lighting');
    },
    show() {
      page.classList.remove('is-lighting');
      show(drawCandles());
      page.hidden = false;
      countdown.focus({ preventScroll: true });
    },
    /** Redraws after a change in the game and keeps the selected evening. */
    refresh() {
      // A late response must not show the hall behind the invitation. `show` redraws everything anyway.
      if (page.hidden) return;
      const next = drawCandles();
      show(selected ?? next);
    },
    hide() {
      page.hidden = true;
      game()?.leave();
    },
  };
}
