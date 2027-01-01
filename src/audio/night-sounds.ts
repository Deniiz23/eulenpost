import type { Bang } from '../scene/fireworks';
import dragon from './dragon.mp3';
import waltz from './waltz.mp3';

/** The waltz comes from `tools/music`, the voice of the dragon from `tools/dragon`. Everything else is synthesised here. */

/** An optional recording that replaces the waltz. Not in Git, see `tools/music/README.md`. */
const TITLE = `${import.meta.env.BASE_URL}audio/title.mp3`;

/** Seconds. The file starts MARGIN before the first bar, see `tools/music/render.py`. The loop starts in the middle of that. */
const MARGIN = 0.5;
const LEAD = MARGIN / 2;
const LOOP_SECONDS = (48 * 3 * 60) / 126;
const MUSIC_VOLUME = 0.34;
/** Factor for the music while other sounds play, about -5 dB. At -10 dB it sounds as if the music had stopped. */
const DUCKED = 0.55;
/** Bells and choir are written in E minor, the waltz is a whole tone lower. */
const WALTZ_TUNING = 2 ** (-2 / 12);

const createNoise = (context: AudioContext) => {
  const buffer = context.createBuffer(1, context.sampleRate * 3, context.sampleRate);
  const samples = buffer.getChannelData(0);
  for (let i = 0; i < samples.length; i += 1) samples[i] = Math.random() * 2 - 1;
  return buffer;
};

/** Embers that crackle: hundreds of tiny clicks, dense at first, then fewer and fewer. */
const createCrackle = (context: AudioContext) => {
  const buffer = context.createBuffer(1, context.sampleRate * 3, context.sampleRate);
  const samples = buffer.getChannelData(0);
  for (let i = 0; i < 420; i += 1) {
    const [at, loud, length] = [Math.floor(Math.random() ** 2 * (samples.length - 400)), 0.8 * Math.random() ** 3, 40 + Math.random() * 300];
    for (let j = 0; j < length; j += 1) samples[at + j]! += (Math.random() * 2 - 1) * loud * (1 - j / length) ** 3;
  }
  return buffer;
};

/** How a sound changes over time: seconds, hertz and volume. */
type Steps = readonly (readonly [at: number, frequency: number, volume: number])[];

/** Reverb of a wide valley: decaying noise as impulse response. */
const createValley = (context: AudioContext) => {
  const length = context.sampleRate * 2.8;
  const buffer = context.createBuffer(2, length, context.sampleRate);
  for (let channel = 0; channel < 2; channel += 1) {
    const samples = buffer.getChannelData(channel);
    for (let i = 0; i < length; i += 1) samples[i] = (Math.random() * 2 - 1) * (1 - i / length) ** 3.2;
  }
  return new ConvolverNode(context, { buffer });
};

