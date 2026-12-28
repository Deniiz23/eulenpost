import { expect, it } from 'vitest';
import { planWriting } from './handwriting';
import { propose } from './plan';

const { greeting, text, signature } = propose(new Date()).letter;
const texts = [greeting, ...text.split('\n'), signature];

it('writes every word once, one after the other', () => {
  const { blocks, duration } = planWriting(texts);
  expect(blocks.map((words) => words.map(({ text }) => text).join(' '))).toEqual(texts);

  const words = blocks.flat();
  words.slice(1).forEach((word, i) => expect(word.delay).toBeGreaterThan(words[i]!.delay + words[i]!.duration));
  expect(duration).toBeGreaterThan(words.at(-1)!.delay + words.at(-1)!.duration);
});

it('takes less than 25 seconds', () => {
  expect(planWriting(texts).duration).toBeLessThan(25_000);
});
