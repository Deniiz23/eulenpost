import {
  BackSide,
  DoubleSide,
  Group,
  InstancedMesh,
  type Material,
  MathUtils,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  PlaneGeometry,
  Quaternion,
  Shape,
  ShapeGeometry,
  SRGBColorSpace,
  TetrahedronGeometry,
  type Texture,
  Vector2,
  Vector3,
} from 'three';
import { NOISE } from './noise';
import type { OpeningPose } from './opening';

/** Width in scene units. The pictures come from `tools/letter`, where the envelope is 1 wide. */
export const LETTER_WIDTH = 0.37;
const ASPECT = 704 / 1024;
/** Ragged paper ends a little inside its picture. */
export const UPPER_EDGE = 0.332;
const SEAL_SIZE = 0.31;
const SEAL_HEIGHT = -0.005;
/** The sheet is folded twice, so that a third of it fits the envelope. */
const SHEET = { width: 0.88, height: 1.68, inside: -0.03, pulledOut: 0.62 };
const PANEL = SHEET.height / 3;
const CRUMBS = 26;
/** What remains of the light on the sheet when it burns. The stylesheet darkens the page to the same tone before. */
const DUSK = /* glsl */ `vec3(112.0, 88.0, 78.0) / 255.0`;

export interface LetterTextures {
  back: Texture;
  pocket: Texture;
  pocketNormal: Texture;
  /** Shadow of the closed flap on the pocket. */
  shadow: Texture;
  flap: Texture;
  flapNormal: Texture;
  lining: Texture;
  seal: Texture;
  sealNormal: Texture;
  parchment: Texture;
}

const createPaper = (map: Texture, normalMap: Texture | null = null) =>
  new MeshStandardMaterial({ map, normalMap, roughness: 0.85, alphaTest: 0.5, alphaToCoverage: true });

/** One half of the seal, left or right of a jagged crack. */
const createHalf = (side: 1 | -1, material: Material) => {
  const crack = [0.02, -0.05, 0.035, -0.02, 0.06, 0, 0.045, -0.04, 0.01];
  const shape = new Shape();
  shape.moveTo(side * 0.5, -0.5);
  crack.forEach((x, i) => shape.lineTo(x, i / (crack.length - 1) - 0.5));
  shape.lineTo(side * 0.5, 0.5);
  const geometry = new ShapeGeometry(shape);
  const position = geometry.getAttribute('position');
  const uv = geometry.getAttribute('uv');
  for (let i = 0; i < position.count; i += 1) uv.setXY(i, position.getX(i) + 0.5, position.getY(i) + 0.5);
  geometry.scale(SEAL_SIZE, SEAL_SIZE, 1);
  const half = new Mesh(geometry, material);
  half.renderOrder = 8;
  return half;
};

const createSeal = (map: Texture, normalMap: Texture) => {
  const material = new MeshStandardMaterial({ map, normalMap, roughness: 0.32, transparent: true, depthWrite: false, side: DoubleSide });
  const whole = new Mesh(new PlaneGeometry(SEAL_SIZE, SEAL_SIZE), material);
  // Its soft shadow blends with the paper, after the landscape behind it.
  whole.renderOrder = 8;
  const halves = ([-1, 1] as const).map((side) => ({ side, half: createHalf(side, material) }));
  const crumbs = new InstancedMesh(new TetrahedronGeometry(0.009), new MeshStandardMaterial({ color: '#8d121c', roughness: 0.35 }), CRUMBS);
  crumbs.frustumCulled = false;

  const seal = new Group();
  seal.position.set(0, SEAL_HEIGHT, 0.014);
  seal.add(whole, crumbs, ...halves.map(({ half }) => half));

  const matrix = new Matrix4();
  const place = new Vector3();
  const spin = new Quaternion();
  const axis = new Vector3(0.6, 0.5, 0.62).normalize();
  const size = new Vector3();

  return {
    object: seal,
    set({ tremble, broken }: OpeningPose) {
      const whole_ = broken === 0;
      whole.visible = whole_;
      crumbs.visible = !whole_;
      whole.rotation.z = Math.sin(tremble * 38) * 0.035 * tremble;
      const fall = 1.9 * broken * broken;
      for (const { side, half } of halves) {
        half.visible = !whole_;
        half.position.set(side * (0.012 + 0.2 * broken), 0.12 * broken - fall, 0.03 + 0.22 * broken);
        half.rotation.set(-1.6 * broken, side * 1.1 * broken, -side * 1.9 * broken);
      }
      for (let i = 0; i < CRUMBS; i += 1) {
        const turn = i * 2.4;
        const speed = 0.25 + 0.5 * ((i * 0.618) % 1);
        place.set(
          Math.cos(turn) * speed * broken + 0.02 * Math.sin(i * 7),
          ((i / CRUMBS - 0.5) * SEAL_SIZE * 0.7) + Math.sin(turn) * speed * 0.7 * broken - fall,
          0.02 + 0.3 * speed * broken,
        );
        matrix.compose(place, spin.setFromAxisAngle(axis, broken * (6 + (i % 7))), size.setScalar(0.5 + ((i * 0.37) % 1)));
        crumbs.setMatrixAt(i, matrix);
      }
      crumbs.instanceMatrix.needsUpdate = true;
    },
  };
};

