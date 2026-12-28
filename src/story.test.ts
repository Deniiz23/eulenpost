import { expect, it } from 'vitest';
import page from '../index.html?raw';
import manifest from '../public/manifest.json';
import { fill, STORY } from './story';

it('fills the placeholders of a text and leaves unknown ones', () => {
  expect(fill('{name} hat {points} Punkte, {name}! {other}', { name: '$&', points: 0 })).toBe('$& hat 0 Punkte, $&! {other}');
  expect(fill('{constructor}', {})).toBe('{constructor}');
});

it('names the app the same on the home screen of every phone', () => {
  // Vite copies `public` as it is, so the manifest cannot take the name from story.json.
  expect(manifest.short_name).toBe(STORY.appName);
  expect(page).not.toMatch(/Eulenpost|Hauspokal/);
});
