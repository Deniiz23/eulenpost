import { MathUtils } from 'three';

/*
 * Where the owl looks. Its eyes jump to a target first and the head follows,
 * while the eyes swing back to the middle. Angles in radians: positive yaw is
 * to the right of the picture, positive pitch is down.
 */

interface Target {
  yaw: number;
  pitch: number;
  /** Tilts the head to one side, as owls do when they are curious. */
  roll: number;
}

const VIEWER: Target = { yaw: 0, pitch: 0, roll: 0 };
const GLANCES: Target[] = [
  { yaw: -0.44, pitch: 0.03, roll: 0 },
  { yaw: 0.42, pitch: 0.05, roll: 0 },
  { yaw: 0.26, pitch: 0.2, roll: 0.06 },
  { yaw: 0, pitch: 0.24, roll: 0 },
  { yaw: 0.06, pitch: 0, roll: 0.34 },
  { yaw: -0.06, pitch: 0, roll: -0.3 },
];

export const EYE_LIMIT = { yaw: 0.26, pitch: 0.17 };
const HEAD_SHARE = 0.82;
const HEAD_SPEED = 7.5;
const EYE_SPEED = 30;
/** In flight the owl keeps an eye on its way. */
const GLANCE_IN_FLIGHT = 0.4;

export function createGaze(random: () => number = Math.random) {
  const between = (low: number, high: number) => MathUtils.lerp(low, high, random());

  const head = { yaw: 0, pitch: 0, roll: 0 };
  const speed = { yaw: 0, pitch: 0, roll: 0 };
  const eyes = { yaw: 0, pitch: 0 };
  let target = VIEWER;
  let hold = between(1.5, 2.5);
  let untilBlink = between(1, 3);
  let blinkSeconds = 0.2;
  let blinkTime = Infinity;

  const startBlink = () => {
    // Now and then a slow blink.
    blinkSeconds = random() < 0.18 ? 0.95 : 0.21;
    blinkTime = 0;
    untilBlink = between(2.2, 5.5);
  };

  return {
    head,
    eyes,
    /** 0 = eyes open, 1 = closed */
    blink: 0,
    /** @param presence 0 in flight, 1 while hovering in front of the viewer */
    update(seconds: number, presence: number) {
      hold -= seconds;
      if (hold <= 0) {
        const looksAway = target === VIEWER;
        target = looksAway ? GLANCES[Math.floor(random() * GLANCES.length)]! : VIEWER;
        hold = looksAway ? between(0.8, 1.9) : between(1.6, 3.6);
        if (random() < 0.45) startBlink();
      }

      const reach = MathUtils.lerp(GLANCE_IN_FLIGHT, 1, presence);
      for (const axis of ['yaw', 'pitch', 'roll'] as const) {
        const share = axis === 'roll' ? 1 : HEAD_SHARE;
        const pull = HEAD_SPEED ** 2 * (target[axis] * reach * share - head[axis]) - 2 * HEAD_SPEED * speed[axis];
        speed[axis] += pull * seconds;
        head[axis] += speed[axis] * seconds;
      }
      for (const axis of ['yaw', 'pitch'] as const) {
        const wanted = MathUtils.clamp(target[axis] * reach - head[axis], -EYE_LIMIT[axis], EYE_LIMIT[axis]);
        eyes[axis] = MathUtils.damp(eyes[axis], wanted, EYE_SPEED, seconds);
      }

      untilBlink -= seconds;
      if (untilBlink <= 0) startBlink();
      blinkTime += seconds;
      const phase = Math.min(blinkTime / blinkSeconds, 1);
      this.blink = phase < 0.35 ? MathUtils.smoothstep(phase, 0, 0.35) : 1 - MathUtils.smoothstep(phase, 0.35, 1);
    },
  };
}
