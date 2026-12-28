import {
  AdditiveBlending,
  type BufferAttribute,
  type BufferGeometry,
  CustomBlending,
  DoubleSide,
  Float32BufferAttribute,
  FrontSide,
  Group,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  MathUtils,
  Mesh,
  NoBlending,
  type Object3D,
  OneFactor,
  OneMinusSrcAlphaFactor,
  type PerspectiveCamera,
  PlaneGeometry,
  ShaderMaterial,
  type Side,
  SRGBColorSpace,
  type Texture,
  Vector3,
  type WebGLRenderer,
} from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { createSquare } from './fire';
import { MOON_DIRECTION } from './flight';
import { FILM } from './hall/light';
import { PICTURE } from './landscape';
import { createMirror, MIRROR, MIRRORED } from './mirror';
import { NOISE } from './noise';
import { WATER, WATER_LEVEL, WORLD } from './water';

/*
 * The castle as a model, for the flight into the great hall, from `tools/castle`. It stands where the picture of the valley
 * shows it, and takes over from the picture before we leave the shore. One picture holds the light on all of its stone:
 * windows and fires, moon, and sky, worked out by Blender. The shaders give each its colour and shade stone, slate and rock with it.
 */

/** How far away the castle stands, in units of the scene. */
const AWAY = 310;
/** Seconds of the flight in which the model fades from the projected picture to its own materials. */
const UNVEILS = [0.4, 5] as const;
/** Heights of the still water: the lake in the scene, and the wet court relative to the floor of the hall. */
const LAKE = WATER_LEVEL * WORLD;
const COURT = -3;
/** Camera z at which the court appears over the roofs, the lake disappears beside the castle, and the court covers everything behind the camera. */
const [COURT_SHOWS, SHORE, COURT_HIDES] = [-232, -250, -352];
/** Camera z between which the paving of the court is visible. */
const PAVING_SHOWS = [-283, -358] as const;

const vector = (numbers: number[]) => `vec${numbers.length}(${numbers.map((number) => number.toFixed(4)).join(', ')})`;

/** Where the moon stands as we see it. It would light nothing on our side, so on the castle it shines from farther to the left. */
const MOON = /* glsl */ `
  const vec3 MOON = ${vector(MOON_DIRECTION.toArray())};
  const vec3 MOONWARD = vec3(-0.7170, 0.5975, -0.3585);`;

/** Tone mapping and haze: distant parts fade to the blue of the night. */
const SHOW = /* glsl */ `
  uniform sampler2D valley;
  uniform float painted;
  ${FILM}
  const vec3 HAZE = vec3(0.022, 0.040, 0.082);
  vec3 distant(vec3 light, float away) { return mix(light, HAZE, 1.0 - exp(-away / 1500.0)); }

  /** What the picture of the valley shows in the direction of a place, as seen from the shore. */
  vec4 picture(vec3 place) {
    vec2 at = place.xy / -place.z * 100.0 - ${vector([PICTURE.shift, PICTURE.bottom])};
    return texture2D(valley, at / ${vector([PICTURE.width, PICTURE.top - PICTURE.bottom])} + vec2(0.5, 0.0));
  }
  /** At first the picture is projected onto the model. It fades out during the flight. */
  vec3 seen(vec3 light, vec3 place) {
    vec3 own = film(distant(light, distance(place, cameraPosition)));
    if (painted <= 0.0) return own;
    vec4 worn = picture(place);
    return mix(own, worn.rgb, painted * worn.a);
  }`;

/** What the model is built of. Its names in the model are the same. */
type Kind = 'stone' | 'slate' | 'rock' | 'paving';
type Uniforms = Record<string, { value: unknown }>;

