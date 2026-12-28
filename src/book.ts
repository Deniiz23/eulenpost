import { drafts } from './drafts';
import { button, element } from './element';
import { EVENINGS, formatEpisodes, formatLongDay, totals } from './evenings';
import { type GameState, isFinished, leaders, possessive } from './game';
import { shrinkPhoto } from './photo';
import { query } from './query';
import { DEMO } from './storage';
import { fill, STORY } from './story';

/** As on the server, see `Book.php`. */
const LONGEST_TEXT = 280;
const TURNING = 700;

const COVER = 0;
/** After the cover and all evenings. */
export const wishPage = () => EVENINGS.length + 1;
export const pageOf = (evening: number) => evening + 1;

/** The book of the evenings: a photo, a sentence and a question for each of them, and the wishes for the cup. */
export function createBook(first: GameState, save: (path: string, body: unknown) => Promise<GameState>, onTurn: () => void) {
  const dialog = query<HTMLDialogElement>('#book');
  const parchment = query('#book-parchment');
  const lessMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let state = first;
  const { me } = first;
  let page = COVER;
  let oldLeaf: HTMLElement | undefined;
  /** Message about a photo that could not be saved after its page was turned. */
  let trouble = '';
  /** The server's message for each draft it refused. Such a draft is sent again only after its text has changed. */
  const refusals = new Map<string, string>();

  const mine = () => state.names[me]!;
  const other = () => state.names[1 - me]!;

  const handInDrafts = async () => {
    for (const name of drafts.names()) {
      const [, player, path] = /^book-(\d)-(.+)$/.exec(name) ?? [];
      // Both may use the same phone.
      if (!path || Number(player) !== me || refusals.has(name)) continue;
      const draft = drafts.get(name)!;
      try {
        state = await save(path, JSON.parse(draft));
        // More may have been written in the meantime.
        if (drafts.get(name) === draft) drafts.set(name, undefined);
      } catch (problem) {
        const { message, cause } = problem as Error;
        const isRefusal = typeof cause === 'number' && cause >= 400 && cause < 500 && cause !== 401;
        if (!isRefusal) throw problem;
        if (drafts.get(name) === draft) refusals.set(name, message);
      }
    }
  };
  let sending = Promise.resolve();
  /** Sends every text that has not reached the server yet, one after the other. */
  const handIn = () => (sending = sending.catch(() => {}).then(handInDrafts));
  const handInQuietly = () => void handIn().catch(console.warn);

  /** A text on the paper that saves itself. An answer names the question it belongs to. */
  const field = (label: string, path: string, saved: string | null, placeholder: string, question?: string) => {
    const name = `book-${me}-${path}`;
    const draft = JSON.parse(drafts.get(name) ?? 'null') as { text: string; question?: string } | null;
    const area = element('textarea', 'ink-field');
    Object.assign(area, { rows: 2, maxLength: LONGEST_TEXT, placeholder, value: draft?.text ?? saved ?? '' });
    const note = element('small', 'field-note', refusals.get(name) ?? '');
    note.role = 'status';
    area.addEventListener('input', () => {
      note.textContent = '';
      refusals.delete(name);
      drafts.set(name, JSON.stringify({ text: area.value, question }));
    });
    area.addEventListener('change', async () => {
      try {
        await handIn();
        note.textContent = refusals.get(name) ?? (area.value.trim() ? 'Steht im Buch.' : '');
      } catch (problem) {
        console.warn(problem);
        note.textContent = `${STORY.unreachable} Dein Text ist gespeichert und fliegt später los.`;
      }
    });
    return element('label', 'field', element('span', '', label), area, note);
  };

  const written = (label: string, text: string) => element('div', 'field', element('span', '', label), element('p', 'ink-text', text));

  const picture = (evening: number, player: number, version: string) => {
    const image = element('img');
    Object.assign(image, { src: DEMO === null ? `/api/evenings/${evening + 1}/photos/${player}?v=${version}` : version, alt: `Foto von ${state.names[player]}` });
    return image;
  };

  const ownPhoto = (evening: number, message = ''): HTMLElement => {
    const version = state.book.evenings[evening]!.photos[me];
    const input = element('input', 'visually-hidden');
    Object.assign(input, { type: 'file', accept: 'image/*' });
    const caption = element('span', '', version ? 'Anderes Foto' : 'Foto einkleben');
    const label = element('label', version ? 'photo' : 'photo is-empty', ...(version ? [picture(evening, me, version)] : []), caption, input);
    const note = element('small', 'field-note', message);
    note.role = 'status';
    const paste = async (image: () => Promise<Blob>) => {
      input.disabled = true;
      note.textContent = 'Der Leim trocknet …';
      try {
        state = await save(`evenings/${evening + 1}/photo`, await image());
        // Replaces only the photo: rendering the whole page would interrupt typing in the fields below.
        const hadFocus = place.contains(document.activeElement);
        const renewed = ownPhoto(evening, state.book.evenings[evening]!.photos[me] ? 'Klebt fest.' : 'Abgelöst.');
        place.replaceWith(renewed);
        if (hadFocus) renewed.querySelector('input')!.focus({ preventScroll: true });
      } catch (problem) {
        const reason = problem instanceof Error ? problem.message : String(problem);
        note.textContent = reason;
        input.disabled = false;
        if (place.isConnected && dialog.open) return;
        trouble = `Das Foto für Abend ${evening + 1} klebt noch nicht. ${reason}`;
        if (dialog.open) parchment.querySelector('h1')!.after(takeTrouble()!);
      }
    };
    input.addEventListener('change', () => {
      const [file] = input.files ?? [];
      if (file) void paste(() => shrinkPhoto(file));
    });
    const remove = version ? [button('Foto ablösen', 'link photo-remove', () => paste(async () => new Blob([], { type: 'image/jpeg' })))] : [];
    const place = element('div', 'photo-place', label, note, ...remove);
    return place;
  };

  const takeTrouble = () => {
    if (!trouble) return;
    const line = element('p', 'tip-error', trouble);
    line.role = 'alert';
    trouble = '';
    return line;
  };

  const sealed = (text: string) => {
    const seal = element('img');
    Object.assign(seal, { src: '/textures/seal.webp', alt: '', width: 512, height: 512 });
    return element('p', 'sealed', seal, element('span', '', text));
  };

  const showCover = () => {
    const filled = state.book.evenings.filter(({ written: by }) => by.includes(true)).length;
    const { length } = EVENINGS;
    return [
      element('h1', 'book-title', fill(STORY.book.title, totals())),
      element('p', 'book-names', state.names.join(' und ')),
      element('p', 'book-hint', isFinished(state) ? STORY.book.opened : fill(STORY.book.sealed, { name: other() })),
      element('p', 'book-count', filled === 0 ? 'Noch sind alle Seiten leer.' : `${filled} von ${length} Abenden ${filled === 1 ? 'ist' : 'sind'} schon beschrieben.`),
    ];
  };

  const showEvening = (index: number) => {
    const evening = state.book.evenings[index]!;
    const path = `evenings/${index + 1}`;
    const theirs = 1 - me;
    const isOpen = isFinished(state);
    const photo = evening.photos[theirs];
    const sentence = evening.sentences[theirs];
    const question = evening.questions[theirs];
    const ownQuestion = evening.questions[me];
    const ownAnswer = evening.answers[theirs];
    return [
      element('h1', '', `Abend ${index + 1}`),
      element('p', 'book-day', `${formatLongDay(EVENINGS[index]!)}, ${formatEpisodes(EVENINGS[index]!)}`),
      element('div', 'photos', ownPhoto(index), ...(photo ? [element('div', 'photo-place', element('div', 'photo', picture(index, theirs, photo), element('span', '', other())))] : [])),
      field('Dein Satz zu diesem Abend', `${path}/sentence`, evening.sentences[me] ?? null, 'Was bleibt von heute?'),
      ...(sentence ? [written(`${possessive(other())} Satz`, sentence)] : []),
      ...(!isOpen && evening.written[theirs] ? [sealed(`${other()} hat hier schon etwas hinterlassen.`)] : []),
      ...(question ? [element('div', 'riddle', written(`${other()} fragt dich`, question), field('Deine Antwort', `${path}/answer`, evening.answers[me] ?? null, 'Ganz ehrlich …', question))] : []),
      element(
        'div',
        'riddle',
        ...(ownAnswer ? [written(`Deine Geheimfrage an ${other()}`, ownQuestion!), written(`${other()} antwortet`, ownAnswer)] : [field(`Deine Geheimfrage an ${other()}`, `${path}/question`, ownQuestion ?? null, 'Hast du eigentlich …')]),
      ),
    ];
  };

  const showWish = () => {
    const { wished, wishes } = state.book;
    const own = wishes[me] ?? null;
    if (!isFinished(state)) {
      return [
        element('h1', '', STORY.book.makeWish),
        element('p', '', fill(STORY.book.rules, { name: other() })),
        field('Dein Wunsch', 'wish', own, 'Ich wünsche mir …'),
        ...(wished[1 - me] ? [sealed(fill(STORY.book.theirWish, { names: possessive(other()) }))] : []),
      ];
    }
    const winners = leaders(state);
    const lines = winners.map((player) => written(`${possessive(state.names[player]!)} Wunsch`, wishes[player] ?? 'Der Zettel ist leer. Dann darf der Wunsch jetzt laut gesagt werden.'));
    return [
      element('h1', '', winners.length > 1 ? STORY.book.wishes : STORY.book.wish),
      ...lines,
      element('p', '', winners.length > 1 ? 'Ihr habt beide gewonnen, also erfüllt ihr euch die Wünsche gegenseitig.' : winners[0] === me ? `${other()} erfüllt ihn dir.` : `Den erfüllst du, ${mine()}.`),
      ...(own && !winners.includes(me) ? [element('p', 'book-hint', 'Dein eigener Wunsch bleibt dein Geheimnis.')] : []),
    ];
  };

  const render = () => {
    const content = page === COVER ? showCover() : page === wishPage() ? showWish() : showEvening(page - 1);
    const back = button('Zurück', 'link', () => turnTo(page - 1));
    const isRead = page === wishPage() && isFinished(state);
    const on = button(page === COVER ? 'Aufschlagen' : isRead ? 'Von vorn' : 'Weiter', 'link', () => turnTo(isRead ? COVER : page + 1));
    // Hidden buttons keep their space, so the others never move.
    back.classList.toggle('is-away', page === COVER);
    on.classList.toggle('is-away', page === wishPage() && !isRead);
    const actions = element('div', 'tip-actions', back, button('Schließen', 'link', () => dialog.close()), on);
    parchment.replaceChildren(element('section', page === COVER ? 'tip-page book-cover' : 'tip-page', ...content, actions));
    const heading = parchment.querySelector('h1')!;
    heading.tabIndex = -1;
    const line = takeTrouble();
    if (line) heading.after(line);
  };

  /** The old page as a loose leaf, exactly where it was. */
  const tearOff = () => {
    const leaf = parchment.cloneNode(true) as HTMLElement;
    leaf.removeAttribute('id');
    leaf.inert = true;
    const areas = parchment.querySelectorAll('textarea');
    leaf.querySelectorAll('textarea').forEach((area, i) => (area.value = areas[i]!.value));
    return leaf;
  };

  const turnTo = (next: number) => {
    handInQuietly();
    onTurn();
    const { scrollTop } = parchment;
    const leaf = tearOff();
    const isForward = next > page;
    page = next;
    render();
    parchment.scrollTop = 0;
    parchment.querySelector('h1')!.focus({ preventScroll: true });
    if (lessMotion.matches) return;

    // Forward the old leaf turns away, backward the new one comes back over it.
    oldLeaf?.remove();
    oldLeaf = leaf;
    dialog.prepend(leaf);
    leaf.scrollTop = scrollTop;
    leaf.classList.toggle('is-above', isForward);
    const turned = { transform: 'perspective(90rem) rotateY(-104deg)', filter: 'brightness(0.55)' };
    const flat = { transform: 'perspective(90rem) rotateY(0deg)', filter: 'brightness(1)' };
    for (const old of parchment.getAnimations()) old.cancel();
    const turning = (isForward ? leaf : parchment).animate(isForward ? [flat, turned] : [turned, flat], {
      duration: TURNING,
      easing: isForward ? 'cubic-bezier(0.5, 0, 0.8, 0.6)' : 'cubic-bezier(0.2, 0.4, 0.4, 1)',
    });
    turning.finished.then(() => leaf.remove(), () => leaf.remove());
  };

  // Saves when the app is swiped away in the middle of a sentence.
  document.addEventListener('visibilitychange', () => document.hidden && handInQuietly());
  dialog.addEventListener('close', () => {
    handInQuietly();
    oldLeaf?.remove();
    dialog.classList.remove('is-visible');
    document.body.append(query('#sound'));
  });

  return {
    /** What an earlier visit could not deliver. */
    handIn: handInQuietly,
    open(at: number, current: GameState) {
      state = current;
      page = at;
      render();
      dialog.showModal();
      // Everything outside an open dialog is inert, so the button for the sound moves inside.
      dialog.append(query('#sound'));
      dialog.classList.add('is-visible');
      parchment.scrollTop = 0;
      parchment.querySelector('h1')!.focus({ preventScroll: true });
    },
  };
}
