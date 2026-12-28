import { MathUtils } from 'three';

/** Metres from the viewer. The boats enter below the picture and land at the foot of the castle rock. */
export const START = 9;
export const LANDING = { x: -5, distance: 385 };

/**
 * How far to the side the boats are at a distance, in metres. They follow each other on one winding line.
 * It swings wider the farther away it is, so the bends look equally wide from here.
 */
export function courseAt(distance: number) {
  const bend = 0.135 * distance * Math.sin(2.7 * Math.log(distance) - 1.2);
  return MathUtils.lerp(bend, LANDING.x, MathUtils.smoothstep(distance, 60, LANDING.distance));
}

/** Where the bow points, in radians: 0 is straight away from the viewer, positive to the right. */
export const headingAt = (distance: number) => Math.atan(courseAt(distance + 0.5) - courseAt(distance - 0.5));
