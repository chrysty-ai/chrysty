// Where a product's key is kept, so its code works once: in the user's own folder (~/.chrysty/products), never in the
// project, where it could end up on GitHub. Its rules are next to it, so it follows them with no internet too. In a
// browser: the page's own storage.
import { CLOSE, LIB, within } from './protocol.ts';
import { ONLINE } from './where.ts';

/**
 * `claim`: one that people buy has a code of its own, for whoever owns it. `next`: the new key it got for its owner,
 * until the line has taken it once. `code`: what the code is known by that it was given.
 */
export type Kept = { line: string; key: string; claim?: string; next?: string; code?: string };
export type Keeper = {
  read(): Promise<Kept | null>;
  write(kept: Kept): Promise<void>;
  /** Its key and its rules: the device was removed. */
  forget(): Promise<void>;
  /** Its rules, as the line wrote them; with a text: keeps that one. */
  rules(text?: string): Promise<string>;
};

type Terminal = { isTTY?: boolean };
type Node = { process: {
  argv: string[]; env: Record<string, string | undefined>; platform: string; cwd(): string;
  stdin?: Terminal; stdout?: Terminal & { write(text: string): unknown };
} };
const node = (): Node['process'] | null => {
  const found = typeof process === 'undefined' ? undefined : (process as unknown as Node['process']);
  return found && Array.isArray(found.argv) && typeof found.cwd === 'function' ? found : null;
};

export const setting = (name: string): string => node()?.env[name] ?? '';

/** What a code is known by, once it was used: never the code itself. */
export const markOf = (code: string): string => {
  let mark = 5381;
  for (const one of code.replace(/[^A-Za-z0-9]/g, '').toUpperCase()) mark = (mark * 33 + one.charCodeAt(0)) >>> 0;
  return mark.toString(36);
};

/** Somebody sits at the terminal: what they type. '' when they only press Enter, null when nobody can be asked. */
export async function askTerminal(question: string, over: AbortSignal): Promise<string | null> {
  const { stdin, stdout } = node() ?? {};
  if (!stdin?.isTTY || !stdout?.isTTY || over.aborted) return null;
  const { createInterface } = await import('node:readline');
  // The terminal's own line, so that Backspace and Ctrl+C work as ever.
  const typing = createInterface({ input: stdin as never, terminal: false });
  return new Promise<string | null>((resolve) => {
    typing.once('line', (line) => resolve(line.trim()));
    typing.once('close', () => resolve(null));
    over.addEventListener('abort', () => resolve(null), { once: true });
    stdout.write(`${question} `);
  }).finally(() => typing.close());
}

/** Each time somebody presses Enter in the terminal of its program. False: there is no terminal. */
export async function onEnter(run: () => void, over: AbortSignal): Promise<boolean> {
  const { stdin, stdout } = node() ?? {};
  if (!stdin?.isTTY || !stdout?.isTTY || over.aborted) return false;
  const { createInterface } = await import('node:readline');
  const typing = createInterface({ input: stdin as never, terminal: false });
  typing.on('line', run);
  over.addEventListener('abort', () => typing.close(), { once: true });
  return true;
}

/** One program is one product: the same file started again is the same one. */
export function keeper(given?: string): Keeper {
  const running = node();
  if (running) {
    const place = async (end = '') => {
      const [{ createHash }, { homedir }, path] = await Promise.all([import('node:crypto'), import('node:os'), import('node:path')]);
      const home = path.join(running.env.CHRYSTY_HOME || path.join(homedir(), '.chrysty'), 'products');
      let program = path.resolve(running.argv[1] || running.cwd());
      if (running.platform === 'win32') program = program.toLowerCase();
      if (given) program += `#${given}`;
      return path.join(home, `${createHash('sha256').update(program).digest('hex').slice(0, 20)}${end}.json`);
    };
    // Whole or not at all: a computer turned off meanwhile never leaves half a key.
    const write = async (file: string, text: string) => {
      const [{ mkdir, rename, writeFile }, path] = await Promise.all([import('node:fs/promises'), import('node:path')]);
      await mkdir(path.dirname(file), { recursive: true });
      await writeFile(`${file}.tmp`, `${text}\n`, { mode: 0o600 });
      await rename(`${file}.tmp`, file);
    };
    return {
      async read() {
        const { readFile } = await import('node:fs/promises');
        try {
          const kept = JSON.parse(await readFile(await place(), 'utf8')) as Partial<Kept>;
          return typeof kept.key === 'string' && typeof kept.line === 'string' ? (kept as Kept) : null;
        } catch {
          return null;
        }
      },
      async write(kept) { await write(await place(), JSON.stringify(kept)); },
      async forget() {
        const { rm } = await import('node:fs/promises');
        for (const end of ['', '.rules']) await rm(await place(end), { force: true });
      },
      async rules(text) {
        if (text !== undefined) await write(await place('.rules'), text);
        const { readFile } = await import('node:fs/promises');
        return text ?? readFile(await place('.rules'), 'utf8').catch(() => '');
      },
    };
  }
  const name = `chrysty-product:${given || 'this-page'}`;
  const storage = typeof localStorage === 'undefined' ? undefined : localStorage;
  let memory: Kept | null = null;
  return {
    async read() {
      try {
        return memory ?? (JSON.parse(storage?.getItem(name) ?? 'null') as Kept | null);
      } catch {
        return null;
      }
    },
    async write(kept) {
      memory = kept;
      storage?.setItem(name, JSON.stringify(kept));
    },
    async forget() {
      memory = null;
      for (const end of ['', ':rules']) storage?.removeItem(name + end);
    },
    async rules(text) {
      if (text !== undefined) storage?.setItem(`${name}:rules`, text);
      return text ?? storage?.getItem(`${name}:rules`) ?? '';
    },
  };
}

