import '@fontsource/im-fell-english/latin-400-italic.css';
import '@fontsource/im-fell-english/latin-400.css';
import '@fontsource/la-belle-aurore/latin-400.css';
import './styles.css';
import { acceptance } from './acceptance';
import { createNightSounds } from './audio/night-sounds';
import { burnPage } from './burning';
import { AFTERWARDS, holdCeremony } from './ceremony';
import { element } from './element';
import { arrange, daysUntil, EVENINGS, formatEpisodes, formatShortDay, formatTime, totals } from './evenings';
import { request } from './game';
import { createGameTable } from './game-table';
import { createWriting, type Quill } from './handwriting';
import { createOverview } from './overview';
import { type Letter, propose } from './plan';
import { query } from './query';
import type { Award, Stage, StageEvents } from './scene/stage';
import { createStill } from './scene/still';
import { DEMO } from './storage';
import { fill, named, remember, speak, TEXT, translatePage } from './text';

/** Milliseconds the invitation waits for the server of the game. */
const PATIENCE = 2500;
/** Milliseconds until the next try, if the server did not answer. */
const RETRY = 5000;
/** Seconds in sight until pictures take the place of a hall that does not load. */
const HALL_PATIENCE = 40;
/** Seconds from the first look at the overview to the first candle, and from one to the next. */
const CANDLES = { wait: 0.7, each: 0.24 };

/** What the stroke through an evening behind us sounds like. The stylesheet draws it as long. */
const STROKE = { letters: 12, seconds: 0.55 };

// The public demo has no server, so there is nothing else to see.
if (import.meta.env.MODE === 'demo' && DEMO === null) location.replace('demo');

translatePage();

const startButton = query<HTMLButtonElement>('#start');
const startLabel = query('#start-label');
const openButton = query<HTMLButtonElement>('#open');
const replayButton = query<HTMLButtonElement>('#replay');
const dialog = query<HTMLDialogElement>('#letter');
const parchment = query('#parchment');
const letterPage = query('#letter-page');
const schedulePage = query('#schedule-page');
const turnButton = query<HTMLButtonElement>('#turn');
const acceptButton = query<HTMLButtonElement>('#accept');
const againButton = query<HTMLButtonElement>('#again');
const homeButton = query<HTMLButtonElement>('#home');
const soundButton = query<HTMLButtonElement>('#sound');
const status = query('#status');
/** Screen readers ignore the page behind an open dialog, so the letter has its own status line. */
const letterStatus = query('#letter-status');
const lessMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** The ceremony in the scene, called off if the scene cannot go on. */
let flight: AbortController | undefined;
let sounds: ReturnType<typeof createNightSounds> | undefined;
const startSounds = () => {
  try {
    sounds ??= createNightSounds();
    sounds.start().catch(console.warn);
    soundButton.setAttribute('aria-pressed', 'true');
  } catch (error) {
    // Without sound everything else still works.
    console.warn(error);
  }
};

const quill: Quill = {
  write: (letters, seconds) => sounds?.write(letters, seconds),
  lift: () => sounds?.lift(),
};
/** Who writes to whom, and what. Until the server knows, the owl writes the proposal to anybody. */
let names: readonly string[] = [TEXT.unnamed.me, TEXT.unnamed.guest];
let words: Letter = propose(new Date()).letter;

