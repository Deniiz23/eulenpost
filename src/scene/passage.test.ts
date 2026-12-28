import { MathUtils, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import { courseAt } from './course';
import { CEREMONY, DOORS_TAKE } from './finale';
import { HALL, owlAt, passageAt, SEAT } from './passage';
import { WATER_LEVEL, WORLD } from './water';

const TAKES = CEREMONY.arrive - CEREMONY.flight;
/** Every hundredth of a second of the flight. */
const seconds = Array.from({ length: TAKES * 100 + 1 }, (_, i) => i / 100);
const at = (second: number) => passageAt(second / TAKES);
const owl = (second: number) => owlAt(second / TAKES);
/** Metres in a second. */
const speed = (second: number) => at(second + 0.05).position.distanceTo(at(second - 0.05).position) / 0.1;
/** Where we look, in degrees: to the left of the far shore, and above the horizon. */
const gaze = (second: number) => {
  const { position, target } = at(second);
  const line = target.sub(position).normalize();
  return { left: MathUtils.radToDeg(Math.atan2(-line.x, -line.z)), up: MathUtils.radToDeg(Math.asin(line.y)) };
};

describe('the flight into the hall', () => {
  it('leads from the shore to the place before the cup', () => {
    expect(passageAt(0).position.length()).toBeCloseTo(0);
    expect(passageAt(1).position.distanceTo(SEAT.clone().add(HALL))).toBeCloseTo(0);
    expect(passageAt(1).target.z).toBeLessThan(passageAt(1).position.z);
  });

  it('never turns back, never jumps and never touches the water', () => {
    let before = at(0).position;
    for (const second of seconds) {
      const { position } = at(second);
      expect(position.z).toBeLessThanOrEqual(before.z + 1e-9);
      expect(position.distanceTo(before)).toBeLessThan(0.46);
      expect(position.y).toBeGreaterThan(WATER_LEVEL * WORLD + 1.5);
      before = position;
    }
  });

  it('stays low: just over the roof, down in the court, and level through the hall', () => {
    let before = Infinity;
    for (const second of seconds) {
      const { position, toDoors } = at(second);
      const height = position.y - HALL.y;
      expect(height).toBeLessThan(17.6);
      if (toDoors < 30) expect(height).toBeLessThan(3.5);
      if (toDoors > 0) continue;
      expect(height).toBeLessThanOrEqual(before);
      expect(Math.abs(gaze(Math.min(second, TAKES - 3)).up)).toBeLessThan(8);
      before = height;
    }
  });

  it('gathers speed softly and loses it softly', () => {
    for (const second of seconds.filter((second) => second > 0.2 && second < TAKES - 0.2)) {
      expect(speed(second)).toBeLessThan(46);
      // Metres in a second, each second.
      const gain = (speed(second + 0.1) - speed(second - 0.1)) / 0.2;
      expect(gain).toBeLessThan(11);
      expect(gain).toBeGreaterThan(-8);
    }
    // Before the doors we all but halt, and take our time to get that slow.
    const slowerThan = (limit: number) => seconds.find((second) => second > 10 && speed(second) < limit)!;
    expect(slowerThan(1.2) - slowerThan(6.4)).toBeGreaterThan(1.7);
    expect(speed(19)).toBeLessThan(1.5);
  });

  it('turns the eye slowly, and hardly at all to the side', () => {
    // In the end the camera comes to rest level before the cup, whatever we look at here: award.ts.
    for (const second of seconds.filter((second) => second > 0.2 && second < TAKES - 4.8)) {
      const [before, after] = [gaze(second - 0.1), gaze(second + 0.1)];
      expect(Math.abs(after.up - before.up) / 0.2).toBeLessThan(9);
      expect(Math.abs(after.left - before.left) / 0.2).toBeLessThan(2.5);
    }
  });

  it('leans into its bends like a bird, and is level before the doors', () => {
    for (const second of seconds) {
      const { roll, toDoors } = at(second);
      expect(Math.abs(MathUtils.radToDeg(roll))).toBeLessThan(8);
      // Degrees within a tenth of a second.
      expect(Math.abs(MathUtils.radToDeg(at(second + 0.1).roll - roll))).toBeLessThan(0.8);
      if (toDoors < 20) expect(roll).toBeCloseTo(0);
    }
    // To the left over the lake, to the right on the way up to the spires.
    expect(MathUtils.radToDeg(at(4.5).roll)).toBeGreaterThan(3);
    expect(MathUtils.radToDeg(at(8).roll)).toBeLessThan(-3);
  });

  it('streaks past the boats without touching one', () => {
    // Wherever a boat is on its line, it fits into a drum: 2.2 metres of the flight across, and up to the top of its lantern.
    const line = Array.from({ length: 753 }, (_, i) => 9 + i * 0.5).map((metres) => [courseAt(metres) * WORLD, -metres * WORLD] as const);
    const room = ({ x, y, z }: Vector3) => Math.min(...line.map(([across, away]) => Math.hypot(Math.max(Math.hypot(x - across, z - away) - 1.1, 0), Math.max(y - (WATER_LEVEL * WORLD + 0.95), 0))));
    const nearest = Math.min(...seconds.filter((second) => second < 8).map((second) => room(at(second).position)));
    expect(nearest).toBeGreaterThan(0.7);
    expect(nearest).toBeLessThan(1.5);
    expect(Math.min(...seconds.filter((second) => second < 8).map((second) => room(owl(second).position)))).toBeGreaterThan(0.7);
  });

  it('passes through open doors, between their posts and above the floor', () => {
    const through = seconds.map(at).filter(({ toDoors }) => Math.abs(toDoors) < 3);
    expect(through.length).toBeGreaterThan(3);
    for (const { position, doors } of through) {
      expect(doors).toBe(1);
      expect(Math.abs(position.x - HALL.x)).toBeLessThan(0.5);
      expect(position.y - HALL.y).toBeGreaterThan(1.8);
      expect(position.y - HALL.y).toBeLessThan(4);
    }
    expect(passageAt(0).doors).toBe(0);
  });

  it('opens the doors while the page plays their sound', () => {
    const doorsAt = (second: number) => at(second - CEREMONY.flight).doors;
    expect(doorsAt(CEREMONY.doors)).toBeLessThan(0.15);
    expect(doorsAt(CEREMONY.doors + DOORS_TAKE)).toBeGreaterThan(0.9);
  });

  it('gives time to look at the closed doors, and lets the owl through open ones', () => {
    const looking = seconds.map(at).filter(({ toDoors, doors }) => toDoors < 12 && doors < 0.1);
    expect(looking.length / 100).toBeGreaterThan(3);
    const passing = seconds.find((second) => owl(second).position.z < HALL.z)!;
    expect(at(passing).doors).toBeGreaterThan(0.5);
  });

  it('lets the light of the owl pass over every beast while the doors are closed', () => {
    const closed = seconds.filter((second) => at(second).toDoors < 14 && at(second).doors < 0.1).map((second) => owl(second).position.sub(HALL));
    expect(Math.min(...closed.map(({ z }) => z))).toBeGreaterThan(1);
    for (const x of [-1.6, -0.6, 0.6, 1.6]) expect(Math.min(...closed.map((place) => place.distanceTo(new Vector3(x, 2.5, 0))))).toBeLessThan(2);
  });

  it('keeps the owl evenly ahead of us until it reaches the cup', () => {
    const ahead = (second: number) => owl(second).position.distanceTo(at(second).position);
    for (const second of seconds.filter((second) => second > 0.2 && owl(second).there === 0)) {
      expect(owl(second).position.z).toBeLessThan(at(second).position.z - 4);
      expect(ahead(second)).toBeGreaterThan(5);
      expect(ahead(second)).toBeLessThan(14);
      // It never darts off, and never jumps.
      expect(Math.abs(ahead(second + 1) - ahead(second))).toBeLessThan(4.5);
      expect(owl(second).position.distanceTo(owl(second - 0.01).position)).toBeLessThan(0.46);
    }
    expect(owl(TAKES).there).toBe(1);
    expect(owl(9).there).toBe(0);
  });

  it('has a place for the owl in every frame, however its time is rounded', () => {
    // Safari counts whole milliseconds. Added up frame by frame they come out a hair before a round number.
    const hairs = Array.from({ length: 8 }, (_, i) => (i + 1) * 1.3e-13);
    expect(() => seconds.forEach((second) => hairs.forEach((hair) => owl(second - hair)))).not.toThrow();
  });
});
