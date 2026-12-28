import {
  AdditiveBlending,
  BackSide,
  BufferGeometry,
  Color,
  Data3DTexture,
  DoubleSide,
  Float32BufferAttribute,
  Group,
  LinearFilter,
  MathUtils,
  Matrix4,
  Mesh,
  MeshStandardMaterial,
  ObjectSpaceNormalMap,
  PlaneGeometry,
  PMREMGenerator,
  Points,
  RepeatWrapping,
  Scene,
  ShaderMaterial,
  SphereGeometry,
  type Material,
  type WebGLRenderer,
} from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { NOISE } from './noise';

/*
 * The house cup: old silver around a glowing crystal, with a flame above it.
 * The model comes from `tools/cup`.
 */

/** Heights on the axis in metres: the light inside stem and bowl, and the rim over which the flame looks. */
const STEM = [0.44, 0.72] as const;
const BOWL = [0.86, 1.28] as const;
const RIM = 1.31;
const SPARKS = 140;

/** The surroundings that polished silver mirrors, a great hall at night: candles by the hundred, tall windows, dark stone. */
const createHall = (renderer: WebGLRenderer) => {
  const hall = new Mesh(
    new SphereGeometry(10, 64, 32),
    new ShaderMaterial({
      side: BackSide,
      vertexShader: /* glsl */ `
        varying vec3 vDirection;
        void main() {
          vDirection = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        varying vec3 vDirection;
        ${NOISE}
        float bell(float x) { return exp(-x * x); }
        void main() {
          vec3 d = normalize(vDirection);
          float turn = atan(d.x, d.z), up = asin(clamp(d.y, -1.0, 1.0));
          vec3 color = mix(vec3(0.004, 0.003, 0.003), vec3(0.010, 0.016, 0.040), smoothstep(-0.3, 1.0, d.y));
          // The far end of the hall and its tables: bands of light, broken by pillars.
          color += vec3(1.0, 0.70, 0.46) * 0.5 * bell((up - 0.10) / 0.07) * (0.1 + noise(vec2(turn * 7.0, 1.0)));
          color += vec3(1.0, 0.68, 0.44) * 0.8 * bell((up + 0.20) / 0.045) * smoothstep(-0.2, 0.7, d.z) * (0.1 + noise(vec2(turn * 11.0, 4.0)));
          // Tall windows in the walls to both sides let the night in, the moon stands on the right.
          float bay = abs(fract(turn * 2.55 + 0.5) - 0.5);
          float window = smoothstep(0.22, 0.18, bay) * smoothstep(0.05, 0.10, up) * smoothstep(0.02, -0.03, up - 1.0 + bay * 1.6) * smoothstep(0.55, 0.85, abs(d.x));
          color += vec3(0.40, 0.64, 1.0) * (d.x > 0.0 ? 2.4 : 0.7) * window;
          // Candles float over the tables, many more to the front than behind.
          for (float i = 0.0; i < 64.0; i += 1.0) {
            vec3 at = vec3((hash(vec2(i, 1.0)) - 0.5) * 13.0, 1.4 + 5.0 * hash(vec2(i, 2.0)), -5.0 + 34.0 * pow(hash(vec2(i, 3.0)), 1.6));
            float size = 0.21 / length(at);
            color += vec3(1.0, 0.83, 0.66) * 30.0 * smoothstep(size, size * 0.5, distance(d, normalize(at)));
          }
          gl_FragColor = vec4(color, 1.0);
        }`,
    }),
  );
  const generator = new PMREMGenerator(renderer);
  const { texture } = generator.fromScene(new Scene().add(hall));
  generator.dispose();
  hall.geometry.dispose();
  hall.material.dispose();
  return texture;
};

/** Four soft random patterns in space that repeat without a seam. */
const createMist = () => {
  const size = 32;
  MathUtils.seededRandom(7);
  let randoms = Float32Array.from({ length: size ** 3 * 4 }, () => MathUtils.seededRandom());
  for (const step of [4, 4 * size, 4 * size * size]) {
    const end = step * (size - 1);
    randoms = randoms.map((random, i) => {
      const place = i % (end + step);
      return (randoms[place < step ? i + end : i - step]! + 2 * random + randoms[place >= end ? i - end : i + step]!) / 4;
    });
  }
  // Blending brings them all close to the middle, so spread them again.
  const mist = new Data3DTexture(Uint8ClampedArray.from(randoms, (random) => 128 + (random - 0.5) * 820), size, size, size);
  mist.wrapS = mist.wrapT = mist.wrapR = RepeatWrapping;
  mist.minFilter = mist.magFilter = LinearFilter;
  mist.needsUpdate = true;
  return mist;
};

