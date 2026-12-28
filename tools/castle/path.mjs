// Writes the camera path for light.py: node path.mjs PATH.json
// The view must match src/scene/award.ts, on a slim phone and on a desktop.
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';

const root = fileURLToPath(new URL('../..', import.meta.url));
const server = await createServer({ root, configFile: false, server: { middlewareMode: true }, appType: 'custom', logLevel: 'error' });
const { passageAt } = await server.ssrLoadModule('/src/scene/passage.ts');
const { CEREMONY } = await server.ssrLoadModule('/src/scene/finale.ts');
const { PerspectiveCamera, MathUtils } = await server.ssrLoadModule('three');

const takes = CEREMONY.arrive - CEREMONY.flight;
const moments = [];
for (let s = 0; s <= 24; s += 0.05) {
  const way = passageAt(s / takes);
  const moment = { s: +s.toFixed(3), toDoors: way.toDoors };
  for (const [name, aspect] of [['tall', 393 / 793], ['wide', 1.6]]) {
    const fov = Math.min(60, 2 * MathUtils.radToDeg(Math.atan(Math.tan(MathUtils.degToRad(35)) / aspect)));
    const camera = new PerspectiveCamera(fov, aspect, 0.5, 2600);
    camera.position.copy(way.position);
    camera.lookAt(way.target);
    camera.rotateX(-MathUtils.degToRad((60 - fov) * 0.35) * MathUtils.smoothstep(way.toDoors, 19, 45) * (1 - MathUtils.smoothstep(way.toDoors, 85, 130)));
    camera.rotateZ(way.roll);
    camera.updateMatrixWorld();
    moment[name] = { fov, matrix: camera.matrixWorld.toArray() };
  }
  moments.push(moment);
}
await server.close();
writeFileSync(process.argv[2], JSON.stringify(moments));
console.log(moments.length, 'moments, through the doors after', moments.find(({ toDoors }) => toDoors < 0)?.s, 's');
