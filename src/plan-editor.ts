import { button, element } from './element';
import { daysUntil, formatEpisodes, formatLongDay, formatShortDay, number, totals } from './evenings';
import { chosenDay, dayOf, follow, isPast, LIMITS, type Plan, type PlannedEvening, proposeNew, type Question, QUESTIONS, resize, restart } from './plan';
import { query } from './query';
import { fill, LANGUAGE, named, TEXT } from './text';

/** A question on the page. The server gives a new one its id. */
type Draft = Omit<Question, 'id'> & { id?: string };

const labelled = (label: string, control: HTMLElement) => element('label', 'field', element('span', '', label), control);
const line = (value: string, maxLength: number) => Object.assign(element('input'), { type: 'text', required: true, autocomplete: 'off', value, maxLength });
const area = (value: string, rows: number, maxLength = -1) => {
  const result = Object.assign(element('textarea'), { required: true, value, rows });
  if (maxLength > 0) result.maxLength = maxLength;
  return result;
};

/** A question on the page, which counts them. */
const createQuestion = ({ id, text, options }: Draft, onRemove: () => void) => {
  const [asks, answers] = [area(text, 2, 120), area(options.join('\n'), Math.max(options.length, 3))];
  const remove = button(TEXT.setup.removeQuestion, 'link', onRemove);
  const title = element('span');
  return {
    asks,
    count(i: number, isOnly: boolean) {
      title.textContent = fill(TEXT.setup.question, { number: i + 1 });
      remove.setAttribute('aria-label', fill(TEXT.setup.removeNumber, { number: i + 1 }));
      remove.hidden = isOnly;
    },
    group: element('div', 'question', element('label', 'field', title, asks), labelled(TEXT.setup.answers, answers), remove),
    read: (): Draft => ({
      ...(id && { id }),
      text: asks.value,
      options: answers.value.split('\n').map((option) => option.trim()).filter(Boolean),
    }),
  };
};

/**
 * @param isFixed somebody has tipped, so the questions can no longer change
 * @param earliest the first moment it can start, if there is one
 */
const createEvening = (evening: PlannedEvening, isFixed: boolean, earliest: string) => {
  const start = Object.assign(element('input'), { type: 'datetime-local', required: true, min: earliest, max: '9999-12-31T23:59', value: evening.start });
  const [min, max] = LIMITS.episodes.map(String);
  const episodes = Object.assign(element('input'), { type: 'number', required: true, min, max, value: String(evening.episodes) });

  const list = element('div');
  let questions: ReturnType<typeof createQuestion>[] = [];
  const count = () => {
    add.hidden = questions.length >= LIMITS.questions[1];
    questions.forEach((question, i) => question.count(i, questions.length <= LIMITS.questions[0]));
  };
  const append = (draft: Draft) => {
    const question = createQuestion(draft, () => {
      questions = questions.filter((other) => other !== question);
      question.group.remove();
      count();
      add.focus();
    });
    questions.push(question);
    list.append(question.group);
    return question;
  };
  const add = button(TEXT.setup.addQuestion, 'link', () => {
    append({ text: '', options: [] }).asks.focus();
    count();
  });
  evening.questions.forEach(append);
  count();

  const fields = element('fieldset', '', ...(isFixed ? [element('p', '', TEXT.setup.questionsFixed)] : []), list, add);
  fields.disabled = isFixed;
  const [title, summary] = [element('b'), element('span')];
  return {
    start,
    title,
    summary,
    group: element('details', '', element('summary', '', title, ' ', summary), element('div', 'when', labelled(TEXT.setup.start, start), labelled(TEXT.setup.episodes, episodes)), fields),
    read: () => ({ start: start.value, episodes: Number(episodes.value), questions: questions.map(({ read }) => read()) }),
  };
};

