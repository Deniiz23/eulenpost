import { storage } from './storage';

const KEY = 'accepted';
const UNSENT = 'unsent';

/** Without a storage the invitation starts from the beginning on the next visit. */
let noted: string | null = null;
const read = () => noted ?? storage.get(KEY);
const note = (value: string) => {
  noted = value;
  storage.set(KEY, value);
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
