import { describe, expect, it } from 'vitest';
import { CALM, CEREMONY, ceremonyAt, WAVE } from './finale';

describe.each([
  ['with the flight', CEREMONY, 6, 4],
  ['calm', CALM, 6, 4],
  ['with the fewest evenings', CEREMONY, 1, 1],
  ['with the most evenings', CEREMONY, 7, 6],
])('the award ceremony, %s', (_, plan, evenings, questions) => {
  const at = (seconds: number) => ceremonyAt(seconds, evenings, questions, plan);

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
    expect(steps).toBe(evenings + questions);
    expect(at(plan.breath).steps).toBe(evenings);
    expect(at(plan.reveal - 0.01).steps).toBe(evenings + questions);
  });

  it('tells nothing before the reveal, and leaves the hall lit', () => {
    expect(at(plan.reveal - 0.01).since).toBeLessThan(0);
    expect(at(plan.reveal - 0.01).out).toBe(1);
    expect(at(plan.reveal - 0.01).waver).toBeCloseTo(1);
    for (const seconds of [plan.end, 1000]) expect(at(seconds)).toMatchObject({ steps: evenings + questions, out: 0, waver: 0 });
  });
});
