import { CatmullRomCurve3, type Color, DataTexture, DynamicDrawUsage, Group, InstancedBufferAttribute, LinearFilter, LinearMipmapLinearFilter, MathUtils, Mesh, type Object3D, RepeatWrapping, ShaderMaterial, Vector3 } from 'three';
import { createDragon, DRAGON_TAKES, headAt, ROARS } from './dragon';
import { createSparks, createSquare, EMBER, FIRE, type FireUniforms, flown, random, scatter, type Spark, toneOf, within } from './fire';

/*
 * The fireworks of the award: rockets, hopping wheels, a dragon and a heart. Places in metres of the
 * great hall, times in seconds since the reveal. Everything depends on that time alone, so nothing
 * jumps after a stutter.
 */

export const FIREWORKS_TAKE = 14.6;

const GOLD = 2;
type Place = readonly [x: number, y: number, z: number];
/** Where something is for a share of its way from 0 to 1. */
type Way = (share: number) => Vector3;

interface Rocket {
  start: number;
  bursts: number;
  way: readonly Place[];
  /** Radius of its spiral, and how many turns. */
  coil: number;
  turns: number;
  /** What it scatters: a ball, a crown that rains down, a ball that crackles, or squibs that run wild. */
  kind: 'ball' | 'crown' | 'crackle' | 'squibs';
  reach: number;
  tone: number;
}

const ROCKETS: readonly Rocket[] = [
  { start: 0.1, bursts: 1.15, way: [[-1.15, 1, -38.2], [-1.35, 3.4, -39.6], [-1.4, 6.1, -43]], coil: 0.34, turns: 3.5, kind: 'ball', reach: 2.2, tone: 0 },
  { start: 0.4, bursts: 1.6, way: [[1.15, 1, -38.2], [1.4, 3.4, -39.4], [1.4, 6.9, -44]], coil: 0.36, turns: 4, kind: 'crown', reach: 2.1, tone: GOLD },
  // This one circles in front of the camera before it bursts.
  { start: 0.85, bursts: 3, way: [[1.1, 1, -38], [1.35, 2.2, -36.7], [0.6, 2.5, -34.9], [-0.33, 2.7, -34.3], [-0.42, 3.55, -34.3], [0.3, 3.8, -34.5], [0.42, 2.95, -34.8], [-0.45, 3, -35.9], [-0.7, 4.8, -39], [0.1, 6.3, -42.5]], coil: 0.09, turns: 8, kind: 'crackle', reach: 2.6, tone: 1 },
  { start: 2.2, bursts: 3.35, way: [[-1.1, 1, -38.2], [-1.5, 3, -40], [-1.5, 5.4, -42.5]], coil: 0.3, turns: 4, kind: 'squibs', reach: 1.5, tone: 0 },
  { start: 3.3, bursts: 4.4, way: [[1.1, 1, -38.2], [1.5, 3.4, -40.5], [1.7, 6.3, -44]], coil: 0.32, turns: 4, kind: 'ball', reach: 2.3, tone: 1 },
  { start: 3.8, bursts: 4.9, way: [[-1.1, 1, -38.2], [-1.5, 3.6, -41], [-1.5, 7, -45]], coil: 0.36, turns: 4, kind: 'crown', reach: 2.4, tone: 0 },
];

interface Wheel {
  start: number;
  /** Seconds from one hop to the next. */
  hop: number;
  /** Where it touches the air before it hops on. */
  touches: readonly Place[];
  radius: number;
  tone: number;
}

const WHEELS: readonly Wheel[] = [
  { start: 2.9, hop: 0.56, touches: [[-3.4, 3.2, -42.5], [-1.9, 4.3, -42], [-0.2, 4.7, -41.5], [1.4, 4.1, -41], [2.1, 5.4, -42], [0.6, 5.3, -43]], radius: 0.42, tone: 0 },
  { start: 3.4, hop: 0.48, touches: [[2.4, 2.4, -40], [1.25, 3.5, -39], [0.25, 3.35, -38.2], [-0.8, 3.6, -37.6], [-1.3, 4.6, -38.4], [-1.2, 6, -41]], radius: 0.3, tone: 1 },
];
const HOP = 0.75;
const rolls = ({ hop, touches }: Wheel) => hop * (touches.length - 1);

