import { describe, expect, it } from 'vitest';
import defaults from '../config/evenings.json';
import { chosenDay, follow, LIMITS, move, type PlannedEvening, propose, resize, restart, spread } from './plan';

const monday = new Date('2026-12-28T21:00');

describe('the plan', () => {
  const startsOf = (evenings: readonly PlannedEvening[]) => evenings.map(({ start }) => start);
  const RELEASES = ['2026-12-25T20:15', '2027-01-04T20:15', '2027-01-11T20:15', '2027-01-18T20:15', '2027-01-25T20:15', '2027-02-01T20:15', '2027-02-08T20:15'];

  it('proposes the evenings on which the episodes come out', () => {
    expect(startsOf(propose(new Date('2026-12-01T12:00')).evenings)).toEqual(RELEASES);
    expect(startsOf(propose(new Date('2027-02-08T20:00')).evenings)).toEqual(RELEASES);
  });

  it('proposes one evening a week from a Monday that leaves the guest three days, once all episodes are out', () => {
    const from = (now: string) => startsOf(propose(new Date(now)).evenings).slice(0, 2);
    expect(from('2027-02-09T12:00')).toEqual(['2027-02-15T20:15', '2027-02-22T20:15']);
    expect(from('2027-02-13T12:00')).toEqual(['2027-02-22T20:15', '2027-03-01T20:15']);
    // Summer time begins on 28 March.
    expect(from('2027-03-19T12:00')).toEqual(['2027-03-22T20:15', '2027-03-29T20:15']);
  });

  it('starts late, but never before an episode is out', () => {
    const { evenings } = propose(monday);
    expect(startsOf(restart(evenings, monday))).toEqual([...RELEASES.slice(1), '2027-02-15T20:15']);
  });

  it('keeps the time, and the first day even if fewer evenings had to wait for more episodes', () => {
    const { evenings } = propose(monday);
    const anew = restart(evenings.map((evening) => ({ ...evening, start: evening.start.replace('20:15', '19:30') })), monday);
    expect(anew[0]!.start).toBe('2027-01-04T19:30');
    const first = chosenDay(anew[0]!);
    expect(first).toBe('2027-01-04');
    expect(resize(resize(anew, 3, first), 7, first)[0]!.start).toBe('2027-01-04T19:30');
  });

  it('moves only the evenings that would no longer come after each other', () => {
    expect(follow(['2027-01-02T20:15', ...RELEASES.slice(1, 3)])).toEqual(['2027-01-02T20:15', ...RELEASES.slice(1, 3)]);
    expect(follow(['2027-01-08T19:00', ...RELEASES.slice(1, 4)])).toEqual(['2027-01-08T19:00', '2027-01-15T19:00', '2027-01-22T19:00', '2027-01-29T19:00']);
  });

  it('has questions with real choices for as many evenings as there can be', () => {
    const all = [...defaults.questions, defaults.finale];
    expect(all).toHaveLength(LIMITS.evenings[1]);
    for (const questions of all) {
      expect(new Set(questions.map(({ id }) => id)).size).toBe(4);
      for (const { options } of questions) {
        expect(new Set(options).size).toBe(options.length);
        expect(options.length).toBeGreaterThanOrEqual(LIMITS.options[0]);
      }
    }
  });

  it('moves a time across midnight and the end of a year', () => {
    expect(move('2026-12-31T23:30', 60 * 60 * 1000)).toBe('2027-01-01T00:30');
  });

  it('spreads the episodes, the first evenings get more', () => {
    expect(spread(8, 7)).toEqual([2, 1, 1, 1, 1, 1, 1]);
    expect(spread(8, 3)).toEqual([3, 3, 2]);
    expect(spread(2, 4)).toEqual([1, 1, 1, 1]);
    expect(spread(20, 2)).toEqual([4, 4]);
  });

  it('keeps the finale and what is already planned when the number of evenings changes', () => {
    const { evenings } = propose(monday);
    const more = resize(evenings, 8);
    // The first two episodes came out on the same day, so the second evening is a week later.
    expect(startsOf(more)).toEqual([RELEASES[0], '2027-01-01T20:15', ...RELEASES.slice(1)]);
    expect(more.at(-1)).toMatchObject({ episodes: 1, questions: defaults.finale });
    expect(more[6]!.questions).toBe(defaults.questions[6]);
    expect(resize(more, 7)).toEqual(evenings);

    const own = [{ id: 'own', text: 'Wer schläft ein?', options: ['{ich}', '{gast}'] }];
    const fewer = resize([{ ...evenings[0]!, questions: own }, ...evenings.slice(1)], 2);
    expect(fewer.map(({ episodes }) => episodes)).toEqual([4, 4]);
    expect(fewer.map(({ questions }) => questions)).toEqual([own, defaults.finale]);
    // Two evenings have to wait for the fourth and the last episode. On the page the first date may be empty.
    expect(startsOf(fewer)).toEqual(['2027-01-11T20:15', '2027-02-08T20:15']);
    expect(startsOf(resize(fewer, 7))).toEqual(RELEASES);
    expect(startsOf(resize([{ ...evenings[0]!, start: '2027-01-08T19:00' }, ...evenings.slice(1)], 8)).slice(0, 3)).toEqual(['2027-01-08T19:00', '2027-01-15T19:00', '2027-01-22T19:00']);
    expect(startsOf(resize([{ ...evenings[0]!, start: '' }, ...evenings.slice(1)], 7))).toEqual(RELEASES);
  });
});
