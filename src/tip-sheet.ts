import { burnPage } from './burning';
import { drafts } from './drafts';
import { button, element } from './element';
import { EVENINGS, formatEpisodes } from './evenings';
import { type Answers, formatGains, type GameState, phaseOf, withNames } from './game';
import type { Question } from './plan';
import { query } from './query';
import { fill, list as listNames, TEXT } from './text';

type Kind = 'tips' | 'solution';

/** The parchment for one evening: asks for the tips, shows them, and takes the solution. */
export function createTipSheet(
  save: (kind: Kind, evening: number, answers: Answers) => Promise<void>,
  burn: (sheet: DOMRect, seal: DOMRect) => Promise<void>,
) {
  const dialog = query<HTMLDialogElement>('#tips');
  const parchment = query('#tips-parchment');
  let state: GameState;
  let index = 0;
  let timer: number | undefined;

  const turnTo = (title: string, ...content: Node[]) => {
    window.clearTimeout(timer);
    const heading = element('h1', '', title);
    heading.tabIndex = -1;
    parchment.replaceChildren(element('section', 'tip-page', heading, ...content));
    parchment.scrollTop = 0;
    heading.focus({ preventScroll: true });
  };
  const close = (label: string) => button(label, 'link', () => dialog.close());
  const questions = () => EVENINGS[index]!.questions.map((question) => ({ ...question, text: withNames(question.text, state.names) }));
  const nameOf = (option: string | undefined) => (option ? withNames(option, state.names) : '–');

  const showTips = () => {
    const { tips, solution } = state.evenings[index]!;
    const phase = phaseOf(state.evenings[index]!, state.me);
    const players = phase === 'waiting' ? [state.me] : [0, 1];
    const list = element(
      'dl',
      'tip-list',
      ...questions().flatMap(({ id, text }) => [
        element('dt', '', text),
        ...players.map((player) => {
          const tip = tips[player]?.[id];
          const hit = tip !== undefined && tip === solution?.[id];
          const line = element('dd', hit ? 'is-hit' : '', element('span', 'tip-name', state.names[player]!), element('span', '', nameOf(tip)));
          if (hit) line.append(element('span', 'visually-hidden', TEXT.tips.isHit));
          return line;
        }),
        ...(solution && !tips.some((tip) => tip?.[id] === solution[id]) ? [element('dd', 'is-solution', element('span', 'tip-name', TEXT.tips.solution), element('span', '', nameOf(solution[id])))] : []),
      ]),
    );
    const change = {
      open: [],
      waiting: [button(TEXT.tips.change, 'link', () => ask('tips'))],
      sealed: [button(TEXT.tips.solve, 'link', () => ask('solution'))],
      solved: [button(TEXT.tips.correct, 'link', () => ask('solution'))],
    }[phase];
    const title = phase === 'waiting' ? TEXT.tips.yours : phase === 'solved' ? TEXT.tips.result : TEXT.tips.both;
    const result = phase === 'solved' ? [element('p', 'tip-result', formatGains(state, index))] : [];
    turnTo(title, list, ...result, element('div', 'tip-actions', ...change, close(TEXT.tips.close)));
  };

  const ask = (kind: Kind) => {
    const { tips, solution } = state.evenings[index]!;
    const saved = kind === 'tips' ? tips[state.me] : solution;
    const draft = `${kind}-${index}-${state.me}`;
    // Once there is a solution, perhaps from the other one, an old draft must not cover it.
    if (kind === 'solution' && solution) drafts.set(draft, undefined);
    const begun = JSON.parse(drafts.get(draft) ?? '{}');
    // Only what still fits, the questions may have changed since.
    const answers: Record<string, string> = {};
    for (const { id, options } of questions()) {
      const answer = begun[id] ?? saved?.[id];
      if (options.includes(answer)) answers[id] = answer;
    }

    const askFor = (step: number) => {
      const question = questions()[step];
      if (question) showQuestion(question, step);
      else confirm();
    };

    const showQuestion = ({ id, text, options }: Question, step: number) => {
      const list = element('ul', 'options');
      for (const option of options) {
        const choice = button(nameOf(option), 'option', () => {
          if (list.classList.contains('is-chosen')) return;
          list.classList.add('is-chosen');
          for (const other of list.querySelectorAll('button')) other.setAttribute('aria-pressed', String(other === choice));
          answers[id] = option;
          drafts.set(draft, JSON.stringify(answers));
          // Long enough to see the mark.
          timer = window.setTimeout(() => askFor(step + 1), 350);
        });
        choice.setAttribute('aria-pressed', String(answers[id] === option));
        const tippedBy = kind === 'solution' ? state.names.filter((_, player) => tips[player]?.[id] === option) : [];
        if (tippedBy.length) choice.append(element('small', '', fill(TEXT.tips.by, { names: listNames(tippedBy) })));
        list.append(element('li', '', choice));
      }
      const back = step > 0 ? button(TEXT.tips.back, 'link', () => askFor(step - 1)) : close(TEXT.tips.later);
      turnTo(text, list, element('div', 'tip-actions', back, element('span', 'tip-step', fill(TEXT.tips.step, { step: step + 1, count: questions().length }))));
    };

    const confirm = () => {
      const list = element('dl', 'tip-list', ...questions().flatMap(({ id, text }) => [element('dt', '', text), element('dd', '', nameOf(answers[id]))]));
      const error = element('p', 'tip-error');
      error.role = 'alert';
      const picture = element('img');
      Object.assign(picture, { src: `${import.meta.env.BASE_URL}textures/seal.webp`, alt: '', width: 512, height: 512 });
      const seal = element('button', 'accept', picture, element('span', '', kind === 'tips' ? TEXT.tips.seal : TEXT.tips.sealSolution));
      seal.type = 'button';
      seal.addEventListener('click', async () => {
        seal.disabled = true;
        error.textContent = '';
        try {
          await save(kind, index, answers);
          drafts.set(draft, undefined);
          // Closed in the meantime, perhaps even open again for another evening.
          if (!dialog.open || !seal.isConnected) return;
          // Once the parchment burns, no other button may be used.
          for (const other of parchment.querySelectorAll('button')) other.disabled = true;
          await burnPage(parchment, parchment.querySelectorAll<HTMLElement>('h1, dt, dd, .accept span, .tip-actions'), burn);
          if (seal.isConnected) dialog.close();
        } catch (problem) {
          console.warn(problem);
          error.textContent = problem instanceof Error ? problem.message : String(problem);
          seal.disabled = false;
        }
      });
      turnTo(kind === 'tips' ? TEXT.tips.check : TEXT.tips.checkSolution, list, seal, error, element('div', 'tip-actions', button(TEXT.tips.back, 'link', () => askFor(questions().length - 1)), close(TEXT.tips.later)));
    };

    // Continues a draft at the first open question. Without a draft it starts at the first question, so saved answers can be reviewed.
    const missing = questions().findIndex(({ id }) => !answers[id]);
    askFor(Object.keys(begun).length === 0 ? 0 : missing === -1 ? questions().length : missing);
  };

  dialog.addEventListener('close', () => {
    window.clearTimeout(timer);
    dialog.classList.remove('is-visible', 'is-accepted', 'is-burning');
    document.body.append(query('#sound'));
  });

  return {
    open(evening: number, current: GameState) {
      [index, state] = [evening, current];
      dialog.setAttribute('aria-label', fill(TEXT.tips.label, { episodes: formatEpisodes(EVENINGS[index]!) }));
      dialog.showModal();
      // Everything outside an open dialog is inert, so the button for the sound moves inside.
      dialog.append(query('#sound'));
      dialog.classList.add('is-visible');
      if (phaseOf(state.evenings[index]!, state.me) === 'open') ask('tips');
      else showTips();
    },
  };
}
