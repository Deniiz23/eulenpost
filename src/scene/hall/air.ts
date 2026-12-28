import {
  AdditiveBlending,
  BufferGeometry,
  CustomBlending,
  DataTexture,
  DoubleSide,
  Float32BufferAttribute,
  Group,
  LinearFilter,
  Mesh,
  OneFactor,
  OneMinusSrcAlphaFactor,
  PlaneGeometry,
  RedFormat,
  ShaderMaterial,
  Vector3,
} from 'three';
import { COMMON, GRAIN, HEAVENS, PAGE, type Uniforms } from './light';
import { DOORS_OPEN } from './stone';

export const createSky = (uniforms: Uniforms) => {
  const roof = new BufferGeometry();
  const [side, eaves, ridge] = [7.6, 10.7, 18.4];
  const line = [[-side, eaves], [0, ridge], [side, eaves]] as const;
  const corners = [1, -49.5].flatMap((z) => line.flatMap(([x, y]) => [x, y, z]));
  roof.setAttribute('position', new Float32BufferAttribute(corners, 3));
  roof.setIndex([0, 1, 4, 0, 4, 3, 1, 2, 5, 1, 5, 4, 3, 4, 5]);
  const sky = new Mesh(
    roof,
    new ShaderMaterial({
      side: DoubleSide,
      uniforms,
      vertexShader: /* glsl */ `
        varying vec3 vPlace;
        void main() {
          vPlace = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        varying vec3 vPlace;
        ${COMMON}
        ${HEAVENS}
        ${PAGE}
        void main() {
          gl_FragColor = vec4(film(heavens(vPlace - viewer) * page()), 1.0);
          #include <colorspace_fragment>
          ${GRAIN}
        }`,
    }),
  );
  sky.frustumCulled = false;
  return sky;
};

/** Moonlight from the windows on the left, in the smoke of the candles. */
export const createBeams = (uniforms: Uniforms) => {
  const [low, high, long] = [4.3, 9.6, 15];
  const falls = new Vector3(0.72, -0.6, 0.36);
  const beams = new BufferGeometry();
  const windows = [-9, -15, -21, -27, -33];
  beams.setAttribute(
    'position',
    new Float32BufferAttribute(windows.flatMap((z) => [low, high].flatMap((y) => [0, long].flatMap((t) => [-6.9 + falls.x * t, y + falls.y * t, z + falls.z * t]))), 3),
  );
  beams.setAttribute('uv', new Float32BufferAttribute(windows.flatMap(() => [0, 0, 1, 0, 0, 1, 1, 1]), 2));
  beams.setIndex(windows.flatMap((_, i) => [0, 1, 3, 0, 3, 2].map((corner) => corner + i * 4)));
  const mesh = new Mesh(
    beams,
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      side: DoubleSide,
      blending: AdditiveBlending,
      uniforms,
      vertexShader: /* glsl */ `
        varying vec2 vUv;
        varying vec3 vPlace;
        void main() {
          vUv = uv;
          vPlace = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        varying vec2 vUv;
        varying vec3 vPlace;
        ${COMMON}
        void main() {
          float bars = 0.6 + 0.5 * noise(vec2(vUv.y * 13.0 + vPlace.z * 0.01, 3.0)) + 0.25 * noise(vec2(vUv.y * 41.0, 8.0));
          float dust = 0.55 + 0.6 * noise(vPlace.xy * 0.7 + vec2(time * 0.10, time * 0.05)) + 0.3 * noise(vPlace.xy * 2.1 - time * 0.07);
          float soft = smoothstep(0.0, 0.22, vUv.y) * smoothstep(1.0, 0.70, vUv.y) * smoothstep(0.0, 0.10, vUv.x) * exp(-vUv.x * 1.7);
          float near = smoothstep(1.5, 8.0, viewer.z - vPlace.z);
          gl_FragColor = vec4(vec3(0.30, 0.56, 0.86) * 0.022 * bars * dust * soft * near * moonlight(), 1.0);
          #include <colorspace_fragment>
        }`,
    }),
  );
  mesh.frustumCulled = false;
  return mesh;
};

/**
 * The hall behind its doors, before we are close: golden light between them, and the candles out of focus in it.
 * A second square before the doors carries the light out into the court.
 */
