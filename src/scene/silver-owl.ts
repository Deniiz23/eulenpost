import {
  AdditiveBlending,
  BufferGeometry,
  CatmullRomCurve3,
  Color,
  DoubleSide,
  Float32BufferAttribute,
  Group,
  type Material,
  MathUtils,
  Mesh,
  type Object3D,
  PlaneGeometry,
  Points,
  ShaderMaterial,
  SkinnedMesh,
  type Texture,
  Vector3,
} from 'three';
import type { FlightPose } from './flight';
import type { createOwl } from './owl';

/*
 * The answer to the invitation: the parchment burns in cold flames, and an owl made of
 * light rises from the seal and carries the answer to the castle. For the award it flies
 * ahead into the hall.
 */

/** Seconds. */
const BURNING = 2.1;
const OWL_RISES = 1.45;
const FLIGHT = 4.1;
/** The last sparks and the glow at the castle. */
const AFTERGLOW = 1.6;
/** Lit windows of the great tower, right in front of the rendered valley. */
const TOWER = new Vector3(4.7, 19.5, -92);

const SPARKS_OF_SHEET = 420;
const SPARKS_OF_TRAIL = 620;
const SILVER = new Color('#a9d4ff');

/** Of two layers with the same shape, the first only marks the nearest surface. Otherwise eyes and wing roots shine through the body. */
const createSilver = (seen: boolean, shapes: Texture) => {
  const material = new ShaderMaterial({
    transparent: true,
    colorWrite: seen,
    depthWrite: !seen,
    blending: AdditiveBlending,
    side: DoubleSide,
    uniforms: { time: { value: 0 }, strength: { value: 0 }, color: { value: SILVER }, shapes: { value: shapes } },
    vertexShader: /* glsl */ `
      #include <common>
      #include <skinning_pars_vertex>
      // Only the plumage has colours, for body and eyes this is zero.
      attribute vec3 color;
      varying vec3 vNormal, vView, vPlace;
      varying vec3 vFeather;
      invariant gl_Position;
      void main() {
        #include <beginnormal_vertex>
        #include <skinbase_vertex>
        #include <skinnormal_vertex>
        vec3 transformed = position;
        #include <skinning_vertex>
        vec4 view = modelViewMatrix * vec4(transformed, 1.0);
        vNormal = normalMatrix * objectNormal;
        vView = -view.xyz;
        vPlace = position;
        vFeather = vec3(uv, step(0.001, color.g));
        gl_Position = projectionMatrix * view;
      }`,
    // Works on display colours throughout, so it needs no conversion.
    fragmentShader: /* glsl */ `
      uniform float time, strength;
      uniform vec3 color;
      uniform sampler2D shapes;
      varying vec3 vNormal, vView, vPlace, vFeather;
      void main() {
        if (vFeather.z > 0.5 && texture2D(shapes, vFeather.xy).g < 0.5) discard;
        float rim = 1.0 - abs(dot(normalize(vNormal), normalize(vView)));
        // Light runs through the body like water.
        float flow = 0.5 + 0.5 * sin(vPlace.x * 1.7 + vPlace.y * 1.1 - time * 5.0 + sin(vPlace.z * 2.0 + time * 2.0));
        float light = 0.19 + 1.15 * rim * rim + 0.2 * flow;
        // Feathers fade towards both ends, so the wings end in light and not in edges.
        light *= mix(1.0, smoothstep(0.0, 0.35, vFeather.y) * (1.4 - 0.9 * vFeather.y), vFeather.z);
        gl_FragColor = vec4(mix(color, vec3(1.0), rim * rim * 0.6) * light * strength, 1.0);
      }`,
  });
  // Body, eyes and lids have no colours. Three.js would take them for white, and so for feathers.
  material.defaultAttributeValues.color = [0, 0, 0];
  return material;
};

const createGlow = () => {
  const glow = new Mesh(
    new PlaneGeometry(1, 1),
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      depthTest: false,
      blending: AdditiveBlending,
      uniforms: { strength: { value: 0 }, color: { value: SILVER } },
      vertexShader: /* glsl */ `
        varying vec2 vPlace;
        void main() {
          vPlace = position.xy * 2.0;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform float strength;
        uniform vec3 color;
        varying vec2 vPlace;
        void main() {
          float d = length(vPlace);
          float light = 0.05 / (d * d + 0.05) * smoothstep(1.0, 0.25, d);
          gl_FragColor = vec4(mix(color, vec3(1.0), light * 0.7) * light * strength, 1.0);
        }`,
    }),
  );
  glow.renderOrder = 9;
  return glow;
};