/** @param uniforms everything the materials share */
const createSurface = (geometry: BufferGeometry, kind: Kind, uniforms: Uniforms, tile: Texture, side: Side) =>
  new Mesh(
    geometry,
    new ShaderMaterial({
      // Drawn after the sky, which is nearer than the castle and has no depth.
      transparent: true,
      blending: NoBlending,
      side,
      defines: { [kind.toUpperCase()]: '' },
      uniforms: { ...uniforms, tile: { value: tile } },
      vertexShader: /* glsl */ `
        attribute vec4 _place;
        attribute vec2 uv1;
        varying vec3 vPlace, vNormal;
        varying vec2 vTile;
        // Taken within the triangle: beyond its edge lies the light of another wall.
        centroid varying vec2 vLight;
        varying float vTone;
        void main() {
          vec4 world = modelMatrix * vec4(_place.xyz, 1.0);
          vPlace = world.xyz;
          vNormal = normal;
          vTile = uv / 1024.0;
          vLight = uv1;
          vTone = _place.w / 1000.0;
          gl_Position = projectionMatrix * viewMatrix * world;
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D light, tile;
        uniform vec3 owl;
        varying vec3 vPlace, vNormal;
        varying vec2 vTile;
        centroid varying vec2 vLight;
        varying float vTone;
        ${NOISE}
        ${SHOW}
        ${MOON}
        ${kind === 'paving' ? MIRROR : ''}
        void main() {
          vec3 gaze = normalize(vPlace - cameraPosition);
          vec3 smoothNormal = normalize(vNormal);
          // The two directions of the tile on the surface.
          vec3 px = dFdx(vPlace), py = dFdy(vPlace);
          vec2 tx = dFdx(vTile), ty = dFdy(vTile);
          vec3 across = cross(py, smoothNormal), along = cross(smoothNormal, px);
          vec3 u = across * tx.x + along * ty.x, v = across * tx.y + along * ty.y;
          float size = inversesqrt(max(max(dot(u, u), dot(v, v)), 1e-12));
          #ifdef ROCK
            // Broken rock has no direction of its own: its tile lies on it from three sides.
            vec3 share = smoothNormal * smoothNormal;
            share *= share;
            share /= share.x + share.y + share.z;
            vec3 a = texture2D(tile, -vPlace.zy / 9.0).rgb, b = texture2D(tile, vPlace.xz / 9.0).rgb, c = texture2D(tile, vPlace.xy * vec2(1.0, -1.0) / 9.0).rgb;
            vec3 rough = normalize(smoothNormal + 2.4 * (share.x * vec3(0.0, a.g - 0.5, 0.5 - a.r) + share.y * vec3(b.r - 0.5, 0.0, 0.5 - b.g) + share.z * vec3(c.rg - 0.5, 0.0)));
            float grain = dot(share, vec3(a.b, b.b, c.b));
          #else
            vec3 texel = texture2D(tile, vec2(vTile.x, -vTile.y)).rgb;
            vec2 slope = (texel.rg - 0.5) * 2.4;
            vec3 rough = normalize(smoothNormal + (u * slope.x + v * slope.y) * size);
            float grain = texel.b;
          #endif

          vec3 baked = texture2D(light, vLight).rgb;
          baked *= baked * vec3(1.6, 1.05, 1.2);
          // How much more or less a stone turns to the moon than its wall does.
          float moon = baked.g * clamp((max(dot(rough, MOONWARD), 0.0) + 0.12) / (max(dot(smoothNormal, MOONWARD), 0.0) + 0.12), 0.0, 2.6);
          float sky = baked.b * (0.72 + 0.28 * dot(rough, vec3(-0.35, 0.92, 0.18))) * (0.72 + 0.28 * dot(rough, smoothNormal));
          // The light of windows and fires comes from where it is brighter.
          float warm = baked.r, warmer = texture2D(light, vLight, 2.0).r;
          vec2 rises = vec2(dFdx(warmer), dFdy(warmer)) / max(warmer, 0.02);
          vec3 towards = (across * rises.x + along * rises.y) / max(abs(dot(px, across)), 1e-9);
          towards *= 3.0 / (1.0 + 3.0 * length(towards));
          warm *= clamp(1.0 + 1.4 * dot(rough - smoothNormal, towards), 0.2, 2.2);
          // The owl is a light too. Its light is weaker in corners, measured by how much sky they see.
          vec3 toOwl = owl - vPlace;
          float silver = max(dot(rough, normalize(toOwl)), 0.0) * (0.15 + baked.b) * 6.5 / (dot(toOwl, toOwl) + 5.0);

          float shade = grain * grain * vTone;
          #ifdef SLATE
            shade *= 1.5;
            moon *= 0.8;
            sky *= 1.7;
            // Slate is smooth: at a flat angle it mirrors the sky around the moon.
            vec3 back = reflect(gaze, rough);
            float gloss = pow(clamp(1.0 - dot(mix(rough, smoothNormal, 0.75), -gaze), 0.0, 1.0), 4.0) * (0.25 + 0.75 * baked.b);
            vec3 sheen = vec3(0.10, 0.15, 0.27) * (0.5 + 3.0 * pow(max(dot(back, MOON), 0.0), 6.0)) * gloss;
          #elif defined(ROCK)
            // Moss and fallen needles lie where it is flat.
            shade *= mix(4.2, 2.4, smoothstep(0.62, 0.9, smoothNormal.y));
            // Keeps hollows from turning black.
            sky = max(sky, 0.16);
            vec3 sheen = vec3(0.0);
          #else
            shade *= 3.2;
            vec3 sheen = vec3(0.0);
          #endif
          #ifdef PAVING
            // Wet from the last rain: darker, and in the hollows the water stands.
            float puddle = smoothstep(0.44, 0.60, 0.62 * noise(vPlace.xz * 0.31 + 3.0) + 0.38 * noise(vPlace.xz * 1.7));
            shade *= 0.62 - 0.30 * puddle;
          #endif
          vec3 shown = seen((vec3(0.42, 0.68, 1.38) * moon + vec3(0.050, 0.072, 0.146) * sky + vec3(2.25, 1.08, 0.37) * warm + vec3(0.34, 0.62, 1.05) * silver) * shade + sheen, vPlace);
          #ifdef PAVING
            vec3 even = normalize(mix(rough, smoothNormal, 0.72 + 0.26 * puddle));
            vec3 back = reflect(gaze, even);
            float grazing = clamp(1.0 - dot(even, -gaze), 0.0, 1.0);
            shown += mirrored(vec2(back.x, max(back.y, 0.0)) / max(-back.z, 0.05), 1.6 - 1.4 * puddle).rgb * (0.045 + 0.95 * pow(grazing, 5.0)) * (0.35 + 0.65 * puddle);
          #endif
          gl_FragColor = vec4(shown, 1.0);
          #include <colorspace_fragment>
        }`,
    }),
  );

