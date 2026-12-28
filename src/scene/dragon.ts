import {
  AdditiveBlending,
  BufferGeometry,
  CatmullRomCurve3,
  CubicInterpolant,
  DataTexture,
  DoubleSide,
  Float32BufferAttribute,
  FloatType,
  Group,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  MathUtils,
  Mesh,
  RGBAFormat,
  ShaderMaterial,
  Vector2,
  Vector3,
} from 'three';
import { COOL, createSquare, EMBER, FIRE, type FireUniforms, random, scatter, STREAK, STREAK_LIGHT, within } from './fire';

/*
 * The dragon of sparks. Its body follows the path of its head like a snake, so the shaders need only a
 * table of that path to place every part, now or at the moment a spark left it.
 *
 * Its own space: x to the side, y towards its back, z ahead. A bone says how far behind the base of
 * the skull a point rides (in metres), and which joint moves it.
 */

/** Seconds from the first glow behind the cup until it bursts. */
export const DRAGON_TAKES = 6.8;
/** It has spread its wings and roars. */
export const ROARS = 2.2;

/** Seconds, where the head is, and where its back points to. */
const COURSE = [
  [-0.9, 0, -14, -45.8, 0, 0, -1],
  [0, 0, -5.3, -45.8, 0, 0, -1],
  [0.55, 0, -0.6, -45.8, 0, 0, -1],
  [1.1, 0, 4.2, -45.7, 0, 0.1, -1],
  [1.65, 0, 6.4, -45.2, 0, 0.6, -0.8],
  [2.1, 0, 7, -44.4, 0, 1, -0.3],
  [2.5, 0, 7.1, -43.7, 0, 1, 0],
  [2.95, 0, 6.95, -42.8, 0, 1, 0],
  [3.3, -0.6, 6.5, -41.3, 0.3, 1, 0],
  [3.65, -1.7, 5.5, -39.1, 0.7, 0.8, 0],
  [4, -0.8, 4.45, -37.2, 0.5, 0.7, -0.6],
  [4.3, 1.1, 4.55, -37.5, -0.4, 0.8, -0.6],
  [4.6, 2.3, 5.6, -39.9, -0.8, 0.7, -0.2],
  [4.95, 1.6, 6.6, -43, -0.7, 0.8, 0.1],
  [5.3, 0, 6.9, -44.7, -0.3, 0.9, 0.6],
  [5.65, -1.2, 6.3, -43.6, 0.6, 0.8, 0.3],
  [6.05, -0.75, 5, -40.7, 0.3, 1, 0],
  [6.4, -0.2, 3.85, -37.4, 0, 1, 0],
  [DRAGON_TAKES, 0, 2.95, -33.6, 0, 1, 0],
] as const;

/** Seconds, wingbeats so far, how wide they are, how high the wings are held, how far they are spread, how far the mouth is open, how far the head is bowed, how far the wings are turned against the wind. */
const MOOD = [
  [0, 0, 0.1, 1.2, 0, 0, 2, 0.2],
  [1, 0, 0.1, 1.2, 0, 0.15, 2, 0.2],
  [1.6, 0.45, 0.6, 0.5, 0.8, 0.25, 1.55, 0.2],
  [2, 0.95, 0.5, 0.25, 1, 0.3, 1.1, 0.2],
  [ROARS, 1.02, 0.3, 0.2, 1, 0.9, 1, 0.2],
  [2.9, 1.5, 0.35, 0.2, 1, 0.9, 0.8, 0.25],
  [3.4, 2.4, 0.5, 0.2, 1, 0.8, 0.1, 0.3],
  [4.1, 3.3, 0.45, 0.15, 1, 0.35, 0, 0.2],
  [4.8, 4.3, 0.6, 0.2, 1, 0.2, 0, 0.2],
  [5.5, 5.4, 0.55, 0.35, 1, 0.35, 0, 0.5],
  [6.2, 6, 0.35, 0.5, 1, 0.8, 0.05, 0.75],
  [DRAGON_TAKES, 6.3, 0.2, 0.55, 1, 1, 0, 0.75],
] as const;

/** Scale of the dragon. All its other measures apply before scaling. */
const SIZE = 1.4;
const LENGTH = 5.3;
/** Metres behind the skull. */
const SHOULDER = 1.42;
const HIP = 2.6;
/** Half the width of the back between the wings. */
const ROOT = 0.14;
const SAMPLES = 512;
const RATE = (SAMPLES - 1) / DRAGON_TAKES;

/** A smooth curve through rows of numbers. The first number of each row is its position on the curve. */
const through = (rows: readonly (readonly number[])[]) => {
  const curve = new CubicInterpolant(Float64Array.from(rows, ([at]) => at!), Float64Array.from(rows.flatMap(([, ...values]) => values)), rows[0]!.length - 1);
  return (at: number): number[] => Array.from(curve.evaluate(MathUtils.clamp(at, rows[0]![0]!, rows.at(-1)![0]!)));
};
const courseAt = through(COURSE);
const moodAt = through(MOOD);

/** Where the head is, in metres of the hall. */
export const headAt = (time: number) => new Vector3().fromArray(courseAt(time));

