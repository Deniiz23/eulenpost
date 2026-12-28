import { describe, expect, it } from 'vitest';
import { courseAt, headingAt, LANDING, START } from './course';

const distances = Array.from({ length: LANDING.distance - START + 1 }, (_, i) => START + i);

describe('course of the boats', () => {
  it('ends at the landing', () => {
    expect(courseAt(LANDING.distance)).toBeCloseTo(LANDING.x);
  });

  it('stays inside the picture of a phone', () => {
    for (const distance of distances) expect(Math.abs(courseAt(distance)) / distance).toBeLessThan(0.2);
  });

  it('never turns a boat sideways', () => {
    for (const distance of distances) expect(Math.abs(headingAt(distance))).toBeLessThan(0.65);
  });
});