/** What every shader of the cup knows. The matrices lead from the cup to the viewer and back, in metres. */
const createLight = () => ({
  toView: { value: new Matrix4() },
  toCup: { value: new Matrix4() },
  left: { value: new Color() },
  right: { value: new Color() },
  strength: { value: 1 },
  power: { value: 1 },
  time: { value: 0 },
  mist: { value: createMist() },
});
type Light = ReturnType<typeof createLight>;

const HOUSES = /* glsl */ `
  uniform vec3 left, right;
  uniform float strength, power, time;
  uniform sampler3D mist;
  // Rounds the mist between its 32 grid points, otherwise they show as creases.
  vec4 cloud(vec3 q) {
    q = q * 32.0 + 0.5;
    vec3 home = floor(q), f = q - home;
    return texture(mist, (home + f * f * (3.0 - 2.0 * f) - 0.5) / 32.0);
  }
  // Colour of the light, seen from the viewer: left and right of the axis.
  vec3 house(float across) { return mix(left, right, smoothstep(-0.07, 0.07, across)); }
  // The same light where it is hottest: blue turns to ice, red to ember, amber to gold.
  vec3 hot(vec3 hue) {
    vec3 light = pow(hue, vec3(0.35));
    return light + vec3(0.12 * hue.b, 0.14 * hue.r * (1.0 - hue.g) + 0.10 * hue.b, 0.10 * hue.g);
  }`;

