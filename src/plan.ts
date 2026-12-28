import defaults from '../config/evenings.json' with { type: 'json' };
import story from '../config/story.json' with { type: 'json' };

export const DAY = 24 * 60 * 60 * 1000;
export const WEEK = 7 * DAY;
/** As `getUTCDay` counts. The episodes come out on Mondays too. */
const MONDAY = 1;
/** Days the guest has at least to read the invitation. */
const NOTICE = 3;

/** As on the server, see `Setup.php`. */
export const LIMITS = { evenings: [2, 8], episodes: [1, 4], questions: [1, 6], options: [2, 6] } as const;

export interface Question {
  id: string;
  text: string;
  /** `{ich}` and `{gast}` stand for the names of the players. */
  options: readonly string[];
}

export interface PlannedEvening {
  /** The time on the clock at home, without a time zone: `2027-01-08T20:00`. */
  start: string;
  episodes: number;
  questions: readonly Question[];
}

export interface Letter {
  greeting: string;
  /** Every line is a paragraph. */
  text: string;
  signature: string;
}

/** What the page `/einrichten` can change. The server keeps it. */
export interface Plan {
  letter: Letter;
  evenings: readonly PlannedEvening[];
}

/** Moves a time on the clock. Counted in UTC, so that a change to summer time does not move the hour. */
export const move = (start: string, by: number) => new Date(Date.parse(`${start}Z`) + by).toISOString().slice(0, 16);

/** Eight episodes in seven evenings: the first evenings get the extra ones. */
export const spread = (episodes: number, evenings: number) =>
  Array.from({ length: evenings }, (_, i) => Math.min(LIMITS.episodes[1], Math.max(1, Math.floor(episodes / evenings) + (i < episodes % evenings ? 1 : 0))));

/** An evening that does not come after the one before moves to a week after it. */
export const follow = (starts: readonly string[]) =>
  starts.reduce<string[]>((all, start) => {
    const before = all.at(-1);
    return [...all, before && start <= before ? move(before, WEEK) : start];
  }, []);

/**
 * Every evening is the day its last episode comes out, or as soon after the others as it can be.
 * @param first the earliest day for the first one
 */
const starts = (episodes: readonly number[], first = '', time = defaults.time) => {
  let seen = 0;
  const days = episodes.map((amount) => defaults.releases[(seen += amount) - 1] ?? '');
  if (first > days[0]!) days[0] = first;
  return follow(days.map((day) => day && `${day}T${time}`));
};

const timeOf = ([first]: readonly PlannedEvening[]) => first!.start.slice(11) || undefined;

/** The day of the evening, or nothing if it only waits for its episodes to come out. */
export const chosenDay = ({ start, episodes }: PlannedEvening) => {
  const day = start.slice(0, 10);
  return day === defaults.releases[episodes - 1] ? '' : day;
};

/**
 * More or fewer evenings, with new dates. The finale keeps its questions.
 * @param first the earliest day for the first evening
 * @param spare questions for each new evening
 */
export function resize(evenings: readonly PlannedEvening[], count: number, first = chosenDay(evenings[0]!), spare: readonly (readonly Question[])[] = defaults.questions): PlannedEvening[] {
  const last = evenings.length - 1;
  const episodes = spread(evenings.reduce((sum, evening) => sum + evening.episodes, 0), count);
  const dates = starts(episodes, first, timeOf(evenings));
  return episodes.map((amount, i) => ({
    start: dates[i]!,
    episodes: amount,
    questions: i === count - 1 ? evenings[last]!.questions : i < last ? evenings[i]!.questions : spare[i]!,
  }));
}

/** The same evenings from the next Monday that leaves enough notice. */
export function restart(evenings: readonly PlannedEvening[], now: Date): PlannedEvening[] {
  const first = new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate() + NOTICE));
  first.setUTCDate(first.getUTCDate() + ((MONDAY - first.getUTCDay() + 7) % 7));
  const dates = starts(evenings.map(({ episodes }) => episodes), first.toISOString().slice(0, 10), timeOf(evenings));
  return evenings.map((evening, i) => ({ ...evening, start: dates[i]! }));
}

/** The plan from `config/`: every episode on the evening it comes out. Once all are out, the evenings begin anew from today. */
export function propose(now: Date): Plan {
  const { greeting, paragraphs, signature } = story.letter;
  const episodes = spread(defaults.releases.length, defaults.evenings);
  const dates = starts(episodes);
  const evenings = episodes.map((amount, i) => ({
    start: dates[i]!,
    episodes: amount,
    questions: i === episodes.length - 1 ? defaults.finale : defaults.questions[i]!,
  }));
  return {
    letter: { greeting, text: paragraphs.join('\n'), signature },
    evenings: new Date(dates.at(-1)!) < now ? restart(evenings, now) : evenings,
  };
}
