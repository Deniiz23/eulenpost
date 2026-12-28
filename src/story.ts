import story from '../config/story.json';

/** Every text that belongs to this story, and not to the game itself. To change one, edit `config/story.json`. */
export const STORY = story;

/** Fills the placeholders of a text: `fill('An {name}', { name: 'Clara' })` */
export const fill = (text: string, values: Record<string, string | number>) =>
  text.replace(/\{(\w+)\}/g, (place, key) => String(values[key] ?? place));
