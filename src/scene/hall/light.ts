import { Color, Vector3 } from 'three';
import { FIREWORKS_TAKE } from '../fireworks';
import { NOISE } from '../noise';

/** Metres from the doors to the last candle. */
const DEPTH = 46;

/** AgX tone mapping with deep shadows, as used when hall and castle were lit in Blender. Shortened from Three.js, licenses in public/notices.txt. */
export const FILM = /* glsl */ `
  vec3 film(vec3 c) {
    c = mat3(0.5448, 0.1404, 0.0888, 0.3738, 0.7541, 0.1789, 0.0814, 0.1054, 0.7323) * c;
    c = clamp((log2(max(c, 1e-10)) + 12.47393) / 16.5, 0.0, 1.0);
    vec3 c2 = c * c, c4 = c2 * c2;
    c = 15.5 * c4 * c2 - 40.14 * c4 * c + 31.96 * c4 - 6.868 * c2 * c + 0.4298 * c2 + 0.1191 * c - 0.00232;
    c = pow(max(c, 0.0), vec3(1.3));
    c = mix(vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), c, 1.1);
    c = pow(max(mat3(1.1271, -0.1413, -0.1413, -0.1106, 1.1578, -0.1106, -0.0165, -0.0165, 1.2519) * c, 0.0), vec3(2.2));
    return clamp(mat3(1.6605, -0.1246, -0.0182, -0.5876, 1.1329, -0.1006, -0.0728, -0.0083, 1.1187) * c, 0.0, 1.0);
  }`;

export const COMMON = /* glsl */ `
  uniform float time, wave, since, scale;
  uniform vec3 viewer;
  ${NOISE}
  const vec3 WARM = vec3(1.0, 0.43, 0.12);

  /** How bright the candles burn at a depth of the hall. The wave runs from the doors to the cup. */
  float candlelight(float depth, float soft) {
    float alive = smoothstep(wave * 1.3 - soft, wave * 1.3 + soft, depth / ${DEPTH.toFixed(1)} + soft);
    // They leap up for the winner and then burn low, so the fireworks are the light of the hall.
    float low = smoothstep(1.0, 2.8, since) * (1.0 - smoothstep(${(FIREWORKS_TAKE - 2.6).toFixed(1)}, ${(FIREWORKS_TAKE - 0.4).toFixed(1)}, since));
    return alive * (1.0 + step(0.0, since) * 1.1 * exp(-since * 1.5)) * (1.0 - 0.8 * low);
  }
  /** Clouds pass before the moon while the candles are out. */
  float moonlight() { return 1.0 - 0.85 * wave; }
  ${FILM}`;
/** The night above the hall in the direction of the gaze: stars behind drifting clouds. It depends only on the direction, like a sky at infinite distance. */
export const HEAVENS = /* glsl */ `
  float stars(vec2 p, float share) {
    vec2 cell = floor(p);
    float random = hash(cell);
    vec2 off = fract(p) - 0.2 - 0.6 * vec2(hash(cell + 17.0), hash(cell + 41.0));
    float twinkle = 0.75 + 0.25 * sin(time * (1.0 + 3.0 * random) + random * 90.0);
    float bright = hash(cell + 5.0);
    bright *= bright * bright;
    return step(share, random) * smoothstep(0.04 + 0.055 * bright, 0.0, length(off)) * twinkle * (0.12 + 1.2 * bright);
  }
  vec3 heavens(vec3 gaze) {
    vec2 p = gaze.xy / max(-gaze.z, 0.4 * length(gaze));
    vec2 q = p * vec2(1.1, 2.2) + vec2(time * 0.012, 0.0);
    q += 0.55 * vec2(noise(q * 2.1 + 3.0), noise(q * 2.1 + vec2(17.0, time * 0.02))) - 0.27;
    float cloud = 0.0, part = 0.46;
    // Each layer lies askew to the one before, so that no grid shows.
    for (int i = 0; i < 5; i += 1) {
      q = mat2(1.64, 1.18, -1.18, 1.64) * q + vec2(time * 0.006, 3.7);
      cloud += part * noise(q);
      part *= 0.55;
    }
    float veil = smoothstep(0.36, 0.74, cloud);
    vec3 color = mix(vec3(0.010, 0.030, 0.050), vec3(0.004, 0.010, 0.022), smoothstep(0.1, 1.1, p.y));
    color += vec3(0.75, 0.88, 1.0) * (stars(p * 27.0, 0.55) + 0.7 * stars(p * 53.0 + 9.0, 0.4)) * (1.0 - veil);
    // The moon is behind the end wall, to the left.
    vec2 moon = p - vec2(-0.45, 0.35);
    color += vec3(0.05, 0.105, 0.16) * (0.35 + 1.4 * exp(-dot(moon, moon) * 2.2)) * veil * (0.4 + 0.9 * smoothstep(0.8, 0.4, cloud));
    return color * (0.4 + 0.6 * moonlight());
  }`;
/** How much light the page leaves to the picture. It writes over the upper and the lower part once we are at rest. */
export const PAGE = /* glsl */ `
  uniform float rest, texts, tall;
  float page() {
    float height = gl_FragCoord.y / tall;
    return 1.0 - 0.7 * rest * smoothstep(0.70, 0.84, height) - 0.9 * texts * smoothstep(0.33, 0.16, height);
  }`;
/** Grain finer than the steps of the screen keeps the dark free of bands. */
export const GRAIN = 'gl_FragColor.rgb += (hash(gl_FragCoord.xy) - 0.5) / 255.0;';

export const createUniforms = () => ({
  time: { value: 0 },
  wave: { value: 0 },
  since: { value: -1 },
  scale: { value: 1 },
  viewer: { value: new Vector3() },
  doors: { value: 0 },
  rest: { value: 0 },
  texts: { value: 0 },
  tall: { value: 1 },
  cupLeft: { value: new Color() },
  cupRight: { value: new Color() },
  cupStrength: { value: 0 },
  sparkLight: { value: new Color() },
  sparkFrom: { value: new Vector3() },
  owl: { value: new Vector3() },
  houseLeft: { value: new Color() },
  houseRight: { value: new Color() },
});
export type Uniforms = ReturnType<typeof createUniforms>;

/** Lets a light shine over the edge of what it stands on. */
export const NEARER = /* glsl */ `
  vec4 nearer(vec4 view, float metres) {
    vec4 place = projectionMatrix * view, front = projectionMatrix * vec4(view.xy, view.z + metres, 1.0);
    return vec4(place.xy, front.z / front.w * place.w, place.w);
  }`;
