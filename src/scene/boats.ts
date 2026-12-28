import {
  AdditiveBlending,
  type BufferGeometry,
  CustomBlending,
  Group,
  MathUtils,
  Mesh,
  OneFactor,
  OneMinusSrcAlphaFactor,
  PlaneGeometry,
  ShaderMaterial,
  type Texture,
  Vector2,
  Vector3,
} from 'three';
import { courseAt, headingAt, LANDING, START } from './course';
import { NOISE } from './noise';
import { WATER, WATER_LEVEL, WORLD } from './water';

const SPEED = 0.75;
/** Beyond this distance a boat shrinks instead, to stay in front of the rendered valley. */
const FARTHEST = 94;
/** The flame on the boat: ahead, up and to the side. The same place as LANTERN in `tools/landscape/boat.py`. */
const LANTERN = new Vector3(2.02, 1.6, 0);

/** Where each boat is at the beginning. */
const DISTANCES = [17, 29, 44, 63, 87, 116, 150, 188, 230, 272, 312, 350];

// Everything here works on display colours, so it needs no conversion.
const LIGHT = /* glsl */ `
  const vec3 FLAME = vec3(1.0, 0.56, 0.2);
  const vec3 NIGHT = vec3(0.30, 0.52, 0.78);
  float flicker() {
    return 0.88 + 0.12 * noise(vec2(time * 5.0, place.y));
  }
  /** Distant boats fade into the haze. */
  float haze() {
    return 0.6 * smoothstep(30.0, 300.0, place.y);
  }
  /** Fades a boat out as it reaches the landing. */
  float ashore() {
    return smoothstep(385.0, 350.0, place.y);
  }`;

const createHull = (geometry: BufferGeometry, uniforms: ShaderMaterial['uniforms']) =>
  new Mesh(
    geometry,
    new ShaderMaterial({
      transparent: true,
      uniforms,
      vertexShader: /* glsl */ `
        attribute vec4 color;
        uniform float time;
        uniform vec2 place;
        varying vec3 vLight;
        varying float vHeight;
        void main() {
          vLight = color.rgb;
          vec3 p = position;
          // The lantern swings on its hook.
          float swing = 0.07 * sin(time * 1.7 + place.y * 0.1) * step(0.4, color.b);
          p.xz += vec2(0.6, 1.0) * swing * (1.86 - p.y);
          vec4 world = modelMatrix * vec4(p, 1.0);
          vHeight = (world.y - modelMatrix[3].y) / length(modelMatrix[1].xyz);
          gl_Position = projectionMatrix * viewMatrix * world;
        }`,
      fragmentShader: /* glsl */ `
        uniform float time, bob;
        uniform vec2 place;
        varying vec3 vLight;
        varying float vHeight;
        ${NOISE}
        ${LIGHT}
        void main() {
          // The lake hides what lies below it. Wet planks above the line are darker.
          float height = vHeight + bob;
          float edge = max(fwidth(height), 0.01);
          float dry = smoothstep(-edge, edge, height);
          if (dry < 0.01) discard;
          vec3 paint = mix(vec3(1.0, 0.6, 0.36), vec3(0.6, 0.42, 0.44), smoothstep(0.0, 0.25, vLight.b));
          vec3 light = (FLAME * vLight.r * vLight.r * 0.95 * flicker() + NIGHT * vLight.g * vLight.g * 0.75) * paint;
          light *= mix(0.45, 1.0, smoothstep(0.02, 0.14, height));
          vec3 color = pow(1.0 - exp(-light), vec3(1.0 / 2.2));
          color = mix(color, mix(FLAME, vec3(1.0, 0.93, 0.78), 0.8), smoothstep(0.75, 1.0, vLight.b));
          color = mix(color, vec3(0.03, 0.13, 0.19), haze() * (1.0 - smoothstep(0.75, 1.0, vLight.b)));
          gl_FragColor = vec4(color, dry * ashore());
        }`,
    }),
  );

