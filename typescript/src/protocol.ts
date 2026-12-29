// The line's protocol as this kit keeps it (docs/protocol.md). The numbers are the line's own.

export const VERSION = 1;
export const SUBPROTOCOL = 'chrysty.v1';
export const LIB = 'typescript/1.0.1';

export const LIMITS = {
  cans: 50, canAbout: 300, args: 8, canSeconds: 600, values: 100, valueText: 60,
  reads: 32, readsPerMessage: 20, readAbout: 200, readText: 120, unit: 16,
  events: 30, eventBytes: 2_048, eventsKept: 100, messagesPerSecond: 20, rules: 30, ruleRestMs: 5_000, toldRestMs: 300,
  helloMs: 10_000, stopAfterMs: 2_000, pingMovingMs: 500, pingIdleMs: 5_000, photoBytes: 524_288,
} as const;

/** What the line asks for when an answer needs a photo: every kit calls it this. */
export const SNAP = 'snap';
/** And for its microphone, its loudspeaker and its face. */
export const SENSES = 'senses';

/** Why the line closed, by its close code. */
export const CLOSE = { replaced: 4001, badKey: 4003, removed: 4004, off: 4009, badHello: 4010, claimed: 4012, released: 4013 } as const;

// ── What the browser of a TV from 2020 has not got ──
/** Object.fromEntries. */
export const fromPairs = <T>(pairs: readonly (readonly [string, T])[]): Record<string, T> => {
  const all: Record<string, T> = {};
  for (const [name, value] of pairs) all[name] = value;
  return all;
};
/** AbortSignal.timeout: like it, it never keeps a program alive. */
export function within(ms: number): AbortSignal {
  const stop = new AbortController();
  const timer: unknown = setTimeout(() => stop.abort(), ms);
  (timer as { unref?: () => void }).unref?.();
  return stop.signal;
}

const NAME = /^[a-z][a-z0-9_]{0,31}$/;
const READING_NAME = /^[a-z][a-z0-9_]{0,39}$/;

export function checkName(name: string, what: string): string {
  if (!NAME.test(name)) throw new Error(`${what} "${name}": use small letters, digits and _, starting with a letter`);
  return name;
}
export function checkReading(name: string): string {
  if (!READING_NAME.test(name)) throw new Error(`reads "${name}": use small letters, digits and _, starting with a letter`);
  return name;
}

export type Value = string | number | boolean | null;

/** The one that is meant: "Hot water" is 'hot_water'. Your function never gets another one. */
export function theOneOf(arg: string, some: readonly (string | number)[], value: unknown): string | number {
  const bare = (one: unknown) => String(one).trim().toLowerCase().replace(/[\s_]+|(?<=\p{L})-(?=\p{L})/gu, '_'); // never "-30" for 30
  const exact = some.find((one) => String(one) === String(value));
  const near = some.filter((one) => typeof one === 'string' && bare(one) === bare(value));
  if (exact === undefined && near.length !== 1) throw new Error(`${arg}: one of ${some.join(', ')}`);
  return exact ?? near[0];
}

/** A value as the line takes it: a number, a short text, true, false or null. */
export function valueOf(value: unknown): Value {
  if (value === undefined || value === null) return null;
  if (typeof value === 'boolean') return value;
  if (typeof value === 'number') return Number.isFinite(value) ? value : null;
  return String(value).slice(0, LIMITS.readText);
}

/** What the first bytes of a photo say it is; '' when it is none. */
function photoType(bytes: Uint8Array): string {
  const word = (at: number, length: number) => String.fromCharCode(...bytes.subarray(at, at + length));
  return bytes[0] === 0xff && bytes[1] === 0xd8 ? 'image/jpeg' : word(1, 3) === 'PNG' ? 'image/png' : word(0, 4) === 'RIFF' && word(8, 4) === 'WEBP' ? 'image/webp' : '';
}

/** A photo as the line takes it: how long its header is, the header, then the photo itself. */
export function photoFrame(photo: unknown): Uint8Array<ArrayBuffer> {
  const bytes = photo instanceof ArrayBuffer ? new Uint8Array(photo) : ArrayBuffer.isView(photo) ? new Uint8Array(photo.buffer, photo.byteOffset, photo.byteLength) : new Uint8Array();
  const type = photoType(bytes);
  if (!type) throw new Error(`it sees nothing: ${bytes.length ? 'this is no JPEG, PNG or WebP' : 'its camera gave no photo'}`);
  if (bytes.length > LIMITS.photoBytes) throw new Error(`its photo is too big (${Math.ceil(bytes.length / 1024)} KB, at most ${LIMITS.photoBytes / 1024}): make it smaller, 1024 pixels wide is plenty`);
  const header = new TextEncoder().encode(JSON.stringify({ t: 'photo', type }));
  const frame = new Uint8Array(4 + header.length + bytes.length);
  new DataView(frame.buffer).setUint32(0, header.length);
  frame.set(header, 4);
  frame.set(bytes, 4 + header.length);
  return frame;
}
