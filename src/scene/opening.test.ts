import { describe, expect, it } from 'vitest';
import { OPENING_SECONDS, openingPose } from './opening';

const moments = Array.from({ length: 95 }, (_, i) => openingPose((i / 94) * OPENING_SECONDS));

describe('openingPose', () => {
  it('starts with a closed letter and ends with an open sheet', () => {
    expect(Object.values(openingPose(0)).every((value) => value === 0)).toBe(true);
    const { travel, flap, slide, sink, settle, unfold } = openingPose(OPENING_SECONDS);
    expect([travel, flap, slide, sink, settle, unfold]).toEqual([1, 1, 1, 1, 1, 1]);
  });

  it('keeps the order: seal, flap, sheet, unfolding', () => {
    for (const { broken, flap, slide, unfold } of moments) {
      if (flap > 0) expect(broken).toBeGreaterThan(0);
      if (slide > 0) expect(flap).toBeGreaterThan(0.8);
      if (unfold > 0) expect(slide).toBe(1);
    }
  });
});
