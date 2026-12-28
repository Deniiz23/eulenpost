import { type Object3D, Quaternion } from 'three';

/**
 * Turns an animated head on top of its animation.
 *
 * The AnimationMixer skips bones whose value did not change since the last frame.
 * A turn left in the bone would therefore add up and make the head jerk, so it is
 * taken out before every mixer update and put back afterwards.
 *
 * @param frame the parent whose axes the turn refers to
 */
export function createSteadyHead(head: Object3D, frame: Object3D) {
  const animated = head.quaternion.clone();
  const parent = new Quaternion();
  const undo = new Quaternion();

  return {
    animate(updateMixer: () => void) {
      head.quaternion.copy(animated);
      updateMixer();
      animated.copy(head.quaternion);
    },
    turn(rotation: Quaternion) {
      parent.identity();
      for (let node = head.parent; node && node !== frame; node = node.parent) parent.premultiply(node.quaternion);
      head.quaternion.copy(undo.copy(parent).invert()).multiply(rotation).multiply(parent).multiply(animated);
    },
  };
}
