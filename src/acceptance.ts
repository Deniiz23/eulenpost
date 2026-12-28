const KEY = 'accepted';
const UNSENT = 'unsent';

/** localStorage can be unavailable in private windows. Then the invitation starts from the beginning on the next visit. */
let noted: string | null = null;
const read = () => {
  try {
    return noted ?? localStorage.getItem(KEY);
  } catch {
    return noted;
  }
};
const note = (value: string) => {
  noted = value;
  try {
    localStorage.setItem(KEY, value);
  } catch (error) {
    console.warn(error);
  }
};

export const acceptance = {
  get given() {
    return read() !== null;
  },
  /** Given on this device, but the server does not know it yet. */
  get isUnsent() {
    return read() === UNSENT;
  },
  give: () => note(UNSENT),
  arrive: () => note(new Date().toISOString()),
};