/** Candlelight behind stained glass. Every window flickers on its own. */
const createWindows = (geometry: BufferGeometry, uniforms: Uniforms, glass: Texture) =>
  new Mesh(
    geometry,
    new ShaderMaterial({
      transparent: true,
      blending: NoBlending,
      uniforms: { ...uniforms, glass: { value: glass } },
      vertexShader: /* glsl */ `
        attribute vec4 _place;
        attribute vec2 uv1;
        varying vec3 vPlace;
        centroid varying vec2 vGlass;
        varying vec2 vLuck;
        varying float vBright;
        void main() {
          vec4 world = modelMatrix * vec4(_place.xyz, 1.0);
          vPlace = world.xyz;
          vGlass = vec2(uv.x / 16384.0, 1.0 - uv.y / 16384.0);
          vLuck = uv1;
          vBright = _place.w / 1000.0;
          gl_Position = projectionMatrix * viewMatrix * world;
        }`,
      fragmentShader: /* glsl */ `
        uniform float time;
        uniform sampler2D glass;
        varying vec3 vPlace;
        centroid varying vec2 vGlass;
        varying vec2 vLuck;
        varying float vBright;
        ${NOISE}
        ${SHOW}
        void main() {
          float flicker = 0.86 + 0.28 * noise(vec2(vLuck.x * 91.0, time * 2.2));
          gl_FragColor = vec4(seen(texture2D(glass, vGlass).rgb * vec3(5.0, 4.0, 2.8) * vBright * flicker, vPlace), 1.0);
          #include <colorspace_fragment>
        }`,
    }),
  );

/** One square for each place in the model, drawn at once. */
const createSquares = (places: BufferGeometry, material: ShaderMaterial) => {
  const geometry = createSquare();
  for (const name of ['_place', '_about']) {
    const { array, normalized } = places.attributes[name] as BufferAttribute;
    geometry.setAttribute(name, new InstancedBufferAttribute(array, 4, normalized));
  }
  return new Mesh(geometry, material);
};

