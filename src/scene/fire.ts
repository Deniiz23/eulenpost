import {
  AdditiveBlending,
  type Color,
  type DataTexture,
  DoubleSide,
  Float32BufferAttribute,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  MathUtils,
  Mesh,
  ShaderMaterial,
  Vector3,
} from 'three';

/*
 * Fire for the award: how hot things look, and sparks that draw their way through the air.
 * All shaders work on display colours, like the owl of light.
 */

/** What all fire of the show shares. */
export interface FireUniforms {
  [name: string]: { value: unknown };
  time: { value: number };
  /** The winning house, the second one after a tie, and gold. */
  tones: { value: Vector3[] };
  /** Half the width of the thinnest spark, as a share of half the height of the picture. */
  thinnest: { value: number };
  noise: { value: DataTexture };
}

/** One colour gives the whole range: white when hot, then gold, then the colour itself, as on film. */
export const FIRE = /* glsl */ `
  vec3 fire(vec3 tone, float heat) { return 1.0 - exp(-tone * heat); }`;

/** The heading stands in the upper sixth of the picture. What burns behind it is cooler, so it can be read. */
export const COOL = /* glsl */ `
  float cool(float height) { return 1.0 - 0.75 * smoothstep(0.45, 0.72, height); }`;

/** A little green under the ruby lets it glow over orange, or hot red turns pink. Blue comes with the green, or hot amber turns to lemon. */
export const toneOf = ({ r, g, b }: Color) => {
  if (r > g && r > b) return new Vector3(r, Math.max(g * 0.4, 0.05), Math.max(b, g * 0.1, 0.012));
  // Emerald and sapphire are darker than ruby, but burn as bright. The eye sees green best, so emerald needs less or its shapes drown.
  const most = Math.max(g, b) * (g > b ? 2.4 : 1);
  return new Vector3(Math.max(r / most, 0.03), g / most, Math.max(b / most, 0.03));
};

/** What cools down ends in its own colour. Amber with as little green as the dragon needs would end in red. */
export const EMBER = /* glsl */ `
  vec3 ember(vec3 tone) { return tone.r > 0.5 && tone.g > 0.1 ? vec3(tone.r, max(tone.g, 0.36), tone.b) : tone; }`;

export interface Spark {
  from: Vector3;
  speed: Vector3;
  born: number;
  life: number;
  /** Half the width of its hot core in metres. */
  width: number;
  /** Seconds of its way that glow behind it. */
  tail: number;
  /** How fast the air slows it down. */
  drag: number;
  /** Speed at which it sinks in the end. */
  sink: number;
  /** About 1 is a dark ember, 10 glows, 100 is white. */
  heat: number;
  /** Which of the three tones. */
  tone: number;
  /** From 0 to 1: how much it crackles. */
  crackle: number;
}

/** Where a spark is after so many seconds. The shader below does the same. */
export const flown = ({ from, speed, drag, sink }: Pick<Spark, 'from' | 'speed' | 'drag' | 'sink'>, age: number) => {
  const slowed = (1 - Math.exp(-drag * age)) / drag;
  return from.clone().addScaledVector(speed, slowed).add(new Vector3(0, -sink * (age - slowed), 0));
};

/** Seeded, so that the fireworks look the same every time. */
export const random = () => MathUtils.seededRandom();
export const within = (low: number, high: number) => low + (high - low) * random();
export const scatter = (reach: number) => {
  const [turn, height] = [random() * Math.PI * 2, random() * 2 - 1];
  const flat = Math.sqrt(1 - height * height);
  return new Vector3(Math.cos(turn) * flat, height, Math.sin(turn) * flat).multiplyScalar(reach);
};

/** Draws a line of light between two points in view space. Everything that glows and moves ends up here. */
export const STREAK = /* glsl */ `
  ${COOL}
  uniform float thinnest;
  varying vec4 vPlace;
  float streak(vec3 head, vec3 end, float width) {
    // What has passed the viewer is cut at the lens.
    const float LENS = -0.12;
    if (head.z > LENS && end.z > LENS) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return 0.0; }
    if (head.z > LENS) head = mix(end, head, (LENS - end.z) / (head.z - end.z));
    if (end.z > LENS) end = mix(head, end, (LENS - head.z) / (end.z - head.z));
    vec4 a = projectionMatrix * vec4(head, 1.0), b = projectionMatrix * vec4(end, 1.0);
    vec2 screen = vec2(projectionMatrix[1][1] / projectionMatrix[0][0], 1.0);
    vec2 from = b.xy / b.w * screen, to = a.xy / a.w * screen;
    float far = distance(from, to);
    vec2 along = far > 1e-5 ? (to - from) / far : vec2(0.0, 1.0);
    // The glow around the core is three times as wide.
    vec2 wide = 3.0 * width * projectionMatrix[1][1] / vec2(b.w, a.w);
    // Limits the width, otherwise a spark close to the camera gets far too thick.
    vec2 drawn = clamp(wide, vec2(thinnest), vec2(max(thinnest, 0.0095)));
    float here = mix(drawn.x, drawn.y, position.y);
    vec2 place = mix(from, to, position.y) + (vec2(-along.y, along.x) * position.x + along * (position.y * 2.0 - 1.0)) * here;
    // Seen from near it is a glowing wire, from afar a soft dot, or it would flicker between the pixels.
    vPlace = vec4(position.x, position.y * (far / here + 2.0) - 1.0, far / here, mix(11.0, 34.0, smoothstep(1.2, 3.0, here / thinnest)));
    gl_Position = vec4(place / screen, mix(b.z / b.w, a.z / a.w, position.y), 1.0);
    // Sparks below the minimum width are drawn darker instead of thinner.
    return sqrt(min(mix(wide.x, wide.y, position.y) / here, 1.0)) * cool(place.y);
  }`;