const DRAGON_STARTS = 4.6;
const DRAGON_BURSTS = DRAGON_STARTS + DRAGON_TAKES;

/** The last rocket draws a heart. */
const SCRIBE = { start: 11.95, heart: 12.3, leaves: 13.15, bursts: 13.45, point: [0, 3.52, -37.5], end: [0.95, 4.95, -38.3] } as const;

/** Something to hear. */
export interface Bang {
  at: number;
  strength: number;
  kind: 'rocket' | 'burst' | 'wheel' | 'roar' | 'finale';
}
export const BANGS: readonly Bang[] = [
  ...ROCKETS.flatMap(({ start, bursts, reach }) => [{ at: start, strength: 0.6, kind: 'rocket' as const }, { at: bursts, strength: reach / 2.6, kind: 'burst' as const }]),
  // Once for every hop.
  ...WHEELS.flatMap(({ start, hop, touches }) => touches.slice(1).map((_, i) => ({ at: start + i * hop, strength: 0.6, kind: 'wheel' as const }))),
  { at: DRAGON_STARTS + ROARS, strength: 1, kind: 'roar' as const },
  { at: DRAGON_BURSTS - 1.05, strength: 0.8, kind: 'roar' as const },
  { at: DRAGON_BURSTS, strength: 1, kind: 'finale' as const },
  { at: SCRIBE.start, strength: 0.35, kind: 'rocket' as const },
  { at: SCRIBE.bursts, strength: 0.25, kind: 'burst' as const },
].sort((a, b) => a.at - b.at);

const curveOf = (way: readonly Place[]) => new CatmullRomCurve3(way.map((place) => new Vector3(...place)), false, 'centripetal');
const along = (places: readonly Place[]): Way => {
  const curve = curveOf(places);
  return (share) => curve.getPointAt(MathUtils.clamp(share, 0, 1));
};

const COIL_STEPS = 120;
/** The way of a rocket, wound around its curve. */
const wind = ({ way, coil, turns }: Rocket): Way => {
  const curve = curveOf(way);
  const { normals, binormals } = curve.computeFrenetFrames(COIL_STEPS);
  const side = (all: readonly Vector3[], u: number) => all[Math.floor(u * COIL_STEPS)]!.clone().lerp(all[Math.min(Math.floor(u * COIL_STEPS) + 1, COIL_STEPS)]!, (u * COIL_STEPS) % 1);
  return (share) => {
    const u = MathUtils.clamp(share, 0, 1) ** 1.2;
    const [turn, reach] = [u * turns * 2 * Math.PI, coil * Math.min(1, u * 5) * (1 - 0.6 * u)];
    return curve.getPointAt(u).addScaledVector(side(normals, u), Math.cos(turn) * reach).addScaledVector(side(binormals, u), Math.sin(turn) * reach);
  };
};

/** Fire that shoots out of something moving, and embers that stay behind and sink. */
const trail = (way: Way, from: number, to: number, tone: number, rate = 1300, size = 1): Spark[] => {
  const count = Math.round((to - from) * rate);
  return Array.from({ length: count }, (_, i) => {
    const share = (i + random()) / count;
    const place = way(share);
    const back = way(share - 0.012).sub(place).normalize();
    const isJet = i % 5 < 2;
    return {
      from: place.addScaledVector(back, 0.03 * size),
      speed: back.multiplyScalar(isJet ? within(1, 5) : within(0.1, 0.9)).add(scatter((isJet ? 0.45 : 0.4) * size * random())),
      born: from + share * (to - from),
      life: isJet ? within(0.06, 0.26) : within(0.4, 1.6),
      width: (isJet ? within(0.004, 0.009) : within(0.0018, 0.0042)) * size,
      tail: 0.05,
      drag: isJet ? 5 : 3,
      sink: isJet ? 0.3 : within(0.4, 1.3),
      heat: isJet ? within(60, 160) : within(14, 80),
      tone: isJet || random() < 0.25 ? GOLD : tone,
      crackle: random() < 0.4 ? 0.85 : 0.2,
    };
  });
};

