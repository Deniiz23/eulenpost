import { EVENINGS } from './evenings';
import type { House } from './houses';
import type { Plan } from './plan';
import { DEMO } from './storage';
import { fill, STORY } from './story';

const mostPoints = () => EVENINGS.reduce((sum, { questions, worth }) => sum + questions.length * worth, 0);

/** Chosen option by question id. */
export type Answers = Readonly<Record<string, string>>;

export interface EveningState {
  /** Both have sealed their tips. Nobody can change them any more, both see everything. */
  closed: boolean;
  submitted: readonly boolean[];
  tips: readonly (Answers | null)[];
  solution: Answers | null;
}

/** Lists hold one entry per player. Null means empty or still hidden from this player. See `Book::stateFor`. */
export interface BookState {
  evenings: readonly {
    /** Whether there is a sentence or a photo, even a sealed one. */
    written: readonly boolean[];
    sentences: readonly (string | null)[];
    /** Version of each photo, part of its URL. */
    photos: readonly (string | null)[];
    questions: readonly (string | null)[];
    answers: readonly (string | null)[];
  }[];
  wished: readonly boolean[];
  wishes: readonly (string | null)[];
}

/** What the server tells this player, see `Game::stateFor`. */
export interface GameState {
  me: number;
  names: readonly string[];
  houses: readonly House[];
  plan: Plan;
  accepted: boolean;
  points: readonly number[];
  evenings: readonly EveningState[];
  book: BookState;
}

/** `open`: my tips are missing. `waiting`: only the other player's are missing. `sealed`: only the solution is missing. The phase does not depend on the date. */
export type Phase = 'open' | 'waiting' | 'sealed' | 'solved';

export function phaseOf({ closed, solution, submitted }: EveningState, me: number): Phase {
  if (solution) return 'solved';
  if (closed) return 'sealed';
  return submitted[me] ? 'waiting' : 'open';
}

/** The player who has set up the game writes the texts, so `{ich}` is the first one. */
export const withNames = (text: string, [ich, gast]: readonly string[]) => fill(text, { ich: ich!, gast: gast! });

export const pointsFor = (tips: Answers | null | undefined, solution: Answers | null, worth = 10) =>
  solution && tips ? worth * Object.keys(solution).filter((question) => tips[question] === solution[question]).length : 0;

/** How high the gems stand in both halves of the hourglass, from 0 to 1. Even a few points are visible. */
export function gemLevels(points: number) {
  const share = Math.min(points / mostPoints(), 1);
  return { above: (1 - share) ** 0.6, below: share ** 0.5 };
}

/** The players in the lead, both for a tie. */
export const leaders = ({ points }: Pick<GameState, 'points'>) =>
  points.flatMap((own, player) => (own === Math.max(...points) ? [player] : []));

/** The last evening is solved, and so is every other one with tips. */
export const isFinished = ({ evenings }: Pick<GameState, 'evenings'>) =>
  Boolean(evenings.at(-1)?.solution) && evenings.every(({ solution, submitted }) => solution || !submitted.includes(true));

/** The evenings somebody has tipped but nobody has solved. */
export const pendingEvenings = ({ evenings }: Pick<GameState, 'evenings'>) =>
  evenings.flatMap(({ solution, submitted }, index) => (!solution && submitted.includes(true) ? [index] : []));

export const solvedEvenings = ({ evenings }: Pick<GameState, 'evenings'>) => evenings.flatMap(({ solution }, index) => (solution ? [index] : []));

/** What a solved evening brought each player. */
export const gainsOf = ({ evenings }: Pick<GameState, 'evenings'>, index: number) => {
  const { tips, solution } = evenings[index]!;
  return tips.map((own) => pointsFor(own, solution, EVENINGS[index]!.worth));
};

/**
 * The standings the award ceremony shows: after each evening before the last one,
 * then after each question of the last one.
 */
export const ceremonySteps = ({ evenings }: Pick<GameState, 'evenings'>) => {
  const last = evenings.length - 1;
  const { tips, solution } = evenings[last]!;
  let points = [0, 0];
  const add = (gains: readonly number[]) => (points = points.map((own, player) => own + gains[player]!));
  return [
    ...evenings.slice(0, last).map((_, index) => add(gainsOf({ evenings }, index))),
    ...EVENINGS[last]!.questions
      .filter(({ id }) => solution && id in solution)
      .map(({ id }) => add(tips.map((own) => pointsFor(own, { [id]: solution![id]! }, EVENINGS[last]!.worth)))),
  ];
};

/** `Moritz +30, Clara +40` */
export const formatGains = (state: Pick<GameState, 'names' | 'evenings'>, index: number) =>
  gainsOf(state, index)
    .map((points, player) => `${state.names[player]} +${points}`)
    .join(', ');

/** The first evening with a question from the other player that waits for my answer, or -1. */
export const askedEvening = ({ me, book }: Pick<GameState, 'me' | 'book'>) => book.evenings.findIndex(({ questions, answers }) => questions[1 - me] && !answers[me]);

/** `Claras`, `Moritz’` */
export const possessive = (name: string) => (/[sßxz]$/i.test(name) ? `${name}’` : `${name}s`);

const UNREACHABLE = `${STORY.unreachable} Versuch es gleich noch einmal.`;

/** Sends a request to the server. The message of a refusal can be shown to the player, `cause` holds the HTTP status. */
export async function request<Answer = GameState>(path: string, body?: unknown, patience = body instanceof Blob ? 60_000 : 8000): Promise<Answer> {
  if (DEMO !== null) return (await import('./demo-game')).answer(path, body) as Promise<Answer>;
  const response = await fetch(`/api/${path}`, {
    signal: AbortSignal.timeout(patience),
    ...(body !== undefined && {
      method: 'POST',
      headers: { 'Content-Type': body instanceof Blob ? 'image/jpeg' : 'application/json' },
      body: body instanceof Blob ? body : JSON.stringify(body),
    }),
  }).catch((cause: unknown) => {
    throw new Error(UNREACHABLE, { cause });
  });
  // A proxy in between answers with HTML.
  const answer = await response.json().catch(() => undefined);
  if (!response.ok || !answer) throw new Error(answer?.error ?? UNREACHABLE, { cause: response.status });
  return answer;
}
