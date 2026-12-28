import { describe, expect, it } from 'vitest';
import { EVENINGS } from './evenings';
import { askedEvening, ceremonySteps, type EveningState, formatGains, gemLevels, isFinished, leaders, pendingEvenings, phaseOf, pointsFor, possessive, solvedEvenings, withNames } from './game';

const evening: EveningState = { closed: false, submitted: [false, false], tips: [null, null], solution: null };

describe('game', () => {
  it('tells the phase of an evening', () => {
    expect(phaseOf(evening, 0)).toBe('open');
    expect(phaseOf({ ...evening, submitted: [true, false] }, 0)).toBe('waiting');
    expect(phaseOf({ ...evening, submitted: [true, false] }, 1)).toBe('open');
    expect(phaseOf({ ...evening, submitted: [true, true], closed: true }, 0)).toBe('sealed');
    expect(phaseOf({ ...evening, closed: true, solution: {} }, 0)).toBe('solved');
  });

  it('formats the points of a solved evening', () => {
    const solved = { ...evening, tips: [{ a: 'Ja', b: 'Ja' }, { a: 'Nein', b: 'Nein' }], solution: { a: 'Ja', b: 'Ja' } };
    const state = { names: ['Moritz', 'Clara'], evenings: EVENINGS.map(() => solved) };
    expect(formatGains(state, 0)).toBe('Moritz +20, Clara +0');
    // The finale counts twice.
    expect(formatGains(state, EVENINGS.length - 1)).toBe('Moritz +40, Clara +0');
  });

  it('fills the hourglass from empty to full', () => {
    const most = 10 * 4 * 6 + 20 * 4;
    expect(gemLevels(0)).toEqual({ above: 1, below: 0 });
    expect(gemLevels(most)).toEqual({ above: 0, below: 1 });
    expect(gemLevels(10).below).toBeGreaterThan(0.08);
    expect(gemLevels(20).below).toBeGreaterThan(gemLevels(10).below);
  });

  it('gives points only once there is a solution', () => {
    expect(pointsFor({ a: 'Ja', b: 'Nein' }, { a: 'Ja', b: 'Ja' })).toBe(10);
    expect(pointsFor({ a: 'Ja' }, null)).toBe(0);
    expect(pointsFor(null, { a: 'Ja' })).toBe(0);
  });

  it('awards the cup only after every evening with tips is solved', () => {
    const solved = { ...evening, submitted: [true, true], solution: {} };
    const tipped = { ...evening, submitted: [true, false] };
    expect(isFinished({ evenings: [solved, solved] })).toBe(true);
    expect(isFinished({ evenings: [evening, solved] })).toBe(true);
    expect(isFinished({ evenings: [tipped, solved] })).toBe(false);
    expect(isFinished({ evenings: [solved, tipped] })).toBe(false);
  });

  it('remembers tipped evenings until they are solved', () => {
    const tipped = { ...evening, submitted: [false, true] };
    const solved = { ...evening, submitted: [true, true], solution: {} };
    expect(pendingEvenings({ evenings: [evening, evening] })).toEqual([]);
    expect(pendingEvenings({ evenings: [tipped, solved, tipped] })).toEqual([0, 2]);
    expect(solvedEvenings({ evenings: [tipped, solved, tipped] })).toEqual([1]);
  });

  it('finds the question that waits for an answer', () => {
    const page = { written: [], sentences: [], photos: [], questions: [null, 'Na?'], answers: [null, null] };
    const book = (...evenings: (typeof page)[]) => ({ evenings, wished: [], wishes: [] });
    expect(askedEvening({ me: 0, book: book({ ...page, answers: ['Ja', null] as never }, page) })).toBe(1);
    expect(askedEvening({ me: 1, book: book(page) })).toBe(-1);
  });

  it('lists the standings for the ceremony', () => {
    const [first, second] = EVENINGS.at(-1)!.questions.map(({ id }) => id) as [string, string];
    const solved = { ...evening, tips: [{ a: 'Ja' }, null], solution: { a: 'Ja' } };
    const last = { ...evening, tips: [{ [first]: 'x', [second]: 'y' }, { [first]: 'y', [second]: 'y' }], solution: { [first]: 'x', [second]: 'y' } };
    const before = EVENINGS.slice(2).map(() => evening);
    expect(ceremonySteps({ evenings: [solved, ...before, last] })).toEqual([[10, 0], ...before.map(() => [10, 0]), [30, 0], [50, 20]]);
  });

  it('forms the German genitive of a name', () => {
    expect(possessive('Clara')).toBe('Claras');
    expect(possessive('Moritz')).toBe('Moritz’');
  });

  it('names the players in the options', () => {
    expect(withNames('{gast}', ['Ada', 'Ben'])).toBe('Ben');
    expect(withNames('Schläft {ich} vor {gast} ein?', ['Ada', 'Ben'])).toBe('Schläft Ada vor Ben ein?');
    expect(withNames('Niemand', ['Ada', 'Ben'])).toBe('Niemand');
  });

  it('gives the cup to both after a tie', () => {
    expect(leaders({ points: [40, 30] })).toEqual([0]);
    expect(leaders({ points: [40, 40] })).toEqual([0, 1]);
  });
});
