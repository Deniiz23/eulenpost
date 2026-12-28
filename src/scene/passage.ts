import { CatmullRomCurve3, MathUtils, Vector3 } from 'three';
import { CEREMONY } from './finale';

/**
 * Where the hall stands in the scene: its doors, at the height of its floor. It closes the upper ward behind the towers,
 * out of sight from the lake. The same place as HALL in `tools/castle/ward.py`.
 */
export const HALL = new Vector3(-7.5, 54, -400);
/** In the hall, from its doors: where the cup stands, and from where we look at it in the end. */
export const CUP = new Vector3(0, 1.5, -38);
export const SEAT = new Vector3(0, 1.75, -32.6);
const GAZE = new Vector3(0, 3.2, -38);
/** Seconds from the shore to the cup. */
const TAKES = CEREMONY.arrive - CEREMONY.flight;

const inHall = (x: number, y: number, z: number) => new Vector3(x, y, z).add(HALL);

// Low over the lake in a soft bend to the left, past the boats, which keep to their own winding line. Then one long arc to the right:
// up along the rock, close over the roof of the front, between the keep and the tower behind it, and low into the court. Through
// the doors and on to the cup we stay no higher than an eye would. Over the lake the bow turns as evenly as a wave: to the left
// until a hundred metres out, then to the right until the spires.
const path = new CatmullRomCurve3(
  [
    new Vector3(0, 0, 0),
    new Vector3(-0.01, -0.5, -8),
    new Vector3(-0.03, -0.85, -14),
    new Vector3(-0.09, -0.8, -20),
    new Vector3(-0.19, -0.4, -26),
    new Vector3(-0.35, -0.25, -32),
    new Vector3(-0.67, 0, -40),
    new Vector3(-1.25, 0.4, -50),
    new Vector3(-2.22, 1, -62),
    new Vector3(-3.6, 2, -75),
    new Vector3(-6.85, 4.3, -100),
    new Vector3(-10.3, 8, -125),
    new Vector3(-13.4, 14, -150),
    new Vector3(-15.6, 22, -175),
    new Vector3(-16.6, 31.5, -200),
    new Vector3(-16.8, 42, -225),
    new Vector3(-16.2, 53, -250),
    new Vector3(-15.25, 61, -270),
    new Vector3(-14, 67.7, -288),
    new Vector3(-13.05, 70.5, -299),
    new Vector3(-12, 71.4, -309),
    new Vector3(-10.75, 71.1, -319),
    new Vector3(-9.55, 70, -328),
    new Vector3(-8.5, 68.2, -338),
    new Vector3(-7.8, 65.4, -349),
    new Vector3(-7.52, 61, -360),
    new Vector3(-7.5, 57.3, -370),
    new Vector3(-7.5, 55.8, -379),
    new Vector3(-7.5, 55.9, -386),
    inHall(0, 2.2, 8),
    inHall(0, 2.1, 0),
    inHall(0, 2, -12),
    inHall(0, 1.85, -24),
    inHall(SEAT.x, SEAT.y, SEAT.z),
  ],
  false,
  'centripetal',
);
// Fine enough that the pace does not ripple from one division to the next.
path.arcLengthDivisions = 4000;
const length = path.getLength();
const along = (metres: number) => MathUtils.clamp(metres / length, 0, 1);

/** Metres we have flown when we are this far from the shore. */
const where = (z: number) => {
  let [before, after] = [0, length];
  while (after - before > 0.005) {
    const middle = (before + after) / 2;
    if (path.getPointAt(along(middle)).z > z) before = middle;
    else after = middle;
  }
  return before;
};
/** Metres we have flown when we pass the doors. */
const DOORS = where(HALL.z);

/** A curve through all points (seconds and a value) that never turns back between them (Fritsch and Carlson). */
const paced = (points: readonly (readonly [number, number])[]) => {
  const slopes = points.slice(1).map(([t, value], i) => (value - points[i]![1]) / (t - points[i]![0]));
  // It is level at both ends.
  const speeds = points.map((_, i) => (i === 0 || i === slopes.length || slopes[i - 1]! * slopes[i]! <= 0 ? 0 : (2 * slopes[i - 1]! * slopes[i]!) / (slopes[i - 1]! + slopes[i]!)));
  return (t: number) => {
    const next = points.findIndex(([from]) => from > t);
    const i = next < 0 ? slopes.length - 1 : Math.max(next - 1, 0);
    const [from, value] = points[i]!;
    const width = points[i + 1]![0] - from;
    const x = MathUtils.clamp((t - from) / width, 0, 1);
    const [x2, x3] = [x * x, x * x * x];
    return (2 * x3 - 3 * x2 + 1) * value + (x3 - 2 * x2 + x) * width * speeds[i]! + (-2 * x3 + 3 * x2) * points[i + 1]![1] + (x3 - x2) * width * speeds[i + 1]!;
  };
};

