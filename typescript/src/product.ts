// Your product, connected to Chrysty: say what it can do and what it reads, and start it.
//
//   import { Product } from 'chrysty';
//
//   const robot = new Product('A home robot with wheels and a camera');
//
//   robot.can('drive', 'Drive to a room: kitchen, living room or bedroom', { room: 'text' }, async ({ room }) => {
//     await wheels.goTo(room);          // your own code
//   });
//
//   robot.reads('battery', 'Battery left, in %', () => power.level());
//
//   robot.hears();                      // its microphone, its loudspeaker and its camera: what its computer has,
//   robot.speaks();                     // or your own functions
//   robot.sees();
//
//   robot.onStop(() => wheels.stop());  // someone pressed Stop, or the connection was lost
//
//   await robot.start();
//
// Chrysty is never the part that keeps a product safe: while something that moves runs, it is stopped after two seconds
// without news from the line, and every onStop is called.
import { askStudio, askTerminal, keeper, markOf, NotConnected, onEnter, over, pair, release, setting, TYPE_IT, type Kept, type Keeper } from './keep.ts';
import { cameraOf, microphoneOf, reached, speakerOf, Talk, WHY, type Does, type Feels, type Microphone, type Speaker } from './own.ts';
import { checkName, checkReading, CLOSE, fromPairs, LIB, LIMITS, photoFrame, SENSES, SNAP, SUBPROTOCOL, theOneOf, valueOf, VERSION, type Value } from './protocol.ts';
import { holds, rulesFrom, type Rule } from './rules.ts';
import { drawing, type Show, type Shown } from './screen.ts';
import { HERE, ONLINE } from './where.ts';

export type Kind = 'text' | 'number' | 'yes/no' | 'any' | 'text?' | 'number?' | 'yes/no?' | 'any?';
/** One of these, and never another one: ['espresso', 'latte', 'hot_water']. With `undefined` in it, it can be left out. */
export type OneOf = readonly (string | number | undefined)[];
export type Args = Record<string, Kind | OneOf> | readonly string[];
type Of<K> = K extends readonly (infer One)[] ? One : K extends 'text' ? string : K extends 'number' ? number : K extends 'yes/no' ? boolean
  : K extends 'text?' ? string | undefined : K extends 'number?' ? number | undefined : K extends 'yes/no?' ? boolean | undefined : unknown;
export type Given<A> = A extends readonly (infer N)[] ? Record<N & string, unknown> : { [K in keyof A]: Of<A[K]> };
export type Running = {
  /** Aborted when it must stop now: someone pressed Stop, or the connection was lost. */
  stopping: AbortSignal;
  /** Who asked, when known. */
  by: string;
};
export type StopWhy = 'stop' | 'line_lost' | 'limit';
/** The bytes of a JPEG, a PNG or a WebP. */
export type Photo = Uint8Array | ArrayBuffer | Blob;
export type CanOptions = {
  /** true: it is always asked first. false: never. Not said: Chrysty reads your sentence and decides. */
  risky?: boolean;
  /** false for what may go on when the connection is lost: a light, a song, a lock. The rest is stopped then. */
  moves?: boolean;
  /** Seconds it may take (30). */
  limit?: number;
};
export type ReadsOptions = {
  unit?: string;
  /** Seconds between two looks (2). */
  every?: number;
  /** Something about a person's health: kept only once its owner says yes. */
  health?: boolean;
};
export type HearsOptions = {
  /** People may speak over it. Only when its microphone doesn't hear its own voice: a speakerphone, a headset. */
  interrupt?: boolean;
};
export type StartOptions = {
  /**
   * A code from the Studio, when it isn't on this computer. For the ones people buy: your device key, the same in
   * each of them. Each one gets a key of its own with it, and a code for its owner (onUnclaimed).
   */
  code?: string;
  line?: string;
  studio?: string;
  /** For a program that keeps its key itself. */
  key?: string;
};
export type ProductOptions = {
  /** Hears what the kit says about the connection. The console by default; null for silence. */
  log?: ((text: string) => void) | null;
  /** Another product started by the same file: its own name here. */
  program?: string;
};

type Can = { name: string; about: string; args: string[]; kinds: string[]; oneOf: Record<string, (string | number)[]>; risky: boolean | null; moves: boolean; limit?: number; run: (args: never, running: Running) => unknown };
type Read = { name: string; about: string; unit: string; health: boolean; every: number; look: (() => unknown) | null; lookedAt: number; looking: boolean; trouble: string };
/** `rule`: nobody asked, one of its own rules did. */
type Asked = { id: string; rule?: true; can: Can; args: Record<string, unknown>; by: string; limitMs: number; until: number; stop: AbortController; answered: boolean };
type Answer = { ok: boolean; v?: Value; err?: string };

const KINDS: Record<string, string> = { text: 'text', number: 'number', 'yes/no': 'bool', any: 'any' };
const kindOf = (kind: string | OneOf): string => {
  if (typeof kind !== 'string') return `${kind.every((one) => typeof one !== 'string') ? 'number' : 'text'}${kind.includes(undefined) ? '?' : ''}`;
  const left = kind.endsWith('?');
  const known = KINDS[left ? kind.slice(0, -1) : kind];
  if (!known) throw new Error(`"${kind}" is not a kind of value: text, number, yes/no or any (with ? when it can be left out)`);
  return left ? `${known}?` : known;
};