/** Embers a flying star loses on its way. */
const shed = (star: Spark, count: number, life: number): Spark[] =>
  Array.from({ length: count }, () => {
    const age = star.life * 0.75 * random() ** 1.5 + 0.03;
    return { ...star, from: flown(star, age), speed: scatter(0.22), born: star.born + age, life: within(0.4, 1) * life, width: within(0.0018, 0.0042), tail: 0.07, drag: 3, sink: within(0.4, 1), heat: within(14, 50) * Math.exp(-1.1 * age), crackle: 0.75 };
  });

const burst = ({ bursts: at, way, kind, reach, tone }: Rocket): Spark[] => {
  const centre = new Vector3(...way.at(-1)!);
  const stars = (count: number, look: Partial<Spark>) =>
    Array.from({ length: count }, (_, i): Spark => {
      const drag = look.drag ?? 3.6;
      // A small golden heart in every ball.
      const isInner = i % 4 === 0;
      return { from: centre, speed: scatter(reach * drag * (isInner ? within(0.3, 0.5) : within(0.8, 1.06))), born: at + random() * 0.02, life: within(0.9, 1.7), width: within(0.005, 0.0095), tail: 0.16, drag, sink: 1.1, heat: within(60, 170), tone: isInner ? GOLD : tone, crackle: 0.15, ...look };
    });
  if (kind === 'crown') return stars(80, { drag: 2.3, life: 2.4, sink: 1.7, tail: 0.32, tone }).flatMap((star) => [star, ...shed(star, 34, 1.5)]);
  if (kind === 'squibs') {
    return Array.from({ length: 9 }, (_, i) => {
      const [aim, turn, spin, lasts] = [scatter(1), random() * 6.28, within(8, 13) * (i % 2 ? 1 : -1), within(1, 1.7)];
      // Every squib flies in curls that grow and shrink.
      const curl = (share: number) => {
        const age = share * lasts;
        const wide = 0.32 * Math.min(1, age * 3) * (1 + 0.6 * Math.sin(age * 5 + turn));
        return centre.clone().addScaledVector(aim, reach * (1 - Math.exp(-2 * age))).add(new Vector3(Math.cos(turn + spin * age) * wide, Math.sin(turn + spin * age) * wide - 0.35 * age * age, Math.sin(turn + 0.7 * spin * age) * wide));
      };
      return trail(curl, at, at + lasts, tone, 480, 0.8);
    }).flat();
  }
  return stars(kind === 'ball' ? 170 : 150, {}).flatMap((star) => [
    star,
    ...shed(star, 13, 1),
    // Every star ends in a handful of tiny bangs.
    ...(kind === 'crackle'
      ? Array.from({ length: 8 }, (): Spark => {
          const age = star.life * within(0.5, 1);
          return { ...star, from: flown(star, age).add(scatter(0.14)), speed: scatter(2.2), born: at + age, life: within(0.06, 0.2), width: 0.005, tail: 0.05, drag: 8, heat: 170, tone: GOLD, crackle: 0 };
        })
      : []),
  ]);
};

/** Wheels hop, and each time they turn a little out of the plane. */
const roll = (wheel: Wheel) => (since: number) => {
  const at = MathUtils.clamp((since - wheel.start) / wheel.hop, 0, wheel.touches.length - 1.001);
  const [from, to, u] = [wheel.touches[Math.floor(at)]!, wheel.touches[Math.floor(at) + 1]!, at % 1];
  return new Vector3().lerpVectors(new Vector3(...from), new Vector3(...to), u).add(new Vector3(0, 4 * HOP * u * (1 - u), 0));
};

