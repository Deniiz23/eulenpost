import { describe, expect, it } from 'vitest';
import { CALM, CEREMONY, ceremonyAt, WAVE } from './finale';

describe.each([
  ['with the flight', CEREMONY],
  ['calm', CALM],
])('the award ceremony, %s', (_, plan) => {
  const at = (seconds: number) => ceremonyAt(seconds, 6, 4, plan);

  it('keeps its parts in order and hardly longer than a minute', () => {
    const { owl, flight, doors, arrive, count, breath, ask, reveal, home, wish, end } = plan;
    const moments = [owl, flight, doors, arrive, count, count + 5 * plan.each, breath, breath + WAVE, ask, ask + 3 * plan.askEach, reveal, home, wish, end];
    expect(moments).toEqual([...moments].sort((a, b) => a - b));
    expect(end).toBeLessThan(63);
  });

  it('counts every standing once, and the last one only shortly before the reveal', () => {
    let steps = 0;
    for (let seconds = 0; seconds <= plan.end; seconds += 0.05) {
      const now = at(seconds).steps;
      expect(now - steps).toBeGreaterThanOrEqual(0);
      if (plan.each) expect(now - steps).toBeLessThanOrEqual(1);
      steps = now;
    }
    expect(steps).toBe(10);
    expect(at(plan.breath).steps).toBe(6);
    expect(at(plan.reveal - 0.01).steps).toBe(10);
  });

  it('tells nothing before the reveal, and leaves the hall lit', () => {
    expect(at(plan.reveal - 0.01).since).toBeLessThan(0);
    expect(at(plan.reveal - 0.01).out).toBe(1);
    expect(at(plan.reveal - 0.01).waver).toBeCloseTo(1);
    for (const seconds of [plan.end, 1000]) expect(at(seconds)).toMatchObject({ steps: 10, out: 0, waver: 0 });
  });
});