/** Firs and pines, as pictures that turn to us. The same places in the picture as TREES in `tools/castle/sprites.py`. */
const createTrees = (places: BufferGeometry, uniforms: Uniforms, sprites: Texture) =>
  createSquares(
    places,
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      premultipliedAlpha: true,
      uniforms: { ...uniforms, sprites: { value: sprites } },
      vertexShader: /* glsl */ `
        attribute vec4 _place, _about;
        uniform float time;
        varying vec2 vUv;
        varying vec3 vPlace, vLit;
        const vec2 PARTS[4] = vec2[4](vec2(3.0, 252.0), vec2(258.0, 280.0), vec2(541.0, 258.0), vec2(802.0, 220.0));
        void main() {
          vec3 foot = (modelMatrix * vec4(_place.xyz, 1.0)).xyz;
          float tall = _place.w / 1000.0, look = floor(_about.w * 255.0 / 16.0 + 0.5), which = floor(look / 2.0);
          vec2 part = PARTS[int(which)];
          vec3 towards = normalize(cameraPosition - foot);
          vec3 right = normalize(vec3(towards.z, 0.0, -towards.x));
          // Seen from above they lean back a little, or they would look short.
          vec3 up = normalize(mix(vec3(0.0, 1.0, 0.0), cross(towards, right), 0.45));
          float height = mix(-8.0, 504.0, position.y) / 496.0;
          float sway = 0.012 * tall * height * height * sin(time * 1.1 + foot.x * 0.35 + foot.z * 0.21);
          vPlace = foot + right * (position.x * tall * part.y / 992.0 + sway) + up * height * tall;
          vUv = vec2((part.x + part.y * (0.5 + 0.5 * position.x * (look > which * 2.0 + 0.5 ? -1.0 : 1.0))) / 1024.0, 1.0 - position.y);
          // Some stand so close to a wall that no light was found for them.
          vLit = max(_about.xyz * _about.xyz * vec3(1.0, 1.1, 0.8), vec3(0.0, 0.25, 0.0));
          gl_Position = projectionMatrix * viewMatrix * vec4(vPlace, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D sprites;
        varying vec2 vUv;
        varying vec3 vPlace, vLit;
        ${SHOW}
        void main() {
          vec3 texel = texture2D(sprites, vUv).rgb;
          float cover = smoothstep(0.08, 0.7, texel.b);
          if (cover < 0.02) discard;
          vec2 shine = texel.rg * texel.rg / max(texel.b, 0.15);
          vec3 light = vec3(0.26, 0.42, 0.80) * shine.r * vLit.x + vec3(0.016, 0.028, 0.050) * shine.g * vLit.y + vec3(1.6, 0.66, 0.15) * shine.g * vLit.z;
          gl_FragColor = vec4(seen(light, vPlace), 1.0);
          #include <colorspace_fragment>
          gl_FragColor *= cover;
        }`,
    }),
  );

/** The air around every window and lantern. From afar it keeps them alight when they are smaller than a pixel. */
const createGlows = (places: BufferGeometry, uniforms: Uniforms) =>
  createSquares(
    places,
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      premultipliedAlpha: true,
      uniforms,
      vertexShader: /* glsl */ `
        attribute vec4 _place, _about;
        uniform float time, painted;
        varying vec2 vAt;
        varying vec4 vGlow;
        ${NOISE}
        void main() {
          vec4 view = viewMatrix * modelMatrix * vec4(_place.xyz, 1.0);
          float size = _place.w / 1000.0, away = -view.z, lantern = _about.z;
          vAt = vec2(position.x, position.y * 2.0 - 1.0);
          float flicker = 0.86 + 0.28 * noise(vec2(_about.y * 91.0, time * 2.2));
          float reach = max(mix(1.6, 7.0, lantern) * size + mix(0.5, 0.4, lantern), away * 0.008);
          // Close by the air is clear.
          vGlow = vec4(vec3(1.0, 0.52, 0.17) * _about.x * flicker * mix(0.30, 0.9, lantern) * smoothstep(3.0, 30.0, away + 22.0 * lantern) * (1.0 - painted), lantern);
          vec4 place = projectionMatrix * vec4(view.xy + vAt * reach, view.z, 1.0);
          // It lies before the wall that carries the window.
          vec4 nearer = projectionMatrix * vec4(view.xy, min(view.z + reach, -0.6), 1.0);
          gl_Position = vec4(place.xy, nearer.z / nearer.w * place.w, place.w);
        }`,
      fragmentShader: /* glsl */ `
        varying vec2 vAt;
        varying vec4 vGlow;
        void main() {
          float away = length(vAt);
          float light = pow(max(1.0 - away, 0.0), 2.2) * (0.55 + 0.45 * vGlow.a / (away * 5.0 + 0.25));
          gl_FragColor = vec4(vGlow.rgb * light, 0.0);
        }`,
    }),
  );