const spray = (wheel: Wheel): Spark[] => {
  const { start, hop, touches, radius, tone } = wheel;
  const place = roll(wheel);
  const spin = wheel.tone ? 17 : -15;
  const sparks = Array.from({ length: Math.round(rolls(wheel) * 1700) }, (_, i): Spark => {
    const born = start + rolls(wheel) * random();
    const turn = spin * born + ((i % 4) * Math.PI) / 2;
    const out = new Vector3(Math.cos(turn), Math.sin(turn), 0.35 * Math.cos(turn));
    const along = new Vector3(Math.sin(turn), -Math.cos(turn), 0).multiplyScalar(Math.sign(spin));
    return { from: place(born).addScaledVector(out, radius), speed: along.multiplyScalar(within(1.6, 4.4)).addScaledVector(out, within(0.4, 1.4)).add(scatter(0.3)), born, life: within(0.15, 0.7), width: within(0.0025, 0.0065), tail: 0.07, drag: 3.2, sink: 1.8, heat: within(30, 150), tone: i % 3 ? tone : GOLD, crackle: 0.3 };
  });
  // Sparks where the wheel touches the air.
  const kicks = touches.slice(1, -1).flatMap((touch, i) =>
    Array.from({ length: 90 }, (): Spark => ({ from: new Vector3(...touch).add(new Vector3(0, -radius, 0)), speed: scatter(3.6 * random()).setY(within(0.2, 3)), born: start + hop * (i + 1), life: within(0.3, 0.9), width: within(0.002, 0.005), tail: 0.08, drag: 3, sink: 2, heat: within(40, 120), tone: GOLD, crackle: 0.3 })),
  );
  return [...sparks, ...kicks];
};

const heart: Way = (share) => {
  const turn = (share * 2 + 1) * Math.PI;
  return new Vector3(16 * Math.sin(turn) ** 3, 13 * Math.cos(turn) - 5 * Math.cos(2 * turn) - 2 * Math.cos(3 * turn) - Math.cos(4 * turn) + 17, 0).multiplyScalar(0.041).add(new Vector3(...SCRIBE.point));
};
/** The strokes of the last rocket: up to the tip of the heart, once around it, and away. */
const STROKES: readonly { from: number; to: number; way: Way; tone: number }[] = [
  { from: SCRIBE.start, to: SCRIBE.heart, way: along([[1.3, 0.9, -37.6], [1.4, 2.3, -37], [0.75, 3, -37.2], SCRIBE.point]), tone: 0 },
  { from: SCRIBE.heart, to: SCRIBE.leaves, way: heart, tone: 0 },
  { from: SCRIBE.leaves, to: SCRIBE.bursts, way: along([SCRIBE.point, [0.5, 3.75, -37.4], [1.05, 4.3, -37.7], SCRIBE.end]), tone: 1 },
];
const pen = (since: number) => {
  const { from, to, way } = STROKES.find((stroke) => since < stroke.to) ?? STROKES.at(-1)!;
  return way((since - from) / (to - from));
};

const scribble = (): Spark[] => {
  const { heart: begins, leaves, bursts, end } = SCRIBE;
  const ink = Array.from({ length: 1900 }, (): Spark => {
    const share = random();
    const born = begins + share * (leaves - begins);
    // All sparks of the heart fade at the same time, whenever they were drawn.
    return { from: heart(share).add(scatter(0.028 * random() ** 2)), speed: scatter(0.06), born, life: within(13.7, 14.5) - born, width: within(0.0018, 0.005), tail: 0.05, drag: 2, sink: within(0.08, 0.3), heat: within(20, 150), tone: random() < 0.3 ? GOLD : random() < 0.5 ? 0 : 1, crackle: 0.75 };
  });
  const wink = Array.from({ length: 130 }, (): Spark => ({ from: new Vector3(...end), speed: scatter(within(1.2, 2.6)), born: bursts, life: within(0.3, 0.9), width: within(0.002, 0.004), tail: 0.08, drag: 3.6, sink: 0.8, heat: within(50, 150), tone: GOLD, crackle: 0.5 }));
  return [...STROKES.flatMap(({ way, from, to, tone }) => trail(way, from, to, tone, 900, 0.7)), ...ink, ...wink].map((spark) => ({ ...spark, life: Math.min(spark.life, FIREWORKS_TAKE - spark.born) }));
};

