import { describe, expect, it } from 'vitest';
import { flightPose } from './flight';

const steps = Array.from({ length: 201 }, (_, i) => i / 200);

describe('flightPose', () => {
  it('starts far away and ends close, facing the camera', () => {
    expect(flightPose(0).position.length()).toBeGreaterThan(60);
    const end = flightPose(1);
    expect(end.position.length()).toBeLessThan(4);
    expect(end.yaw).toBeCloseTo(0);
    expect(end.roll).toBeCloseTo(0);
  });

  it('comes closer all the time', () => {
    const distances = steps.map((t) => flightPose(t).position.length());
    distances.slice(1).forEach((distance, i) => expect(distance).toBeLessThanOrEqual(distances[i]! + 1e-6));
  });

  it('never jumps in its rotation', () => {
    const poses = steps.map(flightPose);
    poses.slice(1).forEach((pose, i) => {
      const previous = poses[i]!;
      for (const axis of ['yaw', 'pitch', 'roll'] as const) {
        expect(Math.abs(pose[axis] - previous[axis])).toBeLessThan(0.12);
      }
    });
  });

  it('holds its pose outside the range', () => {
    expect(flightPose(-1)).toEqual(flightPose(0));
    expect(flightPose(2)).toEqual(flightPose(1));
  });
});
