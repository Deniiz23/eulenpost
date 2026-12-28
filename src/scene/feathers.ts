import {
  BufferGeometry,
  CanvasTexture,
  CustomBlending,
  type Color,
  DoubleSide,
  Float32BufferAttribute,
  MathUtils,
  MeshStandardMaterial,
  OneFactor,
  SkinnedMesh,
  SRGBColorSpace,
  Uint16BufferAttribute,
  Vector3,
  ZeroFactor,
} from 'three';
import { createDown } from './down';

/*
 * The model comes with smooth, tube-like wings. Here they become slim arms that
 * carry real flight feathers. All numbers are model units in the bind pose:
 * x runs along the wing, +y points to the trailing edge, +z is the upper side.
 */

const SHOULDER_X = 1.5;
const ELBOW_X = 4.51;
const WRIST_X = 7.42;
const ARM = [
  new Vector3(1.1, -1.5, 2.5),
  new Vector3(ELBOW_X, -1.35, 2.47),
  new Vector3(WRIST_X, -0.95, 2.22),
  new Vector3(10.4, -0.35, 2.05),
] as const;

const LENGTH_STEPS = 9;
const WIDTH_STEPS = 4;

type Pattern = 0 | 1 | 2;
const PATTERNS = 3;

export interface Feather {
  root: Vector3;
  /** Points from the root to the tip. */
  direction: Vector3;
  /** Upper side of the feather. */
  normal: Vector3;
  length: number;
  width: number;
  /** Bones that carry the feather, with their weights. */
  bones: [index: number, weight: number][];
  /** How far the tip gives way in the air stream. */
  flex: number;
  /** Which part of the texture: 0 = white, 1 = with dark bars, 2 = loose down. */
  pattern: Pattern;
  /** Segments along and across, fewer for small feathers. */
  steps?: [number, number];
  tint?: Color;
}

const armPoint = (x: number) => {
  const beyond = ARM.findIndex((point) => point.x >= x);
  const next = beyond < 0 ? ARM.length - 1 : Math.max(1, beyond);
  const from = ARM[next - 1]!;
  const to = ARM[next]!;
  return from.clone().lerp(to, MathUtils.clamp((x - from.x) / (to.x - from.x), 0, 1));
};

/** Slightly irregular, but the same on every visit. */
const jitter = (seed: number) => (Math.sin(seed * 127.1) * 43758.5453) % 1;

