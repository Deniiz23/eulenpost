import { expect, it } from 'vitest';
import { along } from './silver-owl';

it('leads the silver owl from the seal to the castle without turning back', () => {
  const steps = Array.from({ length: 201 }, (_, i) => along(i / 200));
  expect(steps[0]).toBe(0);
  expect(steps.at(-1)).toBe(1);
  steps.slice(1).forEach((step, i) => expect(step).toBeGreaterThan(steps[i]!));
});
