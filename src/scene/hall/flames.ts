import {
  BufferGeometry,
  CustomBlending,
  Float32BufferAttribute,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  Mesh,
  OneFactor,
  OneMinusSrcAlphaFactor,
  ShaderMaterial,
} from 'three';
import { COMMON, NEARER, type Uniforms } from './light';

/** A square on the screen for each place, from far to near, that covers what lies behind it only where it is solid. */
const createLights = (uniforms: Uniforms, places: BufferGeometry, vertexShader: string, fragmentShader: string) => {
  const square = new InstancedBufferGeometry();
  square.setAttribute('position', new Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3));
  square.setIndex([0, 1, 2, 0, 2, 3]);
  const { position, _about: about } = places.attributes;
  square.setAttribute('place', new InstancedBufferAttribute(position!.array, 3));
  square.setAttribute('about', new InstancedBufferAttribute(about!.array, 3));
  square.instanceCount = position!.count;
  const lights = new Mesh(
    square,
    new ShaderMaterial({ transparent: true, depthWrite: false, blending: CustomBlending, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor, uniforms, vertexShader, fragmentShader }),
  );
  lights.frustumCulled = false;
  return lights;
};

/** Slim candles with their flames, floating and on their stands. */
export const createCandles = (uniforms: Uniforms, places: BufferGeometry) =>
  createLights(
    uniforms,
    places,
    /* glsl */ `
      attribute vec3 place, about;
      varying vec2 vAt;
      varying vec4 vCandle;
      varying float vBurns, vHalo, vFade;
      ${COMMON}
      ${NEARER}
      void main() {
        float seed = hash(place.xz * 7.3 + place.y);
        // Each goes out a moment before or after its neighbours.
        float burns = candlelight(-place.z + (seed - 0.5) * 3.0, 0.012);
        float turn = time * (0.35 + seed * 0.3) + seed * 40.0;
        vec4 view = modelViewMatrix * vec4(place + about.z * vec3(sin(turn) * 0.05, sin(turn * 1.3 + seed * 9.0) * 0.08, cos(turn * 0.8) * 0.05), 1.0);
        float far = -view.z;
        // What passes close to us is out of focus.
        float blur = max(1.0 / scale * far, 0.10 * smoothstep(3.6, 0.8, far));
        // In the distance only points of light are left.
        vHalo = mix(0.20, 0.32, about.z) * (0.75 + 0.25 * min(burns, 2.0)) * mix(1.0, 0.42, smoothstep(6.0, 26.0, far));
        vAt = vec2(position.x * vHalo, position.y > 0.0 ? vHalo : -max(vHalo, about.x + blur));
        vCandle = vec4(about.y, about.x, blur, seed);
        vBurns = burns * (0.88 + 0.12 * sin(time * (7.0 + seed * 6.0) + seed * 50.0) * sin(time * 2.7 + seed * 20.0));
        vFade = smoothstep(0.25, 0.9, far) * exp(-far * 0.010);
        gl_Position = nearer(view + vec4(vAt, 0.0, 0.0), 0.12 * (1.0 - about.z));
      }`,
    /* glsl */ `
      varying vec2 vAt;
      varying vec4 vCandle;
      varying float vBurns, vHalo, vFade;
      ${COMMON}
      /** A line of the half width r, out of focus by s. */
      float slab(float x, float r, float s) { return smoothstep(-s, s, x + r) - smoothstep(-s, s, x - r); }
      void main() {
        float blur = vCandle.z;
        float wax = slab(vAt.x, vCandle.x, blur) * slab(vAt.y + vCandle.y * 0.5, vCandle.y * 0.5, blur);
        // The flame shines through the wax right below it.
        float round = 1.0 - 0.5 * min(vAt.x * vAt.x / (vCandle.x * vCandle.x), 1.0);
        vec3 solid = film(vec3(1.0, 0.60, 0.29) * (0.11 + 1.6 * exp(vAt.y * 10.0)) * vBurns * round + vec3(0.010, 0.016, 0.024));

        float lean = 0.12 * sin(vCandle.w * 60.0 + time * (2.0 + vCandle.w * 2.0)) * max(vAt.y, 0.0);
        float up = vAt.y - 0.034;
        float slim = 0.0125 * (1.0 - 0.55 * smoothstep(-0.02, 0.045, up));
        vec2 wide = vec2(slim * slim, 0.026 * 0.026) + blur * blur * 0.6;
        vec2 off = vec2(vAt.x - lean, up);
        float flame = exp(-dot(off * off / wide, vec2(1.0))) * inversesqrt(wide.x * wide.y / (slim * slim * 0.026 * 0.026));
        float away = length(off) / vHalo;
        float halo = pow(max(1.0 - away, 0.0), 2.5) * (0.22 + 0.030 / (away + 0.06));
        vec3 light = vec3(1.0, 0.74, 0.40) * min(flame * 2.2, 1.6) + vec3(1.0, 0.42, 0.13) * halo * 0.55;
        // The glow is of smoke, which hides a little of the blue behind it.
        gl_FragColor = vec4((solid * wax * (1.0 - min(flame, 1.0)) + light * vBurns) * vFade, max(wax, 0.8 * halo * min(vBurns, 1.0)) * vFade);
        #include <colorspace_fragment>
      }`,
  );

