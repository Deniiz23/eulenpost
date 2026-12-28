/** The scene of the demo that runs in this page, see `demo-game.ts`. Null in the real app. */
export const DEMO = new URLSearchParams(globalThis.location?.search).get('demo');

/** The demo must not touch what this device remembers about a real game, and forgets everything with its tab. */
const place = () => (DEMO === null ? localStorage : sessionStorage);

/** Private windows can refuse the storage. Then nothing is remembered. */
export const storage = {
  entries(): [string, string][] {
    try {
      return Object.entries(place());
    } catch {
      return [];
    }
  },
  get(key: string) {
    try {
      return place().getItem(key);
    } catch {
      return null;
    }
  },
  /** Undefined removes the entry. */
  set(key: string, value: string | undefined) {
    try {
      if (value === undefined) place().removeItem(key);
      else place().setItem(key, value);
    } catch (error) {
      console.warn(error);
    }
  },
};

const SCENE_KEY = 'demo';
/** For the page `/demo`: the next scene starts from the beginning, even if it is the same one. */
export const endScene = () => {
  try {
    sessionStorage.removeItem(SCENE_KEY);
  } catch (error) {
    console.warn(error);
  }
};
// Another language is another scene too.
if (DEMO !== null && storage.get(SCENE_KEY) !== location.search) {
  for (const [key] of storage.entries()) storage.set(key, undefined);
  storage.set(SCENE_KEY, location.search);
}
