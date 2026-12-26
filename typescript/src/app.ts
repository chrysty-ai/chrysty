// Your own app for the people who have your product: a web page, a phone app, anything with `fetch` and `WebSocket`.
// How it looks is yours. This brings what your product can do for them, and what they make with it.
//
//   const jarvis = connect(() => fetch('/jarvis-token').then((answer) => answer.text()));
//   await jarvis.add('QZTN-GAX3-2RTZ');
//   await jarvis.chat('Every morning at 7, wake me with a joke');
//
// The token comes from your server, which knows who is signed in (`chrysty/server`). It says where Chrysty is, too.
//
// It runs as it is on the TVs of LG and Samsung from 2020 on: nothing here is newer than their browser (Chromium 68).
import { startTalk, type LiveTalk } from './talk.ts';
import { ONLINE } from './where.ts';

export type Device = { id: string; name: string; about: string; online: boolean; moving: boolean; readings: Record<string, unknown> };
/** `takes`: what to give it, by name: "number", "text" or "yes/no" (with "?" when it may be left out), or the values to choose from. `asks`: only after a yes. */
export type Can = { name: string; about: string; takes: Record<string, string | string[]>; asks: boolean };
/** What it did, in the words of your code. */
export type Did = { about: string; with: Record<string, unknown>; ok: boolean; running?: true; why?: string };
/** A picture, a film, music, a file: `kind` says which. */
export type Made = { kind: string; url: string; name: string };
/**
 * `question`: it waits for a yes, on two buttons (`answer`). `play`: a game that is ready (`start`). `link`: where they
 * sign in to an account. `undo`: takes back what `changed`. `shows`: what it has or remembers, when they asked to see it.
 */
export type Message = {
  id: number; from: 'user' | 'product'; text: string; at: string; did?: Did[]; made?: Made[];
  changed?: { what: string; value: string; note?: string; gone?: true }[]; undo?: number; shows?: { what: string; value: string }[];
  question?: { id: string; text: string }; link?: { url: string; name: string }; play?: { key: string; name: string };
  /** A talk out loud. Empty when children use the product: what they say isn't kept. `seconds`: how long it was. */
  talk?: { from: 'user' | 'product'; text: string }[]; seconds?: number;
  /** It wrote by itself: the name of its agent. */
  agent?: string;
};
export type Creation = {
  key: string; kind: 'app' | 'agent' | 'rule' | 'notice'; name: string; about: string; when?: string; mine: boolean; by_itself: boolean; on: boolean;
  asks?: { question: string; options: string[] }; shared: 'waiting' | 'open' | 'refused' | null;
};
export type Shared = { id: string; kind: Creation['kind']; name: string; about: string; added: number };
export type Question = { id: string; text: string; about: string; with: Record<string, unknown>; always: boolean; status: 'open' | 'yes' | 'no' | 'over'; result: string; until: string };
export type Account = { id: string; app: string; name: string; status: 'on' | 'waiting' | 'again' };
export type Problem = { id: string; words: string; device: string | null; photo: string | null; at: string; answer: string; closed: boolean };
export type Choice = { id: string; name: string; about: string; chosen: boolean; sample?: string };
export type Me = {
  /** `children`: children from this age on use it, and until `agreed`, its grown-up hasn't said yes: nobody can talk with it. */
  user: string; product: { name: string; about: string; children: number | null; agreed: boolean }; devices: Device[]; can: Can[]; has: { key: string; what: string; value: string }[];
  creations: Creation[]; questions: Question[]; accounts: Account[]; sharing: boolean; remembers: boolean;
};

/** Somebody who plays, with their points. `asked`: the game waits for them; `answered`: they have. `here`: their phone is connected. */
export type Seat = { name: string; points: number; here: boolean; asked?: true; answered?: true };
/**
 * A game that is on. It is whole each time, so draw what stands here: its words, the answers to choose from, who plays.
 * `what`: what is new. `code`: others can join with it now. `seconds`: how long there still is for an answer. `sound`:
 * its voice, for a screen (`screen` plays it); '' stops it. It comes at once, too, when your page opens in the middle of a game.
 */
export type Play = {
  type: 'play'; key: string; name: string; what: 'on' | 'say' | 'ask' | 'players' | 'off'; text: string; options: string[]; players: Seat[];
  seconds?: number; code?: string; sound?: string; why?: string;
};

