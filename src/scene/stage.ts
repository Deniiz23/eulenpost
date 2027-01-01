import {
  ACESFilmicToneMapping,
  DirectionalLight,
  HemisphereLight,
  MathUtils,
  type Mesh,
  type Object3D,
  PerspectiveCamera,
  Quaternion,
  Scene,
  TextureLoader,
  Timer,
  Vector3,
  WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import type { House } from '../houses';
import { storage } from '../storage';
import { CEREMONY } from './finale';
import { FLIGHT_SECONDS, MOON_DIRECTION } from './flight';
import { createLandscape } from './landscape';
import { createLetter, UPPER_EDGE } from './letter';
import { OPENING_SECONDS, openingPose, SEAL_BREAKS, SHEET_APPEARS } from './opening';
import { createOwl } from './owl';
import { createShore } from './shore';
import { createSilverOwl } from './silver-owl';
import { createSky } from './sky';
import type { Bang } from './fireworks';

/** The layer on which a thing is drawn for the first time, with nothing but the lights around it. */
const FIRST = 1;

/** Longest step we simulate at once, so nothing jumps after a stutter. */
const MAX_STEP = 1 / 20;

/** Field of view in degrees: vertical on phones, horizontal at most on wide screens. */
const TALL_VIEW = 60;
const WIDEST_VIEW = 58;
/** Units from the camera between which the lake is drawn. The flight to the hall sees farther. */
const NEAREST = 0.1;
const FARTHEST = 400;

/** Average seconds per frame above which we draw fewer pixels. Phones in low power mode run at 30 frames per second, fewer pixels would not help them. */
const SLOW_FRAME = 1 / 28;
const FRAMES_PER_CHECK = 45;
/** Without the owl the scene is only a backdrop, half the frames save the battery. */
const BACKDROP_FRAME = 1 / 38;
/** On a phone a letter, a tip sheet or the book leaves only a narrow strip of the lake. */
const COVERED_FRAME = 1 / 14;
const PHONE_WIDTH = 500;

/** What the page needs from the scene. `still.ts` offers the same without WebGL. */
export interface Stage {
  launchOwl(): void;
  /**
   * Opens the letter in front of the viewer.
   * @param sheet where the page will show the parchment
   */
  openLetter(sheet: () => DOMRect): Promise<void>;
  /**
   * Takes the parchment over from the page, burns it and sends an owl of light to the castle.
   * @param seal where the page shows the seal
   * @param byOwl without the owl only the fire remains
   */
  sendAnswer(sheet: DOMRect, seal: DOMRect, byOwl?: boolean): Promise<void>;
  /** Loads the great hall. Rejects if that fails, another call tries again. */
  prepare(): Promise<void>;
  /** Shows one moment of the award: the flight into the great hall and the ceremony there. Without an argument the award ends. */
  celebrate(award?: Award): void;
  /** Seconds after the winner is known at which the fireworks go off. Empty until the hall is loaded. */
  readonly bangs: readonly Bang[];
  /** The page shows the parchment now, and the owl is gone. */
  hideLetter(): void;
  /** Only the landscape, as a backdrop. */
  rest(): void;
}

/** What the page tells the scene about the award. The times come from `ceremonyAt` in `finale.ts`. */
export interface Award {
  /** Where the page keeps a place for the cup. */
  place(): DOMRect;
  /** The winning houses, both after a tie. */
  houses: readonly House[];
  /** The houses of both players. */
  rivals: readonly House[];
  /** Seconds into the ceremony. */
  seconds: number;
  out: number;
  waver: number;
  since: number;
}

export interface StageEvents {
  onWingbeat(strength: number): void;
  onArrival(): void;
  onSealBreaks(): void;
  onSheetAppears(): void;
  /** The scene cannot go on with the award it is showing. From now on `prepare` rejects. */
  onHallFails(): void;
}

/** Distance of the letter from the camera while it opens. */
const READING_DISTANCE = 1.2;
/** Radians the view rises on the overview, so there is sky for its heading. Belongs to TALL_VIEW. */
const HOME_TILT = 0.12;

const ATTEMPTS_KEY = 'hall-attempts';
const MOST_ATTEMPTS = 2;
/** Milliseconds the hall has to keep running after the reveal to count as a success. */
const SETTLED = 5000;
/** Consecutive frames that may fail during the award. */
const MOST_FAILURES = 3;
/** A phone that runs out of memory kills the page without an error. The counter survives in the storage, so the next visit knows about the failed attempt. */
const attempts = {
  get count() {
    return Number(storage.get(ATTEMPTS_KEY));
  },
  set count(value) {
    storage.set(ATTEMPTS_KEY, String(value));
  },
};

export async function createStage(canvas: HTMLCanvasElement, events: StageEvents): Promise<Stage> {
  const renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  let pixelRatio = Math.min(window.devicePixelRatio, 2);
  renderer.setPixelRatio(pixelRatio);
  renderer.toneMapping = ACESFilmicToneMapping;

  const textures = new TextureLoader().setPath(import.meta.env.BASE_URL);
  const models = new GLTFLoader().setPath(import.meta.env.BASE_URL);
  const [model, moonSurface, valley, lake, boat, back, pocket, pocketNormal, shadow, flap, flapNormal, lining, seal, sealNormal, parchment] = await Promise.all([
    models.loadAsync('models/owl.glb'),
    textures.loadAsync('textures/moon.jpg'),
    textures.loadAsync('textures/valley.webp'),
    textures.loadAsync('textures/lake.webp'),
    models.loadAsync('models/boat.glb'),
    textures.loadAsync('textures/envelope-back.webp'),
    textures.loadAsync('textures/envelope-pocket.webp'),
    textures.loadAsync('textures/envelope-pocket-normal.webp'),
    textures.loadAsync('textures/envelope-shadow.webp'),
    textures.loadAsync('textures/envelope-flap.webp'),
    textures.loadAsync('textures/envelope-flap-normal.webp'),
    textures.loadAsync('textures/envelope-lining.webp'),
    textures.loadAsync('textures/seal.webp'),
    textures.loadAsync('textures/seal-normal.webp'),
    textures.loadAsync('textures/parchment.webp'),
  ]);

  const scene = new Scene();
  const camera = new PerspectiveCamera(TALL_VIEW, 1, NEAREST, FARTHEST);
  const sky = createSky(moonSurface, pixelRatio);
  const landscape = createLandscape({ valley, lake }, (boat.scene.getObjectByProperty('type', 'Mesh') as Mesh).geometry);
  const letterTextures = { back, pocket, pocketNormal, shadow, flap, flapNormal, lining, seal, sealNormal, parchment };
  const letter = createLetter(letterTextures);
  letter.object.visible = false;
  const owl = createOwl(model, letter.object, events.onWingbeat);
  owl.object.visible = false;
  const silverOwl = createSilverOwl(owl, letter.burn, pixelRatio);

  const moonlight = new DirectionalLight('#c4d4ff', 3.2);
  moonlight.position.copy(MOON_DIRECTION);
  const candlelight = new DirectionalLight('#ffe4c2', 0);
  candlelight.position.set(-0.7, 0.25, 1);
  const lights = [moonlight, candlelight, new HemisphereLight('#a8cdf0', '#1d3a4e', 1.5)];
  for (const light of lights) light.layers.enable(FIRST);
  // The camera carries the letter while it opens.
  scene.add(camera, sky.object, landscape.object, owl.object, silverOwl.object, letter.object, ...lights);

  const onHomeScreen = window.matchMedia('(display-mode: standalone)').matches;
  const shore = createShore();
  scene.add(shore);

  /** Degrees we see of the lake. In the hall it is more on wide screens. */
  let lakeView = TALL_VIEW;
  const resize = () => {
    const { clientWidth: width, clientHeight: height } = canvas;
    // iOS gives the size of the screen as if it stood upright.
    const { width: narrow, height: long } = window.screen;
    shore.visible = onHomeScreen && height < (width < height ? long : narrow);
    camera.aspect = width / height;
    // On wide screens the view narrows, so it never leaves the rendered landscape.
    const widest = 2 * MathUtils.radToDeg(Math.atan(Math.tan(MathUtils.degToRad(WIDEST_VIEW / 2)) / camera.aspect));
    camera.fov = lakeView = Math.min(TALL_VIEW, widest);
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
  };
  resize();
  // Resizing clears the canvas, so it waits for the next frame that draws again.
  let resized = false;
  new ResizeObserver(() => {
    resized = true;
  }).observe(canvas);

  // Uploads everything to the GPU now, otherwise the scene would stutter when owl and letter appear.
  for (const texture of Object.values(letterTextures)) renderer.initTexture(texture);
  await renderer.compileAsync(scene, camera);
  owl.object.visible = letter.object.visible = true;
  renderer.render(scene, camera);
  silverOwl.wear(true);
  await renderer.compileAsync(scene, camera);
  renderer.render(scene, camera);
  silverOwl.wear(false);
  owl.object.visible = letter.object.visible = false;

  let progress = 0;
  let flying = false;
  let descent = 0;
  let rests = false;
  let home = 0;

  let opening: { seconds: number; sheet(): DOMRect; from: Vector3; turn: Quaternion; scale: number; done(): void } | undefined;
  const facing = new Quaternion();

  /** Pixels by which the hall moves the picture, so that the cup stands in its place. */
  const shift = () => (camera.view?.enabled ? [camera.view.offsetX, camera.view.offsetY] as const : [0, 0] as const);

  const openFurther = (seconds: number) => {
    if (!opening) return;
    const before = opening.seconds;
    opening.seconds = Math.min(before + seconds, OPENING_SECONDS);
    const passed = (moment: number) => before < moment && opening!.seconds >= moment;
    if (passed(SEAL_BREAKS)) events.onSealBreaks();
    if (passed(SHEET_APPEARS)) events.onSheetAppears();

    const pose = openingPose(opening.seconds);
    const { clientWidth, clientHeight } = canvas;
    const height = 2 * READING_DISTANCE * Math.tan(MathUtils.degToRad(camera.fov / 2));
    const width = height * camera.aspect;
    const size = Math.min(width * 0.86, height * 0.6);
    const { object } = letter;
    object.scale.setScalar(MathUtils.lerp(opening.scale, size, pose.travel));
    object.position.lerpVectors(opening.from, new Vector3(0, UPPER_EDGE * size - height * 0.06, -READING_DISTANCE), pose.travel);
    object.quaternion.slerpQuaternions(opening.turn, facing, pose.travel);

    // From pixels on the page to units of the letter. The sheet ends slightly in front of it.
    const unit = (height * (1 - (0.08 * size) / READING_DISTANCE)) / clientHeight / size;
    const sheet = opening.sheet();
    const [aside, down] = shift();
    letter.set(pose, {
      width: sheet.width * unit,
      height: sheet.height * unit,
      x: (sheet.x + aside + sheet.width / 2 - clientWidth / 2) * unit,
      y: (clientHeight / 2 - sheet.y - down - sheet.height / 2) * unit + (height * 0.06) / size,
    });
    if (before < OPENING_SECONDS && opening.seconds === OPENING_SECONDS) opening.done();
  };

  /** Between a page being sealed and it being gone. Loading the hall would make the fire stutter. */
  const burns = () => document.querySelector('dialog[open].is-accepted') !== null;
  /** Lets the scene draw a frame between two expensive steps. */
  const calmFrame = async () => {
    do await new Promise(requestAnimationFrame);
    while (burns());
  };

  /** What is still to be drawn for the first time, one thing in a frame. */
  const waiting: (() => void)[] = [];
  /**
   * The GPU prepares a thing only when it is first drawn, and only for the lights of that moment. During the flight this would freeze
   * the scene, so each thing is drawn once beforehand into a single pixel, which the next frame covers.
   */
  const drawFirst = (thing: Object3D) =>
    new Promise<void>((done, fail) => {
      waiting.push(() => {
        const hidden: Object3D[] = [];
        for (let above: Object3D | null = thing; above; above = above.parent) if (!above.visible) hidden.push(above);
        const culled = thing.frustumCulled;
        for (const above of hidden) above.visible = true;
        thing.frustumCulled = false;
        thing.layers.enable(FIRST);
        camera.layers.set(FIRST);
        renderer.setViewport(0, 0, 1, 1);
        try {
          renderer.render(scene, camera);
          done();
        } catch (error) {
          fail(error);
        }
        renderer.setViewport(0, 0, canvas.clientWidth, canvas.clientHeight);
        camera.layers.set(0);
        thing.layers.disable(FIRST);
        thing.frustumCulled = culled;
        for (const above of hidden) above.visible = false;
      });
    });

  const render = (time: number, seconds: number) => {
    if (waiting.length && !burns()) waiting.shift()!();
    // The view starts at the moon and sinks with the owl.
    // It follows softly, because a new flight jumps back to the start.
    descent = MathUtils.damp(descent, MathUtils.smootherstep(progress, 0.05, 0.75), 3, seconds);
    home = MathUtils.damp(home, rests || silverOwl.flies ? 1 : 0, 1.6, seconds);
    // Level, even if a flight was called off in a bend.
    camera.rotation.set(MathUtils.lerp(0.19, 0.13, descent) + (home * HOME_TILT * camera.fov) / TALL_VIEW + Math.sin(time * 0.25) * 0.004, Math.sin(time * 0.17) * 0.006, 0);
    // A little travel shifts the boats against the castle and gives depth.
    camera.position.set(Math.sin(time * 0.21) * 0.12, MathUtils.lerp(1.5, 0, descent), 0);
    candlelight.intensity = MathUtils.smoothstep(progress, 0.55, 0.95) * 2.5;
    if (camera.fov !== lakeView || camera.far !== FARTHEST) {
      camera.fov = lakeView;
      camera.near = NEAREST;
      camera.far = FARTHEST;
      camera.updateProjectionMatrix();
    }
    const view = award && hall?.update(award, time, camera, canvas);
    awarding = view ? view.busy : false;
    // Without an award the hall is hidden.
    if (!award && hall) {
      hall.object.visible = false;
      if (camera.view?.enabled) camera.clearViewOffset();
    }
    sky.update(time, view ? view.blue : 0);
    // The sky is far away wherever we are. The hall has its own.
    sky.object.position.copy(camera.position);
    landscape.object.visible = sky.object.visible = !view?.inside;
    landscape.update(time, camera.position, view ? view.flight : 0);
    if (view?.owl) {
      // The owl keeps to the time of the page, or we would overtake it after a stutter.
      if (leading === undefined || view.owl.now < leading) {
        silverOwl.lead(view.owl.at, view.owl.takes);
        leading = 0;
      }
      silverOwl.update(view.owl.now - leading);
      leading = view.owl.now;
    } else if (leading !== undefined) {
      leading = undefined;
      silverOwl.cancel();
    } else if (silverOwl.active) silverOwl.update(seconds);
    else if (owl.object.visible) owl.update(progress, time, seconds);
    openFurther(seconds);
    renderer.render(scene, camera);
  };

  let checkedFrames = 0;
  let checkedSeconds = 0;
  const keepSmooth = (seconds: number) => {
    checkedFrames += 1;
    checkedSeconds += seconds;
    if (checkedFrames < FRAMES_PER_CHECK) return;
    if (checkedSeconds / checkedFrames > SLOW_FRAME && pixelRatio > 1) {
      pixelRatio = Math.max(1, pixelRatio * 0.8);
      renderer.setPixelRatio(pixelRatio);
      sky.setPixelRatio(pixelRatio);
      silverOwl.setPixelRatio(pixelRatio);
      hall?.setPixelRatio(pixelRatio);
    }
    checkedFrames = 0;
    checkedSeconds = 0;
  };

  // Loaded only when the award is due.
  let award: Award | undefined;
  let hall: Awaited<ReturnType<typeof import('./award').createAward>> | undefined;
  let hallLoads: Promise<void> | undefined;
  let awarding = false;
  /** Seconds the owl has flown ahead into the hall. */
  let leading: number | undefined;

  /** This attempt at the hall, until we have seen it. */
  let trial: { before: number; watch: AbortController; settles?: number } | undefined;
  const endTrial = (count: number) => {
    if (!trial) return;
    attempts.count = count;
    trial.watch.abort();
    trial = undefined;
  };
  /** The last WebGL error since the hall began to load. WebGL reports such errors without throwing. */
  let fault: string | undefined;
  let gaveUp = false;
  const giveUp = (error: unknown) => {
    if (gaveUp) return;
    gaveUp = true;
    if (trial) endTrial(trial.before + 1);
    hallLoads = Promise.reject<void>(error);
    events.onHallFails();
  };
  const isUnderway = () => award !== undefined && award.seconds < CEREMONY.end;
  canvas.addEventListener('webglcontextlost', () => {
    fault = 'The WebGL context of the scene was lost.';
    if (isUnderway()) giveUp(new Error(fault));
  });
  // The pictures of the hall have left the memory, and what the cup mirrors is drawn here. Neither comes back by itself.
  canvas.addEventListener('webglcontextrestored', () => {
    if (hall && !gaveUp) location.reload();
  });

  const hideLetter = () => {
    silverOwl.cancel();
    opening = undefined;
    letter.object.visible = false;
    owl.object.visible = false;
  };

  let failures = 0;
  let lastFrame = 0;
  const timer = new Timer();
  timer.connect(document);
  renderer.setAnimationLoop(() => {
    timer.update();
    if (!owl.object.visible && !silverOwl.active && !awarding) {
      const pause = canvas.clientWidth < PHONE_WIDTH && document.querySelector('dialog[open]') ? COVERED_FRAME : BACKDROP_FRAME;
      if (!resized && !waiting.length && timer.getElapsed() - lastFrame < pause) return;
    } else {
      keepSmooth(Math.min(timer.getDelta(), MAX_STEP));
    }
    const seconds = Math.min(timer.getElapsed() - lastFrame, MAX_STEP);
    lastFrame = timer.getElapsed();
    if (resized) {
      resized = false;
      resize();
    }
    if (flying) {
      progress = Math.min(progress + seconds / FLIGHT_SECONDS, 1);
      if (progress === 1) {
        flying = false;
        events.onArrival();
      }
    }
    try {
      render(timer.getElapsed(), seconds);
      failures = 0;
    } catch (error) {
      console.error(error);
      failures += 1;
      if (failures >= MOST_FAILURES && isUnderway()) giveUp(error);
    }
  });

  return {
    launchOwl() {
      silverOwl.end();
      rests = false;
      home = 0;
      opening = undefined;
      letter.object.visible = true;
      letter.set(openingPose(0), { width: 1, height: 1, x: 0, y: 0 });
      owl.takeLetter();
      owl.object.visible = true;
      progress = 0;
      flying = true;
    },
    openLetter(sheet) {
      owl.releaseLetter();
      camera.attach(letter.object);
      const { position, quaternion, scale } = letter.object;
      return new Promise<void>((done) => {
        opening = { seconds: 0, sheet, from: position.clone(), turn: quaternion.clone(), scale: scale.x, done };
      });
    },
    hideLetter,
    sendAnswer(sheet, seal, byOwl = true) {
      // On a later visit nobody has opened the letter yet.
      camera.add(letter.object);
      opening = { seconds: OPENING_SECONDS, sheet: () => sheet, from: new Vector3(), turn: facing, scale: 1, done() {} };
      letter.object.visible = true;
      const { clientWidth, clientHeight } = canvas;
      const unit = (2 * READING_DISTANCE * Math.tan(MathUtils.degToRad(camera.fov / 2))) / clientHeight;
      const [aside, down] = shift();
      camera.updateMatrixWorld();
      return silverOwl.send({
        at: (x, y) =>
          camera.localToWorld(
            new Vector3((sheet.x + aside + x * sheet.width - clientWidth / 2) * unit, (clientHeight / 2 - sheet.bottom - down + y * sheet.height) * unit, -READING_DISTANCE),
          ),
        seal: { x: (seal.x + seal.width / 2 - sheet.x) / sheet.width, y: (sheet.bottom - seal.y - seal.height / 2) / sheet.height },
        aspect: sheet.height / sheet.width,
      }, byOwl);
    },
    get bangs() {
      return hall?.bangs ?? [];
    },
    prepare() {
      // The context may have been lost while the hall stood ready, for example behind another app.
      if (hall && renderer.getContext().isContextLost()) giveUp(new Error('The WebGL context was lost in the hall.'));
      hallLoads ??= import('./award').then(async ({ createAward }) => {
        const before = attempts.count;
        if (before >= MOST_ATTEMPTS) throw new Error('This device seems too small for the hall.');
        if (renderer.getContext().isContextLost()) throw new Error('There is no WebGL context to draw the hall.');
        // Leaving the page or losing the connection does not count as running out of memory.
        const watch = new AbortController();
        trial = { before, watch };
        const note = () => (attempts.count = document.hidden ? before : before + 1);
        note();
        document.addEventListener('visibilitychange', note, watch);
        window.addEventListener('pagehide', () => (attempts.count = before), watch);
        fault = undefined;
        renderer.debug.onShaderError = (gl, program, vertex, fragment) => {
          // Without a context every shader fails, that says nothing about the hall. A real error would repeat, and loading twice takes twice the memory.
          gaveUp ||= !gl.isContextLost();
          fault = `A shader failed. ${gl.getProgramInfoLog(program)} ${gl.getShaderInfoLog(vertex)} ${gl.getShaderInfoLog(fragment)}`;
        };
        let loaded: Awaited<ReturnType<typeof createAward>> | undefined;
        try {
          loaded = await createAward(renderer, pixelRatio, landscape.water, calmFrame);
          scene.add(loaded.object);
          // Otherwise the hall would stutter into the ceremony.
          await calmFrame();
          await renderer.compileAsync(scene, camera);
          await loaded.warm(drawFirst);
          if (fault) throw new Error(fault);
        } catch (error) {
          if (loaded) scene.remove(loaded.object);
          endTrial(fault ? before + 1 : before);
          throw error;
        } finally {
          renderer.debug.onShaderError = null;
        }
        loaded.setPixelRatio(pixelRatio);
        hall = loaded;
        resized = true;
      });
      // A lost connection is no reason to stay without a hall until the page is reloaded.
      hallLoads.catch(() => {
        if (!gaveUp) hallLoads = undefined;
      });
      return hallLoads;
    },
    celebrate(next) {
      award = next;
      // The flight needs the most memory. If the hall still runs SETTLED milliseconds after the reveal, the attempt counts as a success.
      if (trial && next && next.since >= 0) {
        const { signal } = trial.watch;
        trial.settles ??= window.setTimeout(() => signal.aborted || endTrial(0), SETTLED);
      }
    },
    rest() {
      // A returning visitor starts here, without a journey of the camera.
      if (progress === 0) home = 1;
      rests = true;
      progress = 1;
      descent = 1;
      flying = false;
      hideLetter();
    },
  };
}