interface Spark {
  from: Vector3;
  drift: Vector3;
  born: number;
  life: number;
  size: number;
}

const createSparks = (pixelRatio: number) => {
  const sparks = new Points(
    new BufferGeometry(),
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: AdditiveBlending,
      uniforms: { time: { value: 0 }, pixelRatio: { value: pixelRatio }, color: { value: SILVER } },
      vertexShader: /* glsl */ `
        attribute vec3 drift;
        attribute vec3 course;
        uniform float time, pixelRatio;
        varying float vLight;
        void main() {
          float age = (time - course.x) / course.y;
          vec3 place = position + drift * (1.0 - exp(-2.2 * age));
          // They curl like smoke in cold air.
          float turn = age * 5.0 + course.x * 40.0;
          place += vec3(sin(turn), age * 0.5, cos(turn)) * length(drift) * 0.28 * age;
          vec4 view = modelViewMatrix * vec4(place, 1.0);
          float alive = step(0.0, age) * step(age, 1.0);
          vLight = alive * smoothstep(0.0, 0.08, age) * pow(1.0 - clamp(age, 0.0, 1.0), 1.4) * (0.7 + 0.3 * sin(time * 17.0 + course.x * 90.0));
          gl_PointSize = alive * clamp(course.z / -view.z, 1.4, 26.0) * pixelRatio;
          gl_Position = projectionMatrix * view;
        }`,
      fragmentShader: /* glsl */ `
        uniform vec3 color;
        varying float vLight;
        void main() {
          float d = length(gl_PointCoord - 0.5) * 2.0;
          float core = 0.09 / (d * d + 0.09) * smoothstep(1.0, 0.4, d);
          gl_FragColor = vec4(mix(color, vec3(1.0), core * 0.8) * core * vLight, 1.0);
        }`,
    }),
  );
  sparks.frustumCulled = false;
  sparks.renderOrder = 9;
  sparks.visible = false;

  return {
    object: sparks,
    set(all: readonly Spark[]) {
      sparks.geometry.dispose();
      sparks.geometry = new BufferGeometry();
      const attribute = (name: string, values: number[]) => sparks.geometry.setAttribute(name, new Float32BufferAttribute(values, 3));
      attribute('position', all.flatMap(({ from }) => from.toArray()));
      attribute('drift', all.flatMap(({ drift }) => drift.toArray()));
      attribute('course', all.flatMap(({ born, life, size }) => [born, life, size]));
    },
  };
};

const scatter = (reach: number) => new Vector3().randomDirection().multiplyScalar(reach * Math.random());

const flyTo = (from: Vector3) =>
  new CatmullRomCurve3(
    [from, new Vector3(from.x * 0.6, 0.15, -4.2), new Vector3(-0.75, 1.9, -8.5), new Vector3(-0.9, 5.2, -20), new Vector3(4.6, 11.5, -48), TOWER],
    false,
    'centripetal',
  );

/** Slow while it takes shape, then it draws away at an even pace on screen. */
export const along = (t: number) => MathUtils.lerp(t * 0.1, t ** 2.3, MathUtils.smoothstep(t, 0, 0.55));

const poseAt = (path: CatmullRomCurve3, t: number): FlightPose => {
  const u = along(t);
  const heading = (at: number) => {
    const { x, z } = path.getTangent(MathUtils.clamp(at, 0, 1));
    return Math.atan2(x, z);
  };
  const { x, y, z } = path.getTangent(u);
  const turn = MathUtils.euclideanModulo(heading(u + 0.05) - heading(u - 0.05) + Math.PI, 2 * Math.PI) - Math.PI;
  return {
    position: path.getPoint(u),
    yaw: Math.atan2(x, z),
    // It rises upright from the seal and then stretches into the flight.
    pitch: MathUtils.lerp(-0.9, -Math.asin(y) * 0.7, MathUtils.smoothstep(t, 0.05, 0.4)),
    roll: MathUtils.clamp(-turn * 1.6, -0.7, 0.7),
    effort: 1,
  };
};