export function createNightSounds() {
  // Otherwise the silent switch of an iPhone turns off everything.
  if ('audioSession' in navigator) (navigator.audioSession as { type: string }).type = 'playback';
  const context = new AudioContext();
  const noise = createNoise(context);
  const embers = createCrackle(context);
  const output = new DynamicsCompressorNode(context, { threshold: -14, ratio: 4 });
  const valley = createValley(context);
  const master = new GainNode(context);
  output.connect(master).connect(context.destination);
  let wanted = false;
  let windBlows = false;
  let suspendTimer: number | undefined;
  // A hidden tab is silent. iOS also needs `resume` after a phone call.
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) void context.suspend();
    else if (wanted) context.resume().catch(console.warn);
  });
  /** The clock of a suspended context stands still: everything scheduled meanwhile would play at once later. */
  const asleep = () => context.state !== 'running';
  valley.connect(new GainNode(context, { gain: 0.5 })).connect(output);

  const startWind = () => {
    const now = context.currentTime;
    const source = new AudioBufferSourceNode(context, { buffer: noise, loop: true });
    const filter = new BiquadFilterNode(context, { type: 'bandpass', frequency: 340, Q: 0.7 });
    const level = new GainNode(context, { gain: 0 });
    level.gain.setValueAtTime(0, now);
    level.gain.linearRampToValueAtTime(0.085, now + 3);
    // Slow gusts.
    const gust = new OscillatorNode(context, { frequency: 0.11 });
    gust.connect(new GainNode(context, { gain: 150 })).connect(filter.frequency);
    gust.connect(new GainNode(context, { gain: 0.03 })).connect(level.gain);
    source.connect(filter).connect(level).connect(output);
    source.start();
    gust.start();
  };

  const hootNote = (start: number, seconds: number, volume: number) => {
    const level = new GainNode(context, { gain: 0 });
    level.gain.setValueAtTime(0, start);
    level.gain.linearRampToValueAtTime(volume, start + 0.07);
    level.gain.setValueAtTime(volume, start + seconds * 0.55);
    level.gain.exponentialRampToValueAtTime(0.0001, start + seconds);
    level.connect(output);
    level.connect(valley);
    for (const [ratio, share] of [[1, 1], [2, 0.13], [3, 0.04]] as const) {
      const tone = new OscillatorNode(context, { frequency: 330 * ratio });
      tone.frequency.setValueAtTime(318 * ratio, start);
      tone.frequency.linearRampToValueAtTime(352 * ratio, start + seconds * 0.35);
      tone.frequency.linearRampToValueAtTime(312 * ratio, start + seconds);
      tone.connect(new GainNode(context, { gain: share })).connect(level);
      tone.start(start);
      tone.stop(start + seconds);
    }
  };

  /** A short burst of filtered noise. */
  const burst = (start: number, seconds: number, volume: number, type: BiquadFilterType, frequency: number, Q = 0.8, to: AudioNode = output) => {
    if (asleep()) return;
    const source = new AudioBufferSourceNode(context, { buffer: noise });
    const level = new GainNode(context, { gain: 0 });
    level.gain.setValueAtTime(0, start);
    level.gain.linearRampToValueAtTime(volume, start + Math.min(0.012, seconds * 0.3));
    level.gain.exponentialRampToValueAtTime(0.0001, start + seconds);
    source.connect(new BiquadFilterNode(context, { type, frequency, Q })).connect(level).connect(to);
    source.start(start, Math.random() * 2, seconds);
  };

  /** Bells and voices are scheduled seconds ahead. They share this gain node, so that `hush` can fade them out. */
  const createMagic = () => {
    const level = new GainNode(context);
    level.connect(output);
    level.connect(valley);
    return level;
  };
  let magic = createMagic();

  const bell = (start: number, frequency: number, volume: number) => {
    for (const [ratio, share, seconds] of [[1, 1, 1.6], [2.76, 0.32, 0.7], [5.4, 0.12, 0.3]] as const) {
      const level = new GainNode(context, { gain: 0 });
      level.gain.setValueAtTime(0, start);
      level.gain.linearRampToValueAtTime(volume * share, start + 0.004);
      level.gain.exponentialRampToValueAtTime(0.0001, start + seconds);
      const tone = new OscillatorNode(context, { frequency: frequency * ratio * tuning });
      tone.connect(level);
      level.connect(magic);
      tone.start(start);
      tone.stop(start + seconds);
    }
  };

  const paper = new GainNode(context);
  paper.connect(output);

  const music = new GainNode(context, { gain: 0 });
  music.connect(output);
  const load = async (url: string) => context.decodeAudioData(await (await fetch(url)).arrayBuffer());
  // The title ends with its own fade-out and starts again. The waltz file is cut from an endless loop:
  // any section of exactly LOOP_SECONDS repeats without a seam, wherever the decoder starts.
  let tuning = 1;
  const track = load(TITLE).then(
    (buffer) => ({ buffer, loopStart: 0, loopEnd: buffer.duration, begin: 0 }),
    async () => {
      tuning = WALTZ_TUNING;
      return { buffer: await load(waltz), loopStart: LEAD, loopEnd: LEAD + LOOP_SECONDS, begin: MARGIN };
    },
  );
  // Avoids an unhandled rejection. `playMusic` reports the failure.
  track.catch(() => {});
  /** Starts the music at its first bar. Called once: from then on it loops and only gets quieter. */
  const playMusic = async () => {
    const { begin, ...tape } = await track;
    const player = new AudioBufferSourceNode(context, { ...tape, loop: true });
    player.connect(music);
    const start = context.currentTime + 0.4;
    music.gain.cancelScheduledValues(context.currentTime);
    music.gain.setValueAtTime(0, start);
    music.gain.linearRampToValueAtTime(MUSIC_VOLUME, start + 1.5);
    player.start(start, begin);
  };
  /** Lowers the music for some seconds, then raises it again. */
  const duckMusic = (seconds: number) => {
    const now = context.currentTime;
    music.gain.cancelScheduledValues(now);
    music.gain.setValueAtTime(music.gain.value, now);
    music.gain.linearRampToValueAtTime(MUSIC_VOLUME * DUCKED, now + 0.6);
    music.gain.setValueAtTime(MUSIC_VOLUME * DUCKED, now + seconds);
    music.gain.linearRampToValueAtTime(MUSIC_VOLUME, now + seconds + 3);
  };

  /** Many voices on one chord, that swell and fade like a breath. */
  const choir = (start: number, seconds: number, frequencies: readonly number[], volume: number) => {
    const level = new GainNode(context, { gain: 0 });
    level.gain.setValueAtTime(0, start);
    level.gain.linearRampToValueAtTime(volume, start + seconds * 0.55);
    level.gain.linearRampToValueAtTime(0, start + seconds);
    const mouth = new BiquadFilterNode(context, { type: 'lowpass', frequency: 500, Q: 0.5 });
    mouth.frequency.setValueAtTime(420, start);
    mouth.frequency.linearRampToValueAtTime(2100, start + seconds * 0.6);
    mouth.frequency.linearRampToValueAtTime(500, start + seconds);
    mouth.connect(level);
    level.connect(magic);
    for (const frequency of frequencies) {
      for (const detune of [-5, 4]) {
        const voice = new OscillatorNode(context, { type: 'triangle', frequency: frequency * tuning, detune });
        const vibrato = new OscillatorNode(context, { frequency: 4.4 + Math.random() });
        vibrato.connect(new GainNode(context, { gain: 7 })).connect(voice.detune);
        voice.connect(new GainNode(context, { gain: 1 / frequencies.length })).connect(mouth);
        for (const tone of [voice, vibrato]) {
          tone.start(start);
          tone.stop(start + seconds);
        }
      }
    }
  };

  const follow = (start: number, steps: Steps, frequency: AudioParam, level: AudioParam) =>
    steps.forEach(([at, hertz, volume], i) => {
      frequency[i ? 'exponentialRampToValueAtTime' : 'setValueAtTime'](hertz, start + at);
      level[i ? 'linearRampToValueAtTime' : 'setValueAtTime'](volume, start + at);
    });
  /** Moving air: noise through a filter that wanders. */
  const air = (start: number, type: BiquadFilterType, Q: number, steps: Steps) => {
    const source = new AudioBufferSourceNode(context, { buffer: noise, loop: true });
    const filter = new BiquadFilterNode(context, { type, Q });
    const level = new GainNode(context, { gain: 0 });
    follow(start, steps, filter.frequency, level.gain);
    source.connect(filter).connect(level).connect(magic);
    source.start(start, Math.random() * 2);
    source.stop(start + steps.at(-1)![0]);
  };
  /** A tone that glides, and trembles by so many cents, so many times a second. */
  const glide = (start: number, type: OscillatorType, steps: Steps, [cents, hertz]: readonly [number, number] = [0, 1]) => {
    const tone = new OscillatorNode(context, { type });
    const tremble = new OscillatorNode(context, { frequency: hertz });
    const level = new GainNode(context, { gain: 0 });
    follow(start, steps, tone.frequency, level.gain);
    tremble.connect(new GainNode(context, { gain: cents })).connect(tone.detune);
    tone.connect(level).connect(magic);
    for (const part of [tone, tremble]) {
      part.start(start);
      part.stop(start + steps.at(-1)![0]);
    }
  };
  const crackle = (start: number, volume: number, playbackRate = 1) => {
    const source = new AudioBufferSourceNode(context, { buffer: embers, playbackRate });
    source.connect(new BiquadFilterNode(context, { type: 'highpass', frequency: 1500 })).connect(new GainNode(context, { gain: volume })).connect(magic);
    source.start(start);
  };

  /** A rocket hisses and whistles, higher and higher. On a long flight it first comes past the listener. */
  const whizz = (start: number, seconds: number, strength: number) => {
    const passes = seconds > 1.6 && seconds * 0.45;
    air(start, 'bandpass', 1, [
      [0, 500, 0],
      [0.05, 900, 0.7 * strength],
      [0.3, 1500, 0.32 * strength],
      ...(passes ? ([[passes - 0.12, 3200, 0.8 * strength], [passes + 0.12, 1400, 0.55 * strength], [passes + 0.5, 1700, 0.28 * strength]] as const) : []),
      [seconds, 4200, 0.2 * strength],
      [seconds + 0.03, 4200, 0],
    ]);
    glide(start, 'sine', [
      [0, 620, 0],
      [0.12, 850, 0.05 * strength],
      ...(passes ? ([[passes - 0.12, 2300, 0.09 * strength], [passes + 0.12, 1300, 0.07 * strength]] as const) : []),
      [seconds * 0.92, 2800, 0.045 * strength],
      [seconds, 3000, 0],
    ], [55, 13]);
  };
  /** A burst under the ceiling of the hall. */
  const bang = (start: number, strength: number) => {
    // Phone speakers barely play low frequencies, so the mid range carries the bang.
    glide(start, 'triangle', [[0, 260, 0], [0.008, 230, 0.3 * strength], [0.12, 95, 0.18 * strength], [0.5, 55, 0.05 * strength], [0.7, 50, 0]]);
    air(start, 'bandpass', 0.4, [[0, 1500, 0], [0.006, 1400, 0.6 * strength], [0.08, 650, 0.45 * strength], [0.35, 320, 0.2 * strength], [1.7, 180, 0]]);
    burst(start, 0.05, 0.3 * strength, 'highpass', 2200, 0.8, magic);
    crackle(start + 0.12, 0.4 * strength, 1.2);
  };
  /** A wheel touches down, springs up again and whirrs on. */
  const hop = (start: number, strength: number) => {
    glide(start, 'triangle', [[0, 240, 0], [0.02, 260, 0.13 * strength], [0.16, 560, 0.07 * strength], [0.22, 620, 0]]);
    air(start, 'bandpass', 2, [...Array.from({ length: 12 }, (_, i) => [i * 0.045, i % 2 ? 2700 : 1500, (i % 2 ? 0.5 : 0.1) * strength] as const), [0.56, 1800, 0]]);
  };
  const beat = (start: number) => air(start, 'lowpass', 0.6, [[0, 160, 0], [0.13, 520, 0.6], [0.5, 110, 0]]);
  let growl: AudioBuffer | undefined;
  load(dragon).then((buffer) => (growl = buffer), console.warn);
  /** The dragon falls silent when it bursts, at `end`. */
  const roar = (start: number, strength: number, playbackRate: number, end: number) => {
    if (!growl) return;
    const voice = new AudioBufferSourceNode(context, { buffer: growl, playbackRate });
    const level = new GainNode(context, { gain: 0.8 * strength });
    level.gain.setValueAtTime(0.8 * strength, end);
    level.gain.linearRampToValueAtTime(0, end + 0.15);
    voice.connect(level).connect(magic);
    voice.start(start);
    voice.stop(end + 0.15);
  };

  return {
    /** The wax seal breaks. */
    crack() {
      const now = context.currentTime;
      burst(now, 0.05, 0.75, 'highpass', 1900);
      burst(now + 0.035, 0.09, 0.4, 'bandpass', 950, 1.5);
      burst(now, 0.16, 0.5, 'lowpass', 210);
      for (let i = 0; i < 6; i += 1) burst(now + 0.09 + Math.random() * 0.35, 0.03, 0.14, 'bandpass', 2400 + Math.random() * 2600, 3);
    },
    /** Heavy paper moves, by default sliding out of the envelope and unfolding twice. Soft and low, so nobody takes it for the quill. */
    rustle(folds: readonly number[] = [0, 0.95, 1.4]) {
      if (asleep()) return;
      for (const fold of folds) {
        const start = context.currentTime + fold;
        const source = new AudioBufferSourceNode(context, { buffer: noise });
        const body = new BiquadFilterNode(context, { type: 'bandpass', frequency: 380, Q: 0.6 });
        body.frequency.setValueAtTime(380, start);
        body.frequency.exponentialRampToValueAtTime(1150, start + 0.28);
        body.frequency.exponentialRampToValueAtTime(420, start + 0.6);
        const level = new GainNode(context, { gain: 0 });
        level.gain.setValueAtTime(0, start);
        level.gain.linearRampToValueAtTime(0.16, start + 0.22);
        level.gain.linearRampToValueAtTime(0, start + 0.6);
        source.connect(body).connect(new BiquadFilterNode(context, { type: 'lowpass', frequency: 1700 })).connect(level).connect(output);
        source.start(start, Math.random() * 2, 0.6);
      }
    },
    /** The quill writes one word: about a stroke for every other letter, down and up in turn, and silence until the next word. */
    write(letters: number, seconds: number) {
      if (asleep()) return;
      const now = context.currentTime;
      paper.gain.cancelScheduledValues(now);
      paper.gain.setValueAtTime(1, now);
      const strokes = Math.max(1, Math.round(letters / 2));
      const each = seconds / strokes;
      for (let i = 0; i < strokes; i += 1) {
        const down = i % 2 === 0;
        burst(now + i * each, each * 0.92, (down ? 0.11 : 0.07) * (0.8 + Math.random() * 0.4), 'bandpass', (down ? 2700 : 3700) + Math.random() * 700, 1.4, paper);
      }
    },
    /** Also ends a word that was cut short. */
    lift() {
      paper.gain.setTargetAtTime(0, context.currentTime, 0.02);
    },
    /** The hot wax is pressed onto the parchment. */
    stamp() {
      const now = context.currentTime;
      burst(now, 0.22, 0.5, 'lowpass', 150);
      burst(now + 0.01, 0.07, 0.14, 'bandpass', 700, 1);
    },
    /** The fire that burns the parchment, with or without the owl that rises from it. Times as in `silver-owl.ts`. */
    enchant(byOwl = true) {
      if (asleep()) return;
      const now = context.currentTime;
      const seconds = byOwl ? 5 : 2.9;
      duckMusic(seconds);
      // Cold fire: filtered noise that rises and falls, without crackling.
      air(now, 'bandpass', 1.1, [[0, 300, 0], [seconds * 0.32, 1688, 0.16], [seconds * 0.4, 2600, 0.141], [seconds, 500, 0]]);

      // Open fifths go with any chord the music has reached by now.
      choir(now + 0.1, 3.2, [164.8, 246.9, 329.6], 0.12);
      if (byOwl) choir(now + 1.7, 4.6, [164.8, 246.9, 329.6, 493.9, 659.3], 0.15);
      // High, quiet bells for the sparks, more of them with the owl.
      const scale = [1318.5, 1568, 1760, 1975.5, 2349.3, 2637, 3136, 3520];
      const count = byOwl ? 26 : 14;
      for (let i = 0; i < count; i += 1) {
        const share = i / count;
        bell(now + 0.5 + share ** 0.8 * (seconds - 0.8) + Math.random() * 0.09, scale[Math.min(7, Math.floor(share * 5 + Math.random() * 3))]!, 0.012 + Math.random() * 0.012);
      }
    },
    /** Fades out whatever is still scheduled. */
    hush() {
      magic.gain.setValueAtTime(1, context.currentTime);
      magic.gain.linearRampToValueAtTime(0, context.currentTime + 0.5);
      magic = createMagic();
      // Raises the music again, `duckMusic` has lowered it.
      if (!windBlows) return;
      music.gain.cancelScheduledValues(context.currentTime);
      music.gain.setValueAtTime(music.gain.value, context.currentTime);
      music.gain.linearRampToValueAtTime(MUSIC_VOLUME, context.currentTime + 2);
    },
    /** A choir swells while we follow the owl, and bells rise when we reach the cup after `arrival` seconds. */
    award(arrival: number) {
      if (asleep()) return;
      const now = context.currentTime;
      duckMusic(arrival + 3.5);
      choir(now + 0.2, arrival + 0.6, [164.8, 246.9, 329.6, 493.9], 0.14);
      choir(now + arrival - 0.3, 4.2, [164.8, 246.9, 329.6, 493.9, 659.3, 987.8], 0.2);
      for (let i = 0; i < 16; i += 1) bell(now + 0.5 + (i / 16) * (arrival - 0.8) + Math.random() * 0.1, [1318.5, 1568, 1975.5, 2349.3, 2637][Math.floor(Math.random() * 5)]!, 0.01 + i * 0.0008);
      [329.6, 493.9, 659.3, 987.8, 1318.5, 1975.5, 2637].forEach((tone, i) => bell(now + arrival + i * 0.11, tone, 0.09 - i * 0.007));
    },
    /** The ceremony begins: the music stays low for `seconds`, with a low choir under it. */
    dim(seconds: number) {
      if (asleep()) return;
      duckMusic(seconds + 4);
      choir(context.currentTime + 0.2, Math.min(seconds, 9), [82.4, 123.5, 164.8], 0.09);
    },
    /** Gems fall into the hourglasses: a bell that climbs with every evening, and deeper ones for the questions of the last. */
    count(step: number, isLast: boolean) {
      if (asleep()) return;
      const now = context.currentTime;
      const tone = [329.6, 392, 493.9, 587.3, 659.3, 784, 987.8, 1174.7, 1318.5, 1568][step % 10]!;
      bell(now, tone, isLast ? 0.1 : 0.07);
      if (isLast) {
        bell(now, tone / 2, 0.07);
        burst(now, 0.3, 0.4, 'lowpass', 90, 0.8, magic);
      }
      for (let i = 0; i < 5; i += 1) burst(now + 0.05 + Math.random() * 0.4, 0.025, 0.05, 'bandpass', 4200 + Math.random() * 3000, 4, magic);
    },
    /** The great doors swing open within `seconds`: old hinges, and the leaves come to rest against the walls. */
    doors(seconds: number) {
      if (asleep()) return;
      const now = context.currentTime;
      burst(now, seconds, 0.16, 'bandpass', 180, 6, magic);
      burst(now + 0.2, seconds - 0.4, 0.07, 'bandpass', 620, 9, magic);
      burst(now + seconds - 0.1, 0.5, 0.5, 'lowpass', 80, 0.8, magic);
    },
    /** The candles go out one after the other, within `seconds`. */
    snuff(seconds: number) {
      if (asleep()) return;
      const now = context.currentTime;
      for (let i = 0; i < 14; i += 1) burst(now + (i / 14) * seconds + Math.random() * 0.1, 0.22, 0.05, 'highpass', 3200 - i * 120, 0.8, magic);
    },
    /** Two heartbeats, before the last evening is counted. */
    heartbeat() {
      const now = context.currentTime;
      for (const beat of [0.25, 1.2]) {
        burst(now + beat, 0.2, 0.55, 'lowpass', 70, 0.8, magic);
        burst(now + beat + 0.26, 0.24, 0.4, 'lowpass', 60, 0.8, magic);
      }
    },
    /** The winner is known: a choir over the lowered music. */
    cheer() {
      if (asleep()) return;
      const now = context.currentTime;
      duckMusic(5);
      choir(now, 8, [164.8, 246.9, 329.6, 493.9, 659.3, 987.8], 0.16);
    },
    /** The fireworks in the great hall. Every rocket ends in the burst of the same number, the dragon flies from its first roar to the finale. */
    fireworks(bangs: readonly Bang[]) {
      if (asleep()) return;
      const now = context.currentTime;
      const all = (kind: Bang['kind']) => bangs.filter((one) => one.kind === kind);
      duckMusic(bangs.at(-1)!.at);
      const bursts = all('burst');
      all('rocket').forEach(({ at, strength }, i) => whizz(now + at, bursts[i]!.at - at, strength));
      bursts.forEach(({ at, strength }) => bang(now + at, strength));
      all('wheel').forEach(({ at, strength }) => hop(now + at, strength));
      const roars = all('roar');
      for (const { at, strength } of all('finale')) {
        const end = now + at;
        // The second roar is a little higher.
        roars.forEach((one, i) => roar(now + one.at, one.strength, i ? 1.15 : 1, end));
        for (let wings = now + roars[0]!.at + 0.55; wings < end - 0.8; wings += 0.68) beat(wings);
        // The dragon rushes towards the listener and bursts.
        air(end - 0.8, 'lowpass', 0.6, [[0, 180, 0], [0.6, 900, 0.35 * strength], [0.76, 3000, 0.5 * strength], [0.8, 3000, 0]]);
        bang(end, 0.75 * strength);
        glide(end, 'sine', [[0, 90, 0], [0.05, 82, 0.25 * strength], [0.5, 45, 0.16 * strength], [1.6, 32, 0]]);
        air(end, 'bandpass', 0.4, [[0, 2200, 0], [0.06, 2200, 0.45 * strength], [0.2, 1000, 0.5 * strength], [0.8, 450, 0.28 * strength], [2.6, 200, 0]]);
        crackle(end + 0.1, 0.5 * strength);
        crackle(end + 0.7, 0.4 * strength, 0.8);
        for (let i = 0; i < 12; i += 1) bell(end + 0.35 + i * 0.13 + Math.random() * 0.08, [3520, 3136, 2637, 2349.3, 1975.5, 1568][Math.floor(i / 2)]!, 0.016);
      }
    },
    /** The light of the wish leaves the cup. */
    wish() {
      if (asleep()) return;
      bell(context.currentTime, 1318.5, 0.05);
      bell(context.currentTime + 0.4, 1975.5, 0.045);
      bell(context.currentTime + 0.8, 2637, 0.035);
    },
    /** One bell for each candle that lights up. */
    candles(seconds: number, count: number, each: number) {
      if (asleep()) return;
      const scale = [659.3, 784, 987.8, 1318.5, 1568, 1975.5, 2637];
      for (let i = 0; i < count; i += 1) bell(context.currentTime + seconds + i * each, scale[i % scale.length]!, 0.06);
    },
    /** Has to be called from a tap, otherwise the browser keeps the sound off. */
    async start() {
      wanted = true;
      window.clearTimeout(suspendTimer);
      master.gain.cancelScheduledValues(context.currentTime);
      master.gain.setValueAtTime(1, context.currentTime);
      await context.resume();
      if (windBlows) return;
      windBlows = true;
      startWind();
      playMusic().catch(console.warn);
    },
    /** Until the next `start`. */
    stop() {
      wanted = false;
      master.gain.setValueAtTime(1, context.currentTime);
      master.gain.linearRampToValueAtTime(0, context.currentTime + 0.6);
      suspendTimer = window.setTimeout(() => void context.suspend(), 700);
    },
    hoot(volume = 0.16) {
      // Right after `start` the context is not running yet, so this checks `wanted` instead of its state.
      if (!wanted) return;
      const now = context.currentTime + 0.05;
      hootNote(now, 0.5, volume);
      hootNote(now + 0.75, 0.24, volume * 0.8);
      hootNote(now + 1.02, 0.85, volume);
    },
    wingbeat(strength: number) {
      if (asleep()) return;
      const now = context.currentTime;
      const source = new AudioBufferSourceNode(context, { buffer: noise });
      const filter = new BiquadFilterNode(context, { type: 'lowpass', frequency: 750, Q: 0.6 });
      filter.frequency.setValueAtTime(750, now);
      filter.frequency.exponentialRampToValueAtTime(130, now + 0.34);
      const level = new GainNode(context, { gain: 0 });
      level.gain.setValueAtTime(0, now);
      level.gain.linearRampToValueAtTime(0.5 * strength, now + 0.09);
      level.gain.exponentialRampToValueAtTime(0.0001, now + 0.38);
      source.connect(filter).connect(level).connect(output);
      source.start(now, Math.random() * 2, 0.45);
    },
  };
}
