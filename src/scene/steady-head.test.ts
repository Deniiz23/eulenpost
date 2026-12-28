import { AnimationClip, AnimationMixer, Euler, Object3D, Quaternion, QuaternionKeyframeTrack, Vector3 } from 'three';
import { expect, it } from 'vitest';
import { createSteadyHead } from './steady-head';

const DOWN = new Quaternion().setFromEuler(new Euler(0.3, 0, 0));

it('does not add up its turn while the animation holds still', () => {
  const body = new Object3D();
  const head = new Object3D();
  head.name = 'head';
  body.add(head);
  const still = new QuaternionKeyframeTrack('head.quaternion', [0, 1], [0, 0, 0, 1, 0, 0, 0, 1]);
  const mixer = new AnimationMixer(head);
  mixer.clipAction(new AnimationClip('still', 1, [still])).play();
  const steadyHead = createSteadyHead(head, body);

  for (let frame = 0; frame < 120; frame += 1) {
    steadyHead.animate(() => mixer.update(1 / 60));
    steadyHead.turn(DOWN);
    expect(head.rotation.x).toBeCloseTo(0.3);
  }
});

it('turns around the axes of the frame, whatever the bones in between do', () => {
  const frame = new Object3D();
  const neck = new Object3D();
  const head = new Object3D();
  neck.rotation.set(0.7, -1.1, 0.4);
  head.rotation.set(-0.2, 0.5, 0.9);
  frame.add(neck.add(head));
  const rest = new Vector3(0, 0, 1).applyQuaternion(head.getWorldQuaternion(new Quaternion()));

  createSteadyHead(head, frame).turn(DOWN);
  const turned = new Vector3(0, 0, 1).applyQuaternion(head.getWorldQuaternion(new Quaternion()));
  expect(turned.distanceTo(rest.applyQuaternion(DOWN))).toBeCloseTo(0);
});