/** Puts the letter on its first page and the evenings on the second. The ones behind us will be crossed out. */
const compose = () => {
  const tell = (text: string) => fill(text, { ...named(names), ...totals() });
  const paragraphs = words.text.split(/\s*\n\s*/).map((text) => [element('p'), tell(text)] as const);
  query('#paragraphs').replaceChildren(...paragraphs.map(([paragraph]) => paragraph));
  const evenings = EVENINGS.map((evening, i) => {
    const [day, episodes] = [element('span'), element('span')];
    const isOver = game?.solved().includes(i) || (!game?.pending().includes(i) && daysUntil(evening, new Date()) < 0);
    const item = element('li', '', day, episodes, ...(isOver ? [element('span', 'visually-hidden', TEXT.letter.over), element('span', 'stroke')] : []));
    return { item, lines: [[day, formatShortDay(evening)], [episodes, formatEpisodes(evening)]] as const };
  });
  query('#plan').replaceChildren(...evenings.map(({ item }) => item));
  const strokes = schedulePage.querySelectorAll<HTMLElement>('.stroke');
  strokes.forEach((stroke, i) => stroke.style.setProperty('--index', String(i)));
  const times = [...new Set(EVENINGS.map(formatTime))];
  return {
    letter: createWriting(letterPage, [[query('#greeting'), tell(words.greeting)], ...paragraphs, [query('#signature'), tell(words.signature)]], quill),
    schedule: createWriting(
      schedulePage,
      [
        [query('#schedule-title'), tell(TEXT.evening.all)],
        ...evenings.flatMap(({ lines }) => lines),
        [query('#schedule-hint'), times.length > 1 ? TEXT.letter.differs : fill(TEXT.letter.always, { time: times[0]! })],
      ],
      quill,
      60,
    ),
  };
};

let pages: ReturnType<typeof compose> | undefined;
schedulePage.addEventListener('animationstart', ({ animationName }) => animationName === 'strike' && quill.write(STROKE.letters, STROKE.seconds));

const events: StageEvents = {
  onWingbeat: (strength) => sounds?.wingbeat(strength),
  onArrival: () => {
    sounds?.hoot();
    status.textContent = TEXT.scene.arrival;
    openButton.hidden = false;
    openButton.focus();
  },
  onSealBreaks: () => sounds?.crack(),
  onSheetAppears: () => sounds?.rustle(),
  onHallFails: () => flight?.abort(),
};

const loadStage = async (): Promise<Stage> => {
  if (!lessMotion) {
    try {
      const { createStage } = await import('./scene/stage');
      return await createStage(query<HTMLCanvasElement>('#stage'), events);
    } catch (error) {
      console.warn('Showing pictures instead of the 3D scene.', error);
    }
  }
  return createStill(events);
};

/** The scene, once it has loaded. The game may start before. */
let backdrop: Stage | undefined;
/** What the scene shows of the award, also for a scene that loads later. */
let award: Award | undefined;
let game: ReturnType<typeof createGameTable> | undefined;

/** Pictures of the hall, while the scene has none. */
let pictures: Stage | undefined;
const putAwayPictures = () => {
  if (!pictures) return;
  pictures.celebrate();
  pictures = undefined;
  document.body.classList.remove('is-still');
};
/**
 * Waits for the hall, which fails on a lost connection or a phone with too little memory.
 * @param isWanted whether the page still asks for it by then
 * @returns the scene with the hall ready, or pictures of it
 */
const enterHall = async (isWanted: () => boolean) => {
  const stage = await stageLoads;
  let patience = 0;
  const isReady = await new Promise<void>((done, fail) => {
    stage.prepare().then(done, fail);
    let seconds = 0;
    // Nothing loads while the page is out of sight.
    patience = window.setInterval(() => {
      if (!document.hidden && (seconds += 1) >= HALL_PATIENCE) fail(new Error('The hall takes too long.'));
    }, 1000);
  }).then(
    () => true,
    (error: unknown) => {
      console.warn('No hall.', error);
      return false;
    },
  );
  window.clearInterval(patience);
  if (!isWanted()) return;
  if (isReady) {
    putAwayPictures();
    return stage;
  }
  stage.celebrate();
  return (pictures ??= createStill(events));
};
const showAward = async () => {
  if (!award) {
    putAwayPictures();
    backdrop?.celebrate();
    return;
  }
  const stage = await enterHall(() => award !== undefined);
  if (award) stage?.celebrate(award);
};
const overview = createOverview(() => game);
/** Loads the hall in advance, so the award can start without waiting. */
const prepareHall = () => void stageLoads.then((stage) => stage.prepare()).catch(console.warn);

const sendAcceptance = () => request('acceptance', {}).then(acceptance.arrive, console.warn);