/** Seconds of the flight at which we hover eight metres before the doors. */
const HOVERS = 18.5;
/**
 * Seconds and how fast we fly then, up to the doors. We follow the owl slowly past the boats, gather speed over the open lake
 * and lose it on the way up. From the spires we brake evenly, down into the court, and ever more softly before the doors.
 */
const speed = paced([
  [0, 0],
  [1, 2.5],
  [2, 8],
  [3, 16],
  [4, 25],
  [5, 34],
  [6, 41],
  [7, 44],
  [8, 44],
  [9, 42],
  [10, 38],
  [11, 33],
  [11.7, 29.5],
  [12.7, 23.5],
  [13.7, 17.5],
  [14.7, 11],
  [15.5, 6.4],
  [16.3, 3.2],
  [17.1, 1.5],
  [17.8, 0.95],
  [HOVERS, 1.1],
]);
/** Every 0.4 seconds, the metres flown by then at that speed, stretched so that they end where we hover. */
const approach = (() => {
  const sums = [0];
  for (let i = 1; i <= HOVERS * 100; i += 1) sums.push(sums[i - 1]! + speed((i - 0.5) / 100) / 100);
  return Array.from({ length: Math.ceil(HOVERS / 0.4) }, (_, i) => [i * 0.4, (sums[i * 40]! / sums.at(-1)!) * (DOORS - 8)] as const);
})();
/**
 * Seconds and metres flown by then. Before the closed doors we all but halt: close enough to recognise the beasts on them
 * and to see them open.
 */
const travelled = paced([...approach, [HOVERS, DOORS - 8], [21.4, DOORS - 3.8], [22.4, DOORS], [24.6, DOORS + 12.5], [26.4, DOORS + 20.5], [28.2, DOORS + 27], [TAKES, length]]);

/** Where the bow points, in radians, positive to the left. */
const headingAt = (seconds: number) => {
  const bow = path.getTangentAt(along(travelled(seconds)));
  return Math.atan2(-bow.x, -bow.z);
};
/** How fast it turns, over a second. */
const turnAt = (seconds: number) => headingAt(seconds + 0.5) - headingAt(seconds - 0.5);
/** The same, averaged over 1.2 seconds so that the camera does not jerk. */
const leanAt = (seconds: number) => [-0.6, -0.3, 0, 0.3, 0.6].reduce((sum, off) => sum + turnAt(seconds + off) / 5, 0);

/** What we look at from the lake: the gap between the spires, below the moon. Low over the water the eye stays lower, with the boats and the foot of the rock. */
const SPIRES = new Vector3(-10.6, 74, -316);
const ROCK = new Vector3(-10.6, 28, -316);
/** How high on the front of the hall we look, by the metres to its doors: over its gable from afar, at the carving above the doors in the end. */
const aim = paced([
  [8, 4],
  [14, 5.6],
  [19, 7],
  [40, 12.5],
  [60, 17.5],
  [84, 20],
]);

/**
 * The flight from the shore into the hall.
 * @param t 0 at the shore, 1 before the cup
 */
export function passageAt(t: number) {
  const seconds = MathUtils.clamp(t, 0, 1) * TAKES;
  const metres = travelled(seconds);
  const position = path.getPointAt(along(metres));
  /** Metres to the doors, negative once we are through. */
  const toDoors = DOORS - metres;

  // We look ahead: first to the spires, then to the hall, and down its front as we sink into the court.
  const target = SPIRES.clone().lerp(ROCK, MathUtils.smoothstep(-position.z, 2, 24) * (1 - MathUtils.smoothstep(-position.z, 46, 150)));
  target.lerp(inHall(0, aim(toDoors), 0), MathUtils.smoothstep(-position.z, 200, 317));
  // Before the doors we look at their middle, in the hall at the cup. Sixteen metres ahead, and a little up.
  const ahead = inHall(0, 2.7, position.z - HALL.z - 16);
  ahead.lerp(inHall(GAZE.x, GAZE.y, GAZE.z), MathUtils.smoothstep(metres, DOORS - 4, length - 4));
  ahead.y += 2.4 * MathUtils.smoothstep(toDoors, -2, 7);
  target.lerp(ahead, 1 - MathUtils.smoothstep(toDoors, 8.5, 12));

  return {
    position,
    target,
    /** We lean into a bend as a bird does, the faster it turns, the more. Radians, positive to the left. */
    roll: MathUtils.clamp(1.25 * leanAt(seconds), -0.14, 0.14) * MathUtils.smoothstep(toDoors, 20, 60),
    toDoors,
    /** How far the doors stand open. They are open before we could touch them. */
    doors: 1 - MathUtils.smootherstep(toDoors, 3, 8.2),
  };
}

