import { MathUtils } from 'three';

/** Seconds from the tap until the parchment lies open. */
export const OPENING_SECONDS = 4.7;
export const SEAL_BREAKS = 1.45;
export const SHEET_APPEARS = 2.6;

export interface OpeningPose {
  /** From the beak to its place in front of the viewer. */
  travel: number;
  /** The seal gives way before it breaks. */
  tremble: number;
  /** Seconds since the seal broke, 0 while it is whole. */
  broken: number;
  /** The flap swings up. */
  flap: number;
  /** The folded sheet slides out of the envelope. */
  slide: number;
  /** The envelope sinks out of the picture. */
  sink: number;
  /** The sheet takes its final place and size. */
  settle: number;
  unfold: number;
}

/** All movements of the opening letter, each from 0 to 1. */
export function openingPose(seconds: number): OpeningPose {
  const part = (from: number, to: number) => MathUtils.smootherstep(seconds, from, to);
  return {
    travel: part(0, 1.15),
    tremble: MathUtils.smoothstep(seconds, 1.1, SEAL_BREAKS) * (seconds < SEAL_BREAKS ? 1 : 0),
    broken: Math.max(0, seconds - SEAL_BREAKS),
    flap: part(1.95, 2.75),
    slide: part(SHEET_APPEARS, 3.45),
    sink: part(3.2, 4.1),
    settle: part(3.3, 4.25),
    unfold: part(3.6, 4.6),
  };
}
