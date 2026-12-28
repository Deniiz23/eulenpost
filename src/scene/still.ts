import { CALM } from './finale';
import type { Stage, StageEvents } from './stage';

/** Pictures instead of the 3D scene: for browsers without WebGL and for people who want less motion. */
export function createStill({ onArrival }: StageEvents): Stage {
  const { classList } = document.body;
  classList.add('is-still');
  let flight: number | undefined;
  return {
    launchOwl() {
      classList.remove('is-home');
      classList.add('has-owl');
      flight = window.setTimeout(onArrival, 1200);
    },
    async openLetter() {
      classList.remove('has-owl');
    },
    sendAnswer: () => new Promise((done) => window.setTimeout(done, 1300)),
    bangs: [],
    async prepare() {},
    celebrate(award) {
      classList.toggle('is-in-hall', award !== undefined && award.seconds >= CALM.arrive);
    },
    hideLetter() {},
    rest() {
      window.clearTimeout(flight);
      classList.remove('has-owl');
      classList.add('is-home');
    },
  };
}