/** The path of the head in equal steps of distance, then the values of MOOD in equal steps of time. */
const writeCourse = () => {
  const [begins, FINE] = [COURSE[0][0], 4000];
  const times = Array.from({ length: FINE + 1 }, (_, i) => begins + (i / FINE) * (DRAGON_TAKES - begins));
  const places = times.map(headAt);
  const travelled = [0];
  places.slice(1).forEach((place, i) => travelled.push(travelled[i]! + place.distanceTo(places[i]!)));
  const step = travelled.at(-1)! / (SAMPLES - 1);
  const data = new Float32Array(SAMPLES * 5 * 4);
  const put = (row: number, i: number, values: readonly number[]) => data.set(values, (row * SAMPLES + i) * 4);
  let at = 0;
  for (let i = 0; i < SAMPLES; i += 1) {
    while (at < FINE - 1 && travelled[at + 1]! < i * step) at += 1;
    const ahead = places[Math.min(at + 12, FINE)]!.clone().sub(places[Math.max(at - 12, 0)]!).normalize();
    const back = new Vector3().fromArray(courseAt(times[at]!), 3);
    back.addScaledVector(ahead, -back.dot(ahead)).normalize();
    put(0, i, places[at]!.toArray());
    put(1, i, ahead.toArray());
    put(2, i, back.toArray());

    const time = i / RATE;
    const [beats, width, held, spread, gape, bow, sail] = moodAt(time) as [number, number, number, number, number, number, number];
    const swing = (late: number) => width * Math.sin((beats - late) * 2 * Math.PI);
    // The tips of the wings follow late, and the body sinks and rises against the beat.
    put(3, i, [travelled[Math.round(((time - begins) / (DRAGON_TAKES - begins)) * FINE)]!, held + swing(0), swing(0.2) * 0.34 - 0.05, MathUtils.clamp(spread, 0, 1)]);
    put(4, i, [gape, bow, -0.12 * swing(0.08), sail]);
  }
  const texture = new DataTexture(data, SAMPLES, 5, RGBAFormat, FloatType);
  texture.needsUpdate = true;
  return { texture, step };
};

const POSE = /* glsl */ `
  uniform sampler2D course;
  uniform float stride, now;
  vec4 read(float at, int row) {
    at = clamp(at, 0.0, ${(SAMPLES - 1).toFixed(1)});
    int i = int(at);
    return mix(texelFetch(course, ivec2(i, row), 0), texelFetch(course, ivec2(min(i + 1, ${SAMPLES - 1}), row), 0), at - float(i));
  }
  mat2 turned(float angle) { return mat2(cos(angle), sin(angle), -sin(angle), cos(angle)); }
  /** @param bone metres behind the skull, and the joint: 1 wing, 2 head, 3 jaw */
  vec3 pose(vec3 local, vec2 bone, float seconds, out mat3 axes) {
    axes = mat3(1.0);
    if (now < 0.0) return vec3(1e6);
    vec4 wings = read(seconds * ${RATE.toFixed(4)}, 3), mood = read(seconds * ${RATE.toFixed(4)}, 4);
    if (bone.y == 1.0) {
      float side = sign(local.x), closed = 1.0 - wings.w;
      // Closed, the wing lies back along the body.
      vec2 spread = turned(-1.3 * closed) * vec2(max(abs(local.x) - ${ROOT}, 0.0), local.z);
      spread.x *= 1.0 - 0.4 * closed;
      float lift = wings.y + wings.z * spread.x;
      local.y += mood.w * spread.y * min(spread.x, 1.0);
      local = vec3(side * (${ROOT} + spread.x * cos(lift) - local.y * sin(lift)), local.y * cos(lift) + spread.x * sin(lift), spread.y);
    } else if (bone.y > 1.0) {
      const vec2 HINGE = vec2(-0.1, 0.12);
      if (bone.y == 3.0) local.yz = turned(0.66 * mood.x) * (local.yz - HINGE) + HINGE;
      // The upper jaw rises too when it roars.
      else local.yz = turned(-0.36 * mood.x) * local.yz;
      local.yz = turned(0.8 * mood.y) * local.yz;
    } else {
      // A wave runs down the tail.
      float loose = smoothstep(1.8, 4.8, bone.x);
      local.x += 0.24 * loose * sin(bone.x * 1.9 - seconds * 6.5);
      local.y += loose * (0.12 * sin(bone.x * 1.5 - seconds * 5.0) - 0.4);
    }
    float way = (wings.x - bone.x * ${SIZE}) / stride;
    vec3 ahead = normalize(read(way, 1).xyz), back = normalize(read(way, 2).xyz);
    axes = mat3(cross(back, ahead), back, ahead);
    return read(way, 0).xyz + axes * (local + vec3(0.0, mood.z, 0.0)) * ${SIZE};
  }`;

type Bone = readonly [behind: number, joint: number];
/** Points across the flow of the fire. */
interface Ring {
  points: readonly Vector3[];
  bone: Bone;
  /** For every point: along the flow, across it, how hot it is, and how thick the flames on it are. */
  skin(point: number): readonly [number, number, number, number];
}
interface Shape {
  position: number[];
  bone: number[];
  skin: number[];
  index: number[];
  /** Everything fire can stream over, from the first ring to the last. */
  sheets: { rings: readonly Ring[]; closed: boolean }[];
}
const createShape = (): Shape => ({ position: [], bone: [], skin: [], index: [], sheets: [] });

const cover = (shape: Shape, rings: readonly Ring[], closed = true) => {
  const first = shape.position.length / 3;
  const around = rings[0]!.points.length;
  rings.forEach(({ points, skin, bone }, r) =>
    points.forEach((point, i) => {
      shape.position.push(...point.toArray());
      shape.bone.push(...bone);
      shape.skin.push(...skin(i));
      if (r === 0 || (!closed && i === around - 1)) return;
      const [a, b] = [first + (r - 1) * around + i, first + (r - 1) * around + ((i + 1) % around)];
      shape.index.push(a, b, a + around, b, b + around, a + around);
    }),
  );
  shape.sheets.push({ rings, closed });
};

