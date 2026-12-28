/** Milliseconds. */
const PER_LETTER = 46;
const BETWEEN_WORDS = 45;
const AFTER_SENTENCE = 260;
const BETWEEN_BLOCKS = 420;

/** The sound of the quill. */
export interface Quill {
  write(letters: number, seconds: number): void;
  lift(): void;
}

export interface Word {
  text: string;
  delay: number;
  duration: number;
}

/** When the quill writes which word, for texts that follow one another. */
export function planWriting(texts: readonly string[], pause = BETWEEN_BLOCKS) {
  let now = 0;
  const blocks = texts.map((text) => {
    const words = text.split(' ').map((word): Word => {
      const planned = { text: word, delay: now, duration: word.length * PER_LETTER };
      now += planned.duration + (/[.,]$/.test(word) ? AFTER_SENTENCE : BETWEEN_WORDS);
      return planned;
    });
    now += pause;
    return words;
  });
  return { blocks, duration: now };
}

/**
 * Lets a page of the letter write itself. The stylesheet draws the words in.
 * @param lines elements of the page and their texts, in reading order
 */
export function createWriting(page: HTMLElement, lines: readonly (readonly [HTMLElement, string])[], quill: Quill, pause?: number) {
  const words = new Map<EventTarget | null, Word>();
  const { blocks, duration } = planWriting(lines.map(([, text]) => text), pause);
  blocks.forEach((block, i) => {
    const spans = block.flatMap((word) => {
      const { text, delay, duration: time } = word;
      const span = document.createElement('span');
      span.className = 'word';
      span.textContent = text;
      span.style.setProperty('--delay', `${delay}ms`);
      span.style.setProperty('--time', `${time}ms`);
      words.set(span, word);
      return [span, ' '];
    });
    lines[i]![0].replaceChildren(...spans);
  });

  // The start of each CSS animation triggers its sound, so both stay in sync. A page written anew has other words.
  page.onanimationstart = ({ animationName, target }) => {
    const word = animationName === 'write' && words.get(target);
    if (word) quill.write(word.text.length, word.duration / 1000);
  };

  let timer: number | undefined;
  const finish = () => {
    window.clearTimeout(timer);
    quill.lift();
    page.classList.remove('is-writing');
    page.classList.add('is-written');
  };
  return {
    clear() {
      window.clearTimeout(timer);
      quill.lift();
      page.classList.remove('is-writing', 'is-written');
    },
    write() {
      page.classList.remove('is-written');
      page.classList.add('is-writing');
      timer = window.setTimeout(finish, duration);
    },
    finish,
  };
}
