import { STORY } from './story';

/** A house, named after the gems in its hourglass. What it is called in this story is in `config/story.json`. */
export type House = keyof typeof STORY.houses;

/** What glows on the page in the colour of a house: red, green and blue for `rgb()`. */
export const GLOWS: Readonly<Record<House, string>> = {
  rubies: '255 44 66',
  ambers: '255 158 30',
  sapphires: '64 132 255',
  emeralds: '38 208 112',
};

export const HOUSES = Object.keys(GLOWS) as House[];