export class Product {
  readonly about: string;
  readonly #log: (text: string) => void;
  readonly #program: string | undefined;
  readonly #cans = new Map<string, Can>();
  readonly #reads = new Map<string, Read>();
  readonly #tells = new Map<string, string>();
  readonly #happened: string[] = [];
  readonly #stops: ((why: StopWhy) => unknown)[] = [];
  readonly #shows: ((code: string | null) => unknown)[] = [];
  readonly #values = new Map<string, Value>();
  readonly #unsent = new Set<string>();
  readonly #queue: Asked[] = [];
  /** What is asked while something else runs: a photo, and what belongs to a talk. */
  readonly #beside = new Set<Can>();
  /** Its own microphone, loudspeaker and face, and the talk that goes on with them. */
  #microphone: Microphone | null = null;
  #speaker: Speaker | null = null;
  #interrupt = false;
  #face: ((does: Does, feels: Feels) => unknown) | null = null;
  /** Its face on a screen, drawn here. */
  #drawn: Shown | null = null;
  /** Its face goes on the screen of its computer: that is looked for when it starts. */
  #window = false;
  #does: Does = 'idle';
  #feels: Feels = 'neutral';
  #talk: Talk | null = null;
  /** The talk that the line was asked for, and how often. */
  #asking = { id: '', times: 0 };
  #rules: Rule[] = [];
  #running: Asked | null = null;
  #moving = false;
  #saidMoving: boolean | null = null;
  #socket: WebSocket | null = null;
  #welcomed = false;
  /** Nobody has it yet: the line waits with it. */
  #unclaimed = false;
  /** Its line was opened with the new key. */
  #withNext = false;
  #closed = false;
  #news = 0;
  #atRest = 0;
  #pinged = 0;
  #tokens = 0;
  #tokensAt = 0;
  #openedAt = 0;
  #stoppedForSilence = false;
  #clock: ReturnType<typeof setInterval> | null = null;
  #kept: Kept | null = null;
  #keeper: Keeper | null = null;
  #wait = 500;
  readonly #over = new AbortController();
  /** The kit speaks in the terminal itself, so it may ask there too: for the code that somebody types. */
  #asks: boolean;
  #typed = '';
  #again: ReturnType<typeof setTimeout> | null = null;
  #started: { promise: Promise<void>; resolve: () => void; reject: (error: Error) => void } | null = null;
  /** Its name in the Studio, once connected. */
  name = '';

  constructor(about = '', options: ProductOptions = {}) {
    this.about = about.slice(0, 200);
    this.#log = options.log === null ? () => {} : (options.log ?? ((text) => console.log(`chrysty: ${text}`)));
    this.#asks = options.log === undefined;
    this.#program = options.program;
  }