export class NotConnected extends Error {
  /** `no_studio`: it has no code, and no Studio answers on this computer. `bad_code`: used, over ten minutes old, or mistyped; for a device key: replaced. `full`: no more devices for now. */
  readonly why: string;
  constructor(why: string, message: string) {
    super(message);
    this.why = why;
  }
}

/** A page has a name of its own already. */
const headers = (): Record<string, string> => ({ 'Content-Type': 'application/json', ...(node() ? { 'User-Agent': `chrysty-${LIB}` } : {}) });

/** The key for a code from the Studio, which works once; or for the device key, which every one that is sold has. */
export async function pair(line: string, code: string, name: string, about: string): Promise<Kept> {
  const response = await fetch(`${line}/v1/pair`, {
    method: 'POST',
    headers: headers(),
    body: JSON.stringify({ code, name, lib: LIB, about }),
    signal: within(10_000),
  }).catch(() => { throw new Error(`Nobody answers at ${line}`); });
  const answer = (await response.json().catch(() => ({}))) as { key?: string; error?: string; unit?: boolean; claim?: string };
  if (answer.key) return { line, key: answer.key, ...(answer.unit && answer.claim ? { claim: answer.claim } : {}) };
  if (answer.error === 'bad_code') {
    // A device key has 20 letters, a code has six.
    throw new NotConnected('bad_code', code.replace(/[^a-z0-9]/gi, '').length > 12 ? 'That device key didn\'t work. Make a new one in the Studio, under API keys.'
      : 'That code didn\'t work: it works once, for ten minutes. Get a new one in the Studio.');
  }
  if (answer.error === 'full') throw new NotConnected('full', 'This product has as many devices as it may have now. Its maker can add credit in the Studio, or write to support@chrysty.dev.');
  if (response.status === 429) throw new Error('Many products connect from here right now');
  throw new Error(`the line answered ${response.status} ${answer.error ?? ''}`.trim());
}

/** It is nobody's any more, and waits for its next owner. Whether someone had it. */
export async function release({ line, key, next }: Kept): Promise<boolean> {
  // The line may have taken its new key already, and then the old one opens nothing.
  for (const one of next ? [next, key] : [key]) {
    const response = await fetch(`${line}/v1/reset`, {
      method: 'POST', headers: { ...headers(), Authorization: `Bearer ${one}` }, body: '{}', signal: within(10_000),
    });
    const answer = (await response.json().catch(() => ({}))) as { ok?: boolean; released?: boolean; error?: string };
    if (answer.ok) return answer.released === true;
    if (answer.error !== 'not_unit' && answer.error !== 'bad_key') throw new Error(`the line answered ${response.status} ${answer.error ?? ''}`.trim());
  }
  throw new Error('only one that was started with a device key is given back like this: remove this device in the Studio');
}

const ITS_CODE = `the code from the Studio (${ONLINE}/studio: Connect a device)`;
export const TYPE_IT = `Type ${ITS_CODE}:`;

/** With no code: the Studio running on this computer gives one, for the product it has open. */
export async function askStudio(studio: string, program: string, about: string): Promise<{ line: string; code: string }> {
  let response: Response;
  try {
    response = await fetch(`${studio}/api/connect`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lib: LIB, about, program }), signal: within(5_000),
    });
  } catch {
    throw new NotConnected('no_studio', `It needs ${ITS_CODE}: give it once, ${node() ? 'CHRYSTY_CODE=YOUR-CODE' : 'start({ code: "YOUR-CODE" })'}.`);
  }
  const answer = (await response.json().catch(() => ({}))) as { ok?: boolean; line?: string; code?: string; error?: string };
  if (!answer.ok || !answer.line || !answer.code) throw new Error(`the Studio answered ${response.status} ${answer.error ?? ''}`.trim());
  return { line: answer.line, code: answer.code };
}

/** The line will never take this key again. */
export const over = (code: number): boolean => code === CLOSE.badKey || code === CLOSE.removed;