export const STREAK_LIGHT = /* glsl */ `
  varying vec4 vPlace;
  float streakLight() {
    float along = clamp(vPlace.y, 0.0, vPlace.z);
    // Lines run out thin and dark towards their end, dots stay round.
    float fresh = mix(1.0, along / max(vPlace.z, 0.001), smoothstep(1.0, 8.0, vPlace.z));
    float away = length(vec2(vPlace.x / (0.25 + 0.75 * fresh), vPlace.y - along));
    float halo = max(1.0 - away, 0.0);
    return (exp(-away * away * vPlace.w) + 0.055 * halo * halo) * fresh;
  }`;

/** One square, to be drawn once for every instance. */
export const createSquare = () => {
  const square = new InstancedBufferGeometry();
  square.setAttribute('position', new Float32BufferAttribute([-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0], 3));
  square.setIndex([0, 1, 2, 0, 2, 3]);
  return square;
};

export const createSparks = (sparks: readonly Spark[], uniforms: FireUniforms) => {
  const geometry = createSquare();
  const attribute = (name: string, size: number, values: (spark: Spark) => number[]) =>
    geometry.setAttribute(name, new InstancedBufferAttribute(new Float32Array(sparks.flatMap(values)), size));
  attribute('from', 3, ({ from }) => from.toArray());
  attribute('speed', 3, ({ speed }) => speed.toArray());
  attribute('course', 4, ({ born, life, width, tail }) => [born, life, width, tail]);
  attribute('nature', 4, ({ drag, sink, heat, crackle }) => [drag, sink, heat, crackle]);
  attribute('tone', 1, ({ tone }) => [tone]);
  const mesh = new Mesh(
    geometry,
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      side: DoubleSide,
      uniforms,
      vertexShader: /* glsl */ `
        attribute vec3 from, speed;
        attribute vec4 course, nature;
        attribute float tone;
        uniform float time;
        uniform vec3 tones[3];
        varying vec3 vTone;
        varying float vHeat;
        ${EMBER}
        ${STREAK}
        vec3 flown(float age) {
          float slowed = (1.0 - exp(-nature.x * age)) / nature.x;
          vec3 place = from + speed * slowed;
          place.y -= nature.y * (age - slowed);
          // Rising warm air makes light sparks drift.
          float play = 0.05 * age * min(nature.y, 1.0);
          return place + play * vec3(sin(age * 3.1 + course.x * 91.0), 0.0, cos(age * 2.7 + course.x * 57.0));
        }
        void main() {
          float age = time - course.x, share = age / course.y;
          if (age < 0.0 || share > 1.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
          vec3 head = (modelViewMatrix * vec4(flown(age), 1.0)).xyz;
          vec3 end = (modelViewMatrix * vec4(flown(max(age - course.w * mix(1.0, 0.3, smoothstep(0.15, 0.8, age)), 0.0)), 1.0)).xyz;
          float seen = streak(head, end, course.z);
          float chance = fract(sin(floor(time * 34.0) * 12.9898 + course.x * 417.0 + from.x * 78.233) * 43758.5453);
          vHeat = nature.z * exp(-3.4 * share) * smoothstep(1.0, 0.8, share) * seen * (1.0 - nature.w * step(0.35, chance));
          vTone = ember(tones[int(tone + 0.5)]);
        }`,
      fragmentShader: /* glsl */ `
        varying vec3 vTone;
        varying float vHeat;
        ${FIRE}
        ${STREAK_LIGHT}
        void main() { gl_FragColor = vec4(fire(vTone, vHeat * streakLight()), 1.0); }`,
    }),
  );
  mesh.frustumCulled = false;
  mesh.renderOrder = 12;
  return mesh;
};
