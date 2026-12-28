import { ACESFilmicToneMapping, Color, PerspectiveCamera, Scene, WebGLRenderer } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { createCup } from '../../src/scene/cup';

/*
 * Draws the picture of the cup that the page shows where there is no 3D.
 * Drawn once on black and once on white. The difference tells how much of each pixel the cup covers.
 */

/** Pixels of the square that is drawn, metres it shows at the cup, and metres to the camera. */
const [SIZE, SPAN, FAR] = [1600, 3.4, 5.4];

const canvas = document.createElement('canvas');
const renderer = new WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(SIZE, SIZE, false);
renderer.toneMapping = ACESFilmicToneMapping;

const cup = createCup(await new GLTFLoader().loadAsync('/models/cup.glb'), renderer, 2);
const scene = new Scene();
scene.add(cup.object);
// The same view as in the hall: from a little above the foot.
const camera = new PerspectiveCamera((2 * Math.atan(SPAN / 2 / FAR) * 180) / Math.PI, 1, 0.1, 50);
camera.position.set(0, 0.25, FAR);
camera.lookAt(0, 1.2, 0);
// Candlelight instead of the colours of a house: the page uses this one picture whoever wins.
const candle = new Color('#ffb347');
cup.setLight(candle, candle, 1);
cup.setHall(1);
cup.update(3);
await renderer.compileAsync(scene, camera);

const gl = renderer.getContext();
const draw = (background: number) => {
  renderer.setClearColor(background, 1);
  renderer.render(scene, camera);
  const pixels = new Uint8Array(SIZE * SIZE * 4);
  gl.readPixels(0, 0, SIZE, SIZE, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
  return pixels;
};
const [black, white] = [draw(0x000000), draw(0xffffff)];

const picture = new ImageData(SIZE, SIZE);
const [rows, columns] = [new Array<number>(SIZE).fill(0), new Array<number>(SIZE).fill(0)];
let flame = SIZE;
for (let y = 0; y < SIZE; y += 1) {
  for (let x = 0; x < SIZE; x += 1) {
    // WebGL counts its rows from below.
    const [from, to] = [((SIZE - 1 - y) * SIZE + x) * 4, (y * SIZE + x) * 4];
    const colour = [0, 1, 2].map((channel) => black[from + channel]! / 255);
    const covered = 1 - [0, 1, 2].reduce((sum, channel) => sum + white[from + channel]! - black[from + channel]!, 0) / 765;
    // Flame and glow only add light and cover nothing, so their brightness counts as cover. The faintest glow is cut off, because it would end visibly at the edge of the picture.
    const glow = Math.max(...colour);
    const alpha = Math.max(covered > 0.5 ? covered : 0, glow * Math.min(Math.max((glow - 0.07) / 0.4, 0), 1));
    colour.forEach((value, channel) => (picture.data[to + channel] = 255 * Math.min(value / alpha, 1)));
    picture.data[to + 3] = 255 * alpha;
    if (covered > 0.9) {
      rows[y]! += 1;
      columns[x]! += 1;
    }
    if (alpha > 0.3 && Math.abs(x - SIZE / 2) < SIZE / 10) flame = Math.min(flame, y);
  }
}

// Crops from wing to wing, and from the tip of the flame to the foot.
const solid = (counts: number[]) => [counts.findIndex((count) => count > 8), counts.findLastIndex((count) => count > 8)] as const;
const [[left, right], [, foot]] = [solid(columns), solid(rows)];
const edge = Math.round((right - left) * 0.02);
const [width, height] = [right - left + 2 * edge, foot - flame + 2 * edge];
const whole = document.createElement('canvas');
whole.width = whole.height = SIZE;
whole.getContext('2d')!.putImageData(picture, 0, 0);
const cut = document.createElement('canvas');
[cut.width, cut.height] = [width, height];
cut.getContext('2d')!.drawImage(whole, edge - left, edge - flame);

const metres = (pixels: number) => ((pixels * SPAN) / SIZE).toFixed(2);
const link = document.createElement('a');
link.href = cut.toDataURL('image/png');
link.download = 'house-cup.png';
link.textContent = `house-cup.png, ${width} × ${height} px. It shows ${metres(height)} m in height, its middle is ${metres(height / 2 - edge)} m above the foot.`;
document.body.append(link, cut);
