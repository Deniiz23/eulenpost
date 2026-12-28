import { AnimationMixer, Euler, Group, MathUtils, Matrix4, Object3D, Quaternion, SkinnedMesh, Vector3 } from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { createEyes } from './eyes';
import { createPlumage } from './feathers';
import { type FlightPose, flightPose } from './flight';
import { createGaze } from './gaze';
import { type createLetter, LETTER_WIDTH } from './letter';
import { createSteadyHead } from './steady-head';

/** From model units to scene units. */
const SCALE = 0.1;
/** Inside the beak, measured from the head bone in model units. The tip covers the edge of the letter. */
const BEAK_OFFSET = new Vector3(0, -0.06, 2.1);
/** Moments within one wingbeat, as a share of the clip. */
const WINGS_LEVEL = 0.3;
const DOWNSTROKE = 0.72;

/** While hovering the owl looks down at us a little. */
const HEAD_DIP = 0.12;

/** Share of the bobbing we take out. */
const CALM_BODY = 0.7;
/** Model units a feather tip gives way at full pressure. */
const FEATHER_BEND = 0.75;

/** Radians the legs trail behind, as in every flying owl. */
const TUCK = 0.6;

const GRAVITY = 26;
const DAMPING = 2.4;

const findSkin = (model: Object3D, material: string) => {
  let skin: SkinnedMesh | undefined;
  model.traverse((node) => {
    if (node instanceof SkinnedMesh && node.material.name === material) skin = node;
  });
  if (!skin) throw new Error(`The owl model lacks the mesh with the material ${material}.`);
  return skin;
};