/** What the owl does before the closed doors, in seconds of the flight and places in the hall: its light passes over all four beasts, then it waits above them. */
const BEFORE_DOORS: readonly (readonly [number, number, number, number])[] = [
  [14.7, -0.6, 2.4, 6.5],
  [15.8, -2.4, 3.2, 2.4],
  [16.5, -0.9, 3.1, 1.5],
  [17.2, 0.9, 3.2, 1.5],
  [17.9, 1.6, 4.7, 1.5],
  [18.6, 0.3, 5.9, 1.2],
  [20.5, 0, 5.9, 1.1],
];
const waiting = new CatmullRomCurve3(BEFORE_DOORS.map(([, x, y, z]) => inHall(x, y, z)), false, 'centripetal');
waiting.arcLengthDivisions = 40 * (BEFORE_DOORS.length - 1);
/** Metres the owl has flown before the doors by then. */
const swept = paced(BEFORE_DOORS.map(([seconds], i) => [seconds, waiting.getLengths()[40 * i]!]));

/** Seconds, and how many metres the owl is ahead of us then. It sets out before we do. */
const leads = paced([
  [CEREMONY.owl - CEREMONY.flight, 4.5],
  [0, 6],
  [3.2, 7.5],
  [5.5, 10],
  [11.4, 10],
  [13.4, 13],
  // It brakes before the doors as softly as we do, and gets there first.
  [14.6, 13.2],
  [15.2, 10.8],
  // While it waits above the doors, it is no further ahead than this.
  [20, 7.5],
  [22.4, 10],
]);
/** In the hall the owl leaves our path and flies on to the cup: where it turns off, where it ends, and how far that is. */
const TURNS_OFF = DOORS + 26;
const ABOVE_CUP = inHall(CUP.x, CUP.y + 2, CUP.z);
const LAST = path.getPointAt(along(TURNS_OFF)).add(new Vector3(0, 1.5, 0)).distanceTo(ABOVE_CUP);
/** Seconds and metres the owl has flown by then: evenly ahead of us, and in the hall on to the cup, which it reaches before we come to rest. */
const flown = paced([
  ...Array.from({ length: 60 }, (_, i) => CEREMONY.owl - CEREMONY.flight + i * 0.4).map((seconds) => [seconds, travelled(seconds) + leads(seconds)] as const),
  [24.4, DOORS + 22.5],
  [26.2, DOORS + 32.4],
  [27.8, TURNS_OFF + LAST],
]);

/** Metres flown where the climb begins. */
const CLIMB = where(-150);

function owlPlace(t: number) {
  const seconds = Math.min(t, 1) * TAKES;
  const metres = flown(seconds);
  const there = MathUtils.smoothstep(metres, TURNS_OFF + LAST - 6, TURNS_OFF + LAST);
  /** Over the lake the owl is as small as everything there. From the climb on it grows, otherwise an upright screen would hardly show it between the towers. */
  const size = MathUtils.lerp(0.5, 1, MathUtils.smoothstep(metres, CLIMB, DOORS - 26));
  // Above our line of sight, then straight to the cup.
  const position = path.getPointAt(along(Math.min(metres, TURNS_OFF)));
  position.y += 1.5 * size;
  position.lerp(ABOVE_CUP, MathUtils.clamp((metres - TURNS_OFF) / LAST, 0, 1));
  position.lerp(waiting.getPointAt(MathUtils.clamp(swept(seconds) / waiting.getLength(), 0, 1)), MathUtils.smoothstep(seconds, 14.6, 15.6) * (1 - MathUtils.smoothstep(seconds, 20.2, 21.7)));
  return { position, there, size };
}

/**
 * The owl of light flies ahead of us.
 * @param t as for `passageAt`, and below 0 while the owl sets out alone
 */
export function owlAt(t: number) {
  const { position, there, size } = owlPlace(t);
  // Metres in a second, over a moment long enough to turn softly.
  const way = owlPlace(Math.min(t + 0.008, 1)).position.sub(owlPlace(t - 0.008).position).multiplyScalar(1 / (0.016 * TAKES));
  // While it waits, it looks at the doors.
  const [ahead, speed] = [way.z - 1.5, Math.hypot(way.x, way.z - 1.5)];
  return {
    position,
    yaw: Math.atan2(way.x, ahead),
    pitch: -Math.atan2(way.y, speed) * 0.7,
    roll: 0,
    effort: 1,
    size,
    /** 1 once it has reached the cup and turned into its light. */
    there,
  };
}