/** What glows while it flies, and how strongly it lights the hall. */
interface Flyer {
  from: number;
  to: number;
  size: number;
  tone: number;
  light: number;
  place(since: number): Vector3;
}
const createFlyers = (ways: readonly Way[]): Flyer[] => [
  ...ROCKETS.map(({ start, bursts, tone }, i) => ({ from: start, to: bursts, size: 0.42, tone, light: 0.12, place: (since: number) => ways[i]!((since - start) / (bursts - start)) })),
  ...WHEELS.map((wheel) => ({ from: wheel.start, to: wheel.start + rolls(wheel), size: wheel.radius * 2, tone: wheel.tone, light: 0.14, place: roll(wheel) })),
  { from: SCRIBE.start, to: SCRIBE.bursts, size: 0.3, tone: 0, light: 0.12, place: pen },
];

interface Puff {
  place: Vector3;
  size: number;
  born: number;
  life: number;
  /** How bright the fire in it is at first, and which of the three tones. */
  light: number;
  tone: number;
  /** From 0, a flash and nothing else, to 1, thick smoke. Below zero it is the glow of a flyer. */
  smoke: number;
}

const puffs = (flyers: readonly Flyer[]): readonly Puff[] => [
  ...ROCKETS.flatMap(({ way, bursts, reach, tone }) => {
    const centre = new Vector3(...way.at(-1)!);
    return [
      { place: centre, size: reach * 1.5, born: bursts, life: 0.35, light: 9, tone, smoke: 0 },
      ...Array.from({ length: 6 }, () => ({ place: scatter(reach * 0.55 * random()).add(centre), size: reach * within(0.45, 0.8), born: bursts, life: within(1.6, 2.8), light: 5, tone, smoke: within(0.5, 0.9) })),
    ];
  }),
  // What the dragon leaves behind glows for a while.
  ...Array.from({ length: 16 }, (_, i) => ({ place: headAt(1 + i * 0.35).add(scatter(0.4)), size: within(0.8, 1.3), born: DRAGON_STARTS + 1.15 + i * 0.35, life: 2, light: 1.6, tone: i % 2, smoke: 0.6 })),
  // It bursts right in front of the camera: two flashes that fill the picture, then smoke where it was.
  { place: new Vector3(0, 3.3, -34.1), size: 3.6, born: DRAGON_BURSTS, life: 0.24, light: 4.5, tone: 0, smoke: 0 },
  { place: new Vector3(0, 4, -37), size: 2.4, born: DRAGON_BURSTS, life: 0.25, light: 9, tone: GOLD, smoke: 0 },
  ...Array.from({ length: 12 }, (_, i) => ({ place: new Vector3(within(-2, 2), within(2.8, 6.4), within(-43, -38.5)), size: within(1.2, 2), born: DRAGON_BURSTS, life: within(2, 3), light: 2.6, tone: i % 2, smoke: 0.8 })),
  ...flyers.map(({ from, to, size, tone, place }) => ({ place: place(from), size, born: from, life: to - from, light: 2, tone, smoke: -1 })),
  // Smoke first, or it would dull the flashes. The flyers come last.
].sort((a, b) => b.smoke - a.smoke);

