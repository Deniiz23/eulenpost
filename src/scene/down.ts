import { Color, MathUtils, type MeshStandardMaterial, type SkinnedMesh, SRGBColorSpace, Vector3 } from 'three';
import type { Feather } from './feathers';

/*
 * Small feathers for head, breast and legs. They take their colour from the
 * painted texture below. Bind pose: the face looks along -y, +z is up.
 */

const EYE = new Vector3(0.67, -4.32, 4.02);
const EYE_RING = 0.64;
const BEAK = { centre: new Vector3(0, -5.12, 3.32), size: new Vector3(0.36, 0.55, 0.58) };
const BEAK_ROOT = new Vector3(0, -4.9, 3.75);
const FACE = new Color('#d9dbe3');
const TAILWARDS = new Vector3(0, 1, 0);
/** Snowy owls wear feathers down to their claws. */
const DOWNWARDS = new Vector3(0, 0.35, -1);
const ANKLE = new Vector3(0, -0.65, -1.9);

const randomFrom = (seed: number) => () => {
  seed = (seed * 16807) % 2147483647;
  return seed / 2147483647;
};

const readPicture = (image: CanvasImageSource & { width: number; height: number }) => {
  const canvas = document.createElement('canvas');
  // Small on purpose: one pixel is the average below one feather.
  canvas.width = canvas.height = 256;
  const context = canvas.getContext('2d', { willReadFrequently: true })!;
  context.drawImage(image, 0, 0, 256, 256);
  const { data } = context.getImageData(0, 0, 256, 256);
  return (u: number, v: number) => {
    const at = (MathUtils.clamp(Math.floor(v * 256), 0, 255) * 256 + MathUtils.clamp(Math.floor(u * 256), 0, 255)) * 4;
    return new Color().setRGB(data[at]! / 255, data[at + 1]! / 255, data[at + 2]! / 255, SRGBColorSpace);
  };
};