/** Places in the picture of the air: SEEN and CLOUDS in `tools/castle/air.py`. The upper part holds mountains, the lower one clouds, two in a row. */
const RANGE = { side: 1.12, low: -0.06, high: 0.395, share: 416 / 1024 };
/** How far below the horizon the valley between castle and mountains reaches. */
const VALLEY = -0.9;
/** Channels of the texture: red is moonlight, green is skylight, blue is opacity. */
const IN_THE_AIR = /* glsl */ `
  uniform sampler2D air;
  vec3 lit(vec3 texel, float moon, float sky) {
    return vec3(0.42, 0.66, 1.0) * texel.r * texel.r * moon + vec3(0.035, 0.061, 0.124) * texel.g * texel.g * sky;
  }`;

/** The mountains behind the castle and the dark valley before them, as far away as the sky. At first they show the hills of the picture. */
const createMountains = (uniforms: Uniforms) => {
  const { side, low, high } = RANGE;
  const mountains = new Mesh(
    new PlaneGeometry(2 * side, high - VALLEY).translate(0, (VALLEY + high) / 2, -1).scale(1500, 1500, 1500),
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      premultipliedAlpha: true,
      uniforms,
      vertexShader: /* glsl */ `
        varying vec2 vUv;
        varying vec3 vWay;
        void main() {
          vUv = vec2(uv.x, (1.0 - uv.y) * ${((RANGE.share * (high - VALLEY)) / (high - low)).toFixed(5)});
          vWay = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        varying vec2 vUv;
        varying vec3 vWay;
        uniform float time;
        ${NOISE}
        ${SHOW}
        ${IN_THE_AIR}
        void main() {
          vec3 texel = texture2D(air, vec2(vUv.x, min(vUv.y, ${(RANGE.share - 1.5 / 1024).toFixed(5)}))).rgb;
          float cover = smoothstep(0.15, 0.75, texel.b);
          vec4 worn = picture(vWay);
          float height = vWay.y / -vWay.z;
          // Air gathers in the valleys. Below us it is a sea of mist, and dark woods show through its holes.
          vec3 mist = vec3(0.024, 0.043, 0.077);
          if (height < 0.0) {
            vec2 at = (cameraPosition.xz + vWay.xz / -vWay.y * (cameraPosition.y - 8.0)) / 46.0 + vec2(time * 0.012, 0.0);
            at += 0.8 * vec2(noise(at * 0.7 + 3.0), noise(at * 0.7 + 9.0));
            float billows = 0.50 * noise(at) + 0.32 * noise(at * 2.3 + 4.0) + 0.18 * noise(at * 5.1);
            mist *= mix(1.0, (0.5 + 2.4 * smoothstep(0.25, 0.80, billows)) * mix(1.0, 0.45, smoothstep(-0.3, -0.8, height)), smoothstep(-0.02, -0.16, height));
          }
          vec3 light = mix(lit(texel, 0.33, 0.62), mist, smoothstep(0.13, -0.045, height));
          gl_FragColor = vec4(mix(film(light) * cover, worn.rgb * worn.a, painted), 1.0);
          #include <colorspace_fragment>
          gl_FragColor.a = mix(cover, worn.a, painted);
        }`,
    }),
  );
  return mountains;
};