/** Light of the crystal and the flame on silver and stone: each a glowing line, mirrored where the view meets it. */
const wearLight = (material: MeshStandardMaterial, light: Light, kind: 'silver' | 'skin' | 'stone') => {
  const silver = kind !== 'stone';
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, light);
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `#include <common>
        uniform mat4 toView, toCup;
        ${HOUSES}
        // Returns the light at the point of the line that the view meets. \`around\` is what a dull surface gets of the line, \`through\` what shines through a thin skin.
        IncidentLight glow(vec3 place, vec3 view, vec3 normal, float low, float high, float radius, float bright, inout float around, inout float through) {
          vec3 foot = toView[3].xyz, axis = toView[1].xyz;
          float metre = length(axis);
          vec3 mirrored = reflect(-view, normal);
          vec3 a = foot + axis * low - place, line = axis * (high - low);
          float along = dot(mirrored, line);
          vec3 near = a + line * saturate((dot(mirrored, a) * along - dot(a, line)) / max(dot(line, line) - along * along, 1e-5));
          vec3 aside = dot(near, mirrored) * mirrored - near;
          near += aside * saturate(radius * metre / max(length(aside), 1e-5));
          float far = length(near) / metre;
          IncidentLight result;
          result.direction = normalize(near);
          result.color = house((place.x + near.x - foot.x) / metre * 0.7) * bright * power / (0.3 + far * far * 16.0);
          result.visible = true;
          vec3 middle = a + line * 0.5;
          float reach = length(middle) / metre;
          float facing = saturate(dot(normal, middle) / (reach * metre) * 0.75 + 0.25);
          float light = bright * power / (0.3 + reach * reach * 16.0);
          around += light * facing * facing;
          through += light * (0.35 + 0.65 * saturate(-dot(normal, middle) / (reach * metre))) / (0.3 + reach * reach * 16.0);
          return result;
        }`,
      )
      .replace(
        '#include <lights_fragment_begin>',
        /* glsl */ `#include <lights_fragment_begin>
        float shade = ${silver ? 'mask.r' : 'vColor.r'};
        float around = 0.0, through = 0.0;
        IncidentLight own = glow(geometryPosition, geometryViewDir, geometryNormal, ${BOWL[0].toFixed(2)}, ${BOWL[1].toFixed(2)}, 0.16, 7.5 * shade, around, through);
        RE_Direct(own, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
        own = glow(geometryPosition, geometryViewDir, geometryNormal, ${STEM[0].toFixed(2)}, ${STEM[1].toFixed(2)}, 0.04, 3.0 * shade, around, through);
        RE_Direct(own, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
        own = glow(geometryPosition, geometryViewDir, geometryNormal, ${(RIM + 0.04).toFixed(2)}, ${(RIM + 0.34).toFixed(2)}, 0.07, 6.5 * shade, around, through);
        RE_Direct(own, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
        ${kind === 'skin' ? `// The crystal casts ripples of light into the skin.
        vec3 at = (toCup * vec4(-vViewPosition, 1.0)).xyz;
        vec4 ripple = cloud(at * 0.8 + vec3(0.0, -time * 0.018, time * 0.012));
        ripple = cloud(at * 1.5 + ripple.xyz * 0.12 - vec3(0.0, time * 0.03, 0.0));
        float beam = 1.0 - abs(ripple.r * 2.0 - 1.0);
        through *= 1.6 + 8.0 * beam * beam * beam;` : ''}
        totalEmissiveRadiance += ${{
          silver: 'hue * around * diffuseColor.rgb * 0.35',
          skin: 'through * pow(hue, vec3(0.75 + 0.6 / (1.0 + through))) * smoothstep(0.80, 0.55, mask.g)',
          stone: 'hue * around * 0.03',
        }[kind]};`,
      )
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\nvec3 hue = house(-(vViewPosition.x + toView[3].x) / length(toView[1]));');
    if (!silver) return;
    // The picture holds light, wear and the glow of the eyes, whose pupils are not quite dark. Skin and eyes are clear like enamel. Where many scales share a pixel its normal is short, and the silver looks rougher.
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <map_fragment>',
        /* glsl */ `vec3 mask = texture2D(aoMap, vAoMapUv).rgb;
        float polish = smoothstep(0.36, 0.72, mask.g);
        diffuseColor.rgb = mix(mix(vec3(0.030, 0.028, 0.036), vec3(0.40, 0.39, 0.41), smoothstep(0.18, 0.46, mask.g)), vec3(0.97, 0.96, 0.94), polish);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.05), ${kind === 'skin' ? 'smoothstep(0.80, 0.55, mask.g)' : 'smoothstep(0.04, 0.12, mask.b)'});`,
      )
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix(mix(0.7, 0.28, smoothstep(0.18, 0.46, mask.g)), 0.13, polish) + 0.5 * (1.0 - length(texture2D(normalMap, vNormalMapUv).xyz * 2.0 - 1.0));')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnonPerturbedNormal = normal * 0.25;')
      .replace(
        '#include <lights_physical_fragment>',
        /* glsl */ `#include <lights_physical_fragment>
        float iris = max(mask.b - 0.2, 0.0) / 0.8;
        totalEmissiveRadiance += mix(hue, hot(hue), iris) * iris * iris * (1.8 + 0.6 * strength);`,
      );
  };
};

