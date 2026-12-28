import {
  type BufferGeometry,
  Color,
  DataTexture,
  Group,
  LinearFilter,
  LinearMipmapLinearFilter,
  MathUtils,
  Mesh,
  PlaneGeometry,
  ShaderMaterial,
  SRGBColorSpace,
  type Texture,
  type Vector3,
} from 'three';
import { createBoats } from './boats';
import { MOON_DIRECTION } from './flight';
import { NOISE } from './noise';
import { createRipples, WATER } from './water';

/** Frame of the rendered pictures, as seen from the camera at a distance of 100. */
export const PICTURE = { width: 125, top: 36, bottom: -34, shift: -5 };

interface LandscapeTextures {
  /** Lake, castle and hills with a transparent sky. */
  valley: Texture;
  /** White where the lake is. */
  lake: Texture;
}

const PASS_UV = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }`;

/** Places a picture so that it fills the same part of the view at any distance. */
const createPicture = (material: ShaderMaterial, distance: number) => {
  const scale = distance / 100;
  const height = PICTURE.top - PICTURE.bottom;
  const picture = new Mesh(new PlaneGeometry(PICTURE.width * scale, height * scale), material);
  picture.position.set(PICTURE.shift * scale, (PICTURE.top + PICTURE.bottom) * 0.5 * scale, -distance);
  return picture;
};

/** How bright a window is compared to what the picture can show. */
const BRIGHTEST = 4;

/** The valley as the lake shows it: smeared from top to bottom, and with the full light of the windows. */
const createReflection = ({ image }: Texture) => {
  const [width, height, rows] = [512, 288, 8];
  const canvas = new OffscreenCanvas(width, height);
  const context = canvas.getContext('2d', { willReadFrequently: true })!;
  context.drawImage(image as CanvasImageSource, 0, 0, width, height);
  const { data } = context.getImageData(0, 0, width, height);
  const lines = height / rows;
  const smeared = new Uint8Array(width * lines * 4);
  for (let line = 0; line < lines; line += 1) {
    for (let x = 0; x < width; x += 1) {
      const sum = [0, 0, 0, 0];
      for (let row = 0; row < rows; row += 1) {
        const from = ((line * rows + row) * width + x) * 4;
        const cover = data[from + 3]! / 255 / rows;
        const [red, green, blue] = [0, 1, 2].map((channel) => (data[from + channel]! / 255) ** 2.2) as [number, number, number];
        const light = 1 + (BRIGHTEST - 1) * MathUtils.smoothstep(red, 0.3, 0.8);
        [red, green, blue].forEach((value, channel) => (sum[channel]! += value * light * cover));
        sum[3]! += cover;
      }
      // Upside down, as textures are. The root keeps the dark tones apart.
      const to = ((lines - 1 - line) * width + x) * 4;
      for (let channel = 0; channel < 3; channel += 1) smeared[to + channel] = 255 * Math.sqrt(Math.min(sum[channel]! / BRIGHTEST, 1));
      smeared[to + 3] = 255 * sum[3]!;
    }
  }
  const reflection = new DataTexture(smeared, width, lines);
  reflection.magFilter = LinearFilter;
  reflection.minFilter = LinearMipmapLinearFilter;
  reflection.generateMipmaps = true;
  reflection.needsUpdate = true;
  return reflection;
};

/** The lake goes on below the rendered picture, by this share of its height. */
const FORESHORE = 1.6;
/** Lake and hills go on beside the picture, by this share of its width. */
const BESIDE = 0.7;

const createValley = ({ valley, lake }: LandscapeTextures, reflection: Texture, ripples: Texture) => {
  const picture = createPicture(
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      uniforms: { time: { value: 0 }, valley: { value: valley }, lake: { value: lake }, reflection: { value: reflection }, ripples: { value: ripples }, moon: { value: MOON_DIRECTION }, gone: { value: 0 } },
      vertexShader: PASS_UV,
      fragmentShader: /* glsl */ `
        uniform float time, gone;
        uniform sampler2D valley, lake, reflection;
        uniform vec3 moon;
        varying vec2 vUv;
        ${NOISE}
        ${WATER}
        const vec2 SIZE = vec2(${PICTURE.width.toFixed(1)}, ${(PICTURE.top - PICTURE.bottom).toFixed(1)});
        const float SHIFT = ${PICTURE.shift.toFixed(1)};
        const float BOTTOM = ${PICTURE.bottom.toFixed(1)};

        /** What stands above the lake in a direction, both parts as tangents: the valley, and the sky behind it. */
        vec3 above(vec2 view, float blur) {
          vec3 sky = mix(vec3(0.004, 0.069, 0.138), vec3(0.001, 0.018, 0.042), smoothstep(0.0, 0.3, view.y));
          vec2 off = (view - moon.xy / -moon.z) / vec2(0.05 + blur, 0.06 + blur);
          sky += vec3(0.9, 0.86, 0.72) * exp(-dot(off, off));
          vec2 uv = vec2((view.x * 100.0 - SHIFT) / SIZE.x + 0.5, (view.y * 100.0 - BOTTOM) / SIZE.y);
          vec4 land = texture2D(reflection, uv, blur * 45.0) * step(uv.y, 1.0);
          return sky * (1.0 - land.a) + land.rgb * land.rgb * ${BRIGHTEST.toFixed(1)};
        }
        vec3 surface() {
          vec2 view = vec2((vUv.x - 0.5) * SIZE.x + SHIFT, BOTTOM + vUv.y * SIZE.y) / 100.0;
          float down = max(-view.y, 0.004);
          vec2 place = vec2(view.x, 1.0) * EYE / down;
          vec3 wave = waves(place);
          float steep = down + wave.y;
          vec3 mirrored = vec3(0.0);
          float sum = 0.0;
          for (int i = -2; i <= 2; i++) {
            float share = exp(-0.4 * float(i * i));
            float up = abs(down + 2.0 * (wave.y + float(i) * 0.9 * wave.z));
            mirrored += share * above(vec2(view.x + 2.0 * steep * wave.x, up), wave.z);
            sum += share;
          }
          float grazing = clamp(1.0 - abs(steep), 0.0, 1.0);
          mirrored /= sum;
          // Warm light keeps its colour in dark water.
          mirrored = max(mix(vec3(dot(mirrored, vec3(0.3, 0.5, 0.2))), mirrored, 1.35), 0.0);
          return mix(vec3(0.0004, 0.004, 0.008), mirrored * vec3(0.72, 0.68, 0.74), 0.02 + 0.98 * pow(grazing, 6.5));
        }
        void main() {
          float water = texture2D(lake, vUv).r;
          vec4 color = texture2D(valley, vUv);
          // Far away the rendered lake stays, there the waves are too small to move.
          color.rgb = mix(color.rgb, surface(), water * smoothstep(0.476, 0.36, vUv.y));

          // Candlelight in the windows: the brightest pixels flicker, each window on its own.
          float warm = smoothstep(0.55, 0.9, color.r) * (1.0 - water);
          float flicker = noise(vec2(floor(vUv.x * 230.0) * 3.1 + floor(vUv.y * 90.0) * 7.7, time * 2.2));
          color.rgb *= 1.0 + warm * (flicker - 0.4) * 0.7;

          // During the flight to the hall this picture fades out in favour of the castle model behind it.
          color.a *= 1.0 - gone;
          gl_FragColor = color;
          #include <colorspace_fragment>
        }`,
    }),
    100,
  );
  const { position, uv } = picture.geometry.attributes;
  // The two lower corners.
  for (const corner of [2, 3]) {
    position!.setY(corner, position!.getY(corner) - FORESHORE * (PICTURE.top - PICTURE.bottom));
    uv!.setY(corner, -FORESHORE);
  }
  // Beside the picture its last column goes on: more lake, and hills of the same height.
  for (const corner of [0, 1, 2, 3]) {
    const side = corner % 2 ? 1 : -1;
    position!.setX(corner, position!.getX(corner) + side * BESIDE * PICTURE.width);
    uv!.setX(corner, corner % 2 + side * BESIDE);
  }
  return picture;
};

const createMist = (z: number, y: number, height: number, strength: number, seed: number) => {
  const mist = new Mesh(
    new PlaneGeometry(-z * 1.8, height),
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      uniforms: { time: { value: 0 }, color: { value: new Color('#4f88a6') }, strength: { value: strength }, seed: { value: seed } },
      vertexShader: PASS_UV,
      fragmentShader: /* glsl */ `
        uniform float time, strength, seed;
        uniform vec3 color;
        varying vec2 vUv;
        ${NOISE}
        void main() {
          vec2 p = vec2(vUv.x * 11.0 + time * 0.05 + seed, vUv.y * 2.4 + seed);
          float cloud = noise(p) * 0.5 + noise(p * 2.3 + time * 0.04) * 0.3 + noise(p * 5.1 - time * 0.03) * 0.2;
          cloud = smoothstep(0.3, 0.8, cloud);
          float edge = smoothstep(0.0, 0.45, vUv.y) * smoothstep(1.0, 0.45, vUv.y);
          gl_FragColor = vec4(color, cloud * edge * strength);
          #include <colorspace_fragment>
        }`,
    }),
  );
  mist.position.set(0, y, z);
  return mist;
};

/** @param boat a rowing boat with a lantern, its light baked into the colours */
export function createLandscape(textures: LandscapeTextures, boat: BufferGeometry) {
  textures.valley.colorSpace = SRGBColorSpace;

  const ripples = createRipples();
  const reflection = createReflection(textures.valley);
  const valley = createValley(textures, reflection, ripples);
  const mists = ([[-97, -1.5, 7, 0.4, 1], [-70, -4.5, 4, 0.16, 5]] as const).map(([z, y, height, strength, seed]) => ({ strength, layer: createMist(z, y, height, strength, seed) }));
  const boats = createBoats(boat, ripples);

  const object = new Group();
  // Everything here is transparent and flat: draw strictly from back to front.
  const layers = [valley, ...mists.map(({ layer }) => layer)];
  layers.forEach((layer, i) => {
    layer.renderOrder = i + 1;
  });
  object.add(...layers, boats.object);

  return {
    object,
    /** The picture, and the waves of its lake. The model of the castle begins as this picture, and brings a lake that looks the same. */
    water: { valley: textures.valley, ripples },
    /** @param flight how far the model of the castle has taken over from the picture, on the flight to the hall. There the boats are as small as the model. */
    update(time: number, viewer: Vector3, flight: number) {
      for (const layer of layers) {
        layer.material.uniforms.time!.value = time;
        layer.visible = flight < 1;
      }
      valley.material.uniforms.gone!.value = flight;
      for (const { layer, strength } of mists) layer.material.uniforms.strength!.value = strength * (1 - flight);
      boats.update(time, viewer, flight);
    },
  };
}
