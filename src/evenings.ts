import { DAY, type PlannedEvening, propose, type Question } from './plan';
import { inWords } from './story';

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

/** What a text may say about the evenings: `{abende}` and `{folgen}`. There are always at least two of both. */
export const totals = (evenings = EVENINGS) => ({
  abende: `${inWords(evenings.length)} Abende`,
  folgen: `${inWords(evenings.flatMap(({ episodes }) => episodes).length)} Folgen`,
});

const shortDay = new Intl.DateTimeFormat('de-DE', { weekday: 'short', day: 'numeric', month: 'long' });
const longDay = new Intl.DateTimeFormat('de-DE', { weekday: 'long', day: 'numeric', month: 'long' });
const numericDay = new Intl.DateTimeFormat('de-DE', { day: 'numeric', month: 'numeric' });
const clock = new Intl.DateTimeFormat('de-DE', { hour: 'numeric', minute: '2-digit' });

const dayOf = (date: Date) => Date.UTC(date.getFullYear(), date.getMonth(), date.getDate());
/** Counts calendar days, whatever the time of day. */
export const daysUntil = ({ start }: Evening, now: Date) => (dayOf(new Date(start)) - dayOf(now)) / DAY;

/**
 * The first evening that is not over, or -1 after the finale. Nobody knows when the two really watch:
 * a solved evening is over at once, a tipped one (`pending`) only when it is solved.
 */
export const nextEvening = (now: Date, evenings = EVENINGS, solved: readonly number[] = [], pending: readonly number[] = []) =>
  evenings.findIndex((evening, i) => !solved.includes(i) && (pending.includes(i) || daysUntil(evening, now) >= 0));

/** `20 Uhr` or `19:30 Uhr` */
export const formatTime = ({ start }: Evening) => `${clock.format(new Date(start)).replace(':00', '')} Uhr`;
export const formatShortDay = ({ start }: Evening) => shortDay.format(new Date(start));
export const formatLongDay = ({ start }: Evening) => longDay.format(new Date(start));
export const formatNumericDay = ({ start }: Evening) => numericDay.format(new Date(start));

/** `Folge 3`, `Folgen 1 und 2` or `Folgen 1 bis 4` */
export const formatEpisodes = ({ episodes }: Evening) =>
  episodes.length > 1 ? `Folgen ${episodes[0]} ${episodes.length > 2 ? 'bis' : 'und'} ${episodes.at(-1)}` : `Folge ${episodes[0]}`;

export function formatCountdown(evening: Evening, now: Date) {
  const days = daysUntil(evening, now);
  if (days < 0) return 'Schon gesehen';
  if (days === 0) return 'Heute Abend';
  if (days === 1) return 'Morgen Abend';
  return `In ${days} Tagen`;
}