/** Clouds with the moon behind them: which of the four, its middle, its width, how much of it one sees, whether it is mirrored, and how much lower it lies than its picture. */
type Cloud = readonly [which: number, x: number, y: number, z: number, wide: number, thick: number, turned?: number, low?: number];
/** Behind the castle, over the lake and the court. */
const FAR_CLOUDS: readonly Cloud[] = [
  [0, -760, 60, -1500, 1300, 0.9],
  [1, 640, 90, -1450, 1250, 0.85, 1],
  [1, -330, 24, -1250, 900, 0.9],
  [0, 330, 6, -1150, 860, 0.85, 1],
  [2, -470, 150, -1050, 560, 0.6],
  [3, 420, 170, -1000, 520, 0.6],
  [0, -70, -26, -900, 620, 0.9],
  // Two that the moon shines through.
  [1, -330, 372, -1210, 760, 0.8, 1],
  [0, 270, 452, -1200, 700, 0.7],
];
/** Between the towers and around them. */
const NEAR_CLOUDS: readonly Cloud[] = [
  [1, 74, 66, -470, 210, 0.85],
  [0, -96, 60, -460, 220, 0.85, 1],
  [2, 8, 96, -420, 150, 0.7],
  [3, 58, 84, -372, 110, 0.8],
  [2, -62, 78, -356, 120, 0.85, 1],
  [2, 34, 62, -334, 90, 0.7],
  [3, -44, 92, -318, 84, 0.75],
  [2, 30, 94, -300, 76, 0.7, 1],
  [3, -34, 66, -268, 84, 0.6],
  [2, 26, 46, -240, 90, 0.5],
  [3, -30, 22, -205, 110, 0.4, 1],
  // Mist on the lake, before the shore.
  [0, -52, 2, -190, 170, 0.45, 0, 0.42],
  [1, 74, 2, -186, 170, 0.45, 1, 0.42],
  [2, 14, 1, -172, 120, 0.4, 0, 0.4],
  [3, -50, 0, -150, 110, 0.35, 1, 0.34],
  [2, 48, 0, -140, 100, 0.35, 1, 0.34],
];

const createClouds = (clouds: readonly Cloud[], uniforms: Uniforms) => {
  const geometry = new InstancedBufferGeometry();
  geometry.setAttribute('position', new Float32BufferAttribute([-0.5, -0.1484, 0, 0.5, -0.1484, 0, 0.5, 0.1484, 0, -0.5, 0.1484, 0], 3));
  geometry.setIndex([0, 1, 2, 0, 2, 3]);
  const sorted = [...clouds].sort((a, b) => a[3] - b[3]);
  geometry.setAttribute('place', new InstancedBufferAttribute(new Float32Array(sorted.flatMap(([, x, y, z, wide]) => [x, y, z, wide])), 4));
  geometry.setAttribute('about', new InstancedBufferAttribute(new Float32Array(sorted.flatMap(([which, , , , , thick, turned = 0, low = 1]) => [which, thick, turned, low])), 4));
  return new Mesh(
    geometry,
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: CustomBlending,
      blendSrc: OneFactor,
      blendDst: OneMinusSrcAlphaFactor,
      uniforms,
      vertexShader: /* glsl */ `
        attribute vec4 place, about;
        uniform float time, painted;
        varying vec2 vUv, vAt;
        varying vec3 vPlace;
        varying float vThick, vOnWater;
        void main() {
          vec3 middle = place.xyz + vec3(sin(time * 0.021 + place.x) * 0.09 * place.w, 0.0, 0.0);
          vec3 gaze = middle - cameraPosition;
          vec3 right = normalize(vec3(-gaze.z, 0.0, gaze.x));
          vPlace = middle + right * position.x * place.w + vec3(0.0, position.y * place.w * about.w, 0.0);
          vec2 at = vec2(position.x + 0.5, 0.5 - position.y / 0.2969);
          vAt = at * 2.0 - 1.0;
          if (about.z > 0.5) at.x = 1.0 - at.x;
          vUv = vec2((mod(about.x, 2.0) + at.x) * 0.5, mix(${RANGE.share.toFixed(5)}, 1.0, (floor(about.x * 0.5) + at.y) * 0.5));
          vOnWater = step(about.w, 0.99);
          // Clouds close to the camera fade out, otherwise we would fly through a white wall.
          vThick = about.y * (1.0 - painted) * smoothstep(0.12, 0.62, length(gaze) / place.w);
          gl_Position = projectionMatrix * viewMatrix * vec4(vPlace, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        varying vec2 vUv, vAt;
        varying vec3 vPlace;
        varying float vThick, vOnWater;
        ${SHOW}
        ${MOON}
        ${IN_THE_AIR}
        void main() {
          vec3 texel = texture2D(air, vUv).rgb;
          // Mist rises from the water, it has no edge there.
          vec2 edge = smoothstep(1.0, 0.86, abs(vAt));
          float cover = texel.b * vThick * edge.x * edge.y * mix(1.0, smoothstep(${LAKE.toFixed(1)}, ${(LAKE + 6).toFixed(1)}, vPlace.y), vOnWater);
          if (cover < 0.004) discard;
          vec3 gaze = normalize(vPlace - cameraPosition);
          // The nearer to the moon, the more of its light comes through.
          float through = 0.20 + 1.1 * pow(max(dot(gaze, MOON), 0.0), 6.0);
          vec3 light = lit(texel, through, 1.6) / max(texel.b, 0.05) * mix(vec3(1.0), vec3(0.55, 0.72, 0.95), vOnWater);
          gl_FragColor = vec4(film(light), 1.0);
          #include <colorspace_fragment>
          gl_FragColor *= cover;
        }`,
    }),
  );
};