export function createOwl(model: GLTF, letter: ReturnType<typeof createLetter>['object'], onWingbeat: (strength: number) => void) {
  const clip = model.animations[0];
  const head = model.scene.getObjectByName('Bone002_Armature');
  const hips = model.scene.getObjectByName('Bone_Armature');
  const heights = clip?.tracks.find((track) => track.name === 'Bone_Armature.position')?.values.filter((_, i) => i % 3 === 1);
  if (!clip || !head || !hips || !heights) throw new Error('The owl model lacks its animation or its bones.');
  const middleHeight = (Math.min(...heights) + Math.max(...heights)) / 2;

  const bird = new Group();
  bird.rotation.order = 'YXZ';
  bird.add(model.scene);
  model.scene.scale.setScalar(SCALE);
  const plumage = createPlumage(findSkin(model.scene, 'Material'));
  const eyes = createEyes(findSkin(model.scene, 'Eyes'), head);
  // Wings reach far beyond the bounds of the resting pose.
  model.scene.traverse((node) => {
    node.frustumCulled = false;
  });

  const mixer = new AnimationMixer(model.scene);
  const beat = mixer.clipAction(clip).play();
  mixer.update(0);
  bird.updateMatrixWorld(true);
  const beak = new Object3D();
  beak.position.copy(head.worldToLocal(head.getWorldPosition(new Vector3()).addScaledVector(BEAK_OFFSET, SCALE)));
  head.add(beak);

  const object = new Group();
  object.add(bird);

  const swing = { x: 0, z: 0, speedX: 0, speedZ: 0 };
  const hold = new Vector3();
  const lastHold = new Vector3();
  const velocity = new Vector3();
  const lastVelocity = new Vector3();
  let settled = false;
  let holdsLetter = false;
  /** Seconds since the owl let go of the letter. */
  let away = 0;

  const steadyHead = createSteadyHead(head, bird);
  const gaze = createGaze();
  const level = new Quaternion();
  const headTurn = new Quaternion();
  const angles = new Euler();

  const lookAround = (seconds: number, pitch: number, hover: number) => {
    gaze.update(seconds, hover);
    eyes.set(gaze.eyes, gaze.blink);
    // The head stays level while the body tilts, as real owls do.
    level.setFromEuler(angles.set(HEAD_DIP * hover - pitch * 0.9, 0, 0, 'YXZ'));
    headTurn.setFromEuler(angles.set(gaze.head.pitch, gaze.head.yaw, gaze.head.roll));
    steadyHead.turn(level.multiply(headTurn));
  };

  // The shanks turn around the knees on top of their animation.
  const tucks = ['L', 'R'].map((side) => {
    const leg = model.scene.getObjectByName(`Bone005${side}_Armature`)!;
    const tuck = new Group();
    tuck.matrixAutoUpdate = false;
    leg.parent!.add(tuck);
    tuck.add(leg);
    return { tuck, leg };
  });
  const tuckLegs = (angle: number) => {
    for (const { tuck, leg } of tucks) {
      tuck.matrix
        .makeTranslation(leg.position)
        .multiply(turned.makeRotationX(angle))
        .multiply(back.makeTranslation(-leg.position.x, -leg.position.y, -leg.position.z));
    }
  };
  const turned = new Matrix4();
  const back = new Matrix4();

  const flap = (seconds: number, { effort }: Pick<FlightPose, 'effort'>) => {
    const phase = beat.time / clip.duration;
    // Gliding means: finish the beat, then hold the wings level.
    const nearLevel = 1 - MathUtils.smoothstep(Math.abs(phase - WINGS_LEVEL), 0.02, 0.12);
    const speed = MathUtils.lerp(1, 0.03, nearLevel * (1 - effort)) * MathUtils.lerp(0.9, 1.15, effort);
    steadyHead.animate(() => mixer.update(seconds * speed));
    tuckLegs(TUCK);
    // The body bobs with every beat. Up close that would shake the face too much.
    model.scene.position.y = (middleHeight - hips.position.y) * SCALE * CALM_BODY;
    const next = beat.time / clip.duration;
    if (phase < DOWNSTROKE && next >= DOWNSTROKE) onWingbeat(1 / Math.max(1, bird.position.length() / 4));
    const beatPressure = Math.cos((next - 0.8) * Math.PI * 2);
    plumage.setPressure(MathUtils.lerp(0.5, beatPressure, effort) * FEATHER_BEND);
  };

  const swingLetter = (seconds: number) => {
    beak.getWorldPosition(hold);
    if (!settled || seconds === 0) {
      lastHold.copy(hold);
      lastVelocity.set(0, 0, 0);
      settled = true;
    }
    if (seconds > 0) {
      velocity.subVectors(hold, lastHold).divideScalar(seconds);
      const pushX = MathUtils.clamp((velocity.x - lastVelocity.x) / seconds, -12, 12);
      const pushZ = MathUtils.clamp((velocity.z - lastVelocity.z) / seconds, -12, 12);
      swing.speedZ += (-GRAVITY * swing.z - DAMPING * swing.speedZ - pushX) * seconds;
      swing.speedX += (-GRAVITY * swing.x - DAMPING * swing.speedX + pushZ) * seconds;
      swing.z += swing.speedZ * seconds;
      swing.x += swing.speedX * seconds;
      lastHold.copy(hold);
      lastVelocity.copy(velocity);
    }
    letter.position.copy(hold);
    letter.rotation.set(
      MathUtils.clamp(swing.x, -0.6, 0.6),
      bird.rotation.y * 0.8 + gaze.head.yaw,
      MathUtils.clamp(swing.z, -0.6, 0.6) + gaze.head.roll * 0.35,
    );
  };

  return {
    object,
    featherShapes: plumage.shapes,
    takeLetter() {
      object.add(letter);
      letter.scale.setScalar(LETTER_WIDTH);
      holdsLetter = true;
      settled = false;
      away = 0;
    },
    /** The owl lets go, waits for a moment and flies off. */
    releaseLetter() {
      holdsLetter = false;
    },
    /** Flies along a path of its own, without a letter. */
    follow({ position, yaw, pitch, roll, effort }: FlightPose, size: number, seconds: number) {
      bird.visible = true;
      bird.position.copy(position);
      bird.rotation.set(pitch, yaw, roll);
      bird.scale.setScalar(size);
      flap(seconds, { effort });
      lookAround(seconds, pitch, 0);
      object.updateMatrixWorld(true);
    },
    /** @param progress 0 to 1 along the flight, @param time seconds for the hovering sway */
    update(progress: number, time: number, seconds: number) {
      const pose = flightPose(progress);
      const hover = MathUtils.smoothstep(progress, 0.85, 1);
      bird.position.copy(pose.position);
      bird.position.x += Math.sin(time * 0.9) * 0.05 * hover;
      bird.position.y += Math.sin(time * 1.3) * 0.03 * hover;
      if (!holdsLetter) {
        away += seconds;
        const leaving = Math.max(0, away - 0.35);
        bird.position.y += 1.5 * leaving * leaving;
        bird.position.z -= 0.9 * leaving * leaving;
        bird.visible = away < 2.6;
      } else {
        bird.visible = true;
      }
      if (!bird.visible) return;
      bird.scale.setScalar(1);
      bird.rotation.set(pose.pitch, pose.yaw + Math.sin(time * 0.7) * 0.06 * hover, pose.roll);
      flap(seconds, pose);
      lookAround(seconds, pose.pitch, hover);
      object.updateMatrixWorld(true);
      if (holdsLetter) swingLetter(seconds);
    },
  };
}
