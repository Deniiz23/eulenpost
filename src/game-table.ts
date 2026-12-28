import { createBook, pageOf, wishPage } from './book';
import { type Ceremony, verdict } from './ceremony';
import { EVENINGS, totals } from './evenings';
import { askedEvening, ceremonySteps, formatGains, gainsOf, type GameState, gemLevels, isFinished, leaders, pendingEvenings, type Phase, phaseOf, possessive, request, solvedEvenings } from './game';
import { GLOWS, type House } from './houses';
import { query } from './query';
import { fill, inWords, STORY } from './story';
import { createTipSheet } from './tip-sheet';

/** Milliseconds between two requests for what the other player did. */
const REFRESH = 15_000;

const ACTIONS: Record<Phase, string> = {
  open: 'Tipps abgeben',
  waiting: 'Meine Tipps ansehen',
  sealed: 'Tipps auflösen',
  solved: 'Ergebnis ansehen',
};

interface TableEvents {
  onChange(): void;
  /** @param beforeAward the last evening, whose solution starts the ceremony */
  onOpen(beforeAward: boolean): void;
  /** A page of the book. */
  onTurn(): void;
  onSeal(): void;
  /** The page hands the sealed parchment over. */
  onBurn(sheet: DOMRect, seal: DOMRect): Promise<void>;
  onClose(): void;
  /** The last evening is solved, and this device can start the ceremony. */
  onAwaited(): void;
  /** The award ceremony. @returns once it is over or called off */
  onAward(ceremony: Ceremony): Promise<void>;
  /** The cup stands at its place on the page, for these winning houses. Without them it is gone. */
  onCup(cup: Element, houses?: readonly House[]): void;
}

/** What the page is made for, only once. After a change it has to load again. */
const table = ({ me, names, houses, plan }: GameState) => JSON.stringify([me, names, houses, plan]);

