import { describe, expect, it } from 'vitest';
import hall from '../../public/models/hall.glb?url&inline';
import { HALL, passageAt } from './passage';

const file = Uint8Array.from(atob(hall.split(',')[1]!), (letter) => letter.charCodeAt(0));
// GLB layout: 12-byte header, then the JSON chunk (length, type, data), then the binary chunk (length, type, data).
const head = new DataView(file.buffer).getUint32(12, true);
const { accessors, bufferViews, meshes } = JSON.parse(new TextDecoder().decode(file.subarray(20, 20 + head)));
type Part = { attributes: Record<string, number>; indices: number };
const parts: Record<string, Part> = Object.fromEntries(meshes.map(({ name, primitives }: { name: string; primitives: [Part] }) => [name, primitives[0]]));
const triples = (accessor: number) => {
  const from = 28 + head + bufferViews[accessors[accessor].bufferView].byteOffset;
  const numbers = new Float32Array(file.buffer.slice(from, from + accessors[accessor].count * 12));
  return Array.from({ length: accessors[accessor].count }, (_, i) => [...numbers.subarray(i * 3, i * 3 + 3)] as [number, number, number]);
};

describe('model of the hall', () => {
  it('is light enough for a phone', () => {
    expect(file.length).toBeLessThanOrEqual(4_500_000);
    const corners = Object.values(parts).filter(({ indices }) => indices !== undefined).map(({ indices }) => accessors[indices].count);
    expect(corners.reduce((sum: number, count: number) => sum + count / 3, 0)).toBeLessThanOrEqual(150_000);
  });

  it('keeps heading and cup free of candles in the last view', () => {
    const places = triples(parts.candles!.attributes.POSITION!);
    expect(places.length).toBeGreaterThan(500);
    // Where we stand in the end, on a phone and before a wide screen.
    for (const eye of [-31, -28.8]) {
      const seen = places.filter(([, , z]) => z < eye).map(([x, y, z]) => ({ z, across: Math.abs(x) / (eye - z), up: (y - 1.75) / (eye - z) }));
      expect(seen.filter(({ across, up }) => across < 0.2 && up > 0.29 && up < 0.55)).toEqual([]);
      expect(seen.filter(({ z, across, up }) => z > -38.5 && across < 0.2 && up > -0.05)).toEqual([]);
    }
  });

  it('leaves our way to the cup free of candles', () => {
    const places = triples(parts.candles!.attributes.POSITION!);
    for (let t = 0; t <= 1; t += 1 / 3000) {
      const { position, toDoors } = passageAt(t);
      if (toDoors > 0) continue;
      const eye = position.sub(HALL);
      // A candle hangs half a metre below its flame.
      expect(Math.min(...places.map(([x, y, z]) => Math.hypot(x - eye.x, z - eye.z, Math.max(y - 0.5 - eye.y, eye.y - y, 0))))).toBeGreaterThan(0.7);
    }
  });
});