/** What happens, as it happens. `connected`: also after a pause without a connection, so ask `me()` again. */
export type Happens = {
  connected: { type: 'connected' };
  now: { type: 'now'; device: string; online: boolean; moving: boolean; readings: Record<string, unknown> };
  message: { type: 'message'; message: Message };
  changed: { type: 'changed' };
  working: { type: 'working'; on: string };
  /** It wants to talk, by itself: `talk({ call })` answers. */
  calls: { type: 'calls'; name: string; talk: string; sound: string };
  question: { type: 'question'; question: Question };
  account: { type: 'account'; account: Account; gone?: true };
  rule: { type: 'rule'; words: string; ok: boolean };
  learned: { type: 'learned'; facts: { topic: string; fact: string }[]; forgot: string[] };
  problem: { type: 'problem'; id: string };
  play: Play;
};

/** `code` is for your code ("needs_yes", "offline"), `message` for you. */
export class ChrystyError extends Error {
  readonly code: string;
  readonly status: number;
  constructor(code: string, message: string, status = 0) {
    super(message);
    this.name = 'ChrystyError';
    this.code = code;
    this.status = status;
  }
}

export type GetToken = () => string | Promise<string>;
type Body = Record<string, unknown>;
type Pass = { token: string; at: string; until: number; name: string };

/** A new one is fetched when the old one is good for less than this. */
const SOON_MS = 60_000;
const AGAIN_MS = { first: 1_000, most: 30_000 };

function passOf(token: string, at?: string): Pass {
  const [head] = token.replace(/^chrysty_[ug]t_/, '').split('.');
  let told: { a?: string; x?: number; n?: string } = {};
  try {
    const bytes = Array.from(atob(head.replace(/-/g, '+').replace(/_/g, '/')), (one) => one.charCodeAt(0));
    told = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes))) as typeof told;
  } catch { /* the first request says what is wrong with it */ }
  return { token, at: (at ?? told.a ?? ONLINE).replace(/\/$/, ''), until: told.x ?? Infinity, name: told.n ?? '' };
}

async function asks({ token, at }: Pass, method: string, path: string, body?: Body, signal?: AbortSignal): Promise<Response> {
  const response = await fetch(at + path, {
    method, signal, headers: { Authorization: `Bearer ${token}`, ...(body ? { 'Content-Type': 'application/json' } : {}) }, ...(body ? { body: JSON.stringify(body) } : {}),
  });
  if (response.ok) return response;
  const why = (await response.json().catch(() => ({}))) as { error?: string; message?: string };
  throw new ChrystyError(why.error ?? 'failed', why.message ?? `Chrysty answered ${response.status}.`, response.status);
}

/** What happens, over one connection that comes back by itself. */
class Line {
  readonly #given: { pass(fresh: boolean): Promise<Pass>; hears(news: { type: string }): void; says?(): object[]; over?(): void };
  #live: WebSocket | null = null;
  #again: ReturnType<typeof setTimeout> | null = null;
  #pause = AGAIN_MS.first;
  #on = false;

