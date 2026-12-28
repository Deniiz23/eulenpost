import { storage } from './storage';

const PREFIX = 'draft-';

/** Without a storage a draft lasts until the page closes. */
const drafted = new Map(storage.entries().flatMap(([key, text]) => (key.startsWith(PREFIX) ? [[key.slice(PREFIX.length), text] as const] : [])));

/** Unfinished tips and texts that have not reached the server yet. */
export const drafts = {
  names: () => [...drafted.keys()],
  get: (name: string) => drafted.get(name),
  /** Undefined deletes the draft. */
  set(name: string, text: string | undefined) {
    if (text === undefined) drafted.delete(name);
    else drafted.set(name, text);
    storage.set(PREFIX + name, text);
  },
};