/** The lake, as the picture of the valley paints it from the shore: the same waves, and the same way to mirror what stands above it. */
const createLake = (uniforms: Uniforms, ripples: Texture) =>
  new Mesh(
    new PlaneGeometry(3200, 1600).rotateX(-Math.PI / 2).translate(0, LAKE, -740),
    new ShaderMaterial({
      transparent: true,
      // The boats lie in the same plane, with their mirror images.
      depthWrite: false,
      uniforms: { ...uniforms, ripples: { value: ripples } },
      vertexShader: /* glsl */ `
        varying vec3 vPlace;
        void main() {
          vPlace = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform float time, painted;
        varying vec3 vPlace;
        ${NOISE}
        ${WATER}
        ${MIRROR}
        ${MOON}
        /** What a ray from the water meets, its direction given as tangents: the sky with the moon, and the castle. */
        vec3 above(vec2 view, float blur) {
          vec3 sky = mix(vec3(0.004, 0.069, 0.138), vec3(0.001, 0.018, 0.042), smoothstep(0.0, 0.3, view.y)) * mix(vec3(1.8, 0.66, 1.1), vec3(1.0), painted);
          vec2 off = (view - MOON.xy / -MOON.z) / vec2(0.05 + blur, 0.06 + blur);
          sky += vec3(0.9, 0.86, 0.72) * exp(-dot(off, off)) + (1.0 - painted) * vec3(0.10, 0.16, 0.25) * exp(-0.09 * dot(off, off));
          vec4 land = mirrored(view, blur * 45.0);
          return sky * (1.0 - land.a) + land.rgb;
        }
        void main() {
          vec3 gaze = vPlace - cameraPosition;
          vec2 view = gaze.xy / max(-gaze.z, 0.02 * length(gaze));
          float down = max(-view.y, 0.004);
          vec3 wave = waves(vec2(vPlace.x, -vPlace.z) / ${WORLD.toFixed(1)});
          float steep = down + wave.y;
          // A wave throws the light aside, and the farther the castle, the more so.
          float aside = clamp((vPlace.z + ${AWAY.toFixed(1)}) / (cameraPosition.z + ${AWAY.toFixed(1)}), 0.0, 1.0);
          vec3 sum = vec3(0.0);
          float shares = 0.0;
          for (int i = -2; i <= 2; i++) {
            float share = exp(-0.4 * float(i * i));
            sum += share * above(vec2(view.x + 2.0 * steep * wave.x * aside, abs(down + 2.0 * (wave.y + float(i) * 0.9 * wave.z) * aside)), wave.z);
            shares += share;
          }
          sum /= shares;
          float grazing = clamp(1.0 - abs(steep), 0.0, 1.0);
          // Warm light keeps its colour in dark water.
          sum = max(mix(vec3(dot(sum, vec3(0.3, 0.5, 0.2))), sum, 1.35), 0.0);
          // From higher up water mirrors less, but the windows should stay visible in it.
          // Behind the castle it sinks into the mist of the valley, and has no far edge.
          float veiled = smoothstep(280.0, 620.0, -vPlace.z) * (1.0 - painted);
          gl_FragColor = vec4(mix(vec3(0.0004, 0.004, 0.008), sum * vec3(0.72, 0.68, 0.74), 0.02 + 0.98 * pow(grazing, mix(4.0, 6.5, painted))), 1.0 - veiled);
          #include <colorspace_fragment>
        }`,
    }),
  );