/** Without its server, or without a personal link, there is no game but still the invitation. */
const joinGame = async () => {
  try {
    const state = await request('state', undefined, PATIENCE);
    // The game can be in another language than this browser. Once the owl is on its way, it only changes with the next visit.
    if (DEMO === null && startButton.classList.contains('is-leaving')) remember(state.plan.language);
    else if (DEMO === null && speak(state.plan.language)) return await new Promise<never>(() => {});
    // Before the game, which counts on the evenings.
    arrange(state.plan.evenings);
    overview.arrange();
    [names, words] = [state.names, state.plan.letter];
    game = createGameTable(state, {
      onChange: () => overview.refresh(),
      onOpen(beforeAward) {
        // While the solution is filled in, the hall can load.
        if (beforeAward) prepareHall();
        // Only a tap may start the sound, and the ceremony begins without one.
        if (beforeAward && !sounds) startSounds();
        sounds?.rustle([0]);
      },
      onTurn: () => sounds?.rustle([0]),
      onSeal: () => sounds?.stamp(),
      async onBurn(sheet, seal) {
        sounds?.enchant(false);
        await backdrop?.sendAnswer(sheet, seal, false);
      },
      onClose: () => backdrop?.hideLetter(),
      onAwaited: prepareHall,
      async onAward(ceremony) {
        // Stays silent if the sound was turned off. Safari allows sound only right after a tap.
        if (!sounds || soundButton.getAttribute('aria-pressed') === 'true') startSounds();
        const { signal } = ceremony;
        let told = false;
        const reveal = () => {
          told = true;
          ceremony.reveal();
        };
        const attend = async () => {
          const stage = await enterHall(() => !signal.aborted);
          if (!stage) return;
          const attempt = (flight = new AbortController());
          signal.addEventListener('abort', () => attempt.abort());
          attempt.signal.addEventListener('abort', () => {
            stage.hideLetter();
            sounds?.hush();
          });
          // Still pictures have no flight, so they get the calm version.
          await holdCeremony({ ...ceremony, reveal, signal: attempt.signal }, stage, sounds, document.body.classList.contains('is-still'));
          return attempt.signal.aborted && !signal.aborted && !told;
        };
        // If the scene fails before the winner is known, the ceremony starts again. `enterHall` then returns the still pictures.
        if (await attend()) await attend();
      },
      onCup(cup, houses) {
        award = houses && { place: () => cup.getBoundingClientRect(), houses, rivals: state.houses, ...AFTERWARDS };
        void showAward();
      },
    });
    overview.refresh();
    // The letter was open before the server answered, and shows the proposal.
    if (dialog.open && !acceptButton.disabled) {
      clearPages();
      pages = compose();
      if (dialog.classList.contains('is-visible')) (letterPage.hidden ? pages.schedule : pages.letter).finish();
    }
    // Safari forgets its storage after a week without a visit, the server does not.
    if (state.accepted) acceptance.arrive();
    else if (acceptance.isUnsent) void sendAcceptance();
  } catch (error) {
    console.info('No game.', error);
    const isStranger = error instanceof Error && error.cause === 401;
    if (!isStranger) window.setTimeout(joinGame, RETRY);
  }
};
const goHome = () => {
  startButton.hidden = true;
  document.body.classList.add('is-home');
};
if (acceptance.given) goHome();
// Loads in parallel with the request to the server.
const stageLoads = loadStage().then((stage) => {
  backdrop = stage;
  void showAward();
  if (acceptance.given) stage.rest();
  return stage;
});
await joinGame();

const showOverview = () => {
  backdrop?.rest();
  homeButton.hidden = true;
  soundButton.hidden = false;
  overview.show();
};

if (acceptance.given) {
  goHome();
  showOverview();
  if (DEMO !== null) {
    (await import('./demo-game')).openScene();
    // Safari allows sound only after a real tap, and the scene has opened without one.
    document.addEventListener('click', () => sounds && startSounds(), { once: true, capture: true });
  }
}

const stage = await stageLoads;
document.body.classList.add('has-stage');

const launch = () => {
  // Stays silent if the sound was turned off.
  if (!sounds || soundButton.getAttribute('aria-pressed') === 'true') startSounds();
  overview.hide();
  sounds?.hush();
  replayButton.hidden = true;
  homeButton.hidden = !acceptance.given;
  soundButton.hidden = false;
  status.textContent = '';
  sounds?.hoot(0.07);
  stage.launchOwl();
};

