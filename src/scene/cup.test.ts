import { describe, expect, it } from 'vitest';
import cup from '../../public/models/cup.glb?url&inline';

const file = Uint8Array.from(atob(cup.split(',')[1]!), (letter) => letter.charCodeAt(0));
// GLB layout: 12-byte header, then the JSON chunk (length, type, data).
const { accessors, meshes, nodes } = JSON.parse(new TextDecoder().decode(file.subarray(20, 20 + new DataView(file.buffer).getUint32(12, true))));
const parts = nodes
  .filter(({ mesh }: { mesh?: number }) => mesh !== undefined)
  .flatMap((node: { mesh: number }) => meshes[node.mesh].primitives.map((part: { attributes: { POSITION: number }; indices: number }) => ({ node, places: accessors[part.attributes.POSITION], corners: accessors[part.indices].count })));

describe('model of the cup', () => {
  it('is light enough for a phone', () => {
    expect(file.length).toBeLessThanOrEqual(700_000);
    expect(parts.reduce((sum: number, { corners }: { corners: number }) => sum + corners / 3, 0)).toBeLessThanOrEqual(60_000);
  });

  it('stands on its origin and is 1.7 high', () => {
    const height = (side: 'min' | 'max') => parts.map(({ node, places }: { node: { scale: number[]; translation: number[] }; places: { min: number[]; max: number[] } }) => (places[side][1]! / 32767) * node.scale[1]! + node.translation[1]!);
    expect(Math.min(...height('min'))).toBeCloseTo(0, 3);
    expect(Math.max(...height('max'))).toBeCloseTo(1.7, 3);
  });
});