/** The parchment as three panels, the outer two folded behind the middle one. */
const createSheet = (map: Texture) => {
  const sheet = new Group();
  // Cold flames spread from the seal to the edges.
  const fire = { front: { value: -1 }, dusk: { value: 0 }, seal: { value: new Vector2() }, aspect: { value: 1 }, time: { value: 0 } };
  const burnable = (material: MeshBasicMaterial) => {
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, fire);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>\nuniform float front, dusk, aspect, time;\nuniform vec2 seal;\n${NOISE}`)
        .replace(
          '#include <colorspace_fragment>',
          /* glsl */ `#include <colorspace_fragment>
          vec3 paper = gl_FragColor.rgb;
          gl_FragColor.rgb *= mix(vec3(1.0), ${DUSK}, dusk);
          if (front > -0.5) {
            vec2 place = (vMapUv - seal) * vec2(1.0, aspect);
            float ragged = noise(place * 7.0) * 0.16 + noise(place * 23.0) * 0.07 + noise(place * 60.0 + time) * 0.025;
            float ahead = length(place) + ragged - front;
            if (ahead < 0.0) discard;
            // The flames throw their cold light on the paper around them and char its edge.
            gl_FragColor.rgb += paper * vec3(0.05, 0.22, 0.6) * exp(-ahead * 9.0) * smoothstep(0.0, 0.2, front);
            gl_FragColor.rgb *= smoothstep(0.0, 0.11, ahead);
            float lick = 0.75 + 0.5 * noise(vec2(place.x * 18.0, place.y * 18.0 - time * 7.0));
            gl_FragColor.rgb += vec3(0.16, 0.42, 1.0) * exp(-ahead * 21.0 / lick) * 1.1 + vec3(0.8, 0.95, 1.0) * exp(-ahead * 95.0 / lick);
          }`,
        );
    };
    return material;
  };
  const createPanel = (third: 0 | 1 | 2, pivot: number, offset: number) => {
    const geometry = new PlaneGeometry(SHEET.width, PANEL);
    geometry.translate(0, offset, 0);
    const uv = geometry.getAttribute('uv');
    for (let i = 0; i < uv.count; i += 1) uv.setY(i, (third + uv.getY(i)) / 3);
    // Unlit: it has to match the picture in the page, which takes over from here.
    const material = burnable(new MeshBasicMaterial({ map, alphaTest: 0.5, alphaToCoverage: true, toneMapped: false, side: DoubleSide }));
    const panel = new Mesh(geometry, material);
    panel.position.y = pivot;
    sheet.add(panel);
    return panel;
  };
  const lower = createPanel(0, -PANEL / 2, -PANEL / 2);
  const middle = createPanel(1, 0, 0);
  const upper = createPanel(2, PANEL / 2, PANEL / 2);

  return {
    object: sheet,
    fire,
    setBrightness(value: number) {
      middle.material.color.setScalar(value);
    },
    unfold(amount: number) {
      // The upper part leads, the lower one follows.
      for (const { panel, turn, share } of [
        { panel: upper, turn: -Math.PI, share: MathUtils.smoothstep(amount, 0, 0.7) },
        { panel: lower, turn: Math.PI, share: MathUtils.smoothstep(amount, 0.3, 1) },
      ]) {
        panel.visible = share > 0;
        panel.rotation.x = turn * (1 - share);
        panel.material.color.setScalar(MathUtils.lerp(0.45, 1, share));
      }
    },
  };
};

/** The origin lies on the upper edge, where the beak holds the letter. */
export function createLetter(textures: LetterTextures) {
  for (const picture of [textures.back, textures.pocket, textures.flap, textures.lining, textures.seal, textures.parchment]) {
    picture.colorSpace = SRGBColorSpace;
  }
  for (const texture of Object.values(textures) as Texture[]) texture.anisotropy = 8;

  const plane = new PlaneGeometry(1, ASPECT);
  const back = new Mesh(plane, createPaper(textures.back));
  back.position.z = -0.004;
  const pocket = new Mesh(plane, createPaper(textures.pocket, textures.pocketNormal));
  pocket.position.z = 0.004;
  const shadow = new Mesh(plane, new MeshBasicMaterial({ map: textures.shadow, transparent: true, depthWrite: false }));
  shadow.position.z = 0.005;
  shadow.renderOrder = 7;

  // The flap turns around the upper edge of the envelope.
  const flapPlane = plane.clone().translate(0, -UPPER_EDGE, 0);
  const inside = createPaper(textures.lining);
  inside.side = BackSide;
  const flap = new Group();
  flap.add(new Mesh(flapPlane, createPaper(textures.flap, textures.flapNormal)), new Mesh(flapPlane, inside));

  const seal = createSeal(textures.seal, textures.sealNormal);
  const sheet = createSheet(textures.parchment);
  const envelope = new Group();
  envelope.add(back, pocket, shadow, flap, seal.object);
  const content = new Group();
  content.position.y = -UPPER_EDGE;
  content.add(envelope, sheet.object);
  const letter = new Group();
  letter.add(content);
  letter.scale.setScalar(LETTER_WIDTH);

  return {
    object: letter,
    /**
     * Burns the open sheet. The radius counts in widths of the sheet, -1 leaves it whole.
     * @param seal where the fire starts, from 0 to 1 across and up the sheet
     */
    burn(radius: number, time = 0, seal = { x: 0.5, y: 0.5 }, aspect = 1) {
      const { front, dusk, ...fire } = sheet.fire;
      front.value = radius;
      dusk.value = radius < 0 ? 0 : 1;
      fire.time.value = time;
      fire.seal.value.set(seal.x, seal.y);
      fire.aspect.value = aspect;
    },
    /** @param target size and centre of the open sheet, measured like the envelope */
    set(pose: OpeningPose, target: { width: number; height: number; x: number; y: number }) {
      seal.set(pose);
      flap.position.set(0, UPPER_EDGE, MathUtils.lerp(0.008, -0.006, pose.flap));
      flap.rotation.x = -Math.PI * 1.02 * pose.flap;
      shadow.material.opacity = 1 - MathUtils.smoothstep(pose.flap, 0, 0.7);
      envelope.position.y = -2.6 * pose.sink;
      envelope.visible = pose.sink < 1;

      sheet.object.visible = pose.slide > 0;
      sheet.unfold(pose.unfold);
      const pulledOut = MathUtils.lerp(SHEET.inside, SHEET.pulledOut, pose.slide);
      sheet.object.position.set(
        target.x * pose.settle,
        MathUtils.lerp(pulledOut, target.y, pose.settle),
        0.08 * MathUtils.smoothstep(pose.settle, 0, 0.3),
      );
      sheet.object.scale.set(
        MathUtils.lerp(1, target.width / SHEET.width, pose.settle),
        MathUtils.lerp(1, target.height / SHEET.height, pose.settle),
        1,
      );
      // Dim inside the envelope, bright once it is out.
      sheet.setBrightness(MathUtils.lerp(0.62, 1, pose.settle));
    },
  };
}
