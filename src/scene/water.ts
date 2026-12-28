import { DataTexture, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping } from 'three';

/** Metres. The water lies as far below the camera as in `tools/landscape`. */
export const WATER_LEVEL = -5;
/**
 * On the flight to the hall, units of the scene for a metre of the lake. The model of the castle is built that way
 * (`tools/castle`): seen from the shore everything stays where it was, and the hall has the size against the towers that the flight needs.
 */
export const WORLD = 0.5;

const TEXELS = 256;
/** Waves from one edge of the picture to the other. */
const CELLS = 32;

/**
 * Four fields of smooth noise that repeat without a seam. They are a texture because the GPU then
 * averages everything smaller than a pixel. Calculated in the shader, the far lake would flicker.
 */
export function createRipples() {
  const fields = Array.from({ length: 4 }, () => Float32Array.from({ length: CELLS * CELLS }, Math.random));
  const at = (field: Float32Array, x: number, y: number) => field[(y % CELLS) * CELLS + (x % CELLS)]!;
  const ease = (t: number) => t * t * (3 - 2 * t);
  const data = new Uint8Array(TEXELS * TEXELS * 4);
  for (let i = 0; i < TEXELS * TEXELS; i += 1) {
    const [x, y] = [((i % TEXELS) / TEXELS) * CELLS, (Math.floor(i / TEXELS) / TEXELS) * CELLS];
    const [column, row] = [Math.floor(x), Math.floor(y)];
    const [right, down] = [ease(x - column), ease(y - row)];
    fields.forEach((field, channel) => {
      const above = at(field, column, row) * (1 - right) + at(field, column + 1, row) * right;
      const below = at(field, column, row + 1) * (1 - right) + at(field, column + 1, row + 1) * right;
      data[i * 4 + channel] = 255 * (above * (1 - down) + below * down);
    });
  }
  const ripples = new DataTexture(data, TEXELS, TEXELS);
  ripples.wrapS = ripples.wrapT = RepeatWrapping;
  ripples.magFilter = LinearFilter;
  ripples.minFilter = LinearMipmapLinearFilter;
  ripples.generateMipmaps = true;
  // The lake is seen at a flat angle.
  ripples.anisotropy = 8;
  ripples.needsUpdate = true;
  return ripples;
}

/** One surface for the lake and for everything that is mirrored next to a boat. Needs `time` and `ripples`. */
export const WATER = /* glsl */ `
  uniform sampler2D ripples;
  const float EYE = ${(-WATER_LEVEL).toFixed(1)};

  /**
   * Slope of the waves at a place on the lake, metres to the side and away from the viewer.
   * z: the waves that are too small to be seen from here. They blur what is mirrored.
   */
  vec3 waves(vec2 place) {
    float pixel = fwidth(place.y);
    vec3 sum = vec3(0.0);
    float size = 5.0, steep = 0.030;
    for (int i = 0; i < 4; i++) {
      vec2 p = place / size * vec2(0.42, 1.0);
      vec2 wind = vec2(0.16 - 0.12 * float(i), 0.34) * time / sqrt(size);
      vec2 wave = texture2D(ripples, (p + wind) / ${CELLS.toFixed(1)}).rg + texture2D(ripples, (p * 1.7 - wind * 0.6) / ${CELLS.toFixed(1)}).ba - 1.0;
      float seen = smoothstep(0.55, 0.1, pixel / size);
      sum.xy += wave * steep * seen;
      sum.z += steep * steep * (1.0 - seen * seen) * 0.2;
      size *= 0.37;
      steep *= 1.18;
    }
    return vec3(sum.xy, sqrt(sum.z + 0.00016));
  }`;
