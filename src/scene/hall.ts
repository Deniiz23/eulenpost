import {
  BufferGeometry,
  Color,
  Float32BufferAttribute,
  Group,
  Mesh,
  type MeshStandardMaterial,
  NoColorSpace,
  ShaderMaterial,
  SRGBColorSpace,
  type Texture,
  Vector3,
  Vector4,
  type WebGLRenderer,
} from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { createBeams, createGleam, createGlimmer, createSky } from './hall/air';
import { createBanners } from './hall/banners';
import { createCandles, createFires } from './hall/flames';
import { createUniforms } from './hall/light';
import { pack, raw } from './hall/pack';
import { createStone, createWood, DOORS_OPEN, HINGE } from './hall/stone';
import { MIRRORED } from './mirror';

/*
 * The great hall, built and lit in `tools/hall`. Three pictures lie on its light model, one for each kind of light:
 * candles, moon and the light of the cup. The shaders only mix them, and add what moves: flames, sky, mist and cloth.
 */

/** Metres before the doors from which the inside of the hall is drawn. Until then the closed doors hide it. */
const INSIDE_SHOWS = 30;

/** What the hall looks like at one moment. Colours are linear. */
export interface HallLook {
  /** How far the wave that puts out the candles has come, from the doors (0) to the cup (1). */
  out: number;
  /** Seconds since the reveal, when the candles light up again, negative before. */
  since: number;
  /** How far the doors stand open. */
  doors: number;
  /** 1 once we have come to rest before the cup, where the page puts its heading over the picture. */
  rest: number;
  /** 1 while the page shows its texts over the lower part of the picture. */
  texts: number;
  /** The light of the cup on the stone, to its left and right. */
  cup: { left: Color; right: Color; strength: number };
  /** The colours of the banners left and right. */
  houses: readonly [Color, Color];
  /** A passing light, from the fireworks. */
  spark: { light: Color; from: Vector3 };
  /** Where the owl flies ahead of us. It is a light source too. */
  owl: Vector3;
  /** Where we are, in the hall. */
  viewer: Vector3;
  /** Pixels that a metre at a distance of one metre covers. */
  scale: number;
  /** Width and height of the picture in pixels. */
  picture: { width: number; height: number };
}

/** Softens the colour of the light for stone: pure ruby would look like blood and pure blue like paint. */
const onStone = (light: Color) => light.setRGB(light.r + 0.12 * light.b, 0.21 * light.r + 0.5 * light.g + 0.17 * light.b, 0.03 * light.r + 0.8 * light.b);

/** How tall the flames in the court are, and how far the light of a fire lies above their foot. */
const [COURT_FLAMES, ABOVE_FOOT] = [1.9, 0.62];

/**
 * @param model `hall.glb` from `tools/hall`
 * @param origin where its doors stand in the scene
 * @param court fires in the court before it, the farthest first
 */
