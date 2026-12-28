import { Color, type Mesh, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import { DRAGON_TAKES, headAt } from './dragon';
import { BANGS, createFireworks, FIREWORKS_TAKE } from './fireworks';

const all = (kind: string) => BANGS.filter((bang) => bang.kind === kind);
const moments = Array.from({ length: 200 }, (_, i) => (i / 199) * FIREWORKS_TAKE);
/** Where the camera stands in the hall during the award. */
const CAMERA = new Vector3(0, 2.9, -32.6);

describe('what is heard', () => {
  it('comes in order and ends with the show', () => {
    expect(BANGS.map(({ at }) => at)).toEqual(BANGS.map(({ at }) => at).sort((a, b) => a - b));
    expect(BANGS[0]!.at).toBeGreaterThanOrEqual(0);
    expect(BANGS.at(-1)!.at).toBeLessThan(FIREWORKS_TAKE);
  });

  it('ends every rocket in the burst of the same number, as the sounds expect', () => {
    expect(all('rocket')).toHaveLength(all('burst').length);
    all('rocket').forEach(({ at }, i) => {
      expect(all('burst')[i]!.at - at).toBeGreaterThan(0.9);
      expect(all('burst')[i]!.at - at).toBeLessThan(2.5);
    });
  });

  it('never flashes more than three times a second', () => {
    const flashes = [...all('burst'), ...all('finale')].map(({ at }) => at);
    for (const from of flashes) expect(flashes.filter((at) => at >= from && at < from + 1).length).toBeLessThanOrEqual(3);
  });
});

describe('fireworks', () => {
  const works = createFireworks(2);
  works.start([new Color('#ff2a1c')]);

  it('depend on the time alone, whatever was shown before', () => {
    const inOrder = moments.map((at) => works.update(at));
    const backwards = [...moments].reverse().map((at) => works.update(at)).reverse();
    expect(backwards).toEqual(inOrder);
    expect(createFireworks(2).update(7)).toEqual(works.update(7));
  });

  it('light the hall from inside the hall, and only while they burn', () => {
    expect(works.update(-1).light).toBe(0);
    expect(works.update(FIREWORKS_TAKE).light).toBeLessThan(0.01);
    for (const at of moments) {
      const { light, from } = works.update(at);
      expect(light).toBeLessThan(2);
      expect(Math.abs(from.x)).toBeLessThan(7);
      expect(from.y).toBeGreaterThan(-6);
      expect(from.y).toBeLessThan(11);
      expect(from.z).toBeGreaterThan(-48);
      expect(from.z).toBeLessThan(CAMERA.z);
    }
  });

  it('have burnt out when they end', () => {
    works.object.traverse((part) => {
      const course = (part as Mesh).geometry?.getAttribute('course');
      for (let i = 0; i < (course?.count ?? 0); i += 1) expect(course!.getX(i) + course!.getY(i)).toBeLessThan(FIREWORKS_TAKE + 0.01);
    });
  });
});

describe('the dragon', () => {
  const flight = Array.from({ length: 100 }, (_, i) => headAt((i / 99) * DRAGON_TAKES));

  it('stays inside the hall and in front of the camera', () => {
    for (const { x, y, z } of flight) {
      expect(Math.abs(x)).toBeLessThan(4);
      expect(y).toBeLessThan(8);
      expect(z).toBeGreaterThan(-47);
      expect(z).toBeLessThan(CAMERA.z);
    }
  });

  it('rises behind the cup and ends right in front of the viewer', () => {
    expect(headAt(0).y).toBeLessThan(0);
    expect(headAt(0).z).toBeLessThan(-40);
    expect(headAt(DRAGON_TAKES).distanceTo(CAMERA)).toBeLessThan(1.2);
  });
});