const createCrystal = (light: Light, hall: MeshStandardMaterial['envMap']) => {
  // Milky glass: a little of the hall lies in it, and its polished sides mirror the candles.
  const material = new MeshStandardMaterial({ color: '#46525f', metalness: 0.16, roughness: 0.05, envMap: hall });
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, light);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nuniform mat4 toCup;\nvarying vec3 vPlace, vFrom, vOut;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvPlace = (toCup * mvPosition).xyz;\nvFrom = vPlace - toCup[3].xyz;\nvOut = mat3(toCup) * transformedNormal;');
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `#include <common>
        uniform mat4 toCup;
        varying vec3 vPlace, vFrom, vOut;
        ${NOISE}
        ${HOUSES}
        const float SIDE = 1.0471976;
        vec2 facing(float side) { return vec2(sin(side * SIDE), cos(side * SIDE)); }
        vec2 along(float side) { return vec2(cos(side * SIDE), -sin(side * SIDE)); }
        // Veils of mist that turn slowly around the axis and rise.
        float haze(vec3 p) {
          float turn = time * 0.20 + p.y * 3.4;
          vec3 q = vec3(cos(turn) * p.x - sin(turn) * p.z, p.y * 0.6 - time * 0.035, sin(turn) * p.x + cos(turn) * p.z) * 0.46;
          q += (cloud(q * 1.1 + time * 0.006).xyz - 0.5) * 0.16;
          float veil = max(1.0 - abs(cloud(q).a - 0.5) * 11.0, 0.0);
          float thread = max(1.0 - abs(cloud(q * 2.1 + 0.3).b - 0.5) * 12.0, 0.0);
          return veil * veil * (0.1 + 2.0 * cloud(q * 3.3).g) + 1.1 * thread * thread * (0.2 + veil);
        }
        // Seven candles etched into a side: rough edges catch the light, the flames shine. Across and up in metres.
        float candles(vec2 p) {
          float one = clamp(floor(p.x / 0.0235 + 0.5), -3.0, 3.0), high = 0.072 - 0.0042 * one * one;
          vec2 q = vec2(p.x - one * 0.0235, p.y + 0.0016 * one * one);
          float wax = max(abs(q.x) - 0.0050 - 0.0008 * smoothstep(high, 0.0, q.y), abs(q.y - high * 0.5) - high * 0.5);
          vec2 f = q - vec2(0.0, high + 0.0125);
          float fire = length(vec2(f.x, f.y * (f.y > 0.0 ? 0.36 : 0.95))) - 0.0052;
          return smoothstep(0.0010, 0.0, wax) * (0.25 + 0.75 * smoothstep(-0.0024, -0.0004, wax)) + smoothstep(0.0010, 0.0, fire) * 1.6 + 0.35 * exp(-dot(f, f) * 9000.0);
        }
        // The pointed window in each side, as it stands dark against the light. Across and up in shares of the reach.
        float lattice(float s, float y) {
          float bow = length(vec2(abs(s) + 0.44, max(y - 1.0, 0.0) * 3.6)) - 0.86;
          return max(smoothstep(0.050, 0.022, abs(bow)) * step(0.86, y), smoothstep(0.51, 0.545, abs(s)));
        }`,
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `// Ground by hand: the sides are not quite flat.
        vec3 ripple = cloud(vPlace * vec3(0.9, 0.4, 0.9)).xyz + cloud(vPlace * vec3(2.8, 0.9, 2.8)).yzx * 0.5 - 0.75;
        normal = normalize(normal + ripple * 0.10);`,
      )
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `
        vec3 across = normalize(toCup[0].xyz);
        vec3 outward = normalize(vOut);
        bool bowl = vPlace.y > 0.76, lid = outward.y > 0.9;
        // Distance of the six sides from the axis, and how much they lean out.
        float reach = 0.0, lean = lid ? 0.17 : -outward.y / length(outward.xz);
        for (float i = 0.0; i < 6.0; i += 1.0) reach = max(reach, dot(vPlace.xz, facing(i)));
        if (lid) reach = 0.275;
        float wall = lid ? 0.0 : reach * 0.12;
        vec3 ray = refract(normalize(vFrom), normalize(outward + ripple * 0.14), 0.68);
        // The ray crosses the thick wall, then the hollow. Close to an edge between two sides the glass shines.
        float enter = 0.0, leave = 9.0, next = 9.0, facet = 0.0;
        for (float i = 0.0; i < 6.0; i += 1.0) {
          vec2 n = facing(i);
          float speed = dot(ray.xz, n) - lean * ray.y, t = (reach - wall - dot(vPlace.xz, n)) / speed;
          if (speed < 0.0) enter = max(enter, t);
          else if (t < leave) { next = leave; leave = t; facet = i; }
          else next = min(next, t);
        }
        float ends = ((ray.y > 0.0 ? (bowl ? 1.32 : 0.74) : (bowl ? 0.80 : 0.42)) - vPlace.y) / ray.y;
        leave = min(leave, max(ends, 0.0));
        float hollow = max(leave - enter, 0.0);
        vec3 inside = vec3(0.0);
        float clear = 1.0, grain = 0.35 + 0.3 * hash(gl_FragCoord.xy);
        for (float i = 0.0; i < 20.0; i += 1.0) {
          vec3 p = vPlace + ray * (enter + hollow * (i + grain) / 20.0);
          float n = haze(bowl ? p : p * 2.0);
          float off = length(p.xz) / reach, layer = hollow / reach / 20.0;
          float heart = exp(-off * off * 5.0) * (bowl ? exp(-(p.y - 1.07) * (p.y - 1.07) / 0.0225) : 0.55);
          float body = n * layer;
          vec3 hue = house(dot(p, across) + (n - 0.5) * 0.12);
          inside += clear * (hue * (body * (1.5 + 3.8 * heart) + layer * (0.010 + 0.13 * heart)) + hot(hue) * (body * 6.0 + layer * 0.04) * heart);
          clear *= exp(-body * 1.8);
        }
        vec3 hue = house(dot(vPlace, across));
        // Behind the light stand the far windows and the edges between the far sides.
        vec3 far = vPlace + ray * leave;
        float seam = smoothstep(0.07, 0.0, (next - leave) / reach) * smoothstep(0.0, 0.3, hollow / reach);
        float rim = smoothstep(0.30, 0.0, hollow / reach);
        inside *= (0.78 + 0.22 * sin(facet * 2.4 + 1.0)) * (1.0 - (bowl ? 0.45 * lattice(dot(far.xz, along(facet)) / reach, far.y) : 0.0));
        // Between the dragons three sides are free.
        float side = floor(atan(outward.x, outward.z) / SIDE + 0.5);
        float etched = bowl && !lid && mod(side + 6.0, 2.0) < 0.5 ? candles(vec2(dot(vPlace.xz, along(side)), vPlace.y - 0.925)) : 0.0;
        inside += (hot(hue) * 0.55 + inside * 0.5) * etched;
        vec3 shine = inside + hue * (0.018 + 0.05 * rim + 0.10 * seam) + hot(hue) * 0.03 * seam;
        // Tone mapping bleaches the light, so it starts out richer.
        shine = max(mix(vec3(dot(shine, vec3(0.21, 0.72, 0.07))), shine, 1.3), 0.0);
        totalEmissiveRadiance = shine * power;`,
      );
  };
  return material;
};

