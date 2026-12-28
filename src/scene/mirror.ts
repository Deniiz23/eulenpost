import { HalfFloatType, LinearMipmapLinearFilter, Mesh, type Object3D, PerspectiveCamera, PlaneGeometry, ShaderMaterial, Vector3, Vector4, type WebGLRenderer, WebGLRenderTarget } from 'three';

/** Things on this layer show in still water. */
export const MIRRORED = 2;

/** Pixels of the mirror image, and rows of them that are smeared into one: on water every light is a long streak. */
const [WIDTH, HEIGHT, ROWS] = [640, 256, 8];
/** Units from the eye below the water between which it sees something. */
const [NEAREST, FARTHEST] = [1, 3000];

/** What a ray from the water meets, its direction given as tangents. */
export const MIRROR = /* glsl */ `
  uniform sampler2D mirror;
  /** The middle of the mirror image, half its width, and its height, all of them as tangents. */
  uniform vec3 mirrorView;
  vec4 mirrored(vec2 view, float blur) {
    vec2 at = vec2((view.x - mirrorView.x) / mirrorView.y * 0.5 + 0.5, view.y / mirrorView.z);
    return texture2D(mirror, at, blur) * step(at.y, 1.0);
  }`;

/** A mirror image in level water: the world as somebody below the surface would see it, as far down as we are above. */
export function createMirror(renderer: WebGLRenderer) {
  const sharp = new WebGLRenderTarget(WIDTH, HEIGHT, { type: HalfFloatType });
  const smeared = new WebGLRenderTarget(WIDTH, HEIGHT / ROWS, { type: HalfFloatType, depthBuffer: false, generateMipmaps: true, minFilter: LinearMipmapLinearFilter });
  const eye = new PerspectiveCamera();
  eye.layers.set(MIRRORED);
  const smear = new Mesh(
    new PlaneGeometry(2, 2),
    new ShaderMaterial({
      depthTest: false,
      depthWrite: false,
      uniforms: { sharp: { value: sharp.texture } },
      vertexShader: /* glsl */ `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = vec4(position.xy, 0.0, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D sharp;
        varying vec2 vUv;
        void main() {
          vec4 sum = vec4(0.0);
          for (float row = ${(1 - ROWS / 2).toFixed(1)}; row < ${(ROWS / 2).toFixed(1)}; row += 2.0) {
            vec4 light = texture2D(sharp, vUv + vec2(0.0, row / ${HEIGHT.toFixed(1)}));
            // A window is brighter than white can be on the screen.
            light.rgb *= 1.0 + 3.0 * smoothstep(0.3, 0.8, light.r);
            sum += light;
          }
          gl_FragColor = sum / ${(ROWS / 2).toFixed(1)};
        }`,
    }),
  );
  smear.frustumCulled = false;
  smear.layers.enable(MIRRORED);
  const gaze = new Vector3();
  const uniforms = { mirror: { value: smeared.texture }, mirrorView: { value: new Vector3(0, 1, 1) } };

  const paint = (thing: Object3D, target: WebGLRenderTarget) => {
    const solid = renderer.getClearAlpha();
    renderer.setClearAlpha(0);
    renderer.setRenderTarget(target);
    try {
      renderer.render(thing, eye);
    } finally {
      // Even after an error the next frame has to be drawn to the screen.
      renderer.setRenderTarget(null);
      renderer.setClearAlpha(solid);
    }
  };

  return {
    /** For shaders with `MIRROR`. */
    uniforms,
    /**
     * @param world what is mirrored, if it is on the layer `MIRRORED`
     * @param level the height of the water
     * @param top how far up the mirror image reaches, as a tangent
     */
    draw(world: Object3D, camera: PerspectiveCamera, level: number, top: number) {
      camera.getWorldDirection(gaze);
      const [middle, half] = [gaze.x / Math.max(-gaze.z, 0.1), Math.tan((camera.fov * Math.PI) / 360) * camera.aspect * 1.2 + 0.06];
      uniforms.mirrorView.value.set(middle, half, top);
      eye.position.set(camera.position.x, 2 * level - camera.position.y, camera.position.z);
      const { elements } = eye.projectionMatrix.makePerspective((middle - half) * NEAREST, (middle + half) * NEAREST, top * NEAREST, 0, NEAREST, FARTHEST);
      // The nearest plane it sees is the water itself, so that nothing below shows (Lengyel, Oblique View Frustum).
      const water = new Vector4(0, 1, 0, eye.position.y - level);
      const corner = new Vector4(elements[8]! / elements[0]!, (1 + elements[9]!) / elements[5]!, -1, (1 + elements[10]!) / elements[14]!);
      water.multiplyScalar(2 / water.dot(corner));
      [elements[2], elements[6], elements[10], elements[14]] = [water.x, water.y, water.z + 1, water.w];
      eye.projectionMatrixInverse.copy(eye.projectionMatrix).invert();
      paint(world, sharp);
      paint(smear, smeared);
    },
    /** Draws one thing for the first time, so that the GPU has it ready. */
    warm(thing: Object3D) {
      paint(thing, sharp);
      paint(smear, smeared);
    },
  };
}
