import { Color, FileLoader, Group, MathUtils, type Object3D, type PerspectiveCamera, Quaternion, type Texture, Vector2, Vector3, type WebGLRenderer } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { createCastle } from './castle';
import { createCup } from './cup';
import type { House } from '../houses';
import { CEREMONY } from './finale';
import { BANGS, createFireworks, FIREWORKS_TAKE } from './fireworks';
import { createHall } from './hall';
import { MIRRORED } from './mirror';
import { CUP, HALL, owlAt, passageAt, SEAT } from './passage';
import type { Lead } from './silver-owl';
import type { Award } from './stage';

/*
 * The award ceremony in the scene: the flight over the lake and through the castle into the great hall, the cup,
 * and what happens to the candles and banners. Loaded when it is due, the invitation does not need it.
 */

/** Colours of the houses as light. A pure ruby red would turn the stone pink. */
const LIGHTS: Readonly<Record<House, Color>> = { rubies: new Color('#ff3410'), ambers: new Color('#ffb21e'), sapphires: new Color('#2456ff'), emeralds: new Color('#10d84e') };
/** What the banners wear. Amber cloth takes more light than ruby, in the dark it would turn to rust. */
const CLOTHS: Readonly<Record<House, Color>> = { ...LIGHTS, ambers: new Color('#ffc02e').multiplyScalar(2.4) };
/** The light of the cup before the reveal, and the cloth of the banners before it takes on a colour. */
const COLD = new Color('#4a94ff');
/** The same light when sapphires play, or it would look as if they had won already. */
const PALE = new Color('#a9c4e6');
const PLAIN = new Color('#1b1a1c');
/** Field of view in degrees: vertical on upright screens, horizontal at most on wide ones. */
const TALL_VIEW = 60;
const WIDEST_VIEW = 70;
/** Seconds of the ceremony in which the model of the castle takes over from the picture of the valley: while the owl takes shape, before we move. */
const TAKES_OVER = [0.6, 1.9] as const;
/** Seconds of the flight in which the view of the lake widens to that of the hall, those in which the night turns blue, and seconds at its end in which we come to rest before the cup. */
const WIDENS = [1.5, 6] as const;
const TURNS_BLUE = [1, 8] as const;
const RESTS = 4.8;
/** On our way, as z, where the front of the hall comes into sight over the roofs. */
const HALL_SHOWS = -250;
/** Near and far plane outside the hall, where nothing comes as close and the hills are far away. HILLS_HIDDEN is the distance to the doors, in metres, at which the front of the hall hides the hills. */
const OUTSIDE = { near: 0.5, far: 2600 };
const HILLS_HIDDEN = 14;
const INSIDE = { near: 0.1, far: 400 };
/** Metres that the picture of the cup on the page shows, with wings and flame, and how far above the foot its middle lies. From `tools/cup/picture.html`. */
const PICTURE = { height: 2.18, middle: 1.06 };

/**
 * @param water the picture of the valley and the waves of its lake, from the landscape
 * @param nextFrame resolves when the scene can afford the next expensive step
 */