/** From the back to the belly, the same on both sides, so there is no seam. */
const across = (i: number, around: number) => 1 - Math.abs((2 * i) / around - 1);
const circle = (i: number, around: number) => (i / around) * 2 * Math.PI;

interface Look {
  /** At the first and at the last point, or for a share of the way. */
  heat: readonly [number, number] | ((share: number) => number);
  /** How thick the flames on it are, or below zero for teeth and eyes, which do not burn. */
  fur?: number;
  around?: number;
  /** Rings per point. */
  fine?: number;
}
/** Horns, spikes, bones, claws and teeth. */
const tube = (shape: Shape, points: readonly Vector3[], radii: readonly number[], bone: Bone, { heat, fur = 1, around = 7, fine = 4 }: Look) => {
  const curve = new CatmullRomCurve3([...points]);
  const steps = (points.length - 1) * fine;
  const { normals, binormals } = curve.computeFrenetFrames(steps);
  const long = curve.getLength();
  const thick = through(radii.map((radius, i) => [i / (radii.length - 1), radius]));
  cover(shape, Array.from({ length: steps + 1 }, (_, r): Ring => {
    const u = r / steps;
    const [centre, radius] = [curve.getPointAt(u), Math.max(thick(u)[0]!, 0.0005)];
    return {
      points: Array.from({ length: around }, (_, i) => centre.clone().addScaledVector(normals[r]!, Math.cos(circle(i, around)) * radius).addScaledVector(binormals[r]!, Math.sin(circle(i, around)) * radius)),
      bone,
      skin: (i) => [u * long + points[0]!.z, across(i, around), typeof heat === 'function' ? heat(u) : MathUtils.lerp(...heat, u), fur < 0 ? fur : fur * (1 - 0.7 * u)],
    };
  }));
};

const girth = through([[0, 0.15], [0.35, 0.125], [0.8, 0.145], [1.15, 0.22], [1.5, 0.33], [1.95, 0.31], [2.4, 0.22], [2.75, 0.19], [3.3, 0.11], [4.2, 0.055], [LENGTH, 0.006]]);

/** From behind to the tip: half the width, the ridge above, the lip, and how far the palate arches up behind it. */
const SKULL = [[-0.16, 0.09, 0.09, -0.09, 0], [0.02, 0.19, 0.18, -0.16, 0], [0.17, 0.25, 0.25, -0.12, 0.03], [0.31, 0.255, 0.265, -0.07, 0.07], [0.43, 0.21, 0.215, -0.045, 0.08], [0.56, 0.168, 0.145, -0.035, 0.075], [0.7, 0.15, 0.118, -0.035, 0.07], [0.83, 0.138, 0.135, -0.04, 0.06], [0.92, 0.108, 0.108, -0.052, 0.045], [0.98, 0.068, 0.06, -0.066, 0.02], [1.005, 0.036, 0.005, -0.064, 0.004], [1.015, 0, -0.06, -0.06, 0]] as const;
/** The same for the jaw: half the width, the chin, the lip, and how deep the floor of the mouth lies. */
const JAW = [[0, 0.05, -0.15, -0.1, 0], [0.12, 0.17, -0.2, -0.09, 0.02], [0.27, 0.19, -0.2, -0.07, 0.06], [0.43, 0.165, -0.155, -0.05, 0.06], [0.6, 0.14, -0.125, -0.045, 0.055], [0.76, 0.12, -0.115, -0.045, 0.045], [0.87, 0.085, -0.105, -0.04, 0.03], [0.93, 0.035, -0.085, -0.045, 0.01], [0.95, 0, -0.06, -0.06, 0]] as const;
const skullAt = through(SKULL) as (z: number) => [number, number, number, number];
const jawAt = through(JAW) as (z: number) => [number, number, number, number];