const createWing = (side: 1 | -1, boneIndex: (name: string) => number): Feather[] => {
  const suffix = side === 1 ? 'L' : 'R';
  const upperArm = boneIndex(`Bone007${suffix}_Armature`);
  const foreArm = boneIndex(`Bone008${suffix}_Armature`);
  const hand = boneIndex(`Bone009${suffix}_Armature`);

  const carry = (x: number): Feather['bones'] => {
    const toForeArm = MathUtils.smoothstep(x, ELBOW_X - 0.9, ELBOW_X + 0.9);
    const toHand = MathUtils.smoothstep(x, WRIST_X - 0.9, WRIST_X + 0.9);
    return [
      [upperArm, 1 - toForeArm],
      [foreArm, toForeArm * (1 - toHand)],
      [hand, toHand],
    ];
  };

  const feathers: Feather[] = [];
  const add = (x: number, options: { fan: number; length: number; width: number; lift: number; back: number; flex: number; tilt?: number; normal?: Vector3; pattern?: Pattern }) => {
    const seed = x * 3.7 + options.length * 11 + options.lift;
    const isDown = options.pattern === 2;
    const fan = options.fan + jitter(seed) * (isDown ? 0.12 : 0.05);
    const root = armPoint(x + (isDown ? jitter(seed + 2) * 0.12 : 0));
    root.y += options.back + (isDown ? jitter(seed + 3) * 0.09 : 0);
    root.z += options.lift;
    root.x *= side;
    const tilt = options.tilt ?? 0;
    feathers.push({
      root,
      direction: new Vector3(Math.sin(fan) * side, Math.cos(fan), -tilt).normalize(),
      normal: options.normal ?? new Vector3(0, tilt, 1).normalize(),
      length: options.length * (1 + jitter(seed + 5) * (isDown ? 0.15 : 0.05)),
      width: options.width,
      bones: carry(x),
      flex: options.flex,
      pattern: options.pattern ?? 0,
    });
  };
  const row = (count: number, from: number, to: number, place: (x: number, t: number, i: number) => void) => {
    for (let i = 0; i < count; i += 1) {
      const t = i / (count - 1);
      place(MathUtils.lerp(from, to, t), t, i);
    }
  };

  // Flight feathers: the primaries spread like fingers, the secondaries close the wing.
  row(10, WRIST_X + 0.1, 10.3, (x, t, i) =>
    add(x, { fan: 0.2 + 1.12 * t ** 0.9, length: 5.2 + Math.sin(t * Math.PI * 0.75) * 1.5, width: 1.1 - 0.42 * t, lift: 0.02 * i, back: 0, flex: 1.5, normal: new Vector3(0, -0.4 * t, 1).normalize(), pattern: i % 3 === 1 ? 1 : 0 }),
  );
  row(14, SHOULDER_X, WRIST_X, (x, t, i) =>
    add(x, { fan: -0.12 + 0.3 * t, length: 4.1 + 0.9 * t, width: 1.06, lift: 0.012 * i - 0.1, back: 0.1, flex: 0.6, pattern: i % 4 === 2 ? 1 : 0 }),
  );

  // Coverts on both faces overlap like roof tiles and hide the arm.
  for (const face of [1, -1] as const) {
    row(20, SHOULDER_X - 0.2, 10.4, (x, t, i) =>
      add(x, { fan: -0.05 + 1.05 * t ** 2.4, length: 2.9 - 0.5 * t, width: 0.98 - 0.2 * t, lift: 0.2 * face, back: -0.05, flex: 0.25, tilt: 0.05 * face, pattern: face === 1 && i % 5 === 2 ? 1 : 0 }),
    );
    row(24, SHOULDER_X - 0.3, 10.5, (x, t, i) =>
      add(x, { fan: 0.95 * t ** 2.2, length: 1.95 - 0.45 * t, width: 0.8 - 0.18 * t, lift: 0.33 * face, back: -0.25, flex: 0.1, tilt: 0.1 * face, pattern: face === 1 && i % 4 === 1 ? 1 : 0 }),
    );
    row(28, SHOULDER_X - 0.4, 10.6, (x, t) =>
      add(x, { fan: 0.9 * t ** 2, length: 1.25 - 0.35 * t, width: 0.66 - 0.16 * t, lift: 0.42 * face, back: -0.5, flex: 0, tilt: 0.2 * face }),
    );
    row(30, SHOULDER_X - 0.4, 10.6, (x, t) =>
      add(x, { fan: 0.85 * t ** 2, length: 0.9 - 0.25 * t, width: 0.6 - 0.16 * t, lift: 0.36 * face, back: -0.78, flex: 0, tilt: 0.42 * face, pattern: 2 }),
    );
  }
  // Small feathers wrap the leading edge, three rows deep.
  for (const lift of [-0.2, 0, 0.2]) {
    row(52, SHOULDER_X - 0.5, 10.6, (x, t) =>
      add(x, { fan: 1.42 + lift * 0.3, length: 0.72 - 0.2 * t, width: 0.52 - 0.16 * t, lift, back: -0.86 + 0.25 * t, flex: 0, normal: new Vector3(0, -1, lift * 3).normalize(), pattern: 2 }),
    );
  }
  return feathers;
};

const createTail = (boneIndex: (name: string) => number): Feather[] =>
  Array.from({ length: 11 }, (_, i) => {
    const spread = (i - 5) / 5;
    return {
      root: new Vector3(spread * 0.75, 1.5, 0.45 + 0.02 * (5 - Math.abs(i - 5))),
      direction: new Vector3(spread * 0.5, 0.76, -0.62).normalize(),
      normal: new Vector3(0, 0.62, 0.76),
      length: 3.3 - Math.abs(spread) * 0.45,
      width: 0.95,
      bones: [[boneIndex('Bone003_Armature'), 1]],
      flex: 0.35,
      pattern: i % 2 ? 1 : 0,
    };
  });

/** Half the width of a feather at `t` from quill to tip: slim quill, full vane, round tip. */
const outline = (t: number) => {
  const vane = MathUtils.lerp(0.42, 1, MathUtils.smoothstep(t, 0, 0.3));
  return vane * Math.sqrt(Math.max(0, 1 - MathUtils.smoothstep(t, 0.62, 1.02) ** 1.7));
};