/** Flashes, smoke that is lit from within, and the glow of the flyers. */
const createSmoke = (flyers: readonly Flyer[], uniforms: FireUniforms) => {
  const all = puffs(flyers);
  const geometry = createSquare();
  const places = new InstancedBufferAttribute(new Float32Array(all.flatMap(({ place, size }) => [...place.toArray(), size])), 4).setUsage(DynamicDrawUsage);
  geometry.setAttribute('puff', places);
  geometry.setAttribute('fate', new InstancedBufferAttribute(new Float32Array(all.flatMap(({ born, life, light, tone }) => [born, life, light, tone])), 4));
  geometry.setAttribute('smoke', new InstancedBufferAttribute(new Float32Array(all.map(({ smoke }) => smoke)), 1));
  const mesh = new Mesh(
    geometry,
    new ShaderMaterial({
      transparent: true,
      premultipliedAlpha: true,
      depthWrite: false,
      uniforms,
      vertexShader: /* glsl */ `
        attribute vec4 puff, fate;
        attribute float smoke;
        uniform float time;
        uniform vec3 tones[3];
        varying vec2 vPlace, vCloud;
        varying vec3 vTone, vLook;
        ${EMBER}
        void main() {
          float age = time - fate.x, share = age / fate.y;
          if (age < 0.0 || share > 1.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
          vPlace = vec2(position.x, position.y * 2.0 - 1.0);
          vCloud = vPlace * 0.3 + fract(puff.xy * vec2(3.7, 5.3)) + vec2(0.0, -0.05 * age);
          vTone = ember(tones[int(fate.w + 0.5)]);
          // No flash outshines the others, and none turns yellow-green on its way from white to its colour.
          if (smoke <= 0.0) vTone = vTone.r > 0.5 ? vec3(vTone.rg, 0.25 * vTone.g) * 0.05 / vTone.g : vTone * 0.3;
          vLook = vec3(fate.z * (smoke > 0.0 ? exp(-2.4 * age) : smoke < 0.0 ? 1.0 : pow(1.0 - share, 3.0)), smoothstep(0.0, 0.1, share) * pow(1.0 - share, 1.6) * smoke, smoke);
          vec4 view = modelViewMatrix * vec4(puff.xyz + vec3(0.0, smoke > 0.0 ? 0.22 * age : 0.0, 0.0), 1.0);
          view.xy += vPlace * puff.w * (smoke > 0.0 ? 0.5 + 0.9 * (1.0 - exp(-1.6 * age)) : 1.0);
          gl_Position = projectionMatrix * view;
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D noise;
        varying vec2 vPlace, vCloud;
        varying vec3 vTone, vLook;
        ${FIRE}
        void main() {
          float d = length(vPlace);
          if (vLook.z <= 0.0) {
            float light = 0.012 / (d * d + 0.012) * smoothstep(1.0, 0.1, d);
            gl_FragColor = vec4(fire(vTone, vLook.x * light * (1.0 + 40.0 * light * light)), 0.0);
            return;
          }
          float cloud = texture2D(noise, vCloud).r * 0.6 + texture2D(noise, vCloud * 2.3).g * 0.4;
          float thick = smoothstep(1.0, 0.1, d + (0.5 - cloud) * 1.3) * vLook.y;
          vec3 lit = fire(vTone, vLook.x * cloud * cloud * (0.12 + exp(-d * d * 3.5)));
          gl_FragColor = vec4((lit + vec3(0.03, 0.024, 0.022)) * thick, thick * 0.5);
        }`,
    }),
  );
  mesh.frustumCulled = false;
  mesh.renderOrder = 8;
  return {
    mesh,
    update(since: number) {
      flyers.forEach(({ from, to, place }, i) => {
        if (since > from && since < to) places.setXYZ(all.length - flyers.length + i, ...place(since).toArray());
      });
      places.needsUpdate = true;
    },
  };
};

const NOISE_SIZE = 128;
/** Soft noise without seams. Looking it up is much cheaper than working it out for every pixel. */
const createNoise = () => {
  const data = new Uint8Array(NOISE_SIZE * NOISE_SIZE * 4).fill(255);
  for (const [channel, start] of [[0, 4], [1, 8], [2, 16]] as const) {
    const sum = new Float32Array(NOISE_SIZE * NOISE_SIZE);
    for (let octave = 0; octave < 3; octave += 1) {
      const cells = start * 2 ** octave;
      const grid = Float32Array.from({ length: cells * cells }, random);
      const at = (x: number, y: number) => grid[(y % cells) * cells + (x % cells)]!;
      for (let i = 0; i < sum.length; i += 1) {
        const [x, y] = [((i % NOISE_SIZE) * cells) / NOISE_SIZE, (Math.floor(i / NOISE_SIZE) * cells) / NOISE_SIZE];
        const [column, line] = [Math.floor(x), Math.floor(y)];
        const [u, v] = [MathUtils.smoothstep(x % 1, 0, 1), MathUtils.smoothstep(y % 1, 0, 1)];
        sum[i]! += MathUtils.lerp(MathUtils.lerp(at(column, line), at(column + 1, line), u), MathUtils.lerp(at(column, line + 1), at(column + 1, line + 1), u), v) * 0.55 ** octave;
      }
    }
    const [low, high] = [sum.reduce((a, b) => Math.min(a, b)), sum.reduce((a, b) => Math.max(a, b))];
    sum.forEach((value, i) => (data[i * 4 + channel] = ((value - low) / (high - low)) * 255));
  }
  const texture = new DataTexture(data, NOISE_SIZE, NOISE_SIZE);
  texture.wrapS = texture.wrapT = RepeatWrapping;
  texture.magFilter = LinearFilter;
  texture.minFilter = LinearMipmapLinearFilter;
  texture.generateMipmaps = true;
  texture.needsUpdate = true;
  return texture;
};