const createHead = (shape: Shape) => {
  const AROUND = 32;
  for (const [rows, at, up, joint] of [[SKULL, skullAt, 1, 2], [JAW, jawAt, -1, 3]] as const) {
    const [behind, tip] = [rows[0]![0], rows.at(-1)![0]];
    cover(shape, Array.from({ length: 41 }, (_, r): Ring => {
      const z = tip + (behind - tip) * (r / 40) ** 1.3;
      const [half, outer, lip, hollow] = at(z).map((value, i) => (i % 3 ? value : Math.max(value, 0))) as [number, number, number, number];
      // Outside a rounded back or chin, inside the hollow of the mouth.
      const isInside = (i: number) => Math.cos(circle(i, AROUND)) < -0.001;
      const points = Array.from({ length: AROUND }, (_, i) => {
        const [x, y] = [Math.sin(circle(i, AROUND)), Math.abs(Math.cos(circle(i, AROUND)))];
        return new Vector3(up * Math.sign(x) * Math.abs(x) ** 0.8 * half * (isInside(i) ? 0.93 : 1), lip + (isInside(i) ? up * hollow * y ** 0.8 : (outer - lip) * y ** 0.75), z);
      });
      // Around the nose the fire must not run together in one point.
      const nose = MathUtils.smoothstep(z, 0.78, 0.97);
      const throat = MathUtils.smoothstep(z, 0, 0.12) * (150 * Math.exp(-20 * Math.max(z - 0.1, 0)) + 0.1);
      return {
        points,
        bone: [0, joint],
        skin: (i) => (isInside(i) ? [-z, across(i, AROUND), throat, 0] : [nose * Math.abs(points[i]!.y - lip) - z, MathUtils.lerp(across(i, AROUND), Math.abs(points[i]!.x) * 3, nose), 0.8 * nose, 0.7]),
      };
    }));
  }
  const [head, jaw]: Bone[] = [[0, 2], [0, 3]];
  const tooth = (x: number, lip: number, z: number, long: number, bone: Bone) =>
    tube(shape, [new Vector3(x * 0.88, lip - Math.sign(long) * 0.02, z), new Vector3(x * 0.97, lip + long * 0.5, z + 0.012), new Vector3(x * 0.9, lip + long, z - 0.022)], [0.012 + Math.abs(long) * 0.055, 0.008 + Math.abs(long) * 0.036, 0.0008], bone, { heat: [2.5, 90], fur: -1, around: 8, fine: 3 });
  for (const side of [-1, 1]) {
    const at = (x: number, y: number, z: number) => new Vector3(side * x, y, z);
    tube(shape, [at(0.13, 0.15, 0.2), at(0.21, 0.42, 0.07), at(0.33, 0.66, -0.12), at(0.41, 0.86, -0.38), at(0.35, 1.06, -0.62)], [0.075, 0.06, 0.044, 0.026, 0.002], head!, { heat: [0.4, 26], around: 10 });
    tube(shape, [at(0.2, 0.1, 0.12), at(0.36, 0.2, -0.08), at(0.5, 0.22, -0.32), at(0.58, 0.34, -0.52)], [0.055, 0.038, 0.022, 0.002], head!, { heat: [0.4, 26] });
    tube(shape, [at(0.2, -0.02, 0.08), at(0.34, -0.04, -0.1), at(0.46, -0.08, -0.32)], [0.042, 0.026, 0.002], head!, { heat: [0.4, 24] });
    tube(shape, [at(0.16, -0.15, 0.2), at(0.27, -0.21, 0.04), at(0.34, -0.24, -0.16)], [0.036, 0.022, 0.002], jaw!, { heat: [0.4, 24] });
    // The brow comes down to the snout and makes it look angry.
    tube(shape, [at(0.06, 0.12, 0.68), at(0.12, 0.165, 0.54), at(0.198, 0.245, 0.37), at(0.2, 0.265, 0.2)], [0.008, 0.026, 0.038, 0.02], head!, { heat: [2, 5], around: 9 });
    tube(shape, [at(0.112, 0.118, 0.57), at(0.152, 0.142, 0.47), at(0.21, 0.178, 0.35)], [0.003, 0.034, 0.003], head!, { heat: (u) => (Math.abs(u - 0.4) < 0.05 ? 1 : 420), fur: -1, around: 12, fine: 16 });
    tube(shape, [at(0.045, 0.02, 0.995), at(0.074, 0.055, 0.955), at(0.1, 0.082, 0.895)], [0.003, 0.016, 0.003], head!, { heat: [22, 4], fur: -1 });
    for (const [z, long] of [[0.965, 0.07], [0.89, 0.2], [0.78, 0.08], [0.68, 0.13], [0.57, 0.07], [0.46, 0.09]] as const) tooth(side * skullAt(z)[0], skullAt(z)[2], z, -long, head!);
    for (const [z, long] of [[0.86, 0.17], [0.75, 0.07], [0.65, 0.11], [0.54, 0.06], [0.44, 0.08]] as const) tooth(side * jawAt(z)[0], jawAt(z)[2], z, long, jaw!);
    // A forked tongue.
    tube(shape, [at(0.012, -0.11, 0.42), at(0.018, -0.04, 0.66), at(0.055, 0.035, 0.83), at(0.075, 0.02, 0.96)], [0.03, 0.036, 0.016, 0.001], jaw!, { heat: [1.5, 9], fur: 0.3 });
  }
  tube(shape, [new Vector3(0, -0.12, 0.1), new Vector3(0, -0.09, 0.4), new Vector3(0, -0.05, 0.66)], [0.075, 0.066, 0.003], jaw!, { heat: (u) => 90 * Math.exp(-14 * u) + 1.5, fur: 0.3, around: 10 });
  tube(shape, [new Vector3(0, -0.09, 0.82), new Vector3(0, -0.2, 0.78), new Vector3(0, -0.3, 0.64)], [0.035, 0.02, 0.002], jaw!, { heat: [1, 26] });
};