/** A pose on a path planned by the caller. `there` is 1 once the owl has turned into the light it carries. */
export type Lead = (t: number) => FlightPose & { there: number; size: number };

export interface Sheet {
  /** Points on the sheet in the scene, from 0 to 1 across and up. */
  at(x: number, y: number): Vector3;
  seal: { x: number; y: number };
  /** Height divided by width. */
  aspect: number;
}

export function createSilverOwl(owl: ReturnType<typeof createOwl>, burn: (radius: number, time?: number, seal?: Sheet['seal'], aspect?: number) => void, pixelRatio: number) {
  const silver = createSilver(true, owl.featherShapes);
  const surface = createSilver(false, owl.featherShapes);
  const glow = createGlow();
  const sparks = createSparks(pixelRatio);
  const object = new Group();
  object.add(glow, sparks.object);

  const natural = new Map<Mesh, Material | Material[]>();
  owl.object.traverse((node: Object3D) => {
    if (node instanceof Mesh) natural.set(node, node.material);
  });
  const surfaces = [...natural.keys()].map((mesh) => {
    const twin = mesh instanceof SkinnedMesh ? new SkinnedMesh(mesh.geometry, surface).copy(mesh, false) : new Mesh().copy(mesh, false);
    twin.material = surface;
    twin.renderOrder = 8;
    twin.visible = false;
    mesh.parent!.add(twin);
    return twin;
  });
  const wear = (light: boolean) => {
    for (const [mesh, material] of natural) {
      mesh.material = light ? silver : material;
      mesh.renderOrder = light ? 9 : 0;
    }
    for (const twin of surfaces) twin.visible = light;
  };

  /** Either the answer, from a burning sheet to the castle, or the flight into the hall. */
  type Journey = { seconds: number; byOwl: boolean; leaves: number; arrives: number; done(): void } & (
    | { path: CatmullRomCurve3; fire: { sheet: Sheet; reach: number }; lead?: undefined }
    | { lead: Lead }
  );
  let journey: Journey | undefined;
  /** Also resolves the promise of a cancelled journey, so that its caller continues. */
  const end = () => {
    journey?.done();
    journey = undefined;
    sparks.object.visible = false;
    glow.material.uniforms.strength!.value = 0;
    wear(false);
    burn(-1);
  };

  return {
    object,
    wear,
    setPixelRatio(ratio: number) {
      sparks.object.material.uniforms.pixelRatio!.value = ratio;
    },
    get active() {
      return journey !== undefined;
    },
    get flies() {
      return journey !== undefined && journey.byOwl && journey.seconds > journey.leaves;
    },
    /** @returns once the owl has reached the castle, or without it, once the sheet is gone */
    send(sheet: Sheet, byOwl: boolean) {
      end();
      const { seal, aspect } = sheet;
      // As far as the farthest corner, plus the ragged edge.
      const reach = Math.hypot(Math.max(seal.x, 1 - seal.x), Math.max(seal.y, 1 - seal.y) * aspect) + 0.3;
      const from = sheet.at(seal.x, seal.y);
      const path = flyTo(from.clone().multiplyScalar(2.6 / -from.z));

      const fromSheet = Array.from({ length: SPARKS_OF_SHEET }, (): Spark => {
        const [x, y] = [0.04 + Math.random() * 0.92, 0.02 + Math.random() * 0.96];
        const distance = Math.hypot(x - seal.x, (y - seal.y) * aspect) + 0.12;
        return {
          from: sheet.at(x, y),
          drift: new Vector3((Math.random() - 0.5) * 0.16, 0.08 + Math.random() * 0.34, Math.random() * 0.1),
          born: BURNING * Math.sqrt(distance / reach) + Math.random() * 0.15,
          life: 0.8 + Math.random() * 1.5,
          size: 3 + Math.random() ** 3 * 13,
        };
      });
      const fromOwl = Array.from({ length: SPARKS_OF_TRAIL }, (_, i): Spark => {
        const t = (i / SPARKS_OF_TRAIL) ** 0.8;
        const place = path.getPoint(along(t));
        const wide = 0.35 + -place.z * 0.012;
        return {
          from: place.add(scatter(wide)),
          drift: scatter(wide * 0.8),
          born: OWL_RISES + t * FLIGHT + Math.random() * 0.1,
          life: 0.9 + Math.random() * 1.6,
          size: 9 + Math.random() ** 3 * 34 - place.z * 0.5,
        };
      });
      sparks.set(byOwl ? [...fromSheet, ...fromOwl] : fromSheet);
      sparks.object.visible = true;
      owl.object.visible = false;
      wear(byOwl);
      return new Promise<void>((done) => {
        journey = { seconds: 0, path, fire: { sheet, reach }, byOwl, leaves: OWL_RISES, arrives: byOwl ? OWL_RISES + FLIGHT : BURNING, done };
      });
    },
    /** Flies ahead of the viewer. @param takes seconds for the whole way */
    lead(at: Lead, takes: number) {
      end();
      sparks.set(
        Array.from({ length: SPARKS_OF_TRAIL }, (_, i): Spark => {
          const t = i / SPARKS_OF_TRAIL;
          const { position, size } = at(t);
          return { from: position.add(scatter(0.45 * size)), drift: scatter(0.5 * size), born: t * takes + Math.random() * 0.1, life: 0.8 + Math.random() * 1.3, size: (8 + Math.random() ** 3 * 30) * size };
        }),
      );
      sparks.object.visible = true;
      owl.object.visible = false;
      wear(true);
      journey = { seconds: 0, lead: at, byOwl: true, leaves: 0, arrives: takes, done() {} };
    },
    end,
    /** Stops a journey that has not arrived yet. The final glow at the castle may finish. */
    cancel() {
      if (journey && journey.seconds < journey.arrives) end();
    },
    update(seconds: number) {
      if (!journey) return;
      const before = journey.seconds;
      journey.seconds += seconds;
      const now = journey.seconds;
      const { byOwl, leaves, arrives } = journey;
      sparks.object.material.uniforms.time!.value = now;

      if (journey.lead) {
        const pose = journey.lead(MathUtils.clamp(now / arrives, 0, 1));
        const shape = MathUtils.smoothstep(now, 0, 0.7);
        owl.object.visible = pose.there < 1;
        if (owl.object.visible) {
          silver.uniforms.time!.value = now;
          silver.uniforms.strength!.value = shape * (1 - pose.there);
          owl.follow(pose, pose.size, seconds);
        }
        glow.position.copy(pose.position);
        glow.scale.setScalar((2.6 + 2.4 * pose.there) * pose.size);
        glow.material.uniforms.strength!.value = (0.4 * shape + 0.6 * pose.there) * (1 - MathUtils.smoothstep(now, arrives, arrives + AFTERGLOW));
        if (now >= arrives + AFTERGLOW) end();
        return;
      }

      const { path, fire } = journey;
      // The fire starts slowly and speeds up towards the edges.
      const burnt = now / BURNING;
      burn(fire.reach * burnt * burnt, now, fire.sheet.seal, fire.sheet.aspect);

      const t = byOwl ? (now - leaves) / FLIGHT : 0;
      owl.object.visible = t > 0 && t < 1;
      const pose = poseAt(path, MathUtils.clamp(t, 0, 1));
      if (owl.object.visible) {
        const shape = MathUtils.smoothstep(t, 0, 0.16);
        silver.uniforms.time!.value = now;
        silver.uniforms.strength!.value = shape * (1 - MathUtils.smoothstep(t, 0.93, 1));
        owl.follow(pose, MathUtils.lerp(0.25, 1, shape), seconds);
      }

      // The light gathers in the seal, travels inside the owl and blooms at the castle.
      const gathers = MathUtils.smoothstep(now, 0.3, leaves + 0.25);
      const blooms = MathUtils.smoothstep(t, 0.86, 1);
      const fades = byOwl ? MathUtils.smoothstep(now, arrives, arrives + AFTERGLOW) : MathUtils.smoothstep(now, 1, arrives + 0.4);
      glow.position.copy(pose.position);
      glow.scale.setScalar(MathUtils.lerp(2.6, 3.4, gathers) - pose.position.z * (0.05 + 0.4 * blooms));
      glow.material.uniforms.strength!.value = (gathers * MathUtils.lerp(1, 0.45, MathUtils.smoothstep(t, 0.05, 0.3)) + 0.6 * blooms) * (1 - fades);

      if (before < arrives && now >= arrives) journey.done();
      if (now >= arrives + AFTERGLOW) end();
    },
  };
}