export function createDown(body: SkinnedMesh, boneIndex: (name: string) => number): Feather[] {
  const { geometry } = body;
  const position = geometry.getAttribute('position');
  const uv = geometry.getAttribute('uv');
  const skinIndex = geometry.getAttribute('skinIndex');
  const skinWeight = geometry.getAttribute('skinWeight');
  const corners = geometry.getIndex()!;
  const paint = readPicture((body.material as MeshStandardMaterial).map!.image as ImageBitmap);
  const head = boneIndex('Bone002_Armature');
  const trunk = ['Bone_Armature', 'Bone001_Armature', 'Bone003_Armature'].map(boneIndex);
  const legs = new Set(body.skeleton.bones.flatMap(({ name }, i) => (/^Bone0(0[456]|1\d)/.test(name) ? [i] : [])));
  const random = randomFrom(20261224);

  const bonesOf = (vertex: number) =>
    [0, 1, 2, 3]
      .map((j): [number, number] => [skinIndex.getComponent(vertex, j), skinWeight.getComponent(vertex, j)])
      .filter(([, weight]) => weight > 0);

  const feathers: Feather[] = [];
  const taken = new Map<string, Vector3[]>();
  const CELL = 0.4;
  /** Keeps an even distance between the feathers. */
  const isFree = (point: Vector3, gap: number) => {
    const [x, y, z] = [point.x, point.y, point.z].map((value) => Math.floor(value / CELL)) as [number, number, number];
    for (let i = -1; i <= 1; i += 1)
      for (let j = -1; j <= 1; j += 1)
        for (let k = -1; k <= 1; k += 1)
          if (taken.get(`${x + i},${y + j},${z + k}`)?.some((other) => other.distanceTo(point) < gap)) return false;
    const cell = `${x},${y},${z}`;
    taken.set(cell, [...(taken.get(cell) ?? []), point]);
    return true;
  };

  const [a, b, c] = [new Vector3(), new Vector3(), new Vector3()];
  for (let i = 0; i < corners.count; i += 3) {
    const triangle = [corners.getX(i), corners.getX(i + 1), corners.getX(i + 2)] as const;
    a.fromBufferAttribute(position, triangle[0]);
    b.fromBufferAttribute(position, triangle[1]);
    c.fromBufferAttribute(position, triangle[2]);
    const normal = b.clone().sub(a).cross(c.clone().sub(a));
    const area = normal.length() / 2;
    if (area === 0) continue;
    normal.normalize();
    const bones = bonesOf(triangle[0]);
    const main = bones.reduce((best, bone) => (bone[1] > best[1] ? bone : best))[0];
    const onHead = main === head;
    // The back of the trunk is never in view.
    if (!onHead && !legs.has(main) && (!trunk.includes(main) || normal.z > 0.55)) continue;

    const onLeg = legs.has(main);
    for (let tries = Math.ceil(area * (onHead ? 420 : onLeg ? 900 : 190)); tries > 0; tries -= 1) {
      let s = random();
      let t = random();
      if (s + t > 1) [s, t] = [1 - s, 1 - t];
      const point = a.clone().multiplyScalar(1 - s - t).addScaledVector(b, s).addScaledVector(c, t);
      const eye = EYE.clone().setX(Math.sign(point.x) * EYE.x);
      const toEye = point.distanceTo(eye);
      const toBeak = point.clone().sub(BEAK.centre).divide(BEAK.size).length();
      if (toEye < EYE_RING || toBeak < 1) continue;
      // The claws stick out of the toes.
      const onFoot = onLeg && point.z < -1.9;
      if (onFoot && (point.y < -1.85 || point.y > 0.3)) continue;

      // Short in the face, longer towards the back of the head.
      const fromFace = onHead ? MathUtils.smoothstep(point.distanceTo(BEAK_ROOT), 0.4, 2.6) : 1;
      const bristle = onHead && toBeak < 1.45;
      const length = bristle ? 0.36 : onHead ? MathUtils.lerp(0.24, 0.5, fromFace) : onFoot ? 0.24 : onLeg ? 0.44 : 0.62 + 0.3 * MathUtils.smoothstep(point.z, 1, 3);
      if (!isFree(point, bristle ? 0.08 : length * (onHead ? 0.28 : 0.25))) continue;

      const direction = onHead ? point.clone().sub(BEAK_ROOT).normalize().addScaledVector(TAILWARDS, 0.7 * fromFace) : onFoot ? point.clone().sub(ANKLE).setX(0) : TAILWARDS.clone().lerp(DOWNWARDS, onLeg ? 1 - MathUtils.smoothstep(point.z, -1.4, -0.7) : 0);
      // Around the eyes the feathers stand like rays and form the facial disc.
      direction.lerp(point.clone().sub(eye).normalize(), onHead ? 0.85 * (1 - MathUtils.smoothstep(toEye, 0.7, 1.15)) : 0);
      direction.x += (random() - 0.5) * 0.4;
      direction.z += (random() - 0.5) * 0.4;
      direction.addScaledVector(normal, -direction.dot(normal)).normalize().addScaledVector(normal, bristle ? 0.26 : onHead ? 0.11 : 0.2).normalize();

      // Belly and legs turn away from the sky, and the head shades the breast.
      const depth = onHead ? 0 : Math.max(MathUtils.smoothstep(-normal.z, 0.1, 1), 0.7 * MathUtils.smoothstep(-point.y, 1.6, 3));
      const mixUv = (axis: 0 | 1) => {
        const [first, second, third] = triangle.map((vertex) => uv.getComponent(vertex, axis)) as [number, number, number];
        return first * (1 - s - t) + second * s + third * t;
      };
      feathers.push({
        root: point.addScaledVector(normal, -0.015),
        direction,
        normal: normal.clone().addScaledVector(direction, -normal.dot(direction)).normalize(),
        length: length * (0.88 + random() * 0.26),
        width: bristle ? 0.08 : length * 0.54,
        bones,
        flex: 0,
        pattern: 2,
        steps: [3, 2],
        tint: paint(mixUv(0), mixUv(1))
          .lerp(FACE, onHead ? 1 - MathUtils.smoothstep(fromFace, 0.45, 0.8) : 0)
          .multiplyScalar((1.22 + random() * 0.28) * (1 - 0.26 * depth)),
      });
    }
  }
  return feathers;
}
