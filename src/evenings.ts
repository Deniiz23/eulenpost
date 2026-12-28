import { DAY, type PlannedEvening, propose, type Question } from './plan';
import { fill, inWords, LOCALE, TEXT } from './text';

export interface Evening {
  start: string;
  episodes: readonly number[];
  /** Points for every hit. */
  worth: number;
  questions: readonly Question[];
}

/** Numbers the episodes one after the other. The last evening is the finale and counts twice, as in `Evening.php`. */
export const number = (planned: readonly PlannedEvening[]): Evening[] => {
  let seen = 0;
  return planned.map(({ start, episodes, questions }, i) => ({
    start,
    episodes: Array.from({ length: episodes }, () => (seen += 1)),
    worth: i === planned.length - 1 ? 20 : 10,
    questions,
  }));
};

/** The evenings of the plan. Until the server has sent it, and without a server, they are the proposal from today on. */
export let EVENINGS: readonly Evening[] = number(propose(new Date()).evenings);
export const arrange = (planned: readonly PlannedEvening[]) => {
  EVENINGS = number(planned);
};

/** What a text may say about the evenings, with the German names of the placeholders too. There are always at least two of both. */
export const totals = (planned = EVENINGS) => {
  const evenings = fill(TEXT.evening.evenings, { count: inWords(planned.length) });
  const episodes = fill(TEXT.evening.episodes, { count: inWords(planned.flatMap(({ episodes }) => episodes).length) });
  return { evenings, abende: evenings, episodes, folgen: episodes };
};

const shortDay = new Intl.DateTimeFormat(LOCALE, { weekday: 'short', day: 'numeric', month: 'long' });
const longDay = new Intl.DateTimeFormat(LOCALE, { weekday: 'long', day: 'numeric', month: 'long' });
const numericDay = new Intl.DateTimeFormat(LOCALE, { day: 'numeric', month: 'numeric' });
const clock = new Intl.DateTimeFormat(LOCALE, { hour: 'numeric', minute: '2-digit' });

const dayOf = (date: Date) => Date.UTC(date.getFullYear(), date.getMonth(), date.getDate());
/** Counts calendar days, whatever the time of day. */
export const daysUntil = ({ start }: Evening, now: Date) => (dayOf(new Date(start)) - dayOf(now)) / DAY;

/**
 * The first evening that is not over, or -1 after the finale. Nobody knows when the two really watch:
 * a solved evening is over at once, a tipped one (`pending`) only when it is solved.
 */
export const nextEvening = (now: Date, evenings = EVENINGS, solved: readonly number[] = [], pending: readonly number[] = []) =>
  evenings.findIndex((evening, i) => !solved.includes(i) && (pending.includes(i) || daysUntil(evening, now) >= 0));

export const formatTime = ({ start }: Evening) => fill(TEXT.evening.time, { time: clock.format(new Date(start)) });
export const formatShortDay = ({ start }: Evening) => shortDay.format(new Date(start));
export const formatLongDay = ({ start }: Evening) => longDay.format(new Date(start));
export const formatNumericDay = ({ start }: Evening) => numericDay.format(new Date(start));

/** `Episode 3`, `Episodes 1 and 2` or `Episodes 1 to 4` */
export const formatEpisodes = ({ episodes }: Evening) =>
  fill(TEXT.evening[episodes.length > 2 ? 'more' : episodes.length > 1 ? 'two' : 'one'], { first: episodes[0]!, last: episodes.at(-1)! });

export function formatCountdown(evening: Evening, now: Date) {
  const days = daysUntil(evening, now);
  const { seen, today, tomorrow, later } = TEXT.evening;
  if (days < 0) return seen;
  if (days === 0) return today;
  if (days === 1) return tomorrow;
  return fill(later, { days });
}