const createBody = (shape: Shape) => {
  const [RINGS, AROUND] = [84, 18];
  cover(shape, Array.from({ length: RINGS + 1 }, (_, r): Ring => {
    const behind = (r / RINGS) * LENGTH;
    const radius = girth(behind)[0]!;
    return {
      points: Array.from({ length: AROUND }, (_, i) => new Vector3(Math.sin(circle(i, AROUND)) * radius * 0.92, Math.cos(circle(i, AROUND)) * radius * 1.06, 0)),
      bone: [behind, 0],
      skin: (i) => [behind, across(i, AROUND), 0, 1],
    };
  }));
  // Spikes from the skull to the tail.
  for (let behind = 0.04; behind < 4.9; behind += 0.17) {
    const tall = 0.11 + 0.13 * Math.exp(-(((behind - 0.5) / 0.9) ** 2)) - 0.014 * behind;
    const foot = girth(behind)[0]! * 0.95;
    tube(shape, [new Vector3(0, foot, 0.05), new Vector3(0, foot + tall * 0.55, -0.04), new Vector3(0, foot + tall, -0.2)], [0.05, 0.028, 0.002], [behind, 0], { heat: [3, 40], around: 5, fine: 2 });
  }
  // The tail ends in a blade.
  const blade = through([[0, 0.02], [0.2, 0.15], [0.42, 0.075], [0.7, 0.04], [1, 0.001]]);
  cover(shape, Array.from({ length: 13 }, (_, r): Ring => ({
    points: Array.from({ length: 10 }, (_, i) => new Vector3(Math.sin(circle(i, 10)) * blade(r / 12)[0]!, Math.cos(circle(i, 10)) * 0.02 * (1 - r / 12), 0.12 - 0.62 * (r / 12))),
    bone: [LENGTH - 0.1, 0],
    skin: (i) => [LENGTH + r / 20, across(i, 10), 0.2 * r, 1],
  })));
  // Legs, tucked up in flight.
  const leg: Bone = [HIP, 0.5];
  for (const side of [-1, 1]) {
    const at = (x: number, y: number, z: number) => new Vector3(side * x, y, z);
    tube(shape, [at(0.1, -0.04, 0), at(0.25, -0.24, 0.2), at(0.26, -0.46, -0.08), at(0.25, -0.62, 0)], [0.12, 0.095, 0.045, 0.04], leg, { heat: [0, 8], around: 12, fine: 8 });
    for (const toe of [-0.08, 0, 0.08]) tube(shape, [at(0.25 + toe * 0.5, -0.6, 0), at(0.25 + toe * 1.4, -0.72, 0.1), at(0.25 + toe * 1.7, -0.84, 0.08)], [0.032, 0.024, 0.002], leg, { heat: [8, 80], fur: 0.4, around: 8, fine: 6 });
  }
};

/** The wing lies flat: outwards, and ahead of the shoulder. */
const [ELBOW, WRIST] = [new Vector2(0.8, -0.34), new Vector2(1.3, 0.42)];
const TIPS = [new Vector2(2.95, 0.12), new Vector2(2.74, -0.85), new Vector2(2.1, -1.5), new Vector2(1.28, -1.75)];
const FLANK = new Vector2(ROOT, -1.45);
const SOCKET = new Vector2(ROOT, 0);

/** The fingers from the wrist to their tips. The last curve goes back along the arm and down the flank. */
const FINGERS = [
  ...TIPS.map((tip, i) => {
    const bow = new Vector2(WRIST.y - tip.y, tip.x - WRIST.x).normalize().multiplyScalar(0.24 - i * 0.05);
    const middle = WRIST.clone().add(tip).multiplyScalar(0.5).add(bow);
    return (r: number) => WRIST.clone().multiplyScalar((1 - r) ** 2).addScaledVector(middle, 2 * r * (1 - r)).addScaledVector(tip, r * r);
  }),
  (r: number) => (r < 0.29 ? WRIST.clone().lerp(ELBOW, r / 0.29) : r < 0.54 ? ELBOW.clone().lerp(SOCKET, (r - 0.29) / 0.25) : SOCKET.clone().lerp(FLANK, (r - 0.54) / 0.46)),
];

/** A point of the membrane between two fingers. Past r = 1 it burns off the edge. */
const membrane = (panel: number, f: number, r: number) => {
  const [a, b] = [FINGERS[panel]!, FINGERS[panel + 1]!];
  const inside = Math.min(r, 1);
  // The edge hangs in arcs from finger to finger.
  const point = a(inside).lerp(b(inside), f).lerp(panel === 3 ? new Vector2(0.75, -0.35) : WRIST, 0.2 * Math.sin(Math.PI * f) * inside ** 3);
  return r > 1 ? point.add(a(1).sub(a(0.8)).normalize().lerp(b(1).sub(b(0.8)).normalize(), f).multiplyScalar(r - 1)) : point;
};

const createWings = (hide: Shape) => {
  const veil = createShape();
  const bone: Bone = [SHOULDER, 1];
  for (const side of [-1, 1]) {
    const at = ({ x, y }: Vector2, lift = 0) => new Vector3(side * x, lift, y);
    tube(hide, [at(new Vector2(ROOT - 0.1, 0.02)), at(SOCKET), at(ELBOW), at(WRIST)], [0.11, 0.09, 0.055, 0.05], bone, { heat: [0.6, 8], fur: 0.55 });
    TIPS.forEach((_, i) => tube(hide, Array.from({ length: 6 }, (_, j) => at(FINGERS[i]!(j / 5))), [0.046, 0.034, 0.026, 0.019, 0.012, 0.002], bone, { heat: [8, 40], fur: 0.5, around: 6, fine: 3 }));
    tube(hide, [at(new Vector2(1.27, 0.36)), at(new Vector2(1.38, 0.56), 0.03), at(new Vector2(1.36, 0.76), 0.02)], [0.004, 0.034, 0.002], bone, { heat: [8, 90], fur: 0.4, around: 5 });
    for (let panel = 0; panel < 4; panel += 1) {
      const [ACROSS, OUT] = [8, 16];
      cover(veil, Array.from({ length: OUT + 1 }, (_, j): Ring => {
        const r = (j / OUT) * 1.3;
        return {
          points: Array.from({ length: ACROSS + 1 }, (_, i) => at(membrane(panel, i / ACROSS, r), -0.13 * Math.sin((Math.PI * i) / ACROSS) * Math.min(r, 1))),
          bone,
          skin: (i) => [panel + i / ACROSS, r, i / ACROSS, 1],
        };
      }), false);
    }
  }
  return veil;
};