const buildGeometry = (feathers: Feather[]) => {
  const positions: number[] = [];
  const normals: number[] = [];
  const uvs: number[] = [];
  const colors: number[] = [];
  const flexes: number[] = [];
  const skinIndices: number[] = [];
  const skinWeights: number[] = [];
  const indices: number[] = [];
  const across = new Vector3();
  const point = new Vector3();
  const normal = new Vector3();

  for (const feather of feathers) {
    const first = positions.length / 3;
    const [lengthSteps, widthSteps] = feather.steps ?? [LENGTH_STEPS, WIDTH_STEPS];
    const { r, g, b } = feather.tint ?? { r: 1, g: 1, b: 1 };
    // Down has no surface of its own, it takes the light like the body below.
    const isDown = feather.pattern === 2;
    const vault = isDown ? 0.12 : 0.5;
    across.crossVectors(feather.direction, feather.normal).normalize();
    for (let i = 0; i <= lengthSteps; i += 1) {
      const t = i / lengthSteps;
      const half = (feather.width / 2) * outline(t);
      for (let j = 0; j <= widthSteps; j += 1) {
        const s = (j / widthSteps) * 2 - 1;
        // Vaulted across and drooping towards the tip.
        const height = -0.13 * feather.width * s * s - 0.045 * feather.length * t * t;
        point
          .copy(feather.root)
          .addScaledVector(feather.direction, feather.length * t)
          .addScaledVector(across, half * s)
          .addScaledVector(feather.normal, height);
        normal.copy(feather.normal).addScaledVector(across, vault * s).addScaledVector(feather.direction, isDown ? 0.2 : 0.09 * t).normalize();
        positions.push(point.x, point.y, point.z);
        normals.push(normal.x, normal.y, normal.z);
        uvs.push((feather.pattern + (s * 0.96 + 1) / 2) / PATTERNS, t);
        colors.push(r, g, b);
        flexes.push(feather.flex * t * t);
        for (let bone = 0; bone < 4; bone += 1) {
          const [index, weight] = feather.bones[bone] ?? [0, 0];
          skinIndices.push(index);
          skinWeights.push(weight);
        }
      }
    }
    const columns = widthSteps + 1;
    for (let i = 0; i < lengthSteps; i += 1) {
      for (let j = 0; j < widthSteps; j += 1) {
        const corner = first + i * columns + j;
        indices.push(corner, corner + 1, corner + columns, corner + 1, corner + columns + 1, corner + columns);
      }
    }
  }

  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new Float32BufferAttribute(positions, 3));
  geometry.setAttribute('normal', new Float32BufferAttribute(normals, 3));
  geometry.setAttribute('uv', new Float32BufferAttribute(uvs, 2));
  geometry.setAttribute('color', new Float32BufferAttribute(colors, 3));
  geometry.setAttribute('flex', new Float32BufferAttribute(flexes, 1));
  geometry.setAttribute('skinIndex', new Uint16BufferAttribute(skinIndices, 4));
  geometry.setAttribute('skinWeight', new Float32BufferAttribute(skinWeights, 4));
  geometry.setIndex(indices);
  return geometry;
};

const FEATHER = { width: 256, height: 1024 };

/** One picture with all patterns side by side. The tips are at the top. */
const drawPatterns = (draw: (context: CanvasRenderingContext2D, pattern: Pattern) => void) => {
  const { width, height } = FEATHER;
  const canvas = document.createElement('canvas');
  canvas.width = width * PATTERNS;
  canvas.height = height;
  const context = canvas.getContext('2d')!;
  for (const pattern of [0, 1, 2] as const) {
    context.save();
    context.beginPath();
    context.rect(pattern * width, 0, width, height);
    context.clip();
    context.translate(pattern * width, 0);
    draw(context, pattern);
    context.restore();
  }
  const texture = new CanvasTexture(canvas);
  texture.anisotropy = 8;
  return texture;
};

/** A barb runs from the shaft outwards and up to the tip. */
const drawBarb = (context: CanvasRenderingContext2D, side: number, y: number, reach: number) => {
  const middle = FEATHER.width / 2;
  context.beginPath();
  context.moveTo(middle, y + 60);
  context.quadraticCurveTo(middle + side * reach * 0.5, y + 26, middle + side * reach, y - 46);
  context.stroke();
};