/** Sheets of light that face the viewer. `vPlace` runs from -1 to 1 across and from 0 to 1 up, `vCup` is the place in the cup and `vRay` leads there from the eye. */
const createSheet = (light: Light, vertex: string, fragment: string) => {
  const sheet = new Mesh(
    new PlaneGeometry(2, 1).translate(0, 0.5, 0),
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      uniforms: { ...light },
      vertexShader: /* glsl */ `
        uniform float strength;
        uniform mat4 toView, toCup;
        varying vec2 vPlace;
        varying vec3 vCup, vRay;
        varying float vAbove;
        void main() {
          vPlace = position.xy;
          vAbove = abs(toView[1].z) / length(toView[1].xyz);
          vec2 size;
          float height, ahead;
          ${vertex}
          float metre = length(modelViewMatrix[1].xyz);
          vec4 view = modelViewMatrix * vec4(0.0, height + position.y * size.y, 0.0, 1.0);
          view.xyz += vec3(position.x * size.x, 0.0, ahead) * metre;
          vCup = (toCup * view).xyz;
          vRay = vCup - toCup[3].xyz;
          gl_Position = projectionMatrix * view;
        }`,
      fragmentShader: /* glsl */ `
        varying vec2 vPlace;
        varying vec3 vCup, vRay;
        varying float vAbove;
        uniform mat4 toCup;
        ${HOUSES}
        // The eye blurs the grain because it changes with every frame.
        float grain() { return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))) + time * 37.0); }
        void main() {
          ${fragment}
        }`,
    }),
  );
  sheet.frustumCulled = false;
  return sheet;
};

/** Embers that whirl up from the bowl. */
const createSparks = (light: Light, pixelRatio: number) => {
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new Float32BufferAttribute(Array.from({ length: SPARKS * 3 }, () => Math.random()), 3));
  const sparks = new Points(
    geometry,
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      uniforms: { ...light, pixelRatio: { value: pixelRatio } },
      vertexShader: /* glsl */ `
        ${HOUSES}
        uniform float pixelRatio;
        uniform mat4 toCup;
        varying float vLight;
        varying vec3 vHouse;
        void main() {
          // Each spark has three random numbers: when it leaves, how fast it rises, where it drifts.
          float age = fract(time / (2.2 + 2.6 * position.y) + position.x);
          float turn = position.z * 6.2832 + age * (1.5 + 4.0 * position.y);
          float reach = 0.10 + age * (0.10 + 0.34 * position.y) + 0.03 * sin(time * 2.0 + position.x * 40.0);
          vec3 place = vec3(cos(turn) * reach, ${RIM.toFixed(2)} + age * (0.55 + 0.65 * position.x) * (0.7 + 0.3 * strength), sin(turn) * reach);
          vec4 view = modelViewMatrix * vec4(place, 1.0);
          float awake = smoothstep(0.0, 0.1, 0.22 + 0.36 * strength - fract(position.x * 7.0 + position.z));
          vLight = awake * smoothstep(0.0, 0.08, age) * (1.0 - age) * (0.65 + 0.35 * sin(time * 11.0 + position.x * 90.0)) * min(strength + 0.3, 1.5);
          vHouse = house(dot(place, normalize(toCup[0].xyz)));
          // Between 12 and 40 millimetres with their glow, but never less than a dot.
          gl_PointSize = max((0.012 + 0.028 * position.z * position.z) * length(modelViewMatrix[1].xyz) * projectionMatrix[1][1] / -view.z * 400.0, 2.0) * pixelRatio;
          gl_Position = projectionMatrix * view;
        }`,
      fragmentShader: /* glsl */ `
        varying float vLight;
        varying vec3 vHouse;
        void main() {
          float d = length(gl_PointCoord - 0.5) * 2.0;
          float shine = 0.035 / (d * d + 0.035) * smoothstep(1.0, 0.3, d);
          gl_FragColor = vec4(mix(vHouse, vec3(1.0), shine * 0.85) * shine * vLight * 1.3, 1.0);
        }`,
    }),
  );
  sparks.frustumCulled = false;
  return sparks;
};