const toGeometry = ({ position, bone, skin, index }: Shape) => {
  const geometry = new BufferGeometry();
  geometry.setIndex(index);
  // All rings of the body lie in one plane until they are posed. They are spread out here, because a flat body has no usable normals.
  geometry.setAttribute('position', new Float32BufferAttribute(position.map((value, i) => (i % 3 === 2 ? value - bone[((i - 2) / 3) * 2]! : value)), 3));
  geometry.computeVertexNormals();
  geometry.setAttribute('position', new Float32BufferAttribute(position, 3));
  geometry.setAttribute('bone', new Float32BufferAttribute(bone, 2));
  geometry.setAttribute('skin', new Float32BufferAttribute(skin, 4));
  return geometry;
};

/** Returns a function that picks a random burning point, spread evenly over the surface. Its result gives the point so many metres further along the fire. */
const createPicker = (sheets: Shape['sheets']) => {
  const spread = ({ rings, closed }: Shape['sheets'][number]) => {
    const around = rings[0]!.points.length;
    const place = (r: number, i: number) => rings[r]!.points[i % around]!.clone().add(new Vector3(0, 0, -rings[r]!.bone[0]));
    let [area, long] = [0, 0];
    for (let r = 1; r < rings.length; r += 1) {
      for (let i = 0; i < around - (closed ? 0 : 1); i += 1) {
        const ahead = place(r, i).distanceTo(place(r - 1, i));
        area += ahead * place(r, i).distanceTo(place(r, i + 1));
        long += ahead / around;
      }
    }
    return { area, long };
  };
  const burns = ({ skin }: Ring, point: number) => skin(point)[3] > 0;
  const all = sheets.filter(({ rings }) => burns(rings[0]!, 0)).map((sheet) => ({ ...sheet, ...spread(sheet) }));
  const total = all.reduce((sum, { area }) => sum + area, 0);
  return () => {
    let rest = random() * total;
    const { rings, closed, long } = all.find(({ area }) => (rest -= area) <= 0) ?? all[0]!;
    const around = rings[0]!.points.length;
    let [r, i] = [0, 0];
    do [r, i] = [random() * (rings.length - 1), random() * (around - (closed ? 0 : 1))];
    while (!burns(rings[Math.floor(r)]!, Math.floor(i)));
    /** @returns the place, and how far behind the skull it rides */
    return (metres: number): [Vector3, Bone] => {
      const at = Math.min(r + (metres / long) * (rings.length - 1), rings.length - 1.001);
      const [low, high] = [rings[Math.floor(at)]!, rings[Math.floor(at) + 1]!];
      const on = ({ points }: Ring) => points[Math.floor(i)]!.clone().lerp(points[(Math.floor(i) + 1) % around]!, i % 1);
      return [on(low).lerp(on(high), at % 1), [MathUtils.lerp(low.bone[0], high.bone[0], at % 1), low.bone[1]]];
    };
  };
};

/** Joint number of the breath. Its embers fly towards the viewer. */
const BREATH = 2.5;
const SHELLS = 6;
const THREADS = 6500;
const EMBERS = 15000;

