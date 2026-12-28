const clamp = (value: number, low: number, high: number) => Math.min(Math.max(value, low), high);
const smooth = (value: number, from: number, to: number) => {
  const t = clamp((value - from) / (to - from), 0, 1);
  return t * t * (3 - 2 * t);
};

/** Seconds into the award ceremony at which its parts begin. */
export interface Plan {
  /** The owl of light appears and flies ahead. */
  owl: number;
  /** We follow it across the lake. */
  flight: number;
  /** The doors of the hall begin to open. */
  doors: number;
  /** We have come to rest before the cup. */
  arrive: number;
  /** The first evening is counted. */
  count: number;
  /** From one evening to the next. */
  each: number;
  /** The candles go out, from the doors to the cup. */
  breath: number;
  /** The first question of the last evening is counted. */
  ask: number;
  /** From one question to the next. */
  askEach: number;
  /** The reveal: the flame leaps up in the colour of the winner. */
  reveal: number;
  /** A dragon of fire rises from the cup. It needs the place of the heading. */
  dragon: number;
  /** It has burst into sparks. */
  burst: number;
  /** The page comes back. */
  home: number;
  wish: number;
  end: number;
}

export const CEREMONY: Plan = { owl: 0.8, flight: 2, doors: 20.1, arrive: 32, count: 32.5, each: 0.8, breath: 37.6, ask: 40.6, askEach: 1.1, reveal: 45.2, dragon: 49.6, burst: 56.8, home: 59.6, wish: 60.2, end: 62 };
/** For people who want less motion: a picture of the hall, and the evenings are counted at once. */
export const CALM: Plan = { owl: 0, flight: 0, doors: 0, arrive: 0.8, count: 1.4, each: 0, breath: 2.2, ask: 4.8, askEach: 0, reveal: 5.8, dragon: 5.8, burst: 5.8, home: 8, wish: 8.5, end: 9.5 };

/** Seconds the doors take to open. */
export const DOORS_TAKE = 3.4;
/** Seconds the candles need to go out, one after the other. */
export const WAVE = 2.4;

/**
 * One moment of the ceremony. Past its end it describes what stays.
 * @param evenings how many are counted before the last one
 * @param questions of the last evening
 */
export function ceremonyAt(seconds: number, evenings: number, questions: number, plan = CEREMONY) {
  // Many of them have to hurry, or the next part would begin before the last one is counted.
  const each = Math.min(plan.each, (plan.breath - plan.count) / evenings);
  const askEach = Math.min(plan.askEach, (plan.reveal - plan.ask) / questions);
  const counted = seconds < plan.count ? 0 : each ? Math.min(evenings, 1 + Math.floor((seconds - plan.count) / each)) : evenings;
  const asked = seconds < plan.ask ? 0 : seconds >= plan.reveal || !askEach ? questions : Math.min(questions, 1 + Math.floor((seconds - plan.ask) / askEach));
  return {
    /** Standings that have been shown: first the evenings, then the questions. */
    steps: counted + asked,
    /** How far the wave that puts out the candles has come, from the doors (0) to the cup (1). */
    out: seconds >= plan.reveal ? 0 : clamp((seconds - plan.breath) / WAVE, 0, 1),
    /** How much the flame in the cup wavers between the houses. It grows with every question. */
    waver: seconds >= plan.reveal ? 0 : smooth(seconds, plan.breath + WAVE, plan.ask) * (0.4 + (0.6 * asked) / Math.max(questions, 1)),
    /** Seconds since the reveal, negative before. */
    since: seconds - plan.reveal,
  };
}