/** Call `renderer.compileAsync` before the first frame with the cup, otherwise the page freezes for more than half a second. */
export function createCup(model: GLTF, renderer: WebGLRenderer, pixelRatio: number) {
  const light = createLight();
  const hall = createHall(renderer);
  const meshes: Mesh[] = [];
  model.scene.traverse((node) => {
    if (node instanceof Mesh) meshes.push(node);
  });

  const find = (name: string) => meshes.map(({ material }) => material as MeshStandardMaterial).find((material) => material.name === name)!;
  const { normalMap, aoMap } = find('silver');
  const metal = (settings: object) => new MeshStandardMaterial({ metalness: 1, normalMap, normalMapType: ObjectSpaceNormalMap, aoMap, envMap: hall, ...settings });
  const materials = {
    silver: metal({}),
    skin: metal({ side: DoubleSide }),
    stone: new MeshStandardMaterial({ color: '#5c5866', roughness: 0.14, metalness: 0.6, vertexColors: true, envMap: hall }),
    crystal: createCrystal(light, hall),
  };
  for (const kind of ['silver', 'skin', 'stone'] as const) wearLight(materials[kind], light, kind);

  const object = new Group();
  object.add(model.scene);
  for (const mesh of meshes) {
    mesh.material = materials[(mesh.material as Material).name as keyof typeof materials];
    mesh.onBeforeRender = (_renderer, _scene, camera) => {
      light.toView.value.multiplyMatrices(camera.matrixWorldInverse, object.matrixWorld);
      light.toCup.value.copy(light.toView.value).invert();
    };
  }

  const flame = createSheet(
    light,
    `size = vec2(0.30 + 0.05 * strength, 0.55 + 0.65 * strength); height = ${BOWL[1].toFixed(2)}; ahead = 0.0;`,
    /* glsl */ `
      float y = vCup.y - ${BOWL[1].toFixed(2)}, h = y / (0.45 + 0.50 * strength), wide = (0.125 + 0.02 * strength) * (1.0 - 0.4 * h);
      // Gusts bend the flame, more so towards the top. Finer noise would fold it into loops.
      float x = dot(vCup, normalize(toCup[0].xyz));
      vec4 gust = cloud(vec3(x * 0.25, y * 0.24 - time * 0.24, time * 0.03));
      x += (gust.x - 0.5) * 0.28 * min(y, 0.8);
      float start = grain(), side = 0.0;
      vec3 heat = vec3(0.0);
      for (float i = 0.0; i < 18.0; i += 1.0) {
        vec2 p = vec2(x, ((i + start) / 9.0 - 1.0) * wide);
        // Tongues are drawn out as they rise.
        vec4 lick = cloud(vec3(p.x * 1.9, y * 0.30 - time * 0.42, p.y * 1.2) + (gust.zwx - 0.5) * vec3(0.10, 0.02, 0.10));
        vec4 fine = texture(mist, vec3(p.x * 4.2, y * 0.55 - time * 0.9, p.y * 1.4 + 0.5) + (lick.zwx - 0.5) * vec3(0.12, 0.02, 0.10));
        float t = 1.1 - dot(p, p) / (wide * wide) * 0.9 - 1.1 * h + ((lick.x - 0.5) * 1.7 + (fine.x - 0.5) * 0.5) * smoothstep(-0.1, 0.5, h);
        heat += vec3(smoothstep(0.0, 0.3, t) * (0.55 + 0.45 * fine.y), max(t, 0.0) * max(t, 0.0), pow(max(t, 0.0), 5.0));
        side += (lick.y - 0.5) * 0.008;
      }
      heat *= wide / 9.0 * min(0.25 + 0.5 * strength, 1.4) * smoothstep(0.0, 0.05 + 0.4 * vAbove, vPlace.y) * smoothstep(1.0, 0.85, max(vPlace.y, abs(vPlace.x)));
      vec3 hue = house(dot(vCup, normalize(toCup[0].xyz)) + side), ember = hot(hue);
      gl_FragColor = vec4(hue * heat.x * 9.0 + ember * heat.y * 8.0 + hot(ember) * heat.z * 8.0, 1.0);`,
  );
  const halo = createSheet(
    light,
    'size = vec2(1.5, 3.0); height = -0.42; ahead = -0.5;',
    /* glsl */ `
      vec2 p = vec2(vPlace.x, (vPlace.y - 0.5) * 2.0);
      float d = length(p), turn = atan(p.x, p.y) / 6.2832;
      float rays = cloud(vec3(turn + time * 0.0030, d * 0.02 - time * 0.004, 0.1)).r * cloud(vec3(turn * 2.0 - time * 0.0045, 0.4, time * 0.002)).g;
      float shine = exp(-d * d * 7.0) * 0.44 + exp(-d * 2.6) * smoothstep(0.0, 0.6, rays) * smoothstep(0.1, 0.4, d) * 0.40;
      // The grain hides the steps between dark tones.
      gl_FragColor = vec4((house(p.x * 0.6) * shine * power + (grain() - 0.5) / 255.0) * smoothstep(1.0, 0.6, d), 1.0);`,
  );
  // Glare: light spills over the silver in front of the crystal.
  const dazzle = createSheet(
    light,
    'size = vec2(0.62, 1.5); height = 0.3; ahead = 0.75;',
    /* glsl */ `
      vec2 bowl = (vPlace - vec2(0.0, 0.51)) * vec2(1.0, 2.2), stem = (vPlace - vec2(0.0, 0.18)) * vec2(3.4, 2.6), fire = (vPlace - vec2(0.0, 0.76)) * vec2(1.5, 2.6);
      float shine = exp(-dot(bowl, bowl) * 5.0) * 0.9 + exp(-dot(stem, stem) * 5.0) * 0.35 + exp(-dot(fire, fire) * 5.0) * 0.8;
      gl_FragColor = vec4(house(vPlace.x * 0.5) * shine * 0.20 * power * smoothstep(1.0, 0.7, abs(vPlace.x)), 1.0);`,
  );
  const sparks = createSparks(light, pixelRatio);
  dazzle.renderOrder = 3;
  halo.renderOrder = -1;
  flame.renderOrder = 1;
  sparks.renderOrder = 2;
  object.add(halo, flame, sparks, dazzle);

  return {
    /** Stands on its origin and is 1.7 high without the flame. */
    object,
    /** Colours of crystal and flame as the viewer sees them, different ones after a tie. @param strength 0 only smoulders, 1 is calm, 3 bursts */
    setLight(left: Color, right: Color, strength: number) {
      light.left.value.copy(left);
      light.right.value.copy(right);
      light.strength.value = strength;
    },
    /** How brightly the candles of the hall are mirrored, from 0 to 1. */
    setHall(brightness: number) {
      for (const material of Object.values(materials)) material.envMapIntensity = MathUtils.lerp(0.04, 0.75, brightness);
    },
    update(time: number) {
      light.time.value = time;
      // The candles of the hall float, so their reflections wander.
      for (const material of Object.values(materials)) material.envMapRotation.y = 0.14 * Math.sin(time * 0.23);
      const breath = 0.92 + 0.1 * Math.sin(time * 1.3) + 0.03 * Math.sin(time * 5.3) * Math.sin(time * 3.1);
      light.power.value = breath * MathUtils.lerp(0.16, 1, light.strength.value);
    },
    setPixelRatio(ratio: number) {
      sparks.material.uniforms.pixelRatio!.value = ratio;
    },
  };
}