/** The lake around a boat: its mirror image, the light of the lantern, and the wake. */
const createWater = (uniforms: ShaderMaterial['uniforms']) =>
  new Mesh(
    new PlaneGeometry(2, 1),
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      // The boat covers what the lake mirrors, its light adds to it.
      blending: CustomBlending,
      blendSrc: OneFactor,
      blendDst: OneMinusSrcAlphaFactor,
      uniforms,
      vertexShader: /* glsl */ `
        uniform float follow;
        uniform vec2 place;
        uniform vec3 viewer;
        varying vec3 vSpot;
        varying vec2 vEdge;
        void main() {
          vEdge = vec2(position.x, position.y + 0.5);
          // From behind the boat towards the viewer, because that is where a mirror image goes. On the flight to the hall the viewer is not on the shore.
          vec2 towards = normalize(mix(vec2(-place.x, place.y), viewer.xz, follow));
          float far = mix(place.y, length(viewer.xz), follow);
          float along = mix(-5.0, min(0.55 * far + 7.0, far - 1.0), 1.0 - vEdge.y);
          vec2 spot = towards * along + vec2(towards.y, -towards.x) * position.x * 6.5;
          vSpot = vec3(spot.x, 0.0, spot.y);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(vSpot, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform float time, heading;
        /** Where the boat is on the lake: metres to the side and away from the viewer. */
        uniform vec2 place;
        uniform vec3 lantern, viewer;
        varying vec3 vSpot;
        varying vec2 vEdge;
        ${NOISE}
        ${WATER}
        ${LIGHT}

        /** Height of the waves that the boat leaves behind. They travel with it. */
        float wake(vec2 spot) {
          vec2 bow = vec2(sin(heading), -cos(heading));
          float behind = 2.2 - dot(spot, bow);
          float beside = abs(dot(spot, vec2(-bow.y, bow.x)));
          float arm = beside - 0.25 - 0.27 * behind;
          float started = smoothstep(0.0, 1.5, behind) * exp(-behind * 0.13);
          float arms = sin(arm * 6.5) * exp(-arm * arm * 1.7);
          float stern = 0.45 * sin(behind * 3.4) * smoothstep(0.3, -0.8, arm) * smoothstep(4.4, 6.0, behind);
          return (arms + stern) * started * 0.085;
        }

        void main() {
          vec3 wave = waves(vec2(place.x + vSpot.x, place.y - vSpot.z));
          float crest = wake(vSpot.xz);
          vec2 slope = vec2(wake(vSpot.xz + vec2(0.04, 0.0)) - crest, wake(vSpot.xz + vec2(0.0, 0.04)) - crest) / 0.04;
          // Too small to be seen from afar.
          slope *= smoothstep(0.5, 0.12, fwidth(vSpot.z));

          vec3 normal = normalize(vec3(-wave.x - slope.x, 1.0, wave.y - slope.y));
          vec3 ray = reflect(normalize(vSpot - viewer), normal);
          ray.y = max(ray.y, 0.01);
          float pace = length(ray.xz);
          vec2 ahead = ray.xz / pace;
          float rise = ray.y / pace;

          // The flame is a point: how closely does the mirrored ray pass it?
          vec2 gap = lantern.xz - vSpot.xz;
          float way = max(dot(gap, ahead), 0.0);
          float spread = 2.0 * wave.z * way;
          vec2 size = vec2(0.10 + 0.14 * spread, 0.15 + spread);
          vec2 miss = vec2(dot(gap, vec2(-ahead.y, ahead.x)), rise * way - lantern.y) / size;
          float glint = exp(-dot(miss, miss)) * 0.15 / size.y;
          vec3 light = FLAME * (4.6 * glint + 0.05 / (1.0 + dot(gap, gap)) * (1.0 + 9.0 * max(-slope.y, 0.0))) * flicker();

          // Hull and travellers, cut into slices from stern to bow.
          vec2 bow = vec2(sin(heading), -cos(heading));
          float dark = 0.0;
          for (int i = 0; i < 6; i++) {
            float x = -2.1 + 0.85 * float(i);
            vec2 to = bow * x - vSpot.xz;
            float far = max(dot(to, ahead), 0.0);
            float side = abs(dot(to, vec2(-ahead.y, ahead.x)));
            float height = rise * far;
            float soft = 0.06 + 2.0 * wave.z * far;
            float beam = 0.85 * (1.0 - 0.12 * x * x) + 0.1;
            float top = 0.5 + 0.045 * x * x;
            float slice = smoothstep(beam + soft, beam - soft, side) * smoothstep(top + soft, top - soft, height);
            if (i == 2) slice = max(slice, smoothstep(0.62 + soft, 0.5 - soft, side) * smoothstep(1.45 + soft, 1.35 - soft, height));
            dark = max(dark, slice);
          }

          // The wake reflects the night sky on one side and is dark on the other.
          light += vec3(0.16, 0.27, 0.36) * max(slope.y, 0.0) * 0.55 * (1.0 - haze());
          dark = max(dark * 0.85, min(max(-slope.y, 0.0) * 1.6, 0.5));
          float fade = smoothstep(1.0, 0.75, abs(vEdge.x)) * smoothstep(0.0, 0.15, vEdge.y) * smoothstep(1.0, 0.9, vEdge.y);
          gl_FragColor = vec4(vec3(0.004, 0.012, 0.022) * dark + light, dark) * fade * ashore();
        }`,
    }),
  );

