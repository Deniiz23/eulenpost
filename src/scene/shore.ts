import { Mesh, PlaneGeometry, ShaderMaterial } from 'three';

/**
 * The lake sinks into the colour of the page. For an iPhone that leaves a strip below the app on the
 * home screen, which the page can only colour: https://webkit.org/b/313800
 */
export function createShore() {
  const shore = new Mesh(
    new PlaneGeometry(2, 2),
    new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      // Fixed to the screen and behind everything solid, so the owl stays bright.
      vertexShader: /* glsl */ `
        varying float vHeight;
        void main() {
          vHeight = uv.y;
          gl_Position = vec4(position.xy, 0.9999, 1.0);
        }`,
      // Display colours: --night from the stylesheet.
      fragmentShader: /* glsl */ `
        varying float vHeight;
        void main() {
          gl_FragColor = vec4(vec3(7.0, 11.0, 28.0) / 255.0, smoothstep(0.17, 0.0, vHeight));
        }`,
    }),
  );
  shore.frustumCulled = false;
  // In front of the boats, behind the letter.
  shore.renderOrder = 6.5;
  return shore;
}
