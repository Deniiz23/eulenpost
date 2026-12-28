import { BufferGeometry, DoubleSide, Float32BufferAttribute, Mesh, ShaderMaterial, Vector4 } from 'three';
import { COMMON, GRAIN, type Uniforms } from './light';

/**
 * Two heavy banners that drop from above the picture once the winner is known.
 * They hang where the page leaves room: in the upper corners, beside the heading and above the hourglasses.
 */
export const createBanners = (uniforms: Uniforms) => {
  const cloth = new BufferGeometry();
  const [across, down] = [28, 40];
  const corners = [-1, 1].flatMap((side) => Array.from({ length: (across + 1) * (down + 1) }, (_, i) => [(i % (across + 1)) / across, Math.floor(i / (across + 1)) / down, side]).flat());
  cloth.setAttribute('position', new Float32BufferAttribute(corners, 3));
  cloth.setIndex(
    [0, 1].flatMap((banner) =>
      Array.from({ length: across * down }, (_, i) => {
        const a = banner * (across + 1) * (down + 1) + i + Math.floor(i / across);
        return [a, a + 1, a + across + 2, a, a + across + 2, a + across + 1];
      }).flat(),
    ),
  );
  const own = {
    /** Metres: from the middle to the inner edge, width, height of the pole, length. */
    hang: { value: new Vector4() },
    far: { value: -44 },
  };
  const banners = new Mesh(
    cloth,
    new ShaderMaterial({
      side: DoubleSide,
      uniforms: { ...uniforms, ...own },
      vertexShader: /* glsl */ `
        uniform float time, since, far;
        uniform vec4 hang;
        varying vec2 vUv;
        varying vec3 vPlace;
        varying float vSide, vFold, vSlope, vRoll;
        void main() {
          vSide = position.z;
          vUv = position.xy;
          float falls = clamp((since - 0.15 - 0.1 * vSide) / 1.5, 0.0, 1.0);
          // It drops fast and swings out at the end.
          float open = (1.0 - pow(1.0 - falls, 3.0)) * (1.0 + 0.05 * sin(falls * 9.4) * (1.0 - falls));
          float shown = min(vUv.y, open);
          vRoll = smoothstep(open - 0.03, open, vUv.y) * (1.0 - smoothstep(0.9, 1.0, falls));
          // Heavy folds that widen towards the hem and move like something heavy.
          float u = vUv.x * hang.y;
          float drift = 0.5 * sin(time * 0.42 + vSide) + 0.25 * sin(time * 0.93 + vUv.y * 2.0);
          float a = u * 11.0 + 0.7 * sin(vUv.y * 2.3 + vSide * 2.0) + drift * 0.35 * vUv.y;
          float b = u * 17.0 - 1.1 * sin(vUv.y * 1.7 + 0.8) + vSide;
          float deep = 0.055 + 0.055 * vUv.y;
          vFold = (sin(a) + 0.42 * sin(b)) / 1.42;
          vSlope = deep * (11.0 * cos(a) + 0.42 * 17.0 * cos(b));
          vPlace = vec3(vSide * (hang.x + u), hang.z - shown * hang.w, far + deep * vFold + vRoll * 0.16 + 0.10 * drift * vUv.y * vUv.y);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(vPlace, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform vec3 houseLeft, houseRight, sparkLight, cupLeft, cupRight;
        uniform float cupStrength;
        uniform vec4 hang;
        varying vec2 vUv;
        varying vec3 vPlace;
        varying float vSide, vFold, vSlope, vRoll;
        ${COMMON}
        /** One field of the weave: a pointed oval, and in it a pomegranate between two leaves. */
        float field(vec2 q, float blur) {
          float up = q.y + 0.5;
          q.x = abs(q.x);
          // An ogee, slim at both ends.
          float rim = 0.25 - 0.25 * cos(6.2832 * up) - 0.06 * sin(12.5664 * up);
          float line = smoothstep(blur, -blur, abs(q.x - rim) - 0.020) + 0.6 * smoothstep(blur, -blur, abs(q.x - rim + 0.060) - 0.007);
          float inside = step(q.x, rim - 0.085);
          float r = length((q - vec2(0.0, -0.02)) * vec2(1.0, 0.82));
          float fruit = smoothstep(blur, -blur, r - 0.105) - smoothstep(blur, -blur, abs(r - 0.070) - 0.010);
          float crown = smoothstep(blur, -blur, abs(q.x - 0.32 * (q.y - 0.07)) - 0.014) * step(0.07, q.y) * step(q.y, 0.20);
          float stem = smoothstep(blur, -blur, q.x - 0.008) * step(-0.40, q.y) * step(q.y, -0.13);
          vec2 leaf = q - vec2(0.085, -0.20);
          leaf = vec2(leaf.x * 0.8 + leaf.y * 0.6, leaf.y * 0.8 - leaf.x * 0.6);
          float leaves = smoothstep(blur, -blur, length(leaf * vec2(1.0, 2.8)) - 0.085);
          return min(line + inside * (fruit + crown + stem + leaves), 1.0);
        }
        float damask(vec2 p) {
          float blur = 0.7 * max(fwidth(p.x), fwidth(p.y)) + 0.004;
          return max(field(fract(p) - 0.5, blur), field(fract(p + 0.5) - 0.5, blur));
        }
        void main() {
          vec2 metres = vUv * hang.yw;
          float side = min(metres.x, hang.y - metres.x);
          // It ends in a point.
          float hem = hang.w - 0.42 * abs(vUv.x - 0.5) * 2.0 * hang.y - metres.y;
          float edge = min(side, hem * 0.72);
          if (edge < 0.0) discard;
          vec3 house = vSide < 0.0 ? houseLeft : houseRight;
          float weave = damask(metres / vec2(0.52, 0.80));
          vec3 cloth = house * (0.060 + 0.050 * weave) + vec3(0.0025, 0.0015, 0.0015);
          // A braid of old gold along the edge.
          float soft = fwidth(edge);
          float braid = smoothstep(0.045 - soft, 0.045 + soft, edge) * smoothstep(0.125 + soft, 0.125 - soft, edge);
          float twist = 0.65 + 0.35 * sin((metres.y + metres.x) * 70.0 + (edge - 0.085) * 60.0);
          vec3 gold = vec3(0.52, 0.27, 0.075) * twist;
          vec3 normal = normalize(vec3(-vSlope * vSide * 0.8, 0.12, 1.0));

          // Candles from below and from the walls, the cup from the middle, the night from above.
          float alive = candlelight(-vPlace.z, 0.16);
          vec3 fromFire = normalize(vec3(vSide * 0.55, -0.42, 0.62));
          vec3 fromCup = normalize(vec3(-vPlace.x, 2.8 - vPlace.y, 5.0));
          float hollow = 0.22 + 0.78 * smoothstep(-1.0, 0.7, vFold);
          float low = 0.35 + 0.65 * smoothstep(0.0, 1.0, vUv.y);
          vec3 light = WARM * vec3(1.0, 1.25, 1.6) * (0.25 + 1.9 * max(dot(normal, fromFire), 0.0)) * alive * low * 1.15;
          light += (vSide < 0.0 ? cupLeft : cupRight) * cupStrength * max(dot(normal, fromCup), 0.0) * 0.5;
          light += vec3(0.03, 0.06, 0.09) * moonlight() + sparkLight * 0.4;
          float satin = pow(max(dot(normal, normalize(fromFire + vec3(0.0, 0.0, 1.0))), 0.0), 14.0);
          vec3 color = mix(cloth, gold * 0.7, braid) * light * hollow + light * satin * mix(house * (0.03 + 0.10 * weave) + 0.004, vec3(0.16, 0.10, 0.04) * twist, braid) * hollow;
          color *= 1.0 - 0.6 * vRoll;
          gl_FragColor = vec4(film(color * 1.5), 1.0);
          #include <colorspace_fragment>
          ${GRAIN}
        }`,
    }),
  );
  banners.frustumCulled = false;
  return { banners, own };
};