/**
 * @param model `castle.glb` from `tools/castle`
 * @param water the picture of the valley, and the waves of its lake
 * @param hall where the doors of the hall stand
 */
export async function createCastle(model: GLTF, { valley, ripples }: { valley: Texture; ripples: Texture }, hall: Vector3, renderer: WebGLRenderer) {
  const pictures = (await model.parser.getDependencies('texture')) as Texture[];
  const [light, stone, slate, rock, paving, glass, trees, air] = pictures as [Texture, Texture, Texture, Texture, Texture, Texture, Texture, Texture];
  glass.colorSpace = SRGBColorSpace;
  for (const picture of pictures) picture.anisotropy = 8;
  const mirror = createMirror(renderer);
  const uniforms = { time: { value: 0 }, painted: { value: 1 }, valley: { value: valley }, light: { value: light }, air: { value: air }, owl: { value: new Vector3() }, ...mirror.uniforms };
  const tiles = { stone, slate, rock, paving };
  const object = new Group();
  const add = <Thing extends Mesh>(thing: Thing, order: number, mirrored = true) => {
    // Most of it is moved by its shader.
    thing.frustumCulled = false;
    thing.renderOrder = order;
    if (mirrored) thing.layers.enable(MIRRORED);
    object.add(thing);
    return thing;
  };
  // The lake hides what lies under water. Whatever lets something else shine through comes after what it is laid over.
  const parts = model.scene.children.map((child) => {
    const [zone, kind] = child.name.split('_') as [string, Kind | 'glass'];
    const { geometry } = child as Mesh;
    const mesh =
      zone === 'trees' ? add(createTrees(geometry, uniforms, trees), 0.85)
      : zone === 'glows' ? add(createGlows(geometry, uniforms), 0.9)
      : kind === 'glass' ? add(createWindows(geometry, uniforms, glass), 0.1)
      // Water does not mirror itself.
      : add(createSurface(geometry, kind, uniforms, tiles[kind], zone === 'shell' ? FrontSide : DoubleSide), 0.1, kind !== 'paving');
    mesh.position.copy(child.position);
    mesh.scale.copy(child.scale);
    return { zone, mesh };
  });
  const mountains = add(createMountains(uniforms), 0.05);
  add(createClouds(FAR_CLOUDS, uniforms), 0.5, false);
  const wisps = add(createClouds(NEAR_CLOUDS, uniforms), 0.95, false);
  const lake = add(createLake(uniforms, ripples), 0.8, false);

  return {
    object,
    textures: pictures,
    /** Draws a thing into the mirror image for the first time. */
    warm: mirror.warm,
    /**
     * @param flown seconds of the flight
     * @param owl where it flies ahead of us
     * @param world what shows in still water, if it is on the layer for that
     */
    update(time: number, flown: number, owl: Vector3, camera: PerspectiveCamera, world: Object3D) {
      uniforms.time.value = time;
      uniforms.owl.value.copy(owl);
      uniforms.painted.value = 1 - MathUtils.smoothstep(flown, ...UNVEILS);
      const { x, y, z } = camera.position;
      mountains.position.set(x, y, z);
      wisps.visible = flown > 0;
      const over = z > SHORE;
      lake.visible = over;
      // The glows of castle and court are one mesh, so it is always visible.
      for (const { zone, mesh } of parts) mesh.visible = zone === 'glows' || (zone === 'court' || zone === 'shell' ? z < COURT_SHOWS : z > COURT_HIDES);
      if (over) mirror.draw(world, camera, LAKE, Math.min((95 - 2 * LAKE + y) / (z + 290), 1.4));
      else if (z < PAVING_SHOWS[0] && z > PAVING_SHOWS[1]) mirror.draw(world, camera, hall.y + COURT, 1.6);
    },
  };
}
