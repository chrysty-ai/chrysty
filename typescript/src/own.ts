// Its own microphone, loudspeaker and camera, and a talk with them. Each is your own function, for any hardware; or, with
// none, what its computer has, through a program that is there already (arecord and aplay on Linux, sox, rpicam-jpeg, ffmpeg).
//
// Nothing here takes its own voice out of what it hears. So it doesn't listen while it speaks, unless `interrupt` says
// that its microphone does that itself: a speakerphone, a headset, a board made for it.
import { setting } from './keep.ts';

/** Sound, both ways: so many samples a second, of 16 bits, in one channel. */
export const RATE = 16_000;

/** What it does now, and how it feels while it speaks: for its face, or for a light. */
export type Does = 'idle' | 'listening' | 'thinking' | 'speaking';
export type Feels = 'neutral' | 'happy' | 'laughing' | 'loving' | 'sad' | 'angry' | 'surprised' | 'confused' | 'sleepy' | 'winking';

type Pieces = AsyncIterable<Uint8Array | Int16Array>;
/** Your microphone, opened when a talk begins, until `over`: its sound, piece by piece (a stream of Node is one). */
export type Microphone = (over: AbortSignal) => Pieces | Promise<Pieces>;
/** Your loudspeaker: plays this. The next piece comes once what it returns is done, and never much before its time. */
export type Speaker = (sound: Int16Array) => unknown;

/** Milliseconds: how much of the voice is given before it is heard, so a stop is quick; how long a voice goes on in a room; a wait for an answer. */
const LEAD = 250;
const ROOM = 400;
const THINKS = 20_000;
/** Samples in one message: 40 thousandths of a second. */
const PIECE = 640;
/** Samples of silence after what it said: a program that plays keeps the last ones until it has so many. */
const TAIL = 2_048;

const rest = (ms: number) => new Promise<void>((done) => { setTimeout(done, ms); });
const samplesOf = (sound: Uint8Array | Int16Array | ArrayBuffer): Int16Array => {
  if (sound instanceof Int16Array) return sound;
  const bytes = sound instanceof ArrayBuffer ? new Uint8Array(sound) : sound;
  return new Int16Array(bytes.slice(0, bytes.length - (bytes.length % 2)).buffer);
};
/** Two soft notes: rising, it listens; falling, it no longer does. */
const chime = (up: boolean): Int16Array => {
  const length = Math.round(RATE * 0.11);
  return Int16Array.from({ length: length * 2 }, (_, i) => {
    const [tone, at] = [(up ? [660, 880] : [880, 587])[Math.floor(i / length)]!, (i % length) / RATE];
    return Math.sin(2 * Math.PI * tone * at) * Math.min(1, at / 0.01) * Math.exp(-at * 22) * 7_000;
  });
};

/** Why there is no talk, in words for whoever stands in front of it. */
export const WHY: Record<string, string> = {
  consent: 'children use it, and their grown-up hasn\'t agreed yet, in its maker\'s app', no_voice: 'no voice is ready right now',
  month_limit: 'the most for this month is reached', day_limit: 'the most for today is reached',
  maker_limit: 'its maker\'s AI money is used up: they add some in the Studio, under Account',
  busy: 'too many talks at once: try again in a moment', too_soon: 'one moment: the last one has just ended', no_live: 'the line is an older one', try_later: 'the Studio doesn\'t answer',
};

export type OwnTalk = {
  microphone: Microphone; speaker: Speaker; interrupt: boolean;
  does: (does: Does) => void; log: (text: string) => void; over: () => void;
  /** How loud it speaks now, from 0 to 1: for a mouth that moves with its voice. */
  loud?: (level: number) => void;
};

/** One talk. It begins at once with its microphone, and hears from the moment that the other side is there. */
export class Talk {
  readonly #own: OwnTalk;
  readonly #over = new AbortController();
  #socket: WebSocket | null = null;
  #ready = false;
  /** `note`: its two notes, which are no words of it. */
  #queue: { sound: Int16Array; note?: true }[] = [];
  #playing = false;
  #held = false;
  /** Sentences, by their number: the newest one that came, and the last one that its button stopped. */
  #newest = 0;
  #stopped = 0;
  /** What its loudspeaker was given is heard until then; and its voice until then. */
  #until = 0;
  #voice = 0;
  #does: Does = 'idle';
  #since = 0;
  readonly #clock: ReturnType<typeof setInterval>;