  /** `says`: what this page is, told each time the connection is there. `over`: it is closed for good. */
  constructor(given: { pass(fresh: boolean): Promise<Pass>; hears(news: { type: string }): void; says?(): object[]; over?(): void }) { this.#given = given; }

  open(): void {
    if (this.#on) return;
    this.#on = true;
    void this.#listen();
  }
  say(news: object): void { if (this.#live?.readyState === 1) this.#live.send(JSON.stringify(news)); }
  close(): void {
    this.#on = false;
    if (this.#again) clearTimeout(this.#again);
    this.#again = null;
    const live = this.#live;
    this.#live = null;
    live?.close();
  }
  async #listen(fresh = false): Promise<void> {
    const later = (now = false) => {
      this.#live = null;
      if (!this.#on) return;
      this.#again = setTimeout(() => { this.#again = null; void this.#listen(now); }, now ? 0 : this.#pause);
      if (!now) this.#pause = Math.min(AGAIN_MS.most, this.#pause * 2);
    };
    try {
      const { token, at } = await this.#given.pass(fresh);
      if (!this.#on || this.#live) return;
      const live = new WebSocket(`${at.replace(/^http/, 'ws')}/v1/live`, ['chrysty', token]);
      this.#live = live;
      live.onopen = () => {
        this.#pause = AGAIN_MS.first;
        for (const news of this.#given.says?.() ?? []) this.say(news);
        this.#given.hears({ type: 'connected' });
      };
      live.onmessage = ({ data }) => this.#given.hears(JSON.parse(String(data)) as { type: string });
      live.onclose = ({ code }) => {
        if (this.#live !== live) return;
        // 4404: that game is over. 4401: the token is; the next one comes at once, unless it was refused too.
        if (code === 4404) { this.close(); this.#given.over?.(); } else later(code === 4401 && !fresh);
      };
    } catch { later(); }
  }
}

/** `token`: asks your server for one, whenever a new one is needed. `at`: where Chrysty is, when the token shall not say it. */
export const connect = (token: GetToken, { at }: { at?: string } = {}): App => new App(token, at);

export class App {
  readonly #getToken: GetToken;
  readonly #at?: string;
  #pass: Pass | null = null;
  #asking: Promise<Pass> | null = null;
  readonly #listeners = new Map<string, Set<(news: never) => void>>();
  /** How many parts of this page show games. */
  #screens = 0;
  readonly #line = new Line({
    pass: (fresh) => this.#token(fresh), hears: (news) => this.#tell(news),
    says: () => [...(this.#calls ? [{ type: 'calls', on: true }] : []), ...(this.#screens ? [{ type: 'screen', on: true }] : [])],
  });

  constructor(token: GetToken, at?: string) {
    this.#getToken = token;
    this.#at = at;
  }

  async #token(fresh = false): Promise<Pass> {
    if (!fresh && this.#pass && this.#pass.until - Date.now() > SOON_MS) return this.#pass;
    this.#asking ??= (async () => {
      const token = (await this.#getToken()).trim();
      if (!token) throw new ChrystyError('no_token', 'Your server gave no token: is somebody signed in?');
      return (this.#pass = passOf(token, this.#at));
    })().finally(() => { this.#asking = null; });
    return this.#asking;
  }

  async #send(method: string, path: string, body?: Body, signal?: AbortSignal): Promise<Response> {
    try {
      return await asks(await this.#token(), method, path, body, signal);
    } catch (error) {
      // Signed out, or over: one new token, once.
      if ((error as ChrystyError).code !== 'bad_token') throw error;
      return asks(await this.#token(true), method, path, body, signal);
    }
  }
  /** Any endpoint, by its address: what this class has no word for. */
  async ask<T = Body>(method: 'GET' | 'POST' | 'DELETE', path: string, body?: Body): Promise<T> {
    return (await this.#send(method, path, method === 'POST' ? body ?? {} : undefined)).json() as Promise<T>;
  }

  /** Everything your app shows first: their devices, what they can do, what this person made, what waits for a yes. */
  me(): Promise<Me> { return this.ask('GET', '/v1/me'); }

  // ── Talk and chat ──
  /** They write, it answers, and really does it. This alone is enough for a whole app. */
  async chat(words: string, how: { device?: string; onText?: (text: string) => void; onDid?: (did: Did & { made: Made[] }) => void; onWorking?: (on: string) => void; signal?: AbortSignal } = {}): Promise<Message> {
    const response = await this.#send('POST', '/v1/chat', { words, stream: true, ...(how.device ? { device: how.device } : {}) }, how.signal);
    let done: Message | null = null;
    let rest = '';
    const read = (piece: string) => {
      const lines = (rest + piece).split('\n');
      rest = lines.pop() ?? '';
      for (const line of lines) {
        if (!line.trim()) continue;
        const { type, ...news } = JSON.parse(line) as { type: string; text?: string; on?: string; message?: Message | string; error?: string };
        if (type === 'text') how.onText?.(news.text ?? '');
        else if (type === 'did') how.onDid?.(news as unknown as Did & { made: Made[] });
        else if (type === 'working') how.onWorking?.(news.on ?? '');
        else if (type === 'done') done = news.message as Message;
        else if (type === 'failed') throw new ChrystyError(news.error ?? 'failed', String(news.message ?? ''));
      }
    };
    const reader = response.body?.getReader?.();
    // React Native gives the whole answer at once.
    if (!reader) read(`${await response.text()}\n`);
    else {
      const text = new TextDecoder();
      for (;;) {
        const { done: over, value } = await reader.read();
        read(over ? `${text.decode()}\n` : text.decode(value, { stream: true }));
        if (over) break;
      }
    }
    if (!done) throw new ChrystyError('cut', 'The connection was lost before the answer was there. messages() has it, once it is.');
    return done;
  }
  /** The newest last; `before`: older ones than this message. */
  async messages(before?: number): Promise<Message[]> { return (await this.ask<{ messages: Message[] }>('GET', `/v1/messages${before ? `?before=${before}` : ''}`)).messages; }
  /** Empties the chat. What it remembers of them stays: `forget` is for that. */
  async clear(): Promise<void> { await this.ask('DELETE', '/v1/messages'); }
  /** Takes back the last change; or everything since `message.undo`. */
  async undo(to?: number): Promise<Message> { return (await this.ask<{ message: Message }>('POST', '/v1/undo', to ? { to } : {})).message; }
  /**
   * Out loud, in a browser: call it from a click, and it asks for the microphone. `start`: a game that begins with it.
   * In a phone app, POST /v1/talk gives the address of the sound, for its own microphone.
   */
  async talk(how: { language?: string; device?: string; start?: string; call?: Happens['calls']; onWords?: (from: 'you' | 'product', text: string) => void; onEnd?: () => void; signal?: AbortSignal; program?: string } = {}): Promise<LiveTalk> {
    if (typeof AudioContext === 'undefined' || typeof navigator === 'undefined') throw new ChrystyError('no_sound', 'There is no browser sound here. POST /v1/talk gives the address of the sound: endpoints.md says how it goes.');
    try {
      return await startTalk({
        gaveUp: how.signal ?? new AbortController().signal, program: how.program,
        open: async () => {
          if (how.call) return { ok: true, talk: how.call.talk, sound: how.call.sound };
          return { ok: true, ...(await this.ask<{ talk: string; sound: string }>('POST', '/v1/talk', { language: how.language ?? navigator.language, device: how.device, start: how.start })) };
        },
        end: (talk) => void this.ask('DELETE', `/v1/talks/${talk}`).catch(() => {}),
        onWords: (from, text) => how.onWords?.(from, text),
        onEnd: () => how.onEnd?.(),
      });
    } catch (error) {
      if (error instanceof ChrystyError) throw error;
      const why = (error as { why?: string }).why || 'failed';
      throw new ChrystyError(why, { mic: 'The microphone was not allowed.', no_mic: 'There is no microphone.' }[why] ?? 'The talk could not begin.');
    }
  }

  // ── Their devices ──
  async devices(): Promise<Device[]> { return (await this.ask<{ devices: Device[] }>('GET', '/v1/devices')).devices; }
  /** The code that stands on the device. From then on it is theirs, with everything they made. */
  async add(code: string, name?: string): Promise<Device> { return (await this.ask<{ device: Device }>('POST', '/v1/devices', { code, ...(name ? { name } : {}) })).device; }
  async rename(device: string, name: string): Promise<Device> { return (await this.ask<{ device: Device }>('POST', `/v1/devices/${device}`, { name })).device; }
  /** They sell it or give it away: nothing of them stays on it. */
  async giveBack(device: string): Promise<void> { await this.ask('DELETE', `/v1/devices/${device}`); }
  /** A button of your app. What is risky fails with "needs_yes": ask them, then say it again with `yes: true`. */
  async do(name: string, args: Body = {}, how: { yes?: boolean; device?: string } = {}): Promise<unknown> { return (await this.ask<{ result: unknown }>('POST', '/v1/do', { name, args, ...how })).result; }
  /** Whatever moves, at once, and every game that is on. */
  async stop(device?: string): Promise<void> { await this.ask('POST', '/v1/stop', device ? { device } : {}); }

  // ── What they make: games, apps, agents, rules ──
  async creations(): Promise<Creation[]> { return (await this.ask<{ creations: Creation[] }>('GET', '/v1/creations')).creations; }
  /** What it says and asks comes as `play` to `on`; to play it out loud, `talk({ start: key })`. */
  async start(key: string, device?: string): Promise<Creation> { return (await this.ask<{ creation: Creation }>('POST', `/v1/creations/${key}/start`, device ? { device } : {})).creation; }
  async end(key: string): Promise<Creation> { return (await this.ask<{ creation: Creation }>('POST', `/v1/creations/${key}/stop`)).creation; }
  /** To a game that has asked something: the option they pressed, or their own words. */
  async say(key: string, words: string): Promise<void> { await this.ask('POST', `/v1/creations/${key}/answer`, { words }); }
  async remove(key: string): Promise<Message> { return (await this.ask<{ message: Message }>('DELETE', `/v1/creations/${key}`)).message; }
  /** Gives back a question that shows what others will see of it: it is shared after their yes. Only when you allow sharing. */
  async share(key: string): Promise<Question> { return (await this.ask<{ question: Question }>('POST', `/v1/creations/${key}/share`)).question; }
  async unshare(key: string): Promise<void> { await this.ask('DELETE', `/v1/creations/${key}/share`); }
  /** What the others who have this product share. */
  async shared(): Promise<Shared[]> { return (await this.ask<{ creations: Shared[] }>('GET', '/v1/shared')).creations; }
  async take(shared: string): Promise<Creation> { return (await this.ask<{ creation: Creation }>('POST', `/v1/shared/${shared}/add`)).creation; }

  // ── Games on a TV ──
  /**
   * This page is a screen for games: a TV, a tablet. They open here from now on, wherever they were asked for, and speak
   * here. Draw `play` each time: it is whole. Several people join with their phones, with `play.code` (`guest`).
   */
  screen(fn: (play: Play) => void): () => void {
    const voice = typeof Audio === 'undefined' ? null : new Audio();
    this.#screens += 1;
    if (this.#screens === 1) this.#line.say({ type: 'screen', on: true });
    const deaf = this.on('play', (play) => {
      if (voice && play.sound) {
        voice.src = play.sound;
        // A browser says nothing before the first key or click; a TV does.
        voice.play().catch(() => {});
      } else if (play.what === 'off' || play.sound === '') voice?.pause();
      fn(play);
    });
    return () => {
      voice?.pause();
      this.#screens -= 1;
      if (!this.#screens) this.#line.say({ type: 'screen', on: false });
      deaf();
    };
  }
  /** "We are all here": a button on the TV for a game that waits for its players. */
  async begin(key: string): Promise<void> { await this.ask('POST', `/v1/creations/${key}/begin`); }

  // ── Their accounts, and what waits for a yes ──
  async accounts(): Promise<Account[]> { return (await this.ask<{ accounts: Account[] }>('GET', '/v1/accounts')).accounts; }
  async apps(words = ''): Promise<{ app: string; name: string; about: string }[]> { return (await this.ask<{ apps: { app: string; name: string; about: string }[] }>('GET', `/v1/accounts/apps?words=${encodeURIComponent(words)}`)).apps; }
  /** Open `url` in the browser of their phone: they sign in there. `returnTo`: the address of your app they come back to. */
  signIn(app: string, returnTo?: string): Promise<{ account: Account; url: string }> { return this.ask('POST', '/v1/accounts', { app, ...(returnTo ? { return_to: returnTo } : {}) }); }
  /** They came back to your app: `account` and `code` stand in the address. */
  async signedIn(account: string, code: string): Promise<Account> { return (await this.ask<{ account: Account }>('POST', `/v1/accounts/${account}`, { code })).account; }
  async signOut(account: string): Promise<void> { await this.ask('DELETE', `/v1/accounts/${account}`); }
  async questions(): Promise<Question[]> { return (await this.ask<{ questions: Question[] }>('GET', '/v1/questions')).questions; }
  /** It is done at once after a yes. "always": this account may do it without asking, when `question.always` offers it. */
  async answer(question: string, answer: 'yes' | 'no' | 'always'): Promise<Question> { return (await this.ask<{ question: Question }>('POST', `/v1/questions/${question}`, { answer })).question; }
  /** What it no longer asks for: its camera after their first yes, and what they answered with "always". */
  async allowed(): Promise<{ what: string; name: string }[]> { return (await this.ask<{ allowed: { what: string; name: string }[] }>('GET', '/v1/allowed')).allowed; }
  /** They take that yes back. */
  async askAgain(what: string): Promise<void> { await this.ask('DELETE', `/v1/allowed/${encodeURIComponent(what)}`); }

  // ── What it remembers, and how it is ──
  async memory(): Promise<{ topic: string; fact: string }[]> { return (await this.ask<{ memory: { topic: string; fact: string }[] }>('GET', '/v1/memory')).memory; }
  /** One topic, or everything. */
  async forget(topic?: string): Promise<void> { await this.ask('DELETE', topic ? `/v1/memory/${encodeURIComponent(topic)}` : '/v1/memory'); }
  /** Other voices, or other AI models and services for something it has: `what` is the `key` of a line of `me().has`. */
  async choices(what: string, words = ''): Promise<Choice[]> { return (await this.ask<{ choices: Choice[] }>('GET', `/v1/choices?what=${encodeURIComponent(what)}&words=${encodeURIComponent(words)}`)).choices; }
  async choose(what: string, choice: string): Promise<Message> { return (await this.ask<{ message: Message }>('POST', '/v1/choose', { what, choice })).message; }
  /** How a voice sounds, to play it: `new Audio(URL.createObjectURL(await jarvis.sample(voice)))`. */
  async sample(voice: string): Promise<Blob> { return (await this.#send('GET', `/v1/voice?voice=${encodeURIComponent(voice)}`)).blob(); }

  // ── Problems, for you ──
  async problems(): Promise<Problem[]> { return (await this.ask<{ problems: Problem[] }>('GET', '/v1/problems')).problems; }
  /** `photo`: a data URL, or its base64. */
  async report(words: string, how: { photo?: string; device?: string } = {}): Promise<Problem> { return (await this.ask<{ problem: Problem }>('POST', '/v1/problems', { words, ...how })).problem; }

  // ── What happens, as it happens ──
  /** Gives back how to stop listening. The connection comes back by itself. */
  on<T extends keyof Happens>(type: T, fn: (news: Happens[T]) => void): () => void {
    const all = this.#listeners.get(type) ?? new Set();
    this.#listeners.set(type, all.add(fn as (news: never) => void));
    if (type === 'calls') this.#takesCalls();
    this.#line.open();
    return () => {
      all.delete(fn as (news: never) => void);
      if (type === 'calls') this.#takesCalls();
      if (Array.from(this.#listeners.values()).every((one) => !one.size)) this.close();
    };
  }
  /** It calls only an app that listens for it. Else it writes what it wanted to say. */
  get #calls(): boolean { return Boolean(this.#listeners.get('calls')?.size); }
  #takesCalls(): void { this.#line.say({ type: 'calls', on: this.#calls }); }
  /** Hears nothing any more. */
  close(): void {
    this.#listeners.clear();
    this.#line.close();
  }
  #tell(news: { type: string }): void {
    for (const fn of Array.from(this.#listeners.get(news.type) ?? [])) (fn as (news: object) => void)(news);
  }
}

/**
 * A phone in a game that is on a TV: its buttons, and nothing else of your product. Whoever holds it needs no account.
 * The token comes from your server, for the code on the TV and a name (`join` of `chrysty/server`). Keep it for as long
 * as the page is open: after a reload it is the same seat.
 *
 *   const phone = guest(token);
 *   phone.on((play) => draw(play.you?.asked && !play.you.answered ? play.options : []));
 *   await phone.answer('Jupiter');
 */
export const guest = (token: string): Guest => new Guest(token);

export class Guest {
  /** What they are called: two people called Anna are "Anna" and "Anna 2". */
  readonly name: string;
  readonly #pass: Pass;
  readonly #listeners = new Set<(play: Play & { you?: Seat }) => void>();
  #last: Play | null = null;
  readonly #line = new Line({
    pass: async () => this.#pass, hears: (news) => { if (news.type === 'play') this.#tell(news as Play); },
    // Its end was missed: the phone slept, or the TV was switched off.
    over: () => { if (this.#last?.what !== 'off') this.#tell({ ...(this.#last ?? { type: 'play', key: '', name: '', text: '', players: [] }), what: 'off', options: [] }); },
  });

  constructor(token: string) {
    this.#pass = passOf(token.trim());
    this.name = this.#pass.name;
  }

  /** What the TV shows, each time something is new. `you`: their own seat. When `what` is "off", the game is over. */
  on(fn: (play: Play & { you?: Seat }) => void): () => void {
    this.#listeners.add(fn);
    this.#line.open();
    return () => { this.#listeners.delete(fn); if (!this.#listeners.size) this.close(); };
  }
  /** One of `play.options`, as it stands there; or their own words, when there are none. It counts once. */
  async answer(words: string): Promise<void> { await asks(this.#pass, 'POST', '/v1/player/answer', { words }); }
  /** "We are all here": the game begins. */
  async begin(): Promise<void> { await asks(this.#pass, 'POST', '/v1/player/begin', {}); }
  close(): void {
    this.#listeners.clear();
    this.#line.close();
  }
  #tell(play: Play): void {
    this.#last = play;
    const you = play.players.find((one) => one.name === this.name);
    for (const fn of Array.from(this.#listeners)) fn({ ...play, ...(you ? { you } : {}) });
  }
}