/** The letter and the evenings on the page `/setup`. It starts with the proposal from `config/`. */
export function createPlanEditor(names: () => readonly string[]) {
  const place = query('#evenings');
  const count = query<HTMLSelectElement>('#count');
  const preview = query('#preview');
  const [greeting, text, signature] = [line('', 60), area('', 9, 600), line('', 40)];
  query('#letter-fields').append(labelled(TEXT.setup.greeting, greeting), labelled(TEXT.setup.text, text), labelled(TEXT.setup.signature, signature));
  const [fewest, most] = LIMITS.evenings;
  for (let i: number = fewest; i <= most; i += 1) count.append(new Option(String(i)));

  let evenings: ReturnType<typeof createEvening>[] = [];
  /** The questions of evenings that are gone, in case they come back. */
  let spare: readonly (readonly Question[])[] = QUESTIONS;
  /** The earliest day for the first evening, however many there are. Known once their number changes. */
  let first: string | undefined;
  /** A new game starts today or later. In a running one, an evening may have been earlier than planned. */
  let earliest = `${dayOf(new Date())}T00:00`;
  const readEvenings = () => evenings.map(({ read }) => read()) as PlannedEvening[];

  const past = query('#past');
  const again = query<HTMLButtonElement>('#restart');

  /** Everything that follows from the fields. */
  const refresh = () => {
    const planned = readEvenings();
    const numbered = number(planned);
    const now = new Date();
    // While a year is being typed, the date lies centuries back.
    const days = planned[0]!.start ? daysUntil(numbered[0]!, now) : 0;
    past.hidden = count.disabled || days >= 0 || days < -366;
    if (!past.hidden) again.textContent = fill(TEXT.setup.restart, { day: formatLongDay(number(restart(planned, now))[0]!) });
    numbered.forEach((evening, i) => {
      evenings[i]!.title.textContent = i === numbered.length - 1 ? TEXT.setup.finale : fill(TEXT.evening.name, { evening: i + 1 });
      evenings[i]!.summary.textContent = [evening.start ? formatShortDay(evening) : TEXT.setup.noDate, ...(evening.episodes.length ? [formatEpisodes(evening)] : [])].join(', ');
    });
    const tell = (words: string) => fill(words, { ...named(names()), ...totals(numbered) });
    preview.replaceChildren(...[greeting.value, ...text.value.split('\n'), signature.value].filter((words) => words.trim()).map((words) => element('p', '', tell(words))));
  };

  const arrange = (planned: readonly PlannedEvening[], tipped: readonly number[] = []) => {
    evenings = planned.map((evening, i) => createEvening(evening, tipped.includes(i + 1), earliest));
    count.value = String(planned.length);
    evenings[0]!.start.addEventListener('input', () => (first = undefined));
    evenings.forEach(({ start }, i) => {
      const later = evenings.slice(i + 1);
      // Always from here, because half a typed date can lie far in the future.
      let before: string[] = [];
      start.addEventListener('focus', () => (before = later.map((other) => other.start.value)));
      start.addEventListener('input', () => {
        if (start.value) follow([start.value, ...before]).slice(1).forEach((value, j) => (later[j]!.start.value = value));
      });
    });
    place.replaceChildren(...evenings.map(({ group }) => group));
    refresh();
  };

  again.addEventListener('click', () => {
    first = undefined;
    arrange(restart(readEvenings(), new Date()));
    count.focus();
  });
  count.addEventListener('change', () => {
    const planned = readEvenings();
    const last = planned.length - 1;
    spare = [...planned.slice(0, last).map(({ questions }) => questions), ...spare.slice(last)];
    first ??= chosenDay(planned[0]!);
    const [resized, now] = [resize(planned, Number(count.value), first, spare), new Date()];
    // With fewer episodes, the first evening would go back to the day they came out.
    arrange(isPast(resized[0]!, now) && !isPast(planned[0]!, now) ? resize(planned, Number(count.value), planned[0]!.start.slice(0, 10), spare) : resized);
  });

  /** Fixes what the game has already used, and keeps the rest as it is on the page. */
  const fix = ({ evenings: saved }: Plan, tipped: readonly number[], isStarted: boolean) => {
    count.disabled = isStarted;
    query('#count-note').hidden = !isStarted;
    const planned = readEvenings();
    if (isStarted && planned.length !== saved.length) return arrange(saved, tipped);
    arrange(planned.map((evening, i) => (tipped.includes(i + 1) ? { ...evening, questions: saved[i]!.questions } : evening)), tipped);
  };

  const show = (plan: Plan, tipped: readonly number[] = [], isStarted = false) => {
    [greeting.value, text.value, signature.value] = [plan.letter.greeting, plan.letter.text, plan.letter.signature];
    first = undefined;
    arrange(plan.evenings);
    fix(plan, tipped, isStarted);
  };
  show(proposeNew(new Date()));
  return {
    show,
    /** For the plan of a game that exists already. */
    allowPast: () => (earliest = ''),
    fix,
    refresh,
    read: (): Plan => ({ language: LANGUAGE, letter: { greeting: greeting.value, text: text.value, signature: signature.value }, evenings: readEvenings() }),
  };
}