/** Torches, fire bowls and the baskets outside. */
export const createFires = (uniforms: Uniforms, places: BufferGeometry) =>
  createLights(
    uniforms,
    places,
    /* glsl */ `
      attribute vec3 place, about;
      varying vec2 vAt;
      varying float vBurns, vSeed;
      ${COMMON}
      ${NEARER}
      void main() {
        vSeed = hash(place.xz + place.y);
        vBurns = place.z > 0.0 ? 1.0 : candlelight(-place.z + (vSeed - 0.5) * 2.0, 0.012);
        // In heights of the flame, its foot in the middle of the square.
        vAt = position.xy * 3.0;
        vec4 view = modelViewMatrix * vec4(place, 1.0) + vec4(vAt * about.x, 0.0, 0.0);
        gl_Position = nearer(view, 0.12);
      }`,
    /* glsl */ `
      varying vec2 vAt;
      varying float vBurns, vSeed;
      ${COMMON}
      void main() {
        float up = vAt.y;
        float rise = time * 1.7 + vSeed * 30.0;
        float across = vAt.x + (noise(vec2(vSeed * 70.0, up * 1.3 - rise * 0.8)) - 0.5) * 0.5 * max(up, 0.0);
        float licks = noise(vec2(across * 4.6 + vSeed * 9.0, up * 1.7 - rise)) * 0.55 + noise(vec2(across * 9.7, up * 3.9 - rise * 1.7)) * 0.30 + noise(vec2(across * 21.0, up * 8.0 - rise * 2.6)) * 0.15;
        // Hottest low in the middle, torn into tongues above.
        float fuel = 1.05 - abs(across) / max(0.40 - 0.16 * up, 0.1) - 0.95 * up + (licks - 0.47) * (0.7 + 2.3 * clamp(up, 0.0, 1.0));
        float body = smoothstep(0.0, 0.22, fuel) * smoothstep(-0.12, 0.05, up);
        vec3 fire = mix(vec3(0.80, 0.11, 0.008), vec3(1.0, 0.40, 0.055), smoothstep(0.0, 0.35, fuel));
        fire = mix(fire, vec3(1.0, 0.80, 0.42), smoothstep(0.25, 0.75, fuel));
        float away = length(vAt - vec2(0.0, 0.35)) / 2.6;
        float halo = pow(max(1.0 - away, 0.0), 2.6) * (0.16 + 0.05 / (away + 0.12)) * (0.88 + 0.24 * noise(vec2(time * 5.0, vSeed * 70.0)));
        float strength = min(vBurns, 1.6);
        gl_FragColor = vec4((fire * body + vec3(1.0, 0.36, 0.09) * halo * 0.6) * strength, body * 0.75 * min(strength, 1.0));
        #include <colorspace_fragment>
      }`,
  );
