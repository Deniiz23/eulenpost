const PREFIX = 'draft-';

/** Private windows may refuse the storage, then a draft lasts until the page closes. */
const drafted = new Map<string, string>();
try {
  for (const [key, text] of Object.entries(localStorage)) if (key.startsWith(PREFIX)) drafted.set(key.slice(PREFIX.length), text);
} catch (error) {
  console.warn(error);
}

/** Unfinished tips and texts that have not reached the server yet. */
export const drafts = {
  names: () => [...drafted.keys()],
  get: (name: string) => drafted.get(name),
  /** Undefined deletes the draft. */
  set(name: string, text: string | undefined) {
    if (text === undefined) drafted.delete(name);
    else drafted.set(name, text);
    try {
      if (text === undefined) localStorage.removeItem(PREFIX + name);
      else localStorage.setItem(PREFIX + name, text);
    } catch (error) {
      console.warn(error);
    }
  },
};