  /**
   * Something your product can do. `args`: what it needs, by name and kind ({ level: 'number' }), or the few values it
   * may be ({ room: ['kitchen', 'living_room'] }); leave it out when it needs nothing. What your function returns is told to the person ("arrived"); an error says it didn't work.
   */
  can(name: string, about: string, run: (args: Record<string, never>, running: Running) => unknown, options?: CanOptions): this;
  can<const A extends Args>(name: string, about: string, args: A, run: (args: Given<A>, running: Running) => unknown, options?: CanOptions): this;
  can(name: string, about: string, second: unknown, third?: unknown, fourth?: unknown): this {
    const plain = typeof second === 'function';
    const given = (plain ? {} : second) as Args;
    const run = (plain ? second : third) as Can['run'];
    const options = ((plain ? third : fourth) ?? {}) as CanOptions;
    if (typeof run !== 'function') throw new Error(`can "${name}": give it a function`);
    checkName(name, 'can');
    if (!this.#cans.has(name) && this.#cans.size >= LIMITS.cans) throw new Error(`at most ${LIMITS.cans} things it can do`);
    const args = Array.isArray(given) ? [...(given as readonly string[])] : Object.keys(given);
    if (args.length > LIMITS.args) throw new Error(`can "${name}": at most ${LIMITS.args} values`);
    for (const arg of args) checkName(arg, `can "${name}", value`);
    const wanted = Array.isArray(given) ? {} : (given as Record<string, Kind | OneOf>);
    const oneOf: Record<string, (string | number)[]> = {};
    for (const [arg, kind] of Object.entries(wanted)) {
      if (typeof kind === 'string') continue;
      const some = kind.filter((one) => one !== undefined);
      if (!some.length || some.length > LIMITS.values || some.some((one) => String(one).trim() === '' || String(one).length > LIMITS.valueText)) throw new Error(`can "${name}", ${arg}: 1 to ${LIMITS.values} values, each at most ${LIMITS.valueText} characters`);
      oneOf[arg] = some;
    }
    this.#cans.set(name, {
      name, about: about.slice(0, LIMITS.canAbout), args, oneOf, run,
      kinds: args.map((arg) => kindOf(wanted[arg] ?? 'any')),
      risky: options.risky ?? null, moves: options.moves ?? true,
      ...(options.limit ? { limit: Math.max(1, Math.min(LIMITS.canSeconds, Math.round(options.limit))) } : {}),
    });
    return this;
  }

  /** Something your product knows. `look` is asked every two seconds; what it returns is sent when it changes. */
  reads(name: string, about: string, look?: (() => unknown) | null, options: ReadsOptions = {}): this {
    checkReading(name);
    if (!this.#reads.has(name) && this.#reads.size >= LIMITS.reads) throw new Error(`at most ${LIMITS.reads} things it reads`);
    this.#reads.set(name, {
      name, about: about.slice(0, LIMITS.readAbout), unit: (options.unit ?? '').slice(0, LIMITS.unit), health: options.health === true,
      every: Math.max(0.2, options.every ?? 2) * 1000, look: look ?? null, lookedAt: 0, looking: false, trouble: '',
    });
    return this;
  }

  /**
   * What its camera sees. With nothing: the camera of its computer, or one of several, by its number or its name. Your
   * own: a function that returns a photo, the bytes of a JPEG, a PNG or a WebP. It is asked for one only when an answer
   * needs it ("what is this?"), also while something else runs, and only that photo leaves your product.
   */
  sees(camera: string | number | (() => Photo | Promise<Photo>) = ''): this {
    const look = typeof camera === 'function' ? camera : cameraOf(camera);
    if (!look) return this;
    this.can(SNAP, 'Take a photo of what it sees now', async () => {
      const photo = await look();
      const frame = photoFrame(photo instanceof Blob ? await photo.arrayBuffer() : photo);
      if (this.#welcomed) this.#socket?.send(frame);
      return 'sent';
    }, { risky: false, moves: false });
    this.#beside.add(this.#cans.get(SNAP)!);
    return this;
  }

  /**
   * It hears people. With nothing: the microphone of its computer, or one of several, by its name. Your own: a function
   * that opens it, and gives its sound piece by piece: 16,000 samples a second, 16 bits, one channel. With speaks(),
   * people then talk with it, each time your code calls talk().
   */
  hears(microphone: string | Microphone = '', { interrupt = false }: HearsOptions = {}): this {
    this.#microphone = microphoneOf(microphone);
    this.#interrupt = interrupt;
    return this;
  }

  /**
   * It speaks. With nothing: the loudspeaker of its computer, or one of several, by its name. Your own: a function that
   * plays a piece of sound: 16,000 samples a second, 16 bits, one channel.
   */
  speaks(speaker: string | Speaker = ''): this {
    this.#speaker = speakerOf(speaker);
    return this;
  }

  /**
   * Its face, the one you design in the Studio: it blinks, and moves its mouth while it speaks. face(): on the screen of
   * its computer. face(240, 240, show): on any other screen, so many dots across and down; your function gets the whole
   * picture each time it changes, three bytes a dot.
   *
   * face(show): another face, or a light. Your function is called each time one of the two changes. `does`: idle,
   * listening, thinking or speaking. `feels`: how it feels while it speaks: happy, sad, surprised…
   */
  face(): this;
  face(wide: number, high: number, show: Show): this;
  face(show: (does: Does, feels: Feels) => unknown): this;
  face(first?: number | ((does: Does, feels: Feels) => unknown), high = 0, show?: Show): this {
    if (typeof first === 'function') this.#face = first;
    else [this.#window, this.#drawn] = first === undefined ? [true, null] : [false, drawing(first, high, show!, this.#log)];
    return this;
  }

  /**
   * Somebody wants to talk: call it from its button, or from a wake word of yours. While it speaks, it stops, and
   * listens. While it listens, the talk is over.
   */
  talk(): void {
    if (this.#talk) return this.#talk.press();
    if (!this.#microphone || !this.#speaker) return this.#log('nobody can talk with it yet: give it hears() and speaks()');
    if (!this.#welcomed) return this.#log('it isn\'t connected yet: nobody can talk with it now');
    this.#begin();
    this.#asking.times = 0;
    this.#where();
  }

  /**
   * Something it may tell by itself ("stuck", "door_open"), and what it means. Send one with happened(): it says it out
   * loud to whoever is talking with it.
   */
  tells(name: string, about: string): this {
    checkReading(name);
    if (!this.#tells.has(name) && this.#tells.size >= LIMITS.events) throw new Error(`at most ${LIMITS.events} things it tells`);
    this.#tells.set(name, about.slice(0, LIMITS.readAbout));
    return this;
  }

  /** Called when it must stop now: someone pressed Stop, the connection was lost, or something ran past its time. */
  onStop(stop: (why: StopWhy) => unknown): this {
    this.#stops.push(stop);
    return this;
  }

  /**
   * For the ones people buy (started with your device key): nobody has it yet. Show its code on its screen, or let it
   * say it: whoever adds it in your app with that code owns it. Called again with null once somebody does.
   */
  onUnclaimed(show: (code: string | null) => unknown): this {
    this.#shows.push(show);
    return this;
  }

  /** Its reset button: it is nobody's any more, and waits for its next owner with the same code. Whether someone had it. */
  async reset(): Promise<boolean> {
    if (!this.#kept) throw new Error('it isn\'t connected yet');
    return release(this.#kept);
  }

  /** A new value, right now, without waiting for the next look. */
  now(name: string, value: unknown): void {
    checkReading(name);
    const next = valueOf(value);
    if (this.#values.has(name) && Object.is(this.#values.get(name), next)) return;
    this.#values.set(name, next);
    this.#unsent.add(name);
    if (this.#welcomed) void Promise.resolve().then(() => this.#sendOut());
  }

  /** Something happened: { where: 'hallway' }. While the line is away it is kept, and told when it is back. */
  happened(name: string, details: Record<string, unknown> = {}): void {
    checkReading(name);
    const text = JSON.stringify({ t: 'e', n: name, d: details });
    if (text.length > LIMITS.eventBytes) throw new Error(`"${name}": its details are too long`);
    this.#tellSoon(text);
    for (const rule of this.#rules) if (rule.tells === name && holds(rule, this.#values)) this.#carry(rule);
  }

  /** It moves by itself, outside of what it was asked: it then stops when the connection is lost. */
  moving(on = true): void {
    this.#moving = on;
    this.#sayMoving();
  }

  get connected(): boolean {
    return this.#welcomed;
  }

  /**
   * Connects, and stays connected until close(). It is resolved once your product is connected, or waits for its owner.
   * The first time, it needs a code from the Studio: it asks for it in the terminal. (The Studio on this computer gives it one.)
   */
  start(options: StartOptions = {}): Promise<void> {
    if (this.#started) return this.#started.promise;
    let resolve = () => {};
    let reject: (error: Error) => void = () => {};
    const promise = new Promise<void>((yes, no) => { resolve = yes; reject = no; });
    this.#started = { promise, resolve, reject };
    const go = () => {
      if (this.#closed) return this.#drawn?.close();
      this.#parts();
      this.#clock = setInterval(() => this.#tick(), 50);
      void this.#open(options);
    };
    if (this.#window) void this.#itsScreen().then(go);
    else go();
    return promise;
  }

  /** Disconnects. */
  close(): void {
    this.#closed = true;
    this.#over.abort();
    if (this.#clock) clearInterval(this.#clock);
    if (this.#again) clearTimeout(this.#again);
    if (this.#running) this.#stopNow('stop');
    this.#talk?.end(true);
    this.#drawn?.close();
    this.#socket?.close(1000, 'bye');
    this.#socket = null;
    this.#welcomed = false;
  }

  // ── Its own microphone, loudspeaker and face ──

  /** Only a program on a computer has one: a page in a browser goes on without. */
  async #itsScreen(): Promise<void> {
    try { this.#drawn = (await import('./window.ts')).onScreen(this.about, this.#log); } catch { this.#log('face: it has no screen of its own here. Give face() the size of its screen and your own function'); }
  }

  /** What the line hears of them: that people can talk with it, and that it can show how it feels. */
  #parts(): void {
    const has = [...(this.#microphone && this.#speaker ? ['talks'] : []), ...(this.#face || this.#drawn ? ['face'] : [])];
    if (!has.length) return;
    this.#showFace('idle', 'neutral', true);
    // The other side asks for it: an agent calls, or a feeling comes with its words.
    this.can(SENSES, has.join(', '), { at: 'text?', feels: 'text?' }, ({ at, feels }) => {
      if (feels) this.#showFace(this.#does, feels as Feels);
      if (!at) return;
      if (!this.#microphone || !this.#speaker || this.#talk) throw new Error('nobody can talk with it now');
      this.#begin();
      this.#talk!.open(reached(at, this.#kept?.line));
    }, { risky: false, moves: false, limit: 20 });
    this.#beside.add(this.#cans.get(SENSES)!);
  }

  #begin(): void {
    const talk = new Talk({
      microphone: this.#microphone!, speaker: this.#speaker!, interrupt: this.#interrupt, log: this.#log,
      does: (does) => this.#showFace(does, does === 'idle' ? 'neutral' : this.#feels),
      loud: this.#drawn ? (level) => this.#drawn?.loud(level) : undefined,
      over: () => { if (this.#talk === talk) this.#talk = null; },
    });
    this.#talk = talk;
  }

  #showFace(does: Does, feels: Feels, first = false): void {
    if (!first && does === this.#does && feels === this.#feels) return;
    [this.#does, this.#feels] = [does, feels];
    this.#drawn?.shows(does, feels);
    try { void Promise.resolve(this.#face?.(does, feels)).catch((error) => this.#log(`face: ${(error as Error)?.message ?? error}`)); } catch (error) { this.#log(`face: ${(error as Error)?.message ?? error}`); }
  }

  /** Asks the line where the talk is. */
  #where(): void {
    const id = crypto.randomUUID();
    this.#asking = { id, times: this.#asking.times + 1 };
    this.#send(JSON.stringify({ t: 'live?', id }));
    setTimeout(() => { if (this.#asking.id === id) this.#noTalk('try_later'); }, 12_000);
  }

  #noTalk(why: string): void {
    this.#asking.id = '';
    // Its button was pressed again at once: a moment later, it may.
    if (why === 'too_soon' && this.#talk && this.#asking.times < 3) return void setTimeout(() => { if (this.#talk) this.#where(); }, 1_200);
    this.#log(`no talk: ${WHY[why] ?? why}`);
    this.#talk?.end();
  }

  // ── The line ──

  async #key(options: StartOptions): Promise<Kept> {
    if (options.key) return { key: options.key, line: options.line ?? '' };
    this.#keeper ??= keeper(this.#program);
    const known = await this.#keeper.read();
    const given = options.code || setting('CHRYSTY_CODE');
    // Another code connects it anew. One that somebody bought stays theirs, whatever an update of its program says.
    if (known && (!given || known.claim || known.code === markOf(given))) {
      // It follows its rules from its first second, also when no line can be reached.
      this.#learn(await this.#keeper.rules());
      return known;
    }
    const code = given || this.#typed;
    const line = (options.line || setting('CHRYSTY_LINE') || ONLINE).replace(/\/+$/, '');
    const studio = (options.studio || setting('CHRYSTY_STUDIO') || HERE).replace(/\/+$/, '');
    const from = code ? { line, code } : await askStudio(studio, this.#program ?? '', this.about);
    const kept = await pair(from.line, from.code, this.name || 'Product', this.about);
    if (code && !kept.claim) kept.code = markOf(code);
    this.#typed = '';
    if (known) await this.#keeper.forget();
    await this.#keeper.write(kept);
    return kept;
  }

  async #open(options: StartOptions): Promise<void> {
    if (this.#closed) return;
    try {
      this.#kept ??= await this.#key(options);
    } catch (error) {
      const why = error instanceof NotConnected ? error.why : '';
      // A wrong code never works: say so. One that was typed is typed again. Nobody there yet: try again.
      if (why === 'full' || (why === 'bad_code' && !this.#typed)) return this.#fail(error as Error);
      if (why === 'bad_code') this.#log((error as Error).message);
      if (why && this.#asks) {
        const typed = await askTerminal(`chrysty: ${TYPE_IT}`, this.#over.signal);
        this.#typed = typed ?? '';
        this.#asks = typed !== null;
        if (this.#asks) return this.#open(options);
      }
      if (this.#wait <= 500) this.#log(`${(error as Error).message.replace(/\.?$/, '.')} Trying again…`);
      return this.#later(options);
    }
    if (this.#closed) return;
    const { line, key, next } = this.#kept;
    this.#withNext = Boolean(next);
    const socket = new WebSocket(`${line.replace(/^http/, 'ws')}/v1/line`, [SUBPROTOCOL, `key.${next ?? key}`]);
    this.#socket = socket;
    this.#unclaimed = false;
    this.#openedAt = this.#news = Date.now();
    this.#pinged = 0;
    this.#stoppedForSilence = false;
    socket.onopen = () => {
      this.#news = Date.now();
      this.#saidMoving = this.#armed();
      socket.send(JSON.stringify(this.#hello()));
    };
    socket.onmessage = (event) => {
      this.#news = Date.now();
      if (typeof event.data === 'string' && event.data !== 'pong') this.#hear(event.data);
    };
    const ended = (event: { code: number; reason: string }) => {
      if (this.#socket !== socket) return;
      this.#socket = null;
      const was = this.#welcomed;
      this.#welcomed = false;
      this.#saidMoving = null;
      if (this.#armed()) this.#stopNow('line_lost');
      if (this.#closed) return;
      // Somebody has it now, or nobody any more: it comes back at once, and hears which.
      if (event.code === CLOSE.claimed || event.code === CLOSE.released) {
        if (event.code === CLOSE.released) this.#log('nobody has it any more: it waits for its next owner');
        return this.#later(options, 50);
      }
      // The line gave another one since: the old one opens it.
      if (event.code === CLOSE.badKey && this.#withNext && this.#kept) {
        void this.#keep({ ...this.#kept, next: undefined });
        return this.#later(options, 50);
      }
      // It has just got a new key: its line is opened again with it.
      if (event.code === 1000 && this.#kept?.next && !this.#withNext) return this.#later(options, 50);
      if (over(event.code)) return void this.#lostKey(event.code, options);
      if (event.code === CLOSE.badHello) return this.#fail(new Error(`the line can't read what this product can do: ${event.reason}`));
      if (event.code === CLOSE.replaced) return this.#fail(new Error('this product was started a second time: this copy stops'));
      if (was) this.#log('connection lost, connecting again…');
      this.#later(options, event.code === CLOSE.off ? 60_000 : undefined);
    };
    socket.onclose = ended;
    // Node 22 says only this when nobody answers, and never closes it.
    socket.onerror = () => ended({ code: 1006, reason: '' });
  }

  #typing = false;
  /** In a terminal, Enter is its button. */
  #keys(): void {
    if (this.#typing || !this.#asks || !this.#microphone || !this.#speaker) return;
    this.#typing = true;
    void onEnter(() => this.talk(), this.#over.signal).then((some) => { if (some) this.#log('press Enter, and talk with it'); });
  }

  async #keep(kept: Kept): Promise<void> {
    this.#kept = kept;
    await this.#keeper?.write(kept).catch((error) => this.#log(`its key can't be kept: ${(error as Error)?.message ?? error}`));
  }

  /** The code it shows now; null: somebody has it. */
  #shown?: string | null;
  #show(code: string | null): void {
    if (code === this.#shown) return;
    this.#shown = code;
    for (const show of this.#shows) {
      try { void Promise.resolve(show(code)).catch((error) => this.#log(`onUnclaimed: ${(error as Error)?.message ?? error}`)); } catch (error) { this.#log(`onUnclaimed: ${(error as Error)?.message ?? error}`); }
    }
  }

  /** The key opens nothing any more (this device was removed in the Studio, or this is another Studio): ask for a new one, once. */
  async #lostKey(code: number, options: StartOptions): Promise<void> {
    this.#kept = null;
    this.#rules = [];
    await this.#keeper?.forget().catch(() => {});
    if (options.key || options.code || setting('CHRYSTY_CODE') || code === CLOSE.removed) {
      return this.#fail(new Error(code === CLOSE.removed ? 'this device was removed in the Studio: connect it again with a new code' : 'the line doesn\'t know this key: connect it again with a new code'));
    }
    this.#log('this product is new here, connecting it again…');
    this.#later(options);
  }

  #later(options: StartOptions, wait = this.#wait * (0.8 + Math.random() * 0.4)): void {
    // On this computer, a Studio that was closed is found again soon after it opens.
    const near = !this.#kept || /\/\/(127\.0\.0\.1|localhost)\b/.test(this.#kept.line);
    this.#wait = Math.min(this.#wait * 2, near ? 5_000 : 30_000);
    this.#again = setTimeout(() => void this.#open(options), wait);
  }

  #fail(error: Error): void {
    this.#closed = true;
    this.#over.abort();
    if (this.#clock) clearInterval(this.#clock);
    this.#log(error.message);
    this.#started?.promise.catch(() => {});
    this.#started?.reject(error);
  }

  #hello(): object {
    return {
      t: 'hello', v: VERSION, lib: LIB, name: this.name || 'Product', about: this.about, beat: LIMITS.pingIdleMs, moving: this.#armed(),
      commands: [...this.#cans.values()].map((can) => ({
        name: can.name, about: can.about, args: can.args, kinds: can.kinds, ...(Object.keys(can.oneOf).length ? { values: can.oneOf } : {}),
        risky: can.risky, moves: can.moves, ...(can.limit ? { limit: can.limit } : {}),
      })),
      readings: [...this.#reads.values()].map(({ name, about, unit, health }) => ({ name, about, unit, health })),
      events: [...this.#tells].map(([name, about]) => ({ name, about })),
      ...(this.#microphone && this.#speaker ? { live: true } : {}),
    };
  }

  #hear(text: string): void {
    let message: { t?: string; state?: string; url?: string; id?: string; name?: string; key?: unknown; args?: unknown; limit?: unknown; by?: unknown; why?: string; detail?: string };
    try {
      message = JSON.parse(text);
    } catch {
      return;
    }
    if (message.t === 'unclaimed') {
      this.#unclaimed = true;
      this.#wait = 500;
      const { claim = null } = this.#kept ?? {};
      this.#log(claim ? `nobody has it yet. Its code, for whoever does: ${claim}` : 'nobody has it yet');
      // What the last one made it do by itself is theirs, and so is what it had to tell.
      this.#rules = [];
      this.#happened.length = 0;
      void this.#keeper?.rules('{}').catch(() => {});
      this.#show(claim);
      this.#started?.resolve();
    } else if (message.t === 'key' && typeof message.key === 'string' && this.#kept) {
      // Its owner's time has a key of its own: whoever read the old one before opens nothing with it.
      void this.#keep({ ...this.#kept, next: message.key });
      this.#socket?.close(1000, 'new key');
    } else if (message.t === 'welcome') {
      this.#welcomed = true;
      this.#wait = 500;
      this.name = String(message.name ?? this.name);
      if (this.#withNext && this.#kept?.next) void this.#keep({ ...this.#kept, key: this.#kept.next, next: undefined });
      if (this.#kept?.claim) this.#show(null);
      for (const name of this.#values.keys()) this.#unsent.add(name);
      this.#log(`connected${this.name ? ` as ${this.name}` : ''}`);
      this.#keys();
      this.#look(true);
      this.#sendOut();
      this.#sayMoving();
      this.#started?.resolve();
    } else if (message.t === 'do') this.#asked(message);
    else if (message.t === 'stop') this.#stopNow('stop');
    else if (message.t === 'live' && message.id === this.#asking.id) {
      if (message.state !== 'ready' || !message.url) return this.#noTalk(message.why || 'try_later');
      this.#asking.id = '';
      this.#talk?.open(reached(message.url, this.#kept?.line));
    }
    else if (message.t === 'name') this.name = String(message.name ?? this.name);
    else if (message.t === 'rules') {
      this.#learn(text);
      void this.#keeper?.rules(text).catch((error) => this.#log(`its rules can't be kept: ${(error as Error)?.message ?? error}`));
    }
    else if (message.t === 'slow') {
      // More than the line takes: it dropped some, so what it reads now is told again, a second later.
      this.#tokens = -LIMITS.messagesPerSecond;
      for (const name of this.#values.keys()) this.#unsent.add(name);
    }
    else if (message.t === 'err' || (message.t === 'bye' && message.why && message.why !== 'silent')) this.#log(`the line says: ${message.why}${message.detail ? ` (${message.detail})` : ''}`);
  }

  #send(text: string): void {
    if (this.#socket?.readyState === 1 && (this.#welcomed || text === 'ping')) this.#socket.send(text);
  }

  #tick(): void {
    const now = Date.now();
    const armed = this.#armed();
    const socket = this.#socket;
    if (!armed) this.#atRest = now;
    if (socket) {
      // Without news since… At rest the line's last word can be five seconds old, so what starts moving gets its two
      // seconds from there: never stopped at once on a line that is fine.
      const quiet = now - (armed ? Math.max(this.#news, this.#atRest) : this.#news);
      // The two-second stop. A little early: a timer can come late.
      if (armed && quiet > LIMITS.stopAfterMs - 50 && !this.#stoppedForSilence) {
        this.#stoppedForSilence = true;
        this.#stopNow('line_lost');
      } else if (quiet <= LIMITS.stopAfterMs - 50) this.#stoppedForSilence = false;
      const silent = quiet > (armed || this.#stoppedForSilence ? LIMITS.stopAfterMs + 1_000 : LIMITS.pingIdleMs * 3 + 2_000);
      if (silent || (!this.#welcomed && !this.#unclaimed && now - this.#openedAt > LIMITS.helloMs)) {
        // A line that went quiet is dropped and opened again.
        const drop = socket.onclose;
        socket.onclose = null;
        socket.close();
        drop?.call(socket, { code: 1006, reason: '' } as CloseEvent);
        return;
      }
      if (now - this.#pinged >= (armed ? LIMITS.pingMovingMs : LIMITS.pingIdleMs)) {
        this.#pinged = now;
        this.#send('ping');
      }
    } else if (armed) this.#stopNow('line_lost');
    const running = this.#running;
    if (running && now > running.until && !running.answered) {
      running.answered = true;
      this.#ended(running, { ok: false, err: 'timeout' });
      this.#log(`${running.can.name} took more than ${running.limitMs / 1000} s. When it needs longer: can(…, { limit: ${(running.limitMs / 1000) * 4} })`);
      if (running.can.moves) this.#stopNow('limit');
    }
    this.#look(false);
    this.#follow();
    this.#sendOut();
  }

  // ── What it does by itself ──

  /** Its rules, from the line or from its own folder. */
  #learn(text: string): void {
    try {
      const said = JSON.parse(text || '{}') as { look?: unknown };
      if (said.look) this.#drawn?.look(said.look);
      this.#rules = rulesFrom(said, this.#rules);
    } catch { /* a file that was cut: the line gives them again */ }
  }

  /** A rule runs when its conditions turn true, once; and again after they were false. */
  #follow(): void {
    for (const rule of this.#rules) if (!rule.tells) rule.met = holds(rule, this.#values) && (rule.met || this.#carry(rule));
  }

  /** Does what a rule says, in its turn, as if someone had asked. False: not now, it is looked at again in a moment. */
  #carry(rule: Rule): boolean {
    const can = this.#cans.get(rule.can);
    // Not in this program; or something a person must say yes to, each time: never by itself.
    if (!can || can.risky) return true;
    // What moves needs the line: without it, nobody could stop it.
    if (can.moves && !this.#welcomed) return false;
    // A value that goes up and down around its limit starts it not so often. What your code tells (a button that is pressed)
    // starts it each time, only never while its last time isn't over.
    if (rule.tells && [...this.#queue, this.#running].some((one) => one?.rule && one.id === rule.id)) return false;
    if (Date.now() - rule.ranAt < (rule.tells ? LIMITS.toldRestMs : LIMITS.ruleRestMs)) return false;
    rule.ranAt = Date.now();
    this.#log(`by itself: ${rule.id}`);
    this.#ask(can, rule.args, { id: rule.id, rule: true, by: '' });
    return true;
  }

  // ── What it reads ──

  #look(all: boolean): void {
    if (!this.#welcomed && !this.#rules.length) return;
    const now = Date.now();
    const got = (read: Read, value: unknown) => {
      read.trouble = '';
      this.now(read.name, value);
    };
    // Your own code went wrong: said once, and it is asked again.
    const failed = (read: Read, error: unknown) => {
      const trouble = String((error as Error)?.message ?? error);
      if (trouble !== read.trouble) this.#log(`reads "${read.name}": ${trouble}`);
      read.trouble = trouble;
    };
    for (const read of this.#reads.values()) {
      if (!read.look || read.looking || (!all && now - read.lookedAt < read.every)) continue;
      read.lookedAt = now;
      try {
        const value = read.look();
        if (value instanceof Promise) {
          read.looking = true;
          void value.then((later) => got(read, later)).catch((error) => failed(read, error)).finally(() => { read.looking = false; });
        } else got(read, value);
      } catch (error) {
        failed(read, error);
      }
    }
  }

  /** Told now, or when the line is back. */
  #tellSoon(text: string): void {
    if (this.#unclaimed) return; // nobody has it: there is nobody to tell
    this.#happened.push(text);
    if (this.#happened.length > LIMITS.eventsKept) this.#happened.shift();
    this.#sendOut();
  }

  /** What waits, within what the line takes in a second: a sensor that changes all the time sends its newest value. */
  #sendOut(): void {
    if (!this.#welcomed) return;
    const now = Date.now();
    this.#tokens = Math.min(LIMITS.messagesPerSecond, this.#tokens + ((now - this.#tokensAt) / 1000) * LIMITS.messagesPerSecond);
    this.#tokensAt = now;
    while (this.#unsent.size && this.#tokens >= 1) {
      this.#tokens -= 1;
      const names = [...this.#unsent].slice(0, LIMITS.readsPerMessage);
      for (const name of names) this.#unsent.delete(name);
      this.#send(JSON.stringify({ t: 'r', r: fromPairs(names.map((name) => [name, this.#values.get(name) ?? null])) }));
    }
    while (this.#happened.length && this.#tokens >= 1) {
      this.#tokens -= 1;
      this.#send(this.#happened.shift()!);
    }
  }

  #sayMoving(): void {
    const armed = this.#armed();
    if (!this.#welcomed || armed === this.#saidMoving) return;
    this.#saidMoving = armed;
    this.#send(JSON.stringify({ t: 'moving', on: armed }));
    // The fast beat starts now, so the two seconds are counted from a fresh answer.
    if (armed) {
      this.#pinged = Date.now();
      this.#send('ping');
    }
  }

  // ── What it does ──

  #armed(): boolean {
    return this.#moving || Boolean(this.#running?.can.moves && !this.#running.stop.signal.aborted);
  }

  #asked(message: { id?: string; name?: string; args?: unknown; limit?: unknown; by?: unknown }): void {
    const id = String(message.id ?? '');
    this.#send(JSON.stringify({ t: 'ack', id }));
    const can = this.#cans.get(String(message.name));
    if (!can) return this.#send(JSON.stringify({ t: 'done', id, ok: false, err: 'unknown_command' }));
    this.#ask(can, message.args, { id, by: String(message.by ?? '') }, typeof message.limit === 'number' && message.limit > 0 ? message.limit : undefined);
  }

  /** It waits for its turn: one thing after the other. A photo waits for nothing: "what do you see?", while it drives. */
  #ask(can: Can, wanted: unknown, who: Pick<Asked, 'id' | 'by' | 'rule'>, limit = can.limit ?? 30): void {
    const given = (wanted && typeof wanted === 'object' ? wanted : {}) as Record<string, unknown>;
    const args = fromPairs(can.args.filter((arg) => given[arg] !== undefined && given[arg] !== null).map((arg) => [arg, given[arg]]));
    const asked: Asked = { ...who, can, args, limitMs: Math.min(LIMITS.canSeconds, limit) * 1000, until: Infinity, stop: new AbortController(), answered: false };
    if (this.#beside.has(can)) return void this.#run(asked).then((answer) => this.#ended(asked, answer));
    this.#queue.push(asked);
    void this.#next();
  }

  /** How it ended, for whoever asked; what a rule did is told like news. */
  #ended(asked: Asked, answer: Answer): void {
    if (asked.rule) this.#tellSoon(JSON.stringify({ t: 'ruled', id: asked.id, ok: answer.ok, ...(answer.ok ? {} : { err: answer.err }) }));
    else this.#send(JSON.stringify({ t: 'done', id: asked.id, ...answer }));
  }

  async #run({ can, args, stop, by }: Asked): Promise<Answer> {
    try {
      for (const [arg, some] of Object.entries(can.oneOf)) if (arg in args) args[arg] = theOneOf(arg, some, args[arg]);
      return { ok: true, v: valueOf(await can.run(args as never, { stopping: stop.signal, by })) };
    } catch (error) {
      return { ok: false, err: String((error as Error)?.message ?? error).slice(0, 200) };
    }
  }

  async #next(): Promise<void> {
    if (this.#running) return;
    const asked = this.#queue.shift();
    if (!asked) return;
    this.#running = asked;
    asked.until = Date.now() + asked.limitMs;
    this.#sayMoving();
    const answer = await this.#run(asked);
    if (!asked.answered) this.#ended(asked, asked.stop.signal.aborted ? { ok: false, err: 'stopped' } : answer);
    this.#running = null;
    this.#sayMoving();
    void this.#next();
  }

  #stopNow(why: StopWhy): void {
    const dropped = this.#queue.splice(0);
    this.#moving = false;
    this.#running?.stop.abort();
    for (const stop of this.#stops) {
      try {
        const done = stop(why);
        if (done instanceof Promise) done.catch((error) => this.#log(`onStop: ${(error as Error)?.message ?? error}`));
      } catch (error) {
        this.#log(`onStop: ${(error as Error)?.message ?? error}`);
      }
    }
    for (const asked of dropped) this.#ended(asked, { ok: false, err: 'stopped' });
    this.#sayMoving();
  }
}
