import { CatmullRomCurve3, MathUtils, Vector3 } from 'three';

export const FLIGHT_SECONDS = 11;

/** Where the moon stands, on the overview between the hourglasses. The owl starts in front of it, as a silhouette. */
export const MOON_DIRECTION = new Vector3(-1.4, 39.6, -80).normalize();

// The gaps shrink towards the camera, so the owl grows at an even pace on screen.
const path = new CatmullRomCurve3(
  [
    new Vector3(-3.6, 35.8, -73),
    new Vector3(3.2, 22.6, -51),
    new Vector3(4.4, 10.4, -30),
    new Vector3(0.6, 3.4, -17),
    new Vector3(-0.75, 1, -9),
    new Vector3(0.2, 0.42, -5),
    new Vector3(0, 0.5, -2.9),
  ],
  false,
  'centripetal',
);

export interface FlightPose {
  position: Vector3;
  /** Rotation around the vertical axis, 0 faces the camera. */
  yaw: number;
  /** Positive lowers the beak. */
  pitch: number;
  /** Banking into the turn. */
  roll: number;
  /** 0 = gliding, 1 = beating the wings hard. */
  effort: number;
}

const headingAt = (u: number) => {
  const direction = path.getTangent(MathUtils.clamp(u, 0, 1));
  return { yaw: Math.atan2(direction.x, direction.z), pitch: Math.asin(-direction.y) };
};

/** The owl's pose at `progress` 0 (far away at the moon) to 1 (hovering in front of us). */
export function flightPose(progress: number): FlightPose {
  const t = MathUtils.clamp(progress, 0, 1);
  // A calm start in front of the moon, a long braking phase at the end.
  const u = 1 - (1 - t ** 1.35) ** 1.75;
  const arrival = MathUtils.smoothstep(t, 0.68, 0.96);
  const heading = headingAt(u);
  const turn = headingAt(u + 0.04).yaw - headingAt(u - 0.04).yaw;
  const glide = MathUtils.smoothstep(t, 0.28, 0.36) * (1 - MathUtils.smoothstep(t, 0.54, 0.62));

  return {
    position: path.getPoint(u),
    yaw: heading.yaw * (1 - arrival),
    // On arrival the owl rears up to brake.
    pitch: MathUtils.lerp(heading.pitch * 0.7, -0.72, arrival),
    roll: MathUtils.clamp(-turn * 1.4, -0.75, 0.75) * (1 - arrival),
    effort: 1 - glide,
  };
}
