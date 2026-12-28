import { button } from './element';
import { LANGUAGE, speak, TEXTS } from './text';

/**
 * A button for every other language. The page loads again in it.
 * @param before what the page has to remember until then
 */
export const languageButtons = (isShort: boolean, before: (language: string) => void) =>
  Object.entries(TEXTS)
    .filter(([code]) => code !== LANGUAGE)
    .map(([code, { language }]) => {
      const choice = button(isShort ? code.toUpperCase() : language, 'link', () => {
        before(code);
        speak(code);
      });
      choice.lang = code;
      if (isShort) choice.setAttribute('aria-label', language);
      return choice;
    });
