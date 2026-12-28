import { describe, expect, it } from 'vitest';
import demo from '../demo.html?raw';
import invitation from '../index.html?raw';
import setup from '../setup.html?raw';
import { fill, lookUp, possessive, TEXTS } from './text';

/** Every text by its path. */
const flatten = (value: unknown, path = ''): [string, string][] =>
  typeof value === 'string' ? [[path, value]] : value && typeof value === 'object' ? Object.entries(value).flatMap(([key, part]) => flatten(part, `${path}.${key}`)) : [];
const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map(([, key]) => ({ ich: 'me', gast: 'guest', abende: 'evenings', folgen: 'episodes' })[key!] ?? key).sort();

describe('texts', () => {
  it('fills the placeholders and leaves unknown ones', () => {
    expect(fill('{name} hat {points} Punkte, {name}! {other}', { name: '$&', points: 0 })).toBe('$& hat 0 Punkte, $&! {other}');
    expect(fill('{constructor}', {})).toBe('{constructor}');
  });

  it.each(Object.keys(TEXTS))('in %s has the same placeholders as in German', (language) => {
    const german = new Map(flatten(TEXTS.de));
    const texts = flatten(TEXTS[language]);
    expect(texts.map(([path]) => path).sort()).toEqual([...german.keys()].sort());
    for (const [path, text] of texts) expect([path, placeholders(text)]).toEqual([path, placeholders(german.get(path)!)]);
  });

  it.each(Object.keys(TEXTS))('in %s has everything the pages ask for', (language) => {
    const paths = [demo, invitation, setup].flatMap((page) => [...page.matchAll(/data-(?:text|label|alt)="([^"]*)"/g)].map(([, path]) => path!));
    expect(paths.length).toBeGreaterThan(40);
    for (const path of paths) expect(lookUp(path, TEXTS[language])).not.toBe('');
  });

  it('forms the genitive of a name', () => {
    expect(['Clara', 'Moritz'].map((name) => possessive(name, 'de'))).toEqual(['Claras', 'Moritz’']);
    expect(possessive('Moritz', 'en')).toBe('Moritz’s');
  });
});
