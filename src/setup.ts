import '@fontsource/im-fell-english/latin-400-italic.css';
import '@fontsource/im-fell-english/latin-400.css';
import '@fontsource/la-belle-aurore/latin-400.css';
import './styles/base.css';
import './styles/setup.css';
import { element } from './element';
import { request } from './game';
import { GLOWS, type House, HOUSES } from './houses';
import { languageButtons } from './languages';
import { type Plan, translatePlan } from './plan';
import { createPlanEditor } from './plan-editor';
import { query } from './query';
import { storage } from './storage';
import { fill, speak, TEXT, translatePage } from './text';

/** The page `/setup`: who plays, for which house, and what happens on the evenings. */
interface Player {
  name: string;
  house: House;
  key: string;
}

/** See `Setup.php`. */
interface SetupState {
  /** Nobody until the game is set up. */
  players: readonly Player[];
  plan: Plan | null;
  /** Numbers of the evenings somebody has tipped. */
  tipped: readonly number[];
  /** Something belongs to one of the evenings. */
  started: boolean;
}

const NOTHING: SetupState = { players: [], plan: null, tipped: [], started: false };

translatePage();
const form = query<HTMLFormElement>('#setup');
const problem = query('#problem');
const saveButton = query<HTMLButtonElement>('#save');

const picture = (kind: string) => {
  const image = element('img');
  Object.assign(image, { src: `${import.meta.env.BASE_URL}textures/hourglass-${kind}.webp`, alt: '', width: 272, height: 768 });
  return image;
};

const fields = [TEXT.setup.you, TEXT.setup.guest].map((title, player) => {
  const name = element('input');
  Object.assign(name, { type: 'text', required: true, maxLength: 20, autocomplete: 'off' });
  const choices = HOUSES.map((house, i) => {
    const radio = element('input', 'visually-hidden');
    Object.assign(radio, { type: 'radio', name: `house-${player}`, value: house, checked: i === player });
    const label = element('label', 'house', radio, element('span', 'glass', picture(house), picture('frame')), element('span', '', TEXT.houses[house]));
    label.style.setProperty('--glow', GLOWS[house]);
    return { radio, label };
  });
  const group = element('fieldset', '', element('legend', '', title), element('label', 'name', element('span', '', TEXT.setup.name), name), element('div', 'houses', ...choices.map(({ label }) => label)));
  query('#players').append(group);
  return {
    name,
    get house() {
      return choices.find(({ radio }) => radio.checked)!.radio.value as House;
    },
    set house(house) {
      for (const { radio } of choices) radio.checked = radio.value === house;
    },
    group,
  };
});

// Whoever takes the house of the other one swaps with them.
let houses = fields.map(({ house }) => house);
fields.forEach(({ group }, player) =>
  group.addEventListener('change', () => {
    const [mine, other] = [fields[player]!, fields[1 - player]!];
    query('#swap').textContent = '';
    if (mine.house === other.house) {
      other.house = houses[player]!;
      query('#swap').textContent = fill(player ? TEXT.setup.youSwap : TEXT.setup.guestSwaps, { house: TEXT.houses[other.house] });
    }
    houses = fields.map(({ house }) => house);
  }),
);

const editor = createPlanEditor(() => {
  const [me, guest] = fields.map(({ name }) => name.value.trim());
  return [me || TEXT.unnamed.me, guest || TEXT.unnamed.guest];
});
// Not on `change`: a tap elsewhere triggers it, and WebKit drops that tap if the text under it is replaced.
form.addEventListener('input', editor.refresh);
// The browser cannot point at a mistake inside a closed evening.
form.addEventListener('invalid', ({ target }) => (target as Element).closest('details')?.setAttribute('open', ''), true);

/** Fills in the form. */
const enter = (players: readonly Pick<Player, 'name' | 'house'>[], plan: Plan, tipped: readonly number[], started: boolean) => {
  players.forEach(({ name, house }, player) => {
    const field = fields[player]!;
    field.name.value = name;
    field.house = house;
  });
  houses = players.map(({ house }) => house);
  editor.show(plan, tipped, started);
};
const read = () => ({ players: fields.map(({ name, house }) => ({ name: name.value, house })), plan: editor.read() });

let current = NOTHING;
const show = (state: SetupState) => {
  const { players, plan, tipped, started } = (current = state);
  form.hidden = false;
  if (!plan) return;
  editor.allowPast();
  enter(players, plan, tipped, started);
  saveButton.textContent = TEXT.setup.save;
  query('#link-list').replaceChildren(
    ...players.flatMap(({ name, key }, player) => {
      const address = `${location.origin}/owl/${key}`;
      // Following the link of the guest would sign this device in as them, so it is there to copy only.
      const link = element(player ? 'span' : 'a', '', address);
      if (link instanceof HTMLAnchorElement) link.href = address;
      return [element('dt', '', name), element('dd', '', link)];
    }),
  );
  query('#only-here').textContent = fill(TEXT.setup.onlyHere, { host: location.hostname });
  query('#only-here').hidden = !['localhost', '127.0.0.1'].includes(location.hostname);
  query('#links').hidden = false;
};

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  saveButton.disabled = true;
  problem.textContent = '';
  const isSaved = await request<SetupState>('setup', read()).then(
    (state) => {
      show(state);
      return true;
    },
    async (error: Error) => {
      problem.textContent = error.message;
      // The guest has tipped in the meantime. Whatever else was typed here must not be lost.
      const { plan, tipped, started } = error.cause === 409 ? await request<SetupState>('setup').catch(() => NOTHING) : NOTHING;
      if (plan) editor.fix(plan, tipped, started);
      return false;
    },
  );
  saveButton.disabled = false;
  (isSaved ? query('#links-title') : saveButton).focus();
});

/** What was in the form when the language changed. */
const DRAFT = 'setup-draft';
query('#languages').append(
  ...languageButtons(false, (language) => {
    if (form.hidden) return;
    const { players, plan } = read();
    storage.set(DRAFT, JSON.stringify({ players, plan: translatePlan(plan, language, current.tipped) }));
  }),
);

try {
  const state = await request<SetupState>('setup');
  const draft = storage.get(DRAFT);
  storage.set(DRAFT, undefined);
  // The page speaks the language of the game, unless somebody is about to change it.
  if (draft || !state.plan || !speak(state.plan.language)) {
    show(state);
    if (draft) {
      const { players, plan } = JSON.parse(draft);
      enter(players, plan, state.tipped, state.started);
      // The guest may have tipped after the page had translated the questions.
      if (state.plan) editor.fix(state.plan, state.tipped, state.started);
    }
  }
} catch (error) {
  query('#lead').textContent = (error as Error).message;
}
