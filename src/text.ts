import de from '../config/de.json' with { type: 'json' };
import en from '../config/en.json' with { type: 'json' };
import { DEMO, storage } from './storage';

type Texts = typeof de;
/** Every text a player sees, one file per language. The build fails if a language lacks one. */
export const TEXTS: Readonly<Record<string, Texts>> = { de, en };

const isKnown = (language: string | null): language is string => language !== null && Object.hasOwn(TEXTS, language);
const KEY = 'language';
/** Only the demo takes it from its address, there `speak` never loads the page again. */
const asked = () => (DEMO === null ? storage.get(KEY) : new URLSearchParams(location.search).get('lang'));
/** Of the game this device knows or of the demo, then of the browser. Outside of a browser, in the tests, it is German. */
export const LANGUAGE = globalThis.location ? ([asked(), navigator.language.slice(0, 2)].find(isKnown) ?? 'en') : 'de';
export const TEXT = TEXTS[LANGUAGE]!;
/** Dates as people write them where they live: an American reads another order than a Briton. */
export const LOCALE = globalThis.navigator?.languages?.find((locale) => locale.startsWith(`${LANGUAGE}-`)) ?? TEXT.locale;

/** For the next time the page loads. @returns false if that would change nothing */
export const remember = (language: string) => {
  if (language === LANGUAGE || !isKnown(language)) return false;
  storage.set(KEY, language);
  // A private window can refuse it. Then the page would load again and again.
  return storage.get(KEY) === language;
};

/** Loads the page again in another language. @returns false if there is nothing to change */
export const speak = (language: string) => {
  const changes = remember(language);
  if (changes) location.reload();
  return changes;
};

/** Fills the placeholders of a text: `fill('An {name}', { name: 'Clara' })` */
export const fill = (text: string, values: Record<string, string | number>) =>
  text.replace(/\{(\w+)\}/g, (place, key) => Object.hasOwn(values, key) ? String(values[key]) : place);

/** The names for a text somebody wrote on the page `/setup`, perhaps before they changed the language. The first player is the one who writes. */
export const named = ([me, guest]: readonly string[]) => ({ me: me!, ich: me!, guest: guest!, gast: guest! });

/** `7` becomes `seven`, and larger numbers stay as they are. */
export const inWords = (count: number) => TEXT.numbers[count] ?? String(count);

/** `Claras` and `Moritz’`, or `Clara’s` */
export const possessive = (name: string, language = LANGUAGE) => (language !== 'de' ? `${name}’s` : /[sßxz]$/i.test(name) ? `${name}’` : `${name}s`);

export const list = (names: readonly string[]) => new Intl.ListFormat(LOCALE).format(names);

/** The text at a path such as `scene.open`. */
export const lookUp = (path: string, texts = TEXT) => {
  const text = path.split('.').reduce<unknown>((part, key) => (part as Record<string, unknown> | undefined)?.[key], texts);
  if (typeof text !== 'string') throw new Error(`There is no text ${path}.`);
  return text;
};

/** Writes the texts into the page: `data-text` as content, `data-label` for screen readers, `data-alt` for a picture. */
export const translatePage = () => {
  document.documentElement.lang = LANGUAGE;
  for (const element of document.querySelectorAll<HTMLElement>('[data-text], [data-label], [data-alt]')) {
    const { text, label, alt } = element.dataset;
    if (text) element.textContent = lookUp(text);
    if (label) element.setAttribute('aria-label', lookUp(label));
    if (alt) element.setAttribute('alt', lookUp(alt));
  }
};
