import { Line3, Triangle, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import castle from '../../public/models/castle.glb?url&inline';
import { CEREMONY } from './finale';
import { HALL, owlAt, passageAt } from './passage';

const file = Uint8Array.from(atob(castle.split(',')[1]!), (letter) => letter.charCodeAt(0));
const view = new DataView(file.buffer);
// GLB layout: 12-byte header, then the JSON chunk (length, type, data), then the binary chunk (length, type, data).
const head = view.getUint32(12, true);
const { accessors, bufferViews, meshes, nodes } = JSON.parse(new TextDecoder().decode(file.subarray(20, 20 + head)));
interface Part {
  name: string;
  primitives: [{ attributes: { _PLACE: number }; indices?: number }];
}
const start = ({ bufferView, byteOffset = 0 }: { bufferView: number; byteOffset?: number }) => 28 + head + (bufferViews[bufferView].byteOffset ?? 0) + byteOffset;
/** Its corners in the scene, and a fourth number about each: for trees their height in millimetres. */
const cornersOf = ({ name, primitives }: Part) => {
  const accessor = accessors[primitives[0].attributes._PLACE];
  const { scale, translation } = nodes.find((node: { name: string }) => node.name === name);
  return Array.from({ length: accessor.count }, (_, i) => {
    const at = (axis: number) => view.getInt16(start(accessor) + i * bufferViews[accessor.bufferView].byteStride + axis * 2, true);
    return { place: new Vector3(...[0, 1, 2].map((axis) => at(axis) * scale[axis] + translation[axis])), about: at(3) };
  });
};
const indicesOf = ({ primitives }: Part) => {
  const accessor = accessors[primitives[0].indices!];
  const wide = accessor.componentType === 5125;
  return Array.from({ length: accessor.count }, (_, i) => (wide ? view.getUint32(start(accessor) + i * 4, true) : view.getUint16(start(accessor) + i * 2, true)));
};
const parts: Part[] = meshes;
const walls = parts.filter(({ primitives }) => primitives[0].indices !== undefined);

/** Everything solid along the flight, each triangle with a sphere around it: most are too far away to need the exact distance. */
const solid = walls
  .flatMap((part) => {
    const corners = cornersOf(part);
    const indices = indicesOf(part);
    return Array.from({ length: indices.length / 3 }, (_, i) => {
      const triangle = new Triangle(...([0, 1, 2].map((k) => corners[indices[i * 3 + k]!]!.place) as [Vector3, Vector3, Vector3]));
      const middle = triangle.getMidpoint(new Vector3());
      return { triangle, middle, reach: Math.max(middle.distanceTo(triangle.a), middle.distanceTo(triangle.b), middle.distanceTo(triangle.c)) };
    });
  })
  .filter(({ middle }) => Math.abs(middle.x - HALL.x) < 70);
const trees = cornersOf(parts.find(({ name }) => name === 'trees')!).map(({ place, about }) => ({ stem: new Line3(place, place.clone().setY(place.y + about / 1000)), tall: about / 1000 }));
const nearest = new Vector3();
/** Metres from a place to the nearest stone, rock or tree, up to twenty. */
const room = (place: Vector3) => {
  const stone = solid.reduce((least, { triangle, middle, reach }) => (middle.distanceTo(place) - reach > least ? least : Math.min(least, triangle.closestPointToPoint(place, nearest).distanceTo(place))), 20);
  return trees.reduce((least, { stem, tall }) => Math.min(least, stem.closestPointToPoint(place, true, nearest).distanceTo(place) - 0.25 * tall), stone);
};

describe('model of the castle', () => {
  it('is light enough for a phone', () => {
    expect(file.length).toBeLessThanOrEqual(5_000_000);
    expect(walls.reduce((sum, { primitives }) => sum + accessors[primitives[0].indices!].count / 3, 0)).toBeLessThanOrEqual(90_000);
  });

  it('leaves room around us and around the owl, between the spires and all the way to the doors', () => {
    const takes = CEREMONY.arrive - CEREMONY.flight;
    let [ours, owls] = [20, 20];
    // Every fiftieth of a second: at full speed that is less than a metre.
    for (let t = 0; passageAt(t).toDoors > 1.5; t += 0.02 / takes) {
      ours = Math.min(ours, room(passageAt(t).position));
      owls = Math.min(owls, room(owlAt(t).position));
    }
    expect(ours).toBeGreaterThan(2);
    expect(owls).toBeGreaterThan(1.8);
    // We do pass close: that is what makes the towers tall.
    expect(ours).toBeLessThan(4);
    // It takes seconds on a busy machine.
  }, 30_000);
});