/** Everything that lights the hall: how strongly at a moment, and from where. */
const createLights = (flyers: readonly Flyer[]): ((since: number) => readonly [number, Vector3])[] => {
  const flash = (at: number, strength: number, place: Vector3) => (since: number) => [since < at ? 0 : strength * Math.exp(-4.5 * (since - at)), place] as const;
  const during = (from: number, to: number, strength: number, place: (since: number) => Vector3) => (since: number) => [strength * MathUtils.smoothstep(since, from, from + 0.3) * (since < to ? 1 : 0), place(since)] as const;
  return [
    ...flyers.map(({ from, to, light, place }) => during(from, to, light, place)),
    ...ROCKETS.map(({ bursts, way, reach }) => flash(bursts, reach / 2.6, new Vector3(...way.at(-1)!))),
    (since) => during(DRAGON_STARTS + 0.6, DRAGON_BURSTS, 0.45 + 0.07 * Math.sin(since * 23) + 0.05 * Math.sin(since * 37), (at) => headAt(at - DRAGON_STARTS - 0.2))(since),
    flash(DRAGON_BURSTS, 1.2, headAt(DRAGON_TAKES - 0.3)),
  ];
};

/** Half the width of the thinnest spark in pixels of the screen, for a phone about 800 points high. */
const thinnest = (pixelRatio: number) => (2 * 1.6) / (pixelRatio * 800);

export function createFireworks(pixelRatio: number) {
  MathUtils.seededRandom(1998);
  const uniforms: FireUniforms = { time: { value: -1 }, tones: { value: [new Vector3(), new Vector3(), new Vector3(1, 0.42, 0.09)] }, thinnest: { value: thinnest(pixelRatio) }, noise: { value: createNoise() } };

  const ways = ROCKETS.map(wind);
  const flyers = createFlyers(ways);
  const lights = createLights(flyers);
  const smoke = createSmoke(flyers, uniforms);
  // Each act is drawn only while it burns.
  const acts = [...ROCKETS.map((rocket, i) => [...trail(ways[i]!, rocket.start, rocket.bursts, rocket.tone), ...burst(rocket)]), ...WHEELS.map(spray), scribble()].map((sparks) => ({
    mesh: createSparks(sparks, uniforms),
    from: sparks.reduce((first, { born }) => Math.min(first, born), Infinity),
    to: sparks.reduce((last, { born, life }) => Math.max(last, born + life), 0),
  }));
  const dragon = createDragon(uniforms);
  const object: Object3D = new Group();
  object.add(...acts.map(({ mesh }) => mesh), smoke.mesh, dragon.object);
  object.visible = false;

  return {
    object,
    /** One colour, or two after a tie. Drawing one frame with a negative time uploads everything to the GPU before it is needed. */
    start(colors: readonly Color[]) {
      [colors[0]!, colors.at(-1)!].forEach((color, i) => uniforms.tones.value[i]!.copy(toneOf(color)));
      object.visible = true;
    },
    stop() {
      object.visible = false;
    },
    /** @returns how strongly the fireworks light the hall, and from where */
    update(sinceReveal: number) {
      uniforms.time.value = sinceReveal;
      acts.forEach(({ mesh, from, to }) => (mesh.visible = sinceReveal < 0 || (sinceReveal > from && sinceReveal < to)));
      smoke.update(sinceReveal);
      dragon.update(sinceReveal - DRAGON_STARTS, sinceReveal < 0);
      const lit = lights.map((light) => light(sinceReveal));
      const light = lit.reduce((sum, [strength]) => sum + strength, 0);
      const from = lit.reduce((sum, [strength, place]) => sum.addScaledVector(place, strength / light), new Vector3());
      return { light, from: light > 1e-4 ? from : new Vector3(0, 6, -42) };
    },
    setPixelRatio(ratio: number) {
      uniforms.thinnest.value = thinnest(ratio);
    },
  };
}