export const createDragon = (fire: FireUniforms) => {
  const { texture, step } = writeCourse();
  const uniforms = { ...fire, course: { value: texture }, stride: { value: step }, flight: { value: 0 }, now: { value: 0 } };

  const hideShape = createShape();
  createHead(hideShape);
  createBody(hideShape);
  const veilShape = createWings(hideShape);
  const hide = toGeometry(hideShape);
  // Flames are thin shells around the body, each a little further out and further back.
  const shells = new InstancedBufferGeometry();
  for (const name of ['position', 'normal', 'bone', 'skin']) shells.setAttribute(name, hide.getAttribute(name));
  shells.setIndex(hide.getIndex());
  shells.instanceCount = SHELLS;

  const createSkin = (flames: boolean) =>
    new ShaderMaterial({
      transparent: true,
      premultipliedAlpha: true,
      depthWrite: !flames,
      uniforms,
      defines: flames ? { FLAMES: '' } : {},
      vertexShader: /* glsl */ `
        attribute vec2 bone;
        attribute vec4 skin;
        uniform float flight;
        varying vec4 vSkin;
        varying vec3 vNormal, vView;
        varying float vShell, vSide, vCool;
        ${COOL}
        ${POSE}
        void main() {
          vec3 local = position;
          vShell = 0.0;
          vSkin = skin;
          vSide = position.x;
          #ifdef FLAMES
            vShell = (float(gl_InstanceID) + 1.0) / ${SHELLS.toFixed(1)};
            local += normal * vShell * 0.085 * skin.w;
            local.z -= vShell * vShell * 0.2 * skin.w;
            // Nothing burns on teeth and eyes.
            if (skin.w < 0.02) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
          #endif
          mat3 axes;
          vec4 view = modelViewMatrix * vec4(pose(local, bone, flight, axes), 1.0);
          vNormal = mat3(modelViewMatrix) * (axes * normal);
          vView = -view.xyz;
          gl_Position = projectionMatrix * view;
          vCool = cool(gl_Position.y / gl_Position.w);
        }`,
      fragmentShader: /* glsl */ `
        uniform float flight;
        uniform vec3 tones[3];
        uniform sampler2D noise;
        varying vec4 vSkin;
        varying vec3 vNormal, vView;
        varying float vShell, vSide, vCool;
        ${FIRE}
        void main() {
          // Fire streams from the head to the tail.
          float slow = texture2D(noise, vec2(vSkin.x * 0.3 - flight * 0.8, vSkin.y * 1.6 + 0.2)).r;
          float fast = texture2D(noise, vec2(vSkin.x * 0.45 - flight * 1.7, vSkin.y * 2.6)).g;
          float facing = abs(dot(normalize(vNormal), normalize(vView)));
          vec3 tone = mix(tones[0], tones[1], smoothstep(-0.12, 0.12, vSide + (slow - 0.5) * 0.3));
          #ifdef FLAMES
            float flame = slow * 0.55 + fast * 0.45;
            float left = smoothstep(0.36 + 0.5 * vShell, 0.78 + 0.36 * vShell, flame) * (1.0 - vShell * 0.8);
            gl_FragColor = vec4(fire(tone, vCool * left * (1.0 + 3.0 * vSkin.w + min(vSkin.z, 30.0) * 0.08)), 0.0);
          #else
            float grain = texture2D(noise, vec2(vSkin.x * 0.9 - flight * 2.4, vSkin.y * 3.1)).b;
            float flame = slow * 0.4 + fast * 0.35 + grain * 0.25;
            float crack = smoothstep(0.4, 0.8, flame);
            float rim = (1.0 - facing) * (1.0 - facing) * smoothstep(0.05, 0.3, facing);
            // The mouth is dark except for the glow from the throat, and it is opaque.
            bool isMouth = abs(vSkin.w) < 0.001;
            float heat = 0.22 + (isMouth ? 0.0 : 7.0 * crack * crack * crack + 6.0 * rim * flame) + vSkin.z * (0.2 + 0.8 * flame);
            // Teeth and eyes glow evenly, darker towards their edges.
            if (vSkin.w < -0.5) heat = vSkin.z * (0.15 + 0.85 * facing * facing);
            float solid = isMouth ? 1.0 : smoothstep(0.0, 0.3, facing + min(vSkin.z, 1.0) * 0.3);
            gl_FragColor = vec4(fire(tone, vCool * heat) * mix(0.4, 1.0, solid), (isMouth ? 1.0 : 0.82) * solid);
          #endif
        }`,
    });

  const veil = new ShaderMaterial({
    transparent: true,
    premultipliedAlpha: true,
    depthWrite: false,
    side: DoubleSide,
    uniforms,
    vertexShader: /* glsl */ `
      attribute vec2 bone;
      attribute vec4 skin;
      uniform float flight;
      varying vec3 vSkin;
      varying float vSide, vCool;
      ${COOL}
      ${POSE}
      void main() {
        vSkin = skin.xyz;
        vSide = position.x;
        mat3 axes;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(pose(position, bone, flight, axes), 1.0);
        vCool = cool(gl_Position.y / gl_Position.w);
      }`,
    fragmentShader: /* glsl */ `
      uniform float flight;
      uniform vec3 tones[3];
      uniform sampler2D noise;
      varying vec3 vSkin;
      varying float vSide, vCool;
      ${FIRE}
      void main() {
        // From the bones to the edge, where it burns off.
        float slow = texture2D(noise, vec2(vSkin.x * 0.9, vSkin.y * 0.35 - flight * 0.7)).r;
        float fast = texture2D(noise, vec2(vSkin.x * 2.3, vSkin.y * 0.6 - flight * 1.7)).g;
        float flame = slow * 0.5 + fast * 0.5;
        float finger = min(vSkin.z, 1.0 - vSkin.z) * vSkin.y;
        float edge = smoothstep(1.3, 0.82, vSkin.y + (0.5 - flame) * 0.75);
        float heat = 0.18 + 3.4 * smoothstep(0.45, 0.85, flame) + 4.0 * exp(-finger * 26.0) + 7.0 * smoothstep(0.75, 1.0, vSkin.y) * flame;
        gl_FragColor = vec4(fire(tones[vSide > 0.0 ? 1 : 0], vCool * heat * edge) * edge, 0.3 * edge);
      }`,
  });

  const pick = createPicker([...hideShape.sheets, ...veilShape.sheets]);
  const instanced = (count: number, attributes: Record<string, number>, write: () => number[][]) => {
    const geometry = createSquare();
    const rows = Array.from({ length: count }, write);
    Object.entries(attributes).forEach(([name, size], i) => geometry.setAttribute(name, new InstancedBufferAttribute(new Float32Array(rows.flatMap((row) => row[i]!)), size)));
    return geometry;
  };
  const glowing = (vertexShader: string) =>
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      side: DoubleSide,
      uniforms,
      vertexShader: /* glsl */ `
        uniform float flight;
        uniform vec3 tones[3];
        varying vec3 vTone;
        varying float vHeat;
        ${STREAK}
        ${POSE}
        ${vertexShader}`,
      fragmentShader: /* glsl */ `
        varying vec3 vTone;
        varying float vHeat;
        ${FIRE}
        ${STREAK_LIGHT}
        void main() { gl_FragColor = vec4(fire(vTone, vHeat * streakLight()), 1.0); }`,
    });

  /** Glowing threads that run over the skin. They draw its shape. */
  const threads = instanced(THREADS, { start: 4, middle: 4, end: 4, trait: 4 }, () => {
    const way = pick();
    const long = within(0.12, 0.42);
    const [[a, bone], [b, middle], [c, end]] = [way(0), way(long / 2), way(long)];
    return [[...a.toArray(), bone[0]], [...b.toArray(), middle[0]], [...c.toArray(), end[0]], [bone[1], random(), within(0.22, 0.5), within(4, 9) + 55 * random() ** 3]];
  });
  const threadLight = glowing(/* glsl */ `
    attribute vec4 start, middle, end, trait;
    vec4 on(float u) { return start * (1.0 - u) * (1.0 - 2.0 * u) + middle * 4.0 * u * (1.0 - u) + end * u * (2.0 * u - 1.0); }
    vec3 at(float u) {
      vec4 place = on(clamp(u, 0.0, 1.0));
      mat3 axes;
      // Just above the skin.
      place.xy *= 1.0 + 0.012 / max(length(place.xy), 0.05);
      return (modelViewMatrix * vec4(pose(place.xyz, vec2(place.w, trait.x), flight, axes), 1.0)).xyz;
    }
    void main() {
      float u = fract(trait.y + flight / trait.z) * 1.6;
      float seen = streak(at(u), at(u - 0.6), 0.0035);
      vHeat = trait.w * seen * smoothstep(1.6, 1.1, u) * smoothstep(0.0, 0.2, u);
      vTone = tones[start.x > 0.0 ? 1 : 0];
    }`);

  /** Embers that come loose in flight, its breath, and in the end the whole dragon. A heat below zero stands for gold. */
  const embers = instanced(EMBERS, { from: 3, push: 3, bone: 2, fate: 4 }, () => {
    const kind = random();
    if (kind < 0.16) {
      const isRoar = random() < 0.4;
      const born = isRoar ? ROARS + 0.1 + 0.7 * random() : DRAGON_TAKES - 0.06 - 0.6 * random();
      const pace = within(9, 28);
      return [[within(-0.07, 0.07), within(-0.12, 0), within(0.2, 0.5)], scatter(pace * (isRoar ? 0.7 : 0.24) * random() ** 0.5).setZ(pace).toArray(), [0, BREATH], [born, within(0.3, 1), within(0.0008, 0.003), (random() < 0.5 ? -1 : 1) * within(20, 130)]];
    }
    const [place, bone] = pick()(0);
    if (kind < 0.45) return [place.toArray(), scatter(0.5).toArray(), [...bone], [0.6 + (DRAGON_TAKES - 0.6) * random(), within(0.4, 1.7), within(0.0018, 0.005), within(18, 110)]];
    const isLate = random() < 0.6;
    const push = new Vector3(place.x, place.y, 0).normalize().multiplyScalar(within(0.5, 7)).add(scatter(12 * random() ** 1.6)).add(new Vector3(0, 0, within(-2, 7)));
    return [place.toArray(), push.toArray(), [...bone], [DRAGON_TAKES + 0.05 * random(), isLate ? within(1.6, 3.1) : within(0.4, 1.3), within(0.001, 0.0035), (random() < 0.25 ? -1 : 1) * (12 + 190 * random() ** 3)]];
  });
  const emberLight = glowing(/* glsl */ `
    ${EMBER}
    attribute vec3 from, push;
    attribute vec2 bone;
    attribute vec4 fate;
    vec3 origin, speed;
    vec3 flown(float age) {
      const float DRAG = 2.4;
      float slowed = (1.0 - exp(-DRAG * age)) / DRAG;
      vec3 place = origin + speed * slowed;
      // What glows longer is lighter and sinks more slowly.
      place.y -= 1.5 / max(fate.y, 1.0) * (age - slowed);
      return (modelViewMatrix * vec4(place + 0.07 * age * vec3(sin(age * 3.1 + fate.x * 91.0), 0.0, cos(age * 2.7 + fate.x * 57.0)), 1.0)).xyz;
    }
    void main() {
      float age = now - fate.x, share = age / fate.y;
      if (age < 0.0 || share > 1.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
      mat3 axes;
      origin = pose(from, bone, fate.x, axes);
      float pace = (read(fate.x * ${RATE.toFixed(4)} + 1.0, 3).x - read(fate.x * ${RATE.toFixed(4)} - 1.0, 3).x) * ${(RATE / 2).toFixed(4)};
      speed = bone.y == ${BREATH} ? normalize(cameraPosition - vec3(0.0, 0.5, 0.0) - origin) * push.z + vec3(push.xy, 0.0) : axes * (push + vec3(0.0, 0.0, 0.22 * pace));
      float seen = streak(flown(age), flown(max(age - mix(0.06, 0.018, smoothstep(0.15, 0.9, age)), 0.0)), fate.z);
      float chance = fract(sin(floor(now * 34.0) * 12.9898 + fate.x * 417.0 + from.x * 78.233) * 43758.5453);
      vHeat = abs(fate.w) * exp(-3.6 * share) * smoothstep(1.0, 0.8, share) * seen * (1.0 - 0.6 * step(0.35, chance));
      vTone = ember(tones[fate.w < 0.0 ? 2 : from.x > 0.0 ? 1 : 0]);
    }`);

  const body = new Group();
  const meshes = [new Mesh(hide, createSkin(false)), new Mesh(toGeometry(veilShape), veil), new Mesh(shells, createSkin(true)), new Mesh(threads, threadLight)];
  const loose = new Mesh(embers, emberLight);
  loose.renderOrder = 12;
  loose.frustumCulled = false;
  meshes.forEach((mesh, i) => {
    mesh.frustumCulled = false;
    mesh.renderOrder = 9 + i;
    body.add(mesh);
  });
  const object = new Group();
  object.add(body, loose);

  return {
    object,
    /** @param isWarming uploads everything to the GPU while nothing is visible yet */
    update(time: number, isWarming: boolean) {
      body.visible = isWarming || (time > 0 && time < DRAGON_TAKES);
      loose.visible = isWarming || time > 0;
      uniforms.flight.value = MathUtils.clamp(time, 0, DRAGON_TAKES);
      uniforms.now.value = time;
    },
  };
};