export function createHall(model: GLTF, origin: Vector3, court: number[][]) {
  const uniforms = createUniforms();
  const part = (name: string) => model.scene.getObjectByName(name) as Mesh<BufferGeometry, MeshStandardMaterial>;
  const { seat, end, gate } = model.scene.userData as { seat: number[]; end: number[]; gate: number[] };
  const sheets = ([['Map', part('stone').material], ['End', part('end').material]] as const).flatMap(([place, { map, emissiveMap, roughnessMap }]) => [
    { picture: raw(map!), packs: { [`warm${place}`]: 'bright', [`warm${place}Tint`]: 'tint' } as const },
    { picture: raw(emissiveMap!), packs: { [`night${place}`]: 'bright', [`night${place}Tint`]: 'tint' } as const },
    { picture: raw(roughnessMap!), packs: { [`other${place}`]: 'two' } as const },
  ]);
  /** The packed textures on the GPU, filled by `pack`. */
  const packed: Record<string, { value: Texture | null }> = Object.fromEntries(sheets.flatMap(({ packs }) => Object.keys(packs).map((name) => [name, { value: null }])));
  const { map: colour, emissiveMap: relief, roughnessMap: light } = part('door-left').material;
  colour!.colorSpace = light!.colorSpace = SRGBColorSpace;
  // Directions and heights, no colours.
  relief!.colorSpace = NoColorSpace;
  const grain = part('stone').material.aoMap!;
  const textures = [grain, colour!, relief!, light!];
  for (const texture of textures) texture.anisotropy = 8;
  const flames = part('candles').geometry;
  const own = {
    ...packed,
    grainMap: { value: grain },
    glimmer: { value: createGlimmer(flames) },
    seat: { value: new Vector3().fromArray(seat) },
    end: { value: new Vector4().fromArray(end) },
    origin: { value: origin },
  };
  const wood = {
    colourMap: { value: colour },
    reliefMap: { value: relief },
    lightMap: { value: light },
    grainMap: own.grainMap,
    origin: own.origin,
    middle: { value: part('door-left').position },
    split: { value: gate[0] },
    spread: { value: new Vector4().fromArray(gate, 1) },
  };
  const built = (name: string, material: ShaderMaterial) => {
    const mesh = new Mesh(part(name).geometry, material);
    const { position, scale } = part(name);
    mesh.position.copy(position);
    mesh.scale.copy(scale);
    // We fly through it.
    mesh.frustumCulled = false;
    return mesh;
  };

  // Everything in the hall. From the shore none of it may show through walls that are still taking shape.
  const contents = new Group();
  const stone = (name: string, from: string[]) => built(name, createStone(uniforms, own, from));
  const roof = stone('roof', ['OWN', 'ROOF']);
  roof.material.transparent = true;
  const candles = createCandles(uniforms, flames);
  const { position: places, _about: about } = part('fires').geometry.attributes;
  const hearths = new BufferGeometry()
    .setAttribute('position', new Float32BufferAttribute([...places!.array, ...court.flatMap(([x, y, z]) => [x!, y! - ABOVE_FOOT, z!])], 3))
    .setAttribute('_about', new Float32BufferAttribute([...about!.array, ...court.flatMap(() => [COURT_FLAMES, 0, 0])], 3));
  const fires = createFires(uniforms, hearths);
  const beams = createBeams(uniforms);
  const { banners, own: banner } = createBanners(uniforms);
  roof.renderOrder = 7.2;
  beams.renderOrder = 7.3;
  candles.renderOrder = 7.4;
  fires.renderOrder = 7.42;
  contents.add(createSky(uniforms), stone('end', ['END']), stone('join', ['END', 'OWN']), stone('stone', ['OWN']), roof, beams, candles, banners);
  // The front closes the upper ward of the castle. We see it from the roofs of the castle on.
  const front = stone('front', ['OWN', 'OUTSIDE']);
  const leaves = ([['door-left', -1], ['door-right', 1]] as const).map(([name, side]) => {
    const leaf = built(name, createWood(uniforms, wood, side));
    const hinge = new Group();
    hinge.position.x = side * HINGE;
    leaf.position.x -= side * HINGE;
    hinge.add(leaf);
    return hinge;
  });
  const shell = [front, ...leaves.map((hinge) => hinge.children[0] as typeof front)];
  for (const mesh of shell) {
    mesh.material.transparent = true;
    mesh.renderOrder = 7.2;
  }
  // Only its nearest walls may show, not the ones behind them.
  const nearest = new Mesh(front.geometry, front.material.clone());
  nearest.material.colorWrite = false;
  nearest.material.polygonOffset = true;
  nearest.material.polygonOffsetFactor = nearest.material.polygonOffsetUnits = 2;
  nearest.position.copy(front.position);
  nearest.scale.copy(front.scale);
  nearest.renderOrder = 7.19;
  nearest.frustumCulled = false;

  const object = new Group();
  object.position.copy(origin);
  const gleam = createGleam(uniforms);
  object.add(nearest, gleam, front, ...leaves, fires, contents);
  // The wet court shows the front and all its fires.
  for (const mesh of [nearest, fires, ...shell]) mesh.layers.enable(MIRRORED);

  return {
    object,
    contents,
    /** To be uploaded to the GPU before the hall is due. */
    textures,
    /** The large ones, to be packed there. */
    sheets: sheets.map(({ picture, packs }) => ({
      picture,
      pack(renderer: WebGLRenderer) {
        for (const [name, kind] of Object.entries(packs)) packed[name]!.value = pack(renderer, picture, kind);
      },
    })),
    update(time: number, { out, since, doors, rest, texts, cup, houses, spark, owl, viewer, scale, picture }: HallLook) {
      uniforms.time.value = time;
      uniforms.wave.value = out;
      uniforms.since.value = since;
      uniforms.doors.value = doors;
      uniforms.rest.value = rest;
      uniforms.texts.value = texts;
      uniforms.scale.value = scale;
      uniforms.tall.value = picture.height;
      uniforms.viewer.value.copy(viewer);
      uniforms.owl.value.copy(owl);
      uniforms.cupLeft.value.copy(cup.left);
      uniforms.cupRight.value.copy(cup.right);
      uniforms.cupStrength.value = cup.strength;
      uniforms.sparkFrom.value.copy(spark.from);
      uniforms.sparkLight.value.copy(spark.light);
      uniforms.houseLeft.value.copy(houses[0]);
      uniforms.houseRight.value.copy(houses[1]);
      onStone(uniforms.cupLeft.value);
      onStone(uniforms.cupRight.value);
      banners.visible = since >= 0;
      // Upright screens show the corners of the end wall, wide ones the walls beside it.
      const aside = picture.width / (2 * scale);
      const upright = picture.width < picture.height;
      banner.far.value = upright ? -44 : -38.6;
      const ahead = viewer.z - banner.far.value;
      // High enough for the fireworks too, when the picture shows more of what is above us.
      const top = viewer.y + (picture.height / (2 * scale)) * 1.7 * ahead;
      const bottom = viewer.y + (upright ? 0.285 : 0.14) * ahead;
      banner.hang.value.set(aside * (upright ? 0.745 : 0.74) * ahead, aside * (upright ? 0.42 : 0.34) * ahead, top, top - bottom);
      // Nothing of the front is left behind us.
      nearest.visible = front.visible = viewer.z > -0.5;
      gleam.visible = viewer.z > 2.6;
      // From afar the closed doors hide all of it.
      contents.visible = viewer.z < INSIDE_SHOWS;
      leaves.forEach((hinge, i) => {
        hinge.rotation.y = (i ? -1 : 1) * doors * DOORS_OPEN;
      });
    },
  };
}
