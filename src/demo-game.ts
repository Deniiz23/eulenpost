import demo from '../config/demo.json';
import { number } from './evenings';
import { type Answers, type GameState, isFinished, leaders, pointsFor } from './game';
import type { House } from './houses';
import { DAY, move, type Plan, propose, WEEK } from './plan';
import { query } from './query';
import { DEMO, storage } from './storage';
import { TEXT } from './text';

/** Whoever watches the demo is the guest. The host is made up, and always tips first. */
const [HOST, ME] = [0, 1];
const KEY = 'demo-game';

interface Scene {
  /** Evenings that are over, all but the last one at most. The next one is today. */
  solved: number;
  /** Days until the next evening, if it is not today. */
  notice?: number;
  accepted?: boolean;
  /** The guest has sealed the tips for the next evening too. */
  sealed?: boolean;
  /** The button that is pressed at the beginning. */
  opens?: string;
}

const SCENES: Record<string, Scene> = {
  invitation: { solved: 0, notice: 4, accepted: false },
  candles: { solved: 3 },
  tips: { solved: 3, opens: '#tips-open' },
  book: { solved: 3, opens: '#book-open' },
  finale: { solved: Infinity, sealed: true, opens: '#tips-open' },
};
const sceneOf = (name: string | null) => SCENES[name ?? ''] ?? SCENES.invitation!;

type Pair<Entry> = (Entry | null)[];
/** Everything the server keeps in its database. Pairs hold one entry per player. */
interface Saved {
  accepted: boolean;
  plan: Plan;
  evenings: { tips: Pair<Answers>; solution: Answers | null; sentences: Pair<string>; photos: Pair<string>; questions: Pair<string>; answers: Pair<string> }[];
  wishes: Pair<string>;
}

export function begin(name: string | null, now: Date): Saved {
  const { notice = 0, accepted = true, sealed = false, ...scene } = sceneOf(name);
  const { evenings, ...rest } = propose(now);
  const solved = Math.min(scene.solved, evenings.length - 1);
  const today = new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())).toISOString().slice(0, 11);
  const planned = evenings.map((evening, i) => ({ ...evening, start: move(today + evening.start.slice(11), (i - solved) * WEEK + notice * DAY) }));
  return {
    accepted,
    plan: { ...rest, evenings: planned },
    evenings: planned.map(({ questions }, i) => {
      const hits = demo.hits[i % demo.hits.length]!;
      const { sentences, question, answer: reply } = TEXT.demo.evenings[i % TEXT.demo.evenings.length]!;
      const [isOver, isKnown] = [i < solved, i <= solved];
      const choose = (isHit: (question: number) => boolean) =>
        Object.fromEntries(questions.map(({ id, options }, j) => [id, options[(i + j + (isHit(j) ? 0 : 1)) % options.length]!]));
      return {
        // One knows the first answers and the other one the last, so the finale is open.
        tips: [choose((j) => j < hits[HOST]!), isOver || (isKnown && sealed) ? choose((j) => j >= questions.length - hits[ME]!) : null],
        solution: isOver ? choose(() => true) : null,
        sentences: isOver ? [...sentences] : [null, null],
        photos: [isOver && i + 1 === demo.photo.evening ? demo.photo.src : null, null],
        questions: [isKnown ? question : null, null],
        answers: [null, isOver ? reply : null],
      };
    }),
    wishes: [TEXT.demo.wishes[HOST]!, sealed ? TEXT.demo.wishes[ME]! : null],
  };
}

/** What the guest may see, as in `Game.php` and `Book.php`. */
export function tell({ accepted, plan, evenings: saved, wishes }: Saved): GameState {
  const evenings = saved.map(({ tips, solution }) => {
    const closed = !tips.includes(null);
    return { closed, solution, submitted: tips.map((own) => own !== null), tips: tips.map((own, player) => (closed || player === ME ? own : null)) };
  });
  const numbered = number(plan.evenings);
  const points = [HOST, ME].map((player) => saved.reduce((sum, { tips, solution }, i) => sum + pointsFor(tips[player], solution, numbered[i]!.worth), 0));
  const winners = isFinished({ evenings }) ? leaders({ points }) : [];
  const visible = (entries: Pair<string>) => entries.map((entry, player) => (player === ME || winners.length ? entry : null));
  return {
    me: ME,
    names: demo.names,
    houses: demo.houses as House[],
    plan,
    accepted,
    points,
    evenings,
    book: {
      evenings: saved.map(({ sentences, photos, questions, answers }) => ({
        written: sentences.map((sentence, player) => Boolean(sentence ?? photos[player])),
        sentences: visible(sentences),
        photos: visible(photos),
        questions,
        answers,
      })),
      wished: wishes.map((wish) => wish !== null),
      wishes: wishes.map((wish, player) => (player === ME || winners.includes(player) ? wish : null)),
    },
  };
}

const readPhoto = (photo: Blob) =>
  new Promise<string>((done, fail) => {
    const reader = new FileReader();
    reader.addEventListener('load', () => done(reader.result as string));
    reader.addEventListener('error', () => fail(reader.error));
    reader.readAsDataURL(photo);
  });

/** Enters what the guest sends into `saved`. The paths are those of the server. */
export async function enter(saved: Saved, path: string, body: unknown) {
  const [, evening, kind] = /^(?:evenings\/(\d+)\/)?(\w+)/.exec(path)!;
  const text = () => (body as { text: string }).text.trim() || null;
  if (kind === 'acceptance') saved.accepted = true;
  if (kind === 'wish') saved.wishes[ME] = text();
  if (!evening) return;
  const page = saved.evenings[Number(evening) - 1]!;
  if (kind === 'tips') page.tips[ME] = body as Answers;
  if (kind === 'solution') page.solution = body as Answers;
  if (kind === 'sentence') page.sentences[ME] = text();
  if (kind === 'answer') page.answers[ME] = text();
  if (kind === 'photo') page.photos[ME] = (body as Blob).size ? await readPhoto(body as Blob) : null;
  if (kind === 'question') {
    page.questions[ME] = text();
    page.answers[HOST] = text() && TEXT.demo.reply;
  }
}

let game: Saved | undefined;

/** Takes the place of the server. The page may load again in the middle of a scene. */
export async function answer(path: string, body?: unknown): Promise<GameState> {
  const kept = storage.get(KEY);
  game ??= kept ? (JSON.parse(kept) as Saved) : begin(DEMO, new Date());
  if (body !== undefined) await enter(game, path, body);
  storage.set(KEY, JSON.stringify(game));
  return structuredClone(tell(game));
}

/** Goes straight to what the scene is about. */
export const openScene = () => {
  const { opens } = sceneOf(DEMO);
  if (opens) query(opens).click();
};