export const createGleam = (uniforms: Uniforms) => {
  const gleam = new Group();
  for (const [z, order, name] of [[-2.4, 7.41, 'BEHIND'], [2.6, 7.43, 'BEFORE']] as const) {
    const light = new Mesh(
      new PlaneGeometry(name === 'BEHIND' ? 7 : 16, 13).translate(0, 5, z),
      new ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: CustomBlending,
        blendSrc: OneFactor,
        blendDst: OneMinusSrcAlphaFactor,
        defines: { [name]: '' },
        uniforms,
        vertexShader: /* glsl */ `
          varying vec3 vPlace;
          void main() {
            vPlace = position;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }`,
        fragmentShader: /* glsl */ `
          uniform float doors;
          varying vec3 vPlace;
          ${COMMON}
          float bokeh(vec2 p) {
            vec2 cell = floor(p);
            float random = hash(cell);
            float away = length(fract(p) - 0.5 - 0.3 * (vec2(hash(cell + 7.0), hash(cell + 31.0)) - 0.5));
            return smoothstep(0.36, 0.31, away) * (0.7 + 0.3 * smoothstep(0.1, 0.34, away)) * random * random * (0.85 + 0.15 * sin(time * 5.0 + random * 60.0));
          }
          void main() {
            #ifdef BEHIND
              vec3 gaze = vPlace - viewer;
              vec2 there = viewer.xy + gaze.xy * (viewer.z + 16.0) / -gaze.z;
              vec2 off = vec2(vPlace.x * 0.24, (vPlace.y - 2.2) * 0.17);
              float glow = exp(-dot(off, off) * 2.2);
              vec3 light = mix(vec3(0.26, 0.075, 0.012), vec3(1.0, 0.56, 0.18), glow);
              light += vec3(0.50, 0.34, 0.15) * (bokeh(there * 0.62) + 0.7 * bokeh(there * 0.93 + 5.0)) * smoothstep(1.8, 3.6, there.y);
              // Fades out as we come closer, until the hall itself is visible.
              float strength = smoothstep(2.6, 8.4, viewer.z);
              gl_FragColor = vec4(light * strength * strength, pow(strength, mix(2.5, 1.0, glow))) * smoothstep(0.0, 1.3, vPlace.y);
            #else
              float gap = 2.2 * (1.0 - cos(min(doors * ${DOORS_OPEN}, 1.57)));
              vec2 off = vec2(max(abs(vPlace.x) - gap * 0.7, 0.0), max(max(vPlace.y - 5.2, 0.4 - vPlace.y), 0.0));
              vec2 from = vPlace.xy - vec2(0.0, 2.6);
              float rays = 1.0 + smoothstep(1.5, 4.0, length(from)) * (0.8 * noise(vec2(atan(from.x, from.y) * 7.0, time * 0.15)) - 0.4);
              float glow = exp(-length(off) * 0.95) * rays * min(gap, 1.0) * (1.0 - 0.6 * min(gap / 2.2, 1.0)) * smoothstep(2.7, 6.0, viewer.z);
              glow *= smoothstep(8.0, 5.0, abs(vPlace.x)) * smoothstep(-1.5, 0.5, vPlace.y) * smoothstep(11.5, 8.0, vPlace.y);
              gl_FragColor = vec4(vec3(1.0, 0.46, 0.13) * 0.14 * glow, 0.0);
            #endif
            #include <colorspace_fragment>
            ${GRAIN}
          }`,
      }),
    );
    light.renderOrder = order;
    gleam.add(light);
  }
  return gleam;
};

/** Where the candles hang, seen from above and out of focus, for their reflection in the floor. */
export const createGlimmer = (places: BufferGeometry) => {
  const [wide, long] = [28, 96];
  const light = new Float32Array(wide * long);
  const { position, _about: about } = places.attributes;
  for (let i = 0; i < position!.count; i += 1) {
    if (!about!.getZ(i)) continue;
    const [x, y] = [(position!.getX(i) / 14 + 0.5) * wide, (-position!.getZ(i) / 48) * long];
    for (let row = Math.max(Math.floor(y) - 7, 0); row <= Math.min(Math.floor(y) + 7, long - 1); row += 1) {
      for (let column = Math.max(Math.floor(x) - 3, 0); column <= Math.min(Math.floor(x) + 3, wide - 1); column += 1) {
        light[row * wide + column]! += 0.45 * Math.exp(-((column + 0.5 - x) ** 2) / 2.2 - (row + 0.5 - y) ** 2 / 12);
      }
    }
  }
  const texture = new DataTexture(Uint8Array.from(light, (value) => Math.min(value, 1.6) * 159), wide, long, RedFormat);
  texture.minFilter = texture.magFilter = LinearFilter;
  texture.needsUpdate = true;
  return texture;
};
