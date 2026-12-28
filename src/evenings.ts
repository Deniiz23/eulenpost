import evenings from '../config/evenings.json';

const ZONE = 'Europe/Berlin';
const DAY = 24 * 60 * 60 * 1000;

export interface Question {
  id: string;
  text: string;
  /** `{0}` and `{1}` stand for the names of the players. */
  options: readonly string[];
}

export interface Evening {
  start: string;
  episodes: readonly number[];
  /** Points for every hit, unless they are the usual ten. */
  worth?: number;
  questions: readonly Question[];
}

/** To move an evening or change its questions, edit `config/evenings.json`. */
export const EVENINGS: readonly Evening[] = evenings;

const isoDay = new Intl.DateTimeFormat('sv-SE', { timeZone: ZONE });
const shortDay = new Intl.DateTimeFormat('de-DE', { timeZone: ZONE, weekday: 'short', day: 'numeric', month: 'long' });
const longDay = new Intl.DateTimeFormat('de-DE', { timeZone: ZONE, weekday: 'long', day: 'numeric', month: 'long' });
const numericDay = new Intl.DateTimeFormat('de-DE', { timeZone: ZONE, day: 'numeric', month: 'numeric' });
const clock = new Intl.DateTimeFormat('de-DE', { timeZone: ZONE, hour: 'numeric', minute: '2-digit' });

/** Counts calendar days in Berlin, whatever the time of day. */
export const daysUntil = ({ start }: Evening, now: Date) =>
  Math.round((Date.parse(isoDay.format(new Date(start))) - Date.parse(isoDay.format(now))) / DAY);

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

export const formatEpisodes = ({ episodes }: Evening) =>
  episodes.length > 1 ? `Folgen ${episodes.join(' und ')}` : `Folge ${episodes[0]}`;

export function formatCountdown(evening: Evening, now: Date) {
  const days = daysUntil(evening, now);
  if (days < 0) return 'Schon gesehen';
  if (days === 0) return 'Heute Abend';
  if (days === 1) return 'Morgen Abend';
  return `In ${days} Tagen`;
}