const drawColours = () => {
  const { width, height } = FEATHER;
  const texture = drawPatterns((context, pattern) => {
    // Downy grey at the quill, where the next row casts its shadow.
    const shade = context.createLinearGradient(0, height, 0, 0);
    shade.addColorStop(0, pattern === 2 ? '#8d93ab' : '#868ca8');
    shade.addColorStop(0.3, pattern === 2 ? '#d3d6e2' : '#c3c7d7');
    shade.addColorStop(0.62, '#f1f2f8');
    shade.addColorStop(1, '#ffffff');
    context.fillStyle = shade;
    context.fillRect(0, 0, width, height);

    if (pattern === 1) {
      // Bars follow the barbs, so they bend towards the tip on both sides.
      for (const [y, strength] of [[130, 0.62], [330, 0.5], [530, 0.34]] as const) {
        for (const side of [-1, 1]) {
          for (let i = 0; i < 26; i += 1) {
            const wave = Math.sin(i * 2.4 + y + side);
            context.strokeStyle = `rgb(62 54 60 / ${strength * (0.62 + 0.18 * wave) * 100}%)`;
            context.lineWidth = 5;
            drawBarb(context, side, y + i * 2.6 - 34 + wave * 9, 88 + wave * 20);
          }
        }
      }
    }

    for (let y = -90; y < height + 90; y += pattern === 2 ? 9 : 5) {
      for (const side of [-1, 1]) {
        const light = Math.sin(y * 12.9 + side) > 0.1;
        context.strokeStyle = light ? 'rgb(255 255 255 / 34%)' : `rgb(72 78 108 / ${pattern === 2 ? 11 : 17}%)`;
        context.lineWidth = pattern === 2 ? 4 : 1.6;
        drawBarb(context, side, y, 128);
      }
    }
    if (pattern === 2) return;

    // Darker rims separate neighbouring feathers.
    const rim = context.createLinearGradient(0, 0, width, 0);
    rim.addColorStop(0, 'rgb(58 64 98 / 46%)');
    rim.addColorStop(0.16, 'rgb(70 76 110 / 0%)');
    rim.addColorStop(0.84, 'rgb(70 76 110 / 0%)');
    rim.addColorStop(1, 'rgb(58 64 98 / 46%)');
    context.fillStyle = rim;
    context.fillRect(0, 0, width, height);

    context.strokeStyle = '#b9b2ac';
    context.lineWidth = 5;
    context.beginPath();
    context.moveTo(width / 2, height);
    context.lineTo(width / 2, 30);
    context.stroke();
    context.strokeStyle = 'rgb(255 252 244 / 85%)';
    context.lineWidth = 2;
    context.stroke();
  });
  texture.colorSpace = SRGBColorSpace;
  return texture;
};

/** White is opaque, black is transparent: barbs part at the edges, and down is only loose barbs. */
const drawShapes = () =>
  drawPatterns((context, pattern) => {
    const { width, height } = FEATHER;
    context.fillStyle = pattern === 2 ? '#000' : '#fff';
    context.fillRect(0, 0, width, height);
    if (pattern === 2) {
      context.fillStyle = '#fff';
      context.fillRect(width * 0.24, height * 0.09, width * 0.52, height);
      context.strokeStyle = '#fff';
      for (let y = -30; y < height + 90; y += 9) {
        for (const side of [-1, 1]) {
          context.lineWidth = 5 + 2 * jitter(y + side * 3);
          drawBarb(context, side, y + 5 * jitter(y * 0.7 + side), 108 + 20 * jitter(y * 1.3 + side));
        }
      }
      return;
    }
    context.strokeStyle = '#000';
    context.lineCap = 'round';
    for (let y = -20; y < height; y += 34) {
      for (const side of [-1, 1]) {
        const at = y + 30 * jitter(y + side * 7);
        const depth = 16 + 15 * jitter(y * 1.7 + side);
        context.lineWidth = 3 + 2 * jitter(y * 2.3 + side);
        context.beginPath();
        context.moveTo(width / 2 + side * (width / 2 - depth), at + depth * 0.9);
        context.lineTo(width / 2 + side * (width / 2 + 6), at - 14);
        context.stroke();
      }
    }
  });

