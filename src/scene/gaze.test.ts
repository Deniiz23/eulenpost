import { describe, expect, it } from 'vitest';
import { createGaze, EYE_LIMIT } from './gaze';

const watch = (seconds: number, frame = 1 / 60) => {
  let seed = 7;
  const gaze = createGaze(() => (seed = (seed * 16807) % 2147483647) / 2147483647);
  return Array.from({ length: seconds / frame }, () => {
    gaze.update(frame, 1);
    return { head: { ...gaze.head }, eyes: { ...gaze.eyes }, blink: gaze.blink };
  });
};

describe('gaze', () => {
  it('looks around and comes back to the viewer', () => {
    const yaws = watch(60).map(({ head }) => head.yaw);
    expect(Math.max(...yaws.map(Math.abs))).toBeGreaterThan(0.25);
    expect(yaws.filter((yaw) => Math.abs(yaw) < 0.03).length).toBeGreaterThan(yaws.length * 0.3);
  });

  it('moves the head smoothly, also at a low frame rate', () => {
    for (const frame of [1 / 60, 1 / 20]) {
      const moments = watch(60, frame);
      moments.slice(1).forEach(({ head }, i) => expect(Math.abs(head.yaw - moments[i]!.head.yaw)).toBeLessThan(2 * frame));
    }
  });

  it('keeps the pupils inside the eyes', () => {
    for (const { eyes } of watch(60)) {
      expect(Math.abs(eyes.yaw)).toBeLessThanOrEqual(EYE_LIMIT.yaw);
      expect(Math.abs(eyes.pitch)).toBeLessThanOrEqual(EYE_LIMIT.pitch);
    }
  });

  it('blinks, but keeps the eyes open most of the time', () => {
    const blinks = watch(60).map(({ blink }) => blink);
    expect(Math.max(...blinks)).toBeGreaterThan(0.95);
    expect(blinks.filter((blink) => blink === 0).length).toBeGreaterThan(blinks.length * 0.75);
  });
});