export async function createAward(renderer: WebGLRenderer, pixelRatio: number, water: { valley: Texture; ripples: Texture }, nextFrame: () => Promise<void>) {
  const [files, models] = [new FileLoader().setResponseType('arraybuffer'), new GLTFLoader()];
  const [hallFile, cupFile, castleFile] = await Promise.all(['hall', 'cup', 'castle'].map((name) => files.loadAsync(`${import.meta.env.BASE_URL}models/${name}.glb`) as Promise<ArrayBuffer>));
  // The files may arrive at any time, and unpacking them is expensive too.
  const unpack = async (file: ArrayBuffer) => {
    await nextFrame();
    return models.parseAsync(file, `${import.meta.env.BASE_URL}models/`);
  };
  const hallModel = await unpack(hallFile!);
  const cupModel = await unpack(cupFile!);
  const castleModel = await unpack(castleFile!);
  const upload = async (textures: readonly Texture[]) => {
    for (const texture of textures) {
      await nextFrame();
      renderer.initTexture(texture);
      // The GPU has its own copy.
      if (texture.image instanceof ImageBitmap) texture.image.close();
    }
  };
  // One after the other: before they are packed, the largest one takes 50 MB.
  const hall = createHall(hallModel, HALL, (castleModel.scene.userData as { fires: number[][] }).fires);
  for (const { picture, pack } of hall.sheets) {
    await nextFrame();
    pack(renderer);
    picture.dispose();
    if (picture.image instanceof ImageBitmap) picture.image.close();
  }
  await upload(hall.textures);
  const castle = await createCastle(castleModel, water, HALL, renderer);
  await upload(castle.textures);
  await nextFrame();
  const cup = createCup(cupModel, renderer, pixelRatio);
  cup.object.position.copy(CUP);
  await nextFrame();
  const fireworks = createFireworks(pixelRatio);
  hall.contents.add(cup.object, fireworks.object);

  const object = new Group();
  object.add(castle.object, hall.object);
  object.visible = false;

  const [left, right, clothLeft, clothRight] = [new Color(), new Color(), new Color(), new Color()];
  /** How much of the fireworks' light the stone takes. Low, so that the dragon glows and not the hall. */
  const SPARKLIGHT = 0.5;
  const spark = { light: new Color(0, 0, 0), from: new Vector3() };
  const [seat, viewer, size] = [new Vector3(), new Vector3(), new Vector2()];
  const LEVEL = new Quaternion();
  let burning = false;
  let place: DOMRect | undefined;
  const { owl: leaves, flight, arrive } = CEREMONY;
  /** The owl sets out before us and reaches the cup before we do. */
  const lead: Lead = (t) => owlAt((leaves + t * (arrive - leaves) - flight) / (arrive - flight));

  return {
    object,
    bangs: BANGS,
    /**
     * Gets everything drawn once before it is due.
     * @param draw draws one thing, as small as a dot, under the lights of the scene
     */
    async warm(draw: (thing: Object3D) => Promise<void>) {
      fireworks.start([LIGHTS.rubies]);
      fireworks.update(-1);
      const things: Object3D[] = [];
      object.traverse((thing) => 'material' in thing && things.push(thing));
      for (const thing of things) await draw(thing);
      for (const thing of things.filter(({ layers }) => layers.isEnabled(MIRRORED))) {
        await nextFrame();
        castle.warm(thing);
      }
      fireworks.stop();
    },
    /**
     * Moves the camera and sets castle and hall for one moment. The camera comes as the lake left it.
     * @returns whether we are inside, whether anything moves fast, how far the model of the castle has taken over from the picture, how blue the night is, and the flight of the owl while it lasts
     */
    update(award: Award, time: number, camera: PerspectiveCamera, canvas: HTMLCanvasElement) {
      /** Seconds we have flown. */
      const flown = Math.max(award.seconds - flight, 0);
      const t = flown / (arrive - flight);
      const shown = MathUtils.smoothstep(award.seconds, ...TAKES_OVER);
      object.visible = shown > 0;
      const sinceOwl = award.seconds - leaves;
      const owl = sinceOwl >= 0 && sinceOwl < arrive - leaves + 2 ? { at: lead, takes: arrive - leaves, now: sinceOwl } : undefined;
      camera.clearViewOffset();
      if (!object.visible) return { inside: false, busy: true, flight: 0, blue: 0, owl };

      const way = passageAt(t);
      const inside = way.toDoors < 0;
      // Nothing of the castle is left behind the doors.
      castle.object.visible = !inside;
      Object.assign(camera, way.toDoors > HILLS_HIDDEN ? OUTSIDE : INSIDE);
      // Wide screens see more of the hall, not a closer one.
      const view = Math.min(TALL_VIEW, 2 * MathUtils.radToDeg(Math.atan(Math.tan(MathUtils.degToRad(WIDEST_VIEW / 2)) / camera.aspect)));
      camera.fov = MathUtils.lerp(camera.fov, view, MathUtils.smoothstep(flown, ...WIDENS));
      const tangent = Math.tan(MathUtils.degToRad(camera.fov / 2));

      // We come to rest where the cup stands in the place the page keeps for it: as far away as its size there asks for.
      const rest = MathUtils.smoothstep(flown, arrive - flight - RESTS, arrive - flight);
      const { clientWidth, clientHeight } = canvas;
      // A page that is out of sight has no place for it.
      const now = award.place();
      if (now.height > 1) place = now;
      // A wide screen has room to spare beside the fireworks. There we lean in while they burn, and the cup sinks to make room above it.
      const lean = MathUtils.smoothstep(camera.aspect, 0.9, 1.5) * MathUtils.smoothstep(award.since, 1.6, 3.6) * (1 - MathUtils.smoothstep(award.since, FIREWORKS_TAKE - 2.8, FIREWORKS_TAKE - 0.8));
      const distance = (place ? (PICTURE.height * clientHeight) / (2 * tangent * place.height) : SEAT.z - CUP.z) / (1 + 0.35 * lean);
      camera.position.multiplyScalar(1 - MathUtils.smoothstep(flown, 0, 4)).add(way.position);
      camera.position.lerp(seat.set(CUP.x, SEAT.y, CUP.z + distance).add(HALL), rest);
      const before = camera.quaternion.clone();
      camera.lookAt(way.target);
      // A wide screen is less tall. On the way down into the court the doors would sink below its edge, so there we look lower.
      camera.rotateX(-MathUtils.degToRad((TALL_VIEW - camera.fov) * 0.35) * MathUtils.smoothstep(way.toDoors, 19, 45) * (1 - MathUtils.smoothstep(way.toDoors, 85, 130)));
      camera.rotateZ(way.roll);
      camera.quaternion.slerp(LEVEL, rest);
      // We turn away from the valley as softly as we leave it.
      camera.quaternion.copy(before.slerp(camera.quaternion, MathUtils.smoothstep(flown, 0, 3)));
      if (rest > 0 && place) {
        // The camera stays level, so that the pillars stand upright. The picture moves instead, until the middle of the cup lies on the middle of its place.
        const natural = (CUP.y + PICTURE.middle - SEAT.y) / (2 * distance * tangent);
        const down = natural - MathUtils.lerp(0.5 - (place.y + place.height / 2) / clientHeight, -0.13, lean);
        const aside = 0.5 - (place.x + place.width / 2) / clientWidth;
        camera.setViewOffset(clientWidth, clientHeight, rest * aside * clientWidth, -rest * down * clientHeight, clientWidth, clientHeight);
      }
      camera.updateProjectionMatrix();
      camera.updateMatrixWorld();
      // Before that point the castle hides the hall.
      hall.object.visible = camera.position.z < HALL_SHOWS;
      const bird = owlAt((award.seconds - flight) / (arrive - flight)).position;
      if (!inside) castle.update(time, flown, bird, camera, object);

      const known = award.since >= 0;
      const winners = [LIGHTS[award.houses[0]!], LIGHTS[award.houses.at(-1)!]] as const;
      if (known) {
        left.copy(winners[0]);
        right.copy(winners[1]);
      } else {
        // The flame wavers between both house colours, more with every question.
        const leaning = MathUtils.smoothstep(Math.sin(time * 5.3) * Math.sin(time * 1.9 + 1) + 0.5 * Math.sin(time * 11), -0.4, 0.4);
        const [one, other] = award.rivals;
        left.copy(LIGHTS[one!]).lerp(LIGHTS[other!], leaning).lerp(award.rivals.includes('sapphires') ? PALE : COLD, 1 - MathUtils.smoothstep(award.waver, 0, 0.3));
        right.copy(left);
      }
      // Dim while the candles burn, brighter once they are out and the cup is the only light.
      const strength = known ? 0.6 + 1.6 * Math.exp(-award.since * 0.8) : 0.4 + 0.3 * award.out + award.waver * (0.1 + 0.2 * Math.sin(time * 13) * Math.sin(time * 3.7));
      cup.setLight(left, right, strength);
      // The silver mirrors the candles of the hall: none in the dark, few while the fireworks burn.
      const low = MathUtils.smoothstep(award.since, 1, 2.8) * (1 - MathUtils.smoothstep(award.since, FIREWORKS_TAKE - 2.6, FIREWORKS_TAKE - 0.4));
      cup.setHall((1 - award.out) * (1 - 0.8 * low));
      cup.update(time);
      const worn = MathUtils.smoothstep(award.since, 0, 0.8);
      clothLeft.copy(PLAIN).lerp(CLOTHS[award.houses[0]!], worn);
      clothRight.copy(PLAIN).lerp(CLOTHS[award.houses.at(-1)!], worn);

      const fires = known && award.since < FIREWORKS_TAKE;
      if (fires && !burning) fireworks.start(winners);
      if (!fires && burning) fireworks.stop();
      burning = fires;
      if (fires) {
        const fire = fireworks.update(award.since);
        spark.from.copy(fire.from);
        spark.light.copy(winners[0]).lerp(winners[1], 0.5).multiplyScalar(fire.light * SPARKLIGHT);
      } else spark.light.setScalar(0);

      hall.update(time, {
        out: award.out,
        since: award.since,
        doors: way.doors,
        rest,
        // The page hides its texts while the camera is closer.
        texts: rest * (1 - lean),
        cup: { left, right, strength },
        houses: [clothLeft, clothRight],
        spark,
        owl: bird.sub(HALL),
        viewer: viewer.copy(camera.position).sub(HALL),
        scale: (clientHeight * renderer.getPixelRatio()) / (2 * tangent),
        picture: renderer.getDrawingBufferSize(size),
      });
      return { inside, busy: award.seconds < CEREMONY.end, flight: shown, blue: MathUtils.smoothstep(flown, ...TURNS_BLUE), owl };
    },
    setPixelRatio(ratio: number) {
      cup.setPixelRatio(ratio);
      fireworks.setPixelRatio(ratio);
    },
  };
}
