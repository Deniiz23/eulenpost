import { LinearFilter, LinearMipmapLinearFilter, Mesh, NoColorSpace, OrthographicCamera, PlaneGeometry, RedFormat, RGFormat, ShaderMaterial, type Texture, type WebGLRenderer, WebGLRenderTarget } from 'three';

/*
 * Unpacked, a picture takes four bytes per pixel. Together, those of the hall take 150 MB of GPU memory.
 * The files themselves keep colour at half the size of brightness. Doing the same here brings them down to 60 MB.
 */

/** Reads the pictures back, as linear light. */
export const UNPACK = /* glsl */ `
  vec3 unpacked(sampler2D bright, sampler2D tint, vec2 at) {
    float light = texture2D(bright, at).r;
    vec2 off = texture2D(tint, at).rg - 128.0 / 255.0;
    vec3 color = light + vec3(1.402 * off.y, -0.344136 * off.x - 0.714136 * off.y, 1.772 * off.x);
    return sRGBTransferEOTF(vec4(max(color, 0.0), 1.0)).rgb;
  }
  vec3 unpacked(sampler2D two, vec2 at) { return sRGBTransferEOTF(vec4(texture2D(two, at).rg, 0.0, 1.0)).rgb; }`;

const BRIGHT = 'dot(color, vec3(0.299, 0.587, 0.114))';
/** What a texel keeps, how many channels that takes, and by how much the picture shrinks. */
const KINDS = {
  bright: { keeps: `vec4(${BRIGHT}, 0.0, 0.0, 1.0)`, format: RedFormat, shrinks: 1 },
  tint: { keeps: `vec4((color.b - ${BRIGHT}) / 1.772 + 128.0 / 255.0, (color.r - ${BRIGHT}) / 1.402 + 128.0 / 255.0, 0.0, 1.0)`, format: RGFormat, shrinks: 2 },
  two: { keeps: 'vec4(color.rg, 0.0, 1.0)', format: RGFormat, shrinks: 1 },
} as const;

/** Draws a texture on the GPU into a smaller one. The original can be disposed of afterwards. */
export function pack(renderer: WebGLRenderer, picture: Texture, kind: keyof typeof KINDS) {
  const { keeps, format, shrinks } = KINDS[kind];
  const { width, height } = picture.image as ImageBitmap;
  const target = new WebGLRenderTarget(Math.ceil(width / shrinks), Math.ceil(height / shrinks), {
    format,
    depthBuffer: false,
    generateMipmaps: true,
    minFilter: LinearMipmapLinearFilter,
    anisotropy: 8,
  });
  const sheet = new Mesh(
    new PlaneGeometry(2, 2),
    new ShaderMaterial({
      depthTest: false,
      depthWrite: false,
      uniforms: { picture: { value: picture } },
      vertexShader: /* glsl */ `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = vec4(position.xy, 0.0, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D picture;
        varying vec2 vUv;
        void main() {
          vec3 color = texture2D(picture, vUv).rgb;
          gl_FragColor = ${keeps};
        }`,
    }),
  );
  sheet.frustumCulled = false;
  renderer.setRenderTarget(target);
  try {
    renderer.render(sheet, new OrthographicCamera());
  } finally {
    // Even after an error the next frame has to be drawn to the screen.
    renderer.setRenderTarget(null);
    sheet.geometry.dispose();
    sheet.material.dispose();
  }
  return target.texture;
}

/** For a picture that is only here to be packed: its numbers as they are, and no smaller copies. */
export const raw = (picture: Texture) => Object.assign(picture, { colorSpace: NoColorSpace, generateMipmaps: false, minFilter: LinearFilter });
