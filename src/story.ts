import story from '../config/story.json';

/** Every text that belongs to this story, and not to the game itself. To change one, edit `config/story.json`. */
export const STORY = story;

/** Fills the placeholders of a text: `fill('An {name}', { name: 'Clara' })` */
export const fill = (text: string, values: Record<string, string | number>) =>
  text.replace(/\{(\w+)\}/g, (place, key) => Object.hasOwn(values, key) ? String(values[key]) : place);

const WORDS = ['null', 'eine', 'zwei', 'drei', 'vier', 'fünf', 'sechs', 'sieben', 'acht', 'neun', 'zehn', 'elf', 'zwölf'];
/** `7` becomes `sieben`, and what German writes in digits stays a number. */
export const inWords = (count: number) => WORDS[count] ?? String(count);