  constructor(own: OwnTalk) {
    this.#own = own;
    this.#clock = setInterval(() => this.#tick(), 50);
    void this.#hears().catch((error) => {
      if (this.#over.signal.aborted) return;
      own.log(`it can't hear: ${(error as Error)?.message ?? error}`);
      this.end();
    });
  }

  /** Where this talk is: the line has said it. */
  open(address: string): void {
    if (this.#over.signal.aborted) return;
    const socket = new WebSocket(address);
    this.#socket = socket;
    socket.binaryType = 'arraybuffer';
    socket.onmessage = ({ data }) => {
      if (typeof data === 'string') return this.#news(data);
      const sentence = new DataView(data as ArrayBuffer).getUint32(0, true);
      this.#newest = Math.max(this.#newest, sentence);
      if (sentence <= this.#stopped) return; // it was still on its way
      this.#queue.push({ sound: new Int16Array((data as ArrayBuffer).slice(8)) });
      void this.#plays();
    };
    socket.onclose = () => this.end();
    socket.onerror = () => this.end();
  }

  /** Its button: it stops speaking, and listens. While it listens: the talk is over. */
  press(): void {
    if (!this.#ready || !this.#loud) return this.end();
    this.#stopped = this.#newest;
    this.#cut();
    this.#socket?.send('{"t":"cut"}');
  }

  /** `now`: not another sound, its program is closing. */
  end(now = false): void {
    if (now) this.#queue = [];
    if (this.#over.signal.aborted) return;
    this.#over.abort();
    clearInterval(this.#clock);
    if (this.#socket?.readyState === 1) this.#socket.send('{"t":"bye"}');
    this.#socket?.close();
    this.#show('idle');
    this.#own.over();
    this.#held = false;
    // Its last words are heard to their end; then the two notes that say it no longer listens.
    if (this.#ready && !now) this.#queue.push({ sound: chime(false), note: true });
    void this.#plays();
  }

  get #loud(): boolean {
    return this.#queue.some((one) => !one.note) || Date.now() < this.#voice + ROOM;
  }

  #show(does: Does): void {
    if (does === this.#does) return;
    this.#does = does;
    this.#since = Date.now();
    this.#own.does(does);
  }

  #tick(): void {
    if ((this.#does === 'speaking' && !this.#loud) || (this.#does === 'thinking' && Date.now() - this.#since > THINKS)) this.#show('listening');
  }

  #cut(): void {
    this.#queue = [];
    this.#voice = Math.min(this.#voice, Date.now() + LEAD);
    this.#held = false;
    this.#show('listening');
  }

  #news(text: string): void {
    let news: { t?: string; why?: string };
    try { news = JSON.parse(text); } catch { return; }
    if (news.t === 'ready') {
      this.#ready = true;
      this.#queue.push({ sound: chime(true), note: true });
      void this.#plays();
      this.#show('listening');
    } else if (news.t === 'you') this.#show('thinking');
    else if (news.t === 'hold') {
      this.#held = true;
      this.#show('listening');
    } else if (news.t === 'on') {
      this.#held = false;
      void this.#plays();
    } else if (news.t === 'cut') this.#cut();
    else if (news.t === 'over') {
      if (news.why && WHY[news.why]) this.#own.log(`the talk is over: ${WHY[news.why]}`);
      this.end();
    }
  }

  async #plays(): Promise<void> {
    if (this.#playing) return;
    this.#playing = true;
    try {
      while (this.#queue.length && !this.#held) {
        const early = this.#until - Date.now() - LEAD;
        if (early > 0) {
          await rest(early);
          continue;
        }
        const { sound, note } = this.#queue.shift()!;
        this.#until = Math.max(this.#until, Date.now()) + (sound.length / RATE) * 1_000;
        if (!note) {
          this.#voice = this.#until;
          if (!this.#over.signal.aborted) this.#show('speaking');
        }
        if (this.#own.loud && !note) this.#own.loud(sound.reduce((sum, one) => sum + Math.abs(one), 0) / Math.max(1, sound.length) / 32_768);
        await this.#own.speaker(sound);
      }
    } catch (error) {
      this.#own.log(`it can't speak: ${(error as Error)?.message ?? error}`);
      this.#queue = [];
    } finally {
      this.#playing = false;
    }
  }

  async #hears(): Promise<void> {
    let kept = new Int16Array(0);
    for await (const piece of await this.#own.microphone(this.#over.signal)) {
      if (this.#over.signal.aborted) return;
      if (!this.#ready) continue;
      const sound = samplesOf(piece);
      const all = new Int16Array(kept.length + sound.length);
      all.set(kept);
      all.set(sound, kept.length);
      let at = 0;
      for (; at + PIECE <= all.length; at += PIECE) {
        const said = all.slice(at, at + PIECE);
        if (this.#loud && !this.#own.interrupt) said.fill(0);
        if (this.#socket?.readyState === 1) this.#socket.send(said);
      }
      kept = all.slice(at);
    }
    if (!this.#over.signal.aborted) throw new Error('its microphone gives no more sound');
  }
}

/** Where its sound goes. The Studio on "this computer" is another one for a robot: then it goes where its line goes. */
export function reached(address: string, line = address): string {
  const [at, its] = [new URL(address), new URL(line || address)];
  const local = (host: string) => host === '127.0.0.1' || host === 'localhost';
  const on = !local(at.hostname) || local(its.hostname) ? at : its;
  return `${on.protocol.replace(/^http/, 'ws')}//${on.host}${at.pathname}?rate=${RATE}&ahead=2`;
}

// ── What its computer has ──

type Child = {
  stdout: AsyncIterable<Uint8Array>; stdin: { write(data: Uint8Array): boolean; once(event: string, run: () => void): unknown; on(event: string, run: () => void): unknown; end(): void };
  once(event: string, run: (given: never) => void): unknown; kill(): unknown;
};
type System = 'linux' | 'darwin' | 'win32';
const system = (): System => (typeof process === 'undefined' ? 'linux' : process.platform === 'win32' || process.platform === 'darwin' ? process.platform : 'linux');
const RAW = ['-t', 'raw', '-r', String(RATE), '-e', 'signed', '-b', '16', '-c', '1'];
const ALSA = ['-q', '-t', 'raw', '-f', 'S16_LE', '-r', String(RATE), '-c', '1', '-F', '20000'];
const DRIVER = { linux: 'alsa', darwin: 'coreaudio', win32: 'waveaudio' };

/**
 * What records, what plays and what takes a photo, the first of them that is there. `name`: of one of several.
 * As they are, the two that play wait for half a second of sound before they begin: not these.
 */
export const programs = {
  record: (on: System, name: string): string[][] => [
    ...(on === 'linux' ? [['arecord', ...ALSA, ...(name ? ['-D', name] : [])]] : []),
    ['sox', '-q', '--buffer', '4096', '-t', DRIVER[on], name || 'default', ...RAW, '-'],
  ],
  play: (on: System, name: string): string[][] => [
    ...(on === 'linux' ? [['aplay', ...ALSA, '-R', '1', ...(name ? ['-D', name] : [])]] : []),
    ['sox', '-q', '--buffer', String(TAIL), ...RAW, '-', '-t', DRIVER[on], name || 'default'],
  ],
  photo: (on: System, name: string): string[][] => [
    ...(on === 'linux' && !name ? [['rpicam-jpeg', '-n', '-t', '500', '--width', '1024', '--height', '768', '-o', '-']] : []),
    ['ffmpeg', '-hide_banner', '-loglevel', 'error', ...(on === 'linux' ? ['-f', 'v4l2', '-i', name || '/dev/video0'] : on === 'darwin' ? ['-f', 'avfoundation', '-framerate', '30', '-i', name || '0'] : ['-f', 'dshow', '-i', `video=${name}`]),
      '-ss', '0.5', '-frames:v', '1', '-vf', 'scale=1024:-2', '-f', 'image2pipe', '-c:v', 'mjpeg', '-'],
  ],
};
const HELP = {
  record: { linux: 'sudo apt install alsa-utils', darwin: 'brew install sox', win32: 'install SoX' },
  photo: { linux: 'sudo apt install ffmpeg', darwin: 'brew install ffmpeg', win32: 'install FFmpeg, and give sees() the name of your camera' },
};

/** The first of these programs that is on this computer, started. */
async function started(which: string[][], help: string): Promise<Child> {
  if (typeof process === 'undefined') throw new Error('in a web page, people talk with it through chrysty/app');
  const { spawn } = await import('node:child_process');
  for (const [name, ...args] of which) {
    const child = spawn(name!, args, { stdio: ['pipe', 'pipe', 'ignore'], windowsHide: true }) as unknown as Child;
    if (await new Promise<boolean>((done) => { child.once('spawn', () => done(true)); child.once('error', () => done(false)); })) return child;
  }
  throw new Error(`this computer has no program for it (${help}), or give your own function`);
}

/** A WAV file in the place of a microphone: once, at the pace it was spoken, then silence. */
async function* recorded(file: string, over: AbortSignal): AsyncGenerator<Int16Array> {
  const { readFile } = await import('node:fs/promises');
  const wav = await readFile(file);
  const begin = wav.indexOf('data', 12, 'latin1') + 8;
  if (wav.toString('latin1', 0, 4) !== 'RIFF' || begin < 20 || wav.readUInt32LE(24) !== RATE || wav.readUInt16LE(22) !== 1 || wav.readUInt16LE(34) !== 16) throw new Error(`${file}: a WAV with ${RATE} samples a second, 16 bits, one channel`);
  const sound = samplesOf(wav.subarray(begin, begin + wav.readUInt32LE(begin - 4)));
  const from = Date.now();
  for (let at = 0; !over.aborted; at += PIECE) {
    const piece = new Int16Array(PIECE);
    piece.set(sound.subarray(at, at + PIECE));
    yield piece;
    await rest(from + ((at + PIECE) / RATE) * 1_000 - Date.now());
  }
}

/** "off": there is none. For a computer with several of them, and for a try with nobody there: a name, or a file. */
const OFF = 'off';

export function microphoneOf(given: string | Microphone = ''): Microphone | null {
  const set = setting('CHRYSTY_MICROPHONE');
  if (set === OFF) return null;
  const name = set || given;
  if (typeof name !== 'string') return name;
  if (/\.wav$/i.test(name)) return (over) => recorded(name, over);
  return async (over) => {
    const child = await started(programs.record(system(), name), HELP.record[system()]);
    if (over.aborted) child.kill();
    else over.addEventListener('abort', () => child.kill(), { once: true });
    return child.stdout;
  };
}

export function speakerOf(given: string | Speaker = ''): Speaker | null {
  const set = setting('CHRYSTY_SPEAKER');
  if (set === OFF) return null;
  const name = set || given;
  if (typeof name !== 'string') return name;
  if (/\.wav$/i.test(name)) return keeps(name);
  let open: Promise<Child> | null = null;
  let until = 0;
  let after: ReturnType<typeof setTimeout> | undefined;
  return async (sound) => {
    clearTimeout(after);
    open ??= started(programs.play(system(), name), HELP.record[system()]).then((child) => {
      // It ended, or its loudspeaker was taken away: the next words open it again.
      child.once('exit', () => { open = null; });
      child.stdin.on('error', () => { open = null; });
      return child;
    }).catch((error) => { open = null; throw error; });
    const { stdin } = await open;
    until = Math.max(until, Date.now()) + (sound.length / RATE) * 1_000;
    // Nothing comes after it? What the program still keeps is heard too, and a little later its loudspeaker is let go.
    after = setTimeout(() => {
      stdin.write(new Uint8Array(2 * TAIL));
      after = setTimeout(() => { open = null; stdin.end(); }, 2_000);
    }, Math.max(60, until - Date.now() - 150));
    if (!stdin.write(new Uint8Array(sound.buffer, sound.byteOffset, sound.byteLength))) await Promise.race([new Promise<void>((done) => { stdin.once('drain', done); }), rest(1_000)]);
  };
}

/** A WAV file in the place of a loudspeaker: it holds everything that was said. */
function keeps(file: string): Speaker {
  const said: Int16Array[] = [];
  return async (sound) => {
    said.push(sound.slice());
    const { writeFile } = await import('node:fs/promises');
    const length = said.reduce((sum, one) => sum + one.byteLength, 0);
    const wav = Buffer.alloc(44 + length);
    wav.write('RIFF', 0, 'latin1');
    wav.writeUInt32LE(36 + length, 4);
    wav.write('WAVEfmt ', 8, 'latin1');
    for (const [at, value, bytes] of [[16, 16, 4], [20, 1, 2], [22, 1, 2], [24, RATE, 4], [28, RATE * 2, 4], [32, 2, 2], [34, 16, 2], [40, length, 4]] as const) wav.writeUIntLE(value, at, bytes);
    wav.write('data', 36, 'latin1');
    let at = 44;
    for (const one of said) {
      wav.set(new Uint8Array(one.buffer, one.byteOffset, one.byteLength), at);
      at += one.byteLength;
    }
    await writeFile(file, wav);
  };
}

/** A photo by the camera of its computer; null: it has none. */
export function cameraOf(given: string | number = ''): (() => Promise<Uint8Array>) | null {
  const set = setting('CHRYSTY_CAMERA');
  if (set === OFF) return null;
  const name = set || String(given);
  if (/\.(jpe?g|png|webp)$/i.test(name)) return async () => (await import('node:fs/promises')).readFile(name);
  return async () => {
    const child = await started(programs.photo(system(), system() === 'linux' && /^\d+$/.test(name) ? `/dev/video${name}` : name), HELP.photo[system()]);
    const late = setTimeout(() => child.kill(), 8_000);
    const pieces: Uint8Array[] = [];
    try { for await (const piece of child.stdout) pieces.push(piece); } finally { clearTimeout(late); }
    const photo = Buffer.concat(pieces);
    if (!photo.length) throw new Error('its camera gave no photo: is it plugged in, and used by nothing else?');
    return photo;
  };
}