/** The game on the overview: two hourglasses with the points and the way to the tips. */
export function createGameTable(first: GameState, { onChange, onOpen, onTurn, onSeal, onBurn, onClose, onAwaited, onAward, onCup }: TableEvents) {
  const LAST = EVENINGS.length - 1;
  let state = first;
  let selected = 0;
  /** Names the player this page belongs to, the cookie may have changed since. */
  const send = async (path: string, body: unknown) => {
    const latest = await request(`${path}?player=${first.me}`, body);
    if (table(latest) === table(first)) return latest;
    location.reload();
    return new Promise<never>(() => {});
  };
  const page = query('#overview');
  const note = query('#tips-note');
  const openButton = query<HTMLButtonElement>('#tips-open');
  const bookButton = query<HTMLButtonElement>('#book-open');
  const againButton = query<HTMLButtonElement>('#ceremony-again');
  const heading = query('#countdown');
  const cup = query('#cup');
  const dialog = query<HTMLDialogElement>('#tips');
  const template = query<HTMLTemplateElement>('#hourglass');

  const glasses = state.houses.map((gems, player) => {
    page.style.setProperty(`--house-${player}`, GLOWS[gems]);
    const glass = (template.content.cloneNode(true) as DocumentFragment).querySelector('figure')!;
    // WebKit does not paint a mask that arrives after the first frame.
    const showStones = () => glass.style.setProperty('--stones', `url(/textures/hourglass-${gems}.webp)`);
    glass.querySelector('.gems-filling')!.addEventListener('load', showStones, { once: true });
    for (const image of glass.querySelectorAll<HTMLImageElement>('.gems-filling')) image.src = `/textures/hourglass-${gems}.webp`;
    for (const image of glass.querySelectorAll<HTMLImageElement>('.gems-heap')) image.src = `/textures/hourglass-${gems}-top.webp`;
    glass.querySelector('.hourglass-name')!.textContent = state.names[player]!;
    query('#scores')[player === 0 ? 'prepend' : 'append'](glass);
    return glass;
  });

  /** Until this device has shown the ceremony, nothing may tell how the last evening went. */
  const isVeiled = () => Boolean(state.evenings[LAST]!.solution) && !verdict.seen;
  /** The points this device may show. */
  const shownPoints = () => (isVeiled() ? ceremonySteps(state)[LAST - 1]! : state.points);

  const standing = () => {
    if (isFinished(state)) return '';
    if (selected === LAST) return ` ${STORY.cup.missing}`;
    const [first, tie] = leaders({ points: shownPoints() }).map((player) => state.names[player]!);
    return tie ? ' Insgesamt steht es unentschieden.' : ` Insgesamt führt ${first}.`;
  };

  const praise = () => {
    const [first, tie] = leaders(state);
    return tie === undefined ? fill(STORY.cup.winner, { name: state.names[first!]! }) : STORY.cup.tie;
  };
  const winningHouses = () => leaders(state).map((player) => state.houses[player]!);
  const wishers = () => leaders(state).filter((player) => state.book.wished[player]);

  const closing = () => {
    const [first, second] = wishers();
    if (second !== undefined) return STORY.cup.wishes;
    if (first !== undefined) return fill(STORY.cup.wish, { names: possessive(state.names[first]!) });
    return fill(STORY.cup.total, { points: state.points[0]! + state.points[1]!, ...totals() });
  };

  const notes = (phase: Phase) => {
    const other = state.names[1 - state.me]!;
    const evening = state.evenings[selected]!;
    const { length } = EVENINGS[selected]!.questions;
    const asks = `${inWords(length).replace(/^./, (letter) => letter.toUpperCase())} ${length > 1 ? 'Fragen' : 'Frage'}`;
    const isNew = !state.evenings.some(({ submitted }) => submitted[state.me]);
    const rules = selected === LAST ? 'Im Finale zählt jeder Treffer doppelt. ' : isNew ? `${asks} zum Abend, zehn Punkte je Treffer. ` : '';
    return {
      open: rules + (evening.submitted[1 - state.me] ? `${other} hat schon getippt.` : 'Geheim, bis beide versiegelt haben.'),
      waiting: `Versiegelt. Jetzt fehlt noch ${other}.`,
      sealed: 'Beide haben versiegelt. Nach der Folge löst ihr zusammen auf.',
      solved: selected !== LAST || !isFinished(state) ? `${selected === LAST && isVeiled() ? 'Aufgelöst' : formatGains(state, selected)}.${standing()}` : `${formatGains(state, selected)}.\n${closing()}`,
    }[phase];
  };

  const paint = (points: readonly number[]) =>
    glasses.forEach((glass, player) => {
      const { above, below } = gemLevels(points[player]!);
      glass.style.setProperty('--above', String(above));
      glass.style.setProperty('--below', String(below));
      // The zero of this typeface looks like a ring, so zero points stay empty.
      glass.querySelector('.hourglass-points')!.textContent = String(points[player] || '');
      glass.querySelector('.hourglass-unit')!.textContent = points[player] ? 'Punkte' : 'Keine Punkte';
    });

  /** Where the book opens, and what calls for it. */
  const bookmark = () => {
    const asked = askedEvening(state);
    if (asked !== -1) return { label: `${state.names[1 - state.me]} fragt dich etwas`, page: pageOf(asked) };
    if (selected === LAST && isFinished(state) && wishers().length) return { label: STORY.book.wish, page: wishPage() };
    return { label: 'Unser Buch', page: pageOf(selected) };
  };

  /** The ceremony while it runs. It paints the hourglasses and the heading itself. */
  let award: AbortController | undefined;
  /** This device has shown the winner, and the cup stands on the page. */
  let isGiven = false;
  /** The solution that decides the game has just been sealed on this device. */
  let justSolved = false;
  let title = '';
  const hold = async () => {
    award?.abort();
    const { signal } = (award = new AbortController());
    isGiven = false;
    page.dataset.ceremony = 'soon';
    title = heading.textContent ?? '';
    render();
    await onAward({
      cup,
      steps: ceremonySteps(state),
      houses: winningHouses(),
      rivals: state.houses,
      winner: praise(),
      wish: bookmark().page === wishPage() ? bookButton : undefined,
      paint,
      say(text) {
        title = text;
        heading.textContent = text;
      },
      reveal() {
        verdict.see();
        isGiven = true;
        // The last candle has burnt down too.
        onChange();
      },
      signal,
    }).catch(console.warn);
    // Another evening was chosen in the meantime.
    if (signal.aborted) return;
    delete page.dataset.ceremony;
    award = undefined;
    verdict.see();
    isGiven = true;
    render();
  };

  const callOff = () => {
    award?.abort();
    award = undefined;
    isGiven = false;
    delete page.dataset.ceremony;
  };

  const render = () => {
    if (!state.evenings[LAST]!.solution) verdict.forget();
    const isOver = selected === LAST && isFinished(state);
    if (!isOver) {
      callOff();
    } else if (!award && verdict.seen) {
      isGiven = true;
    } else if (!award && justSolved) {
      justSolved = false;
      void hold();
      return;
    }
    const isCounting = award !== undefined && !isGiven;
    // The overview has just written its own heading.
    if (isCounting && heading.textContent !== title) heading.textContent = title;
    if (!isCounting) paint(shownPoints());
    const phase = phaseOf(state.evenings[selected]!, state.me);
    const waits = isOver && !isGiven;
    if (waits && !award) onAwaited();
    const calls = isOver && isGiven && bookmark().page === wishPage();
    openButton.textContent = waits ? 'Zur Siegerehrung' : ACTIONS[phase];
    openButton.disabled = waits && award !== undefined;
    // The sheet would show the solution before the ceremony can.
    openButton.hidden = selected === LAST && isVeiled() && !isOver;
    bookButton.textContent = bookmark().label;
    // The book tells who won.
    bookButton.hidden = isVeiled() && isFinished(state);
    // After the award the wish comes first.
    openButton.classList.toggle('quiet-first', !calls);
    bookButton.classList.toggle('quiet-first', calls);
    againButton.hidden = !(isOver && isGiven);
    // Setting the same text again would make screen readers repeat it.
    const text = waits ? (award ? STORY.ceremony.soon : STORY.cup.ready) : notes(phase);
    if (note.textContent !== text) note.textContent = text;
    // Once it is given, the cup keeps its place, whatever evening the page shows.
    const stands = isFinished(state) && !isVeiled();
    cup.hidden = !isOver && !stands;
    cup.classList.toggle('is-coming', !isGiven && (isOver || !stands));
    if (isOver && isGiven) page.dataset.houses = leaders(state).join(' ');
    else delete page.dataset.houses;
    if (isOver && !isCounting) {
      heading.textContent = isGiven ? praise() : STORY.cup.open;
    }
    // While the ceremony runs, it leads the scene.
    if (!award) onCup(cup, stands ? winningHouses() : undefined);
  };

  const sheet = createTipSheet(async (kind, evening, answers) => {
    state = await send(`evenings/${evening + 1}/${kind}`, answers);
    justSolved = kind === 'solution' && isFinished(state) && isVeiled();
    // The page steps back behind the burning parchment, or it would show up once more before the owl comes.
    if (justSolved && selected === LAST) page.dataset.ceremony = 'soon';
    onSeal();
    if (!dialog.open) onChange();
  }, onBurn);
  againButton.addEventListener('click', hold);
  openButton.addEventListener('click', () => {
    if (selected === LAST && isFinished(state) && !isGiven) return void hold();
    onOpen(selected === LAST && phaseOf(state.evenings[LAST]!, state.me) === 'sealed');
    sheet.open(selected, state);
  });

  const bookDialog = query<HTMLDialogElement>('#book');
  const book = createBook(
    state,
    async (path, body) => {
      state = await send(path, body);
      // The other device has solved the last evening, and the open book would tell who won.
      if (isVeiled() && isFinished(state)) bookDialog.close();
      // The cup must not arrive behind the open book.
      if (!bookDialog.open) onChange();
      return state;
    },
    onTurn,
  );
  // Deferred, because `onChange` needs the finished game table, which the caller assigns only after this function returns.
  window.setTimeout(book.handIn);
  bookDialog.addEventListener('close', () => {
    onChange();
    void refresh();
  });
  bookButton.addEventListener('click', () => {
    onTurn();
    book.open(bookmark().page, state);
  });

  const refresh = async () => {
    const isBusy = () => document.querySelector('dialog[open]');
    if (document.hidden || page.hidden || isBusy()) return;
    book.handIn();
    const before = state;
    try {
      const latest = await request('state');
      if (table(latest) !== table(first)) return location.reload();
      // Saving was faster, or the sheet is in use.
      if (state !== before || isBusy()) return;
      // Nothing new: rendering again would make screen readers repeat the page.
      if (JSON.stringify(latest) === JSON.stringify(state)) return;
      state = latest;
      onChange();
    } catch (error) {
      console.warn(error);
    }
  };
  window.setInterval(refresh, REFRESH);
  document.addEventListener('visibilitychange', refresh);
  // Updates only after the dialog has closed, so the falling gems are visible.
  dialog.addEventListener('close', () => {
    onClose();
    onChange();
    void refresh();
  });

  page.classList.add('has-game');
  query('#scores').hidden = false;
  note.hidden = false;
  openButton.hidden = false;
  bookButton.hidden = false;

  return {
    // Until the ceremony the last candle keeps burning.
    pending: () => (isVeiled() ? [...pendingEvenings(state), LAST] : pendingEvenings(state)),
    solved: () => solvedEvenings(state).filter((evening) => evening !== LAST || !isVeiled()),
    /** The overview is out of sight. */
    leave() {
      callOff();
      onCup(cup);
    },
    winners: (index: number) => leaders({ points: gainsOf(state, index) }),
    select(index: number) {
      selected = index;
      render();
    },
  };
}