/** Shrinks the tube wings of the model to arms that disappear under the coverts. */
const slimArms = (body: SkinnedMesh) => {
  const position = body.geometry.getAttribute('position');
  const skinIndex = body.geometry.getAttribute('skinIndex');
  const skinWeight = body.geometry.getAttribute('skinWeight');
  const wingBones = new Set(
    body.skeleton.bones.flatMap((bone, i) => (/^Bone00[789][LR]_/.test(bone.name) ? [i] : [])),
  );
  for (let i = 0; i < position.count; i += 1) {
    let share = 0;
    for (let j = 0; j < 4; j += 1) if (wingBones.has(skinIndex.getComponent(i, j))) share += skinWeight.getComponent(i, j);
    const x = Math.abs(position.getX(i));
    const slim = share * MathUtils.smoothstep(x, 1.4, 3.2);
    if (slim === 0) continue;
    const target = armPoint(Math.min(x, 10));
    position.setX(i, Math.sign(position.getX(i)) * MathUtils.lerp(x, Math.min(x, 9.4), slim));
    position.setY(i, MathUtils.lerp(position.getY(i), target.y + (position.getY(i) - target.y) * 0.2, slim));
    position.setZ(i, MathUtils.lerp(position.getZ(i), target.z + (position.getZ(i) - target.z) * 0.35, slim));
  }
  body.geometry.computeVertexNormals();
};

/** Even light makes the white feathers look flat, so one side of the owl is shaded. */
const SHAPED_LIGHT = /* glsl */ `#include <lights_fragment_end>
  float lit = mix(0.54, 1.0, smoothstep(-0.35, 0.8, dot(normal, normalize(vec3(-0.65, 0.5, 0.57)))));
  reflectedLight.directDiffuse *= lit;
  reflectedLight.indirectDiffuse *= lit;`;

export function createPlumage(body: SkinnedMesh) {
  const boneIndex = (name: string) => {
    const index = body.skeleton.bones.findIndex((bone) => bone.name === name);
    if (index < 0) throw new Error(`The owl model lacks the bone ${name}.`);
    return index;
  };
  const geometry = buildGeometry([...createWing(1, boneIndex), ...createWing(-1, boneIndex), ...createTail(boneIndex), ...createDown(body, boneIndex)]);

  const bend = { value: 0 };
  const shapes = drawShapes();
  const material = new MeshStandardMaterial({
    map: drawColours(),
    alphaMap: shapes,
    alphaTest: 0.5,
    alphaToCoverage: true,
    // Soft edges must not leave holes in the opacity of the canvas, they would sparkle.
    blending: CustomBlending,
    blendSrc: OneFactor,
    blendDst: ZeroFactor,
    blendSrcAlpha: OneFactor,
    blendDstAlpha: OneFactor,
    vertexColors: true,
    roughness: 0.9,
    side: DoubleSide,
  });
  material.onBeforeCompile = (shader) => {
    shader.uniforms.bend = bend;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float flex;\nuniform float bend;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed.z += flex * bend;');
    // The moon shines through a spread wing.
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <lights_fragment_end>',
      `${SHAPED_LIGHT}
      reflectedLight.directDiffuse += 0.2 * saturate(-dot(normal, directionalLights[0].direction)) * directionalLights[0].color * BRDF_Lambert(material.diffuseColor);`,
    )
      // From afar the gaps between the barbs are smaller than a pixel, and the owl would dissolve.
      .replace('#include <alphamap_fragment>', '#include <alphamap_fragment>\ndiffuseColor.a = mix(diffuseColor.a, 1.0, smoothstep(0.03, 0.1, fwidth(vAlphaMapUv.y)));');
  };

  const skin = body.material as MeshStandardMaterial;
  skin.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <lights_fragment_end>', SHAPED_LIGHT)
      // Hides painted strokes on the forehead that look like cartoon eyebrows.
      .replace('#include <map_fragment>', '#include <map_fragment>\ndiffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.6), smoothstep(0.9, 0.93, vMapUv.y) * smoothstep(0.57, 0.6, vMapUv.x));');
  };

  slimArms(body);
  const plumage = new SkinnedMesh(geometry, material);
  plumage.bind(body.skeleton, body.bindMatrix);
  body.parent?.add(plumage);

  return {
    shapes,
    /** @param pressure air under the feathers: positive on the downstroke bends the tips up */
    setPressure(pressure: number) {
      bend.value = pressure;
    },
  };
}