/** The air around the lantern. */
const createHalo = (uniforms: ShaderMaterial['uniforms']) =>
  new Mesh(
    new PlaneGeometry(4.4, 4.4),
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      uniforms,
      vertexShader: /* glsl */ `
        varying vec2 vMetres;
        void main() {
          vMetres = position.xy;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform float time;
        uniform vec2 place;
        varying vec2 vMetres;
        ${NOISE}
        ${LIGHT}
        void main() {
          float d = length(vMetres);
          gl_FragColor = vec4(FLAME * 0.034 / (d * d + 0.05) * smoothstep(2.2, 0.3, d) * flicker() * ashore(), 1.0);
        }`,
    }),
  );

/** Boats with lanterns that cross the lake to the castle. */
export function createBoats(geometry: BufferGeometry, ripples: Texture) {
  const object = new Group();
  const boats = DISTANCES.map((distance) => {
    const uniforms = {
      time: { value: 0 },
      ripples: { value: ripples },
      place: { value: new Vector2() },
      heading: { value: 0 },
      bob: { value: 0 },
      lantern: { value: new Vector3() },
      viewer: { value: new Vector3() },
      follow: { value: 0 },
    };
    const [water, hull, halo] = [createWater(uniforms), createHull(geometry, uniforms), createHalo(uniforms)];
    // The shader moves the corners.
    water.frustumCulled = false;
    const boat = new Group();
    boat.add(water, hull, halo);
    object.add(boat);
    return { boat, water, hull, halo, uniforms, start: distance - START };
  });

  return {
    object,
    /** @param flight 1 on the flight to the hall: every boat is where the model of the castle has the lake, and we pass close by */
    update(time: number, viewer: Vector3, flight: number) {
      for (const { boat, water, hull, halo, uniforms, start } of boats) {
        const distance = START + ((start + time * SPEED) % (LANDING.distance - START));
        const x = courseAt(distance);
        const heading = headingAt(distance);
        // Seen from the shore a boat looks the same at any scale, as long as it shrinks towards the eye.
        const scale = MathUtils.lerp(Math.min(1, FARTHEST / distance), WORLD, flight);
        boat.position.set(x, WATER_LEVEL, -distance).multiplyScalar(scale);
        boat.scale.setScalar(scale);

        // Long waves lift the bow first, then the rest.
        const swell = time * 0.9 + start;
        hull.rotation.set(Math.sin(time * 0.7 + start * 1.7) * 0.035, Math.PI / 2 - heading, Math.sin(swell + 0.9) * 0.022, 'YZX');
        uniforms.bob.value = Math.sin(swell) * 0.035;
        hull.position.y = uniforms.bob.value;
        halo.position.copy(LANTERN).applyEuler(hull.rotation);
        halo.position.y += uniforms.bob.value;
        // The glow is flat. From the shore it faces us anyway.
        if (flight > 0) halo.lookAt(viewer);
        else halo.rotation.set(0, 0, 0);

        uniforms.time.value = time;
        uniforms.place.value.set(x, distance);
        uniforms.heading.value = heading;
        uniforms.lantern.value.copy(halo.position);
        uniforms.viewer.value.copy(viewer).sub(boat.position).divideScalar(scale);
        uniforms.follow.value = flight;

        // Near boats cover far ones, and all of them the valley.
        const order = 6 - distance / LANDING.distance;
        water.renderOrder = order;
        hull.renderOrder = order + 0.0004;
        halo.renderOrder = order + 0.0008;
      }
    },
  };
}
