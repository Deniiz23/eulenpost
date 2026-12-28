import { describe, expect, it } from 'vitest';
import { daysUntil, type Evening, EVENINGS, formatCountdown, formatEpisodes, formatLongDay, formatTime, nextEvening } from './evenings';

// Fixed dates, so that moving an evening does not break the tests.
const first: Evening = { start: '2026-12-25T20:00:00+01:00', episodes: [1, 2], questions: [] };
const second: Evening = { start: '2027-01-04T20:00:00+01:00', episodes: [3], questions: [] };
const both = [first, second];

describe('evenings', () => {
  it('covers all eight episodes in order', () => {
    expect(EVENINGS.flatMap(({ episodes }) => episodes)).toEqual([1, 2, 3, 4, 5, 6, 7, 8]);
    const starts = EVENINGS.map(({ start }) => Date.parse(start));
    expect(starts).toEqual([...starts].sort((a, b) => a - b));
  });

  it('counts calendar days in Berlin, not hours', () => {
    expect(daysUntil(first, new Date('2026-12-24T23:59:00+01:00'))).toBe(1);
    expect(daysUntil(first, new Date('2026-12-25T00:01:00+01:00'))).toBe(0);
    // Still the 24th in UTC.
    expect(daysUntil(first, new Date('2026-12-24T23:30:00Z'))).toBe(0);
  });

  it('keeps an evening until its day is over', () => {
    expect(nextEvening(new Date('2026-12-24T18:00:00+01:00'), both)).toBe(0);
    expect(nextEvening(new Date('2026-12-25T23:30:00+01:00'), both)).toBe(0);
    expect(nextEvening(new Date('2026-12-26T00:30:00+01:00'), both)).toBe(1);
    expect(nextEvening(new Date('2027-01-05T12:00:00+01:00'), both)).toBe(-1);
  });

  it('lets the game decide when an evening is over', () => {
    const tonight = new Date('2026-12-25T23:30:00+01:00');
    const muchLater = new Date('2027-01-05T12:00:00+01:00');
    expect(nextEvening(tonight, both, [0])).toBe(1);
    expect(nextEvening(muchLater, both, [], [0])).toBe(0);
    expect(nextEvening(muchLater, both, [0], [1])).toBe(1);
    expect(nextEvening(tonight, both, [0, 1])).toBe(-1);
  });

  it('asks four questions every evening, as the overview promises', () => {
    expect(EVENINGS.map(({ questions }) => questions.length)).toEqual(EVENINGS.map(() => 4));
  });

  it('formats dates in German', () => {
    expect(formatLongDay(first)).toBe('Freitag, 25. Dezember');
    expect(formatTime(first)).toBe('20 Uhr');
    expect(formatTime({ ...first, start: '2026-12-25T19:30:00+01:00' })).toBe('19:30 Uhr');
    expect(formatEpisodes(first)).toBe('Folgen 1 und 2');
    expect(formatEpisodes(second)).toBe('Folge 3');
    const christmasEve = new Date('2026-12-24T18:00:00+01:00');
    expect(formatCountdown(first, christmasEve)).toBe('Morgen Abend');
    expect(formatCountdown(second, christmasEve)).toBe('In 11 Tagen');
    expect(formatCountdown(first, new Date('2027-01-01T12:00:00+01:00'))).toBe('Schon gesehen');
  });
});