const clearPages = () => {
  pages?.letter.clear();
  pages?.schedule.clear();
};

const openLetter = async () => {
  openButton.hidden = true;
  clearPages();
  pages = compose();
  letterPage.hidden = false;
  schedulePage.hidden = true;
  turnButton.disabled = false;
  acceptButton.disabled = false;
  letterStatus.textContent = '';
  dialog.className = 'letter';
  // Open but still invisible, so that the 3D sheet knows where to land.
  dialog.showModal();
  // Everything outside an open dialog is inert, so these buttons move inside.
  dialog.append(homeButton, soundButton);
  parchment.scrollTop = 0;
  await stage.openLetter(() => parchment.getBoundingClientRect());
  if (!dialog.open) return;
  dialog.classList.add('is-visible');
  if (lessMotion) pages?.letter.finish();
  // Once the page has faded in, unless the owl already carries the letter again.
  window.setTimeout(() => {
    if (!dialog.open) return;
    stage.hideLetter();
    if (!lessMotion) pages?.letter.write();
  }, 400);
};

const turnPage = async () => {
  turnButton.disabled = true;
  await letterPage.animate({ opacity: [1, 0] }, 350).finished;
  if (!dialog.open) return;
  letterPage.hidden = true;
  schedulePage.hidden = false;
  parchment.scrollTop = 0;
  query('#schedule-title').focus({ preventScroll: true });
  sounds?.rustle([0]);
  if (lessMotion) pages?.schedule.finish();
  // The page has to lie still before the quill touches it.
  else window.setTimeout(() => dialog.open && pages?.schedule.write(), 650);
};

/** Whether the overview lights its candles, because the answer has just arrived. */
let answered = false;
const accept = async () => {
  acceptance.give();
  if (game) void sendAcceptance();
  answered = true;
  homeButton.hidden = true;
  acceptButton.disabled = true;
  letterStatus.textContent = TEXT.letter.accepted;
  sounds?.stamp();

  await burnPage(parchment, schedulePage.querySelectorAll<HTMLElement>('.word, .stroke, #accept span'), (sheet, seal) => {
    sounds?.enchant();
    return stage.sendAnswer(sheet, seal);
  });
  dialog.close();
};

/** A returning visitor who reads the invitation again can leave at any time. */
const leave = () => {
  if (dialog.open) return dialog.close();
  openButton.hidden = true;
  showOverview();
};

startButton.addEventListener(
  'click',
  () => {
    startButton.classList.add('is-leaving');
    startButton.disabled = true;
    window.setTimeout(() => (startButton.hidden = true), 800);
    launch();
  },
  { once: true },
);
openButton.addEventListener('click', openLetter);
replayButton.addEventListener('click', launch);
againButton.addEventListener('click', launch);
homeButton.addEventListener('click', leave);
turnButton.addEventListener('click', turnPage);
acceptButton.addEventListener('click', accept);
soundButton.addEventListener('click', () => {
  if (soundButton.getAttribute('aria-pressed') === 'true') {
    sounds?.stop();
    soundButton.setAttribute('aria-pressed', 'false');
  } else {
    startSounds();
  }
});
const skipWriting = () => {
  if (letterPage.classList.contains('is-writing')) pages?.letter.finish();
  if (schedulePage.classList.contains('is-writing')) pages?.schedule.finish();
};
parchment.addEventListener('click', skipWriting);
dialog.addEventListener('keydown', ({ key }) => {
  if (key === 'Enter' || key === ' ') skipWriting();
});
dialog.addEventListener('close', () => {
  document.body.append(homeButton, soundButton);
  clearPages();
  stage.hideLetter();
  if (acceptance.given) {
    showOverview();
    if (answered) {
      if (!lessMotion) overview.light(CANDLES);
      sounds?.candles(CANDLES.wait, EVENINGS.length, CANDLES.each);
    }
    answered = false;
  } else {
    replayButton.hidden = false;
    replayButton.focus();
  }
});

startLabel.textContent = TEXT.scene.start;
startButton.disabled = false;
againButton.disabled = false;
