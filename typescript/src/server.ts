// The part for your own server, which holds your secret key and knows who your users are.
//
//   const chrysty = server(process.env.CHRYSTY_KEY);
//   app.get('/jarvis-token', signedIn, async (req, res) => res.send(await chrysty.token(req.user.id)));
//
// The page "API keys" of the Studio makes the key. Never put it into an app or a web page: everybody could read it there.
import { createHmac, randomUUID, timingSafeEqual } from 'node:crypto';

import { App, ChrystyError, type Device, type Problem, type Shared } from './app.ts';
import { HERE, LOCAL_KEY, ONLINE } from './where.ts';

export { ChrystyError } from './app.ts';

/** One of your users, by their id on your server. What they write, make and connect is theirs, and not here. */
export type User = { user: string; since: string; seen_at: string | null; devices: number; online: number; usd_this_month: number; newest: boolean };
/** One product that you made. `user`: whose it is; null while it waits for its first owner. */
export type Unit = { device: string; about: string; kit: string; made_at: string; user: string | null; name: string; online: boolean; seen_at: string | null };
export type Product = { name: string; version: number; sent: number | null; users: number; devices: number; online: number; trying: number; behind: number; sharing: 'no' | 'looked' | 'yes' };
/** `about`: how the device was in that moment. `worry`: a child said that it may need help, and nobody in its home was told. */
export type Report = Problem & { user: string; about: Body; worry: boolean };
/** `code`: the program of a game or an app, to read before you allow it. */
export type Review = Shared & { status: 'waiting' | 'open' | 'refused'; code?: string };
/** What your server hears, for a message on their phone. `money` is about you: your own AI money ends, or your products rest. */
export type Event = {
  type: 'message' | 'question' | 'account' | 'device.added' | 'device.removed' | 'limit' | 'problem' | 'worry' | 'shared';
  timestamp: string;
  data: { user: string } & Record<string, unknown>;
} | { type: 'money'; timestamp: string; data: { left_usd: number; rests: boolean } };
type Body = Record<string, unknown>;
type Headers_ = Headers | Record<string, string | string[] | undefined>;

/** An event that is older than this was kept by somebody, and sent again. */
const OLD_S = 300;
/** What only Chrysty and your server can make: it holds for this event, this moment and these bytes. */
const signature = (secret: string, id: string, at: string, body: string): Buffer => {
  if (!secret) throw new ChrystyError('no_secret', 'Give it the secret of your webhook: CHRYSTY_WEBHOOK_SECRET, or server(key, { secret }).');
  return createHmac('sha256', Buffer.from(secret.replace(/^whsec_/, ''), 'base64')).update(`${id}.${at}.${body}`).digest();
};

/** `secret`: the one your webhook got ("whsec_…"), or CHRYSTY_WEBHOOK_SECRET. `at`: where Chrysty is, or CHRYSTY_STUDIO (your key says it, too). */
export const server = (key: string | undefined, options: { secret?: string; at?: string } = {}): Server => new Server(key, options);

export class Server {
  readonly #key: string;
  readonly #secret: string;
  readonly #at: string;

  constructor(key: string | undefined, { secret = process.env.CHRYSTY_WEBHOOK_SECRET, at = process.env.CHRYSTY_STUDIO }: { secret?: string; at?: string } = {}) {
    if (!key?.startsWith('chrysty_sk_')) throw new ChrystyError('no_key', key ? 'This isn\'t a secret key: it begins with chrysty_sk_.' : 'Give it your secret key: the page "API keys" of the Studio makes one.');
    this.#key = key;
    this.#secret = secret ?? '';
    this.#at = (at || (key.startsWith(LOCAL_KEY) ? HERE : ONLINE)).replace(/\/$/, '');
  }

  /** Any endpoint, by its address. `user`: for one of your users, without a token. */
  async ask<T = Body>(method: 'GET' | 'POST' | 'PUT' | 'DELETE', path: string, body?: Body, user?: string): Promise<T> {
    const response = await fetch(this.#at + path, {
      method, headers: { Authorization: `Bearer ${this.#key}`, ...(user ? { 'Chrysty-User': encodeURIComponent(user) } : {}), 'Content-Type': 'application/json' },
      ...(method === 'POST' || method === 'PUT' ? { body: JSON.stringify(body ?? {}) } : {}),
    });
    const answer = (await response.json().catch(() => ({}))) as T & { error?: string; message?: string };
    if (!response.ok) throw new ChrystyError(answer.error ?? 'failed', answer.message ?? `Chrysty answered ${response.status}.`, response.status);
    return answer;
  }

  /**
   * For your app: it is good for this person and this product, for an hour. The first one makes their own copy of the
   * product. `child`: it is for their child, who talks and plays, and can set up, change, buy or say yes to nothing.
   */
  async token(user: string, how: { language?: string; zone?: string; seconds?: number; child?: boolean } = {}): Promise<string> { return (await this.ask<{ token: string }>('POST', '/v1/tokens', { user, ...how })).token; }
  /** Somebody joins a game on a TV, with the code that stands there: the token for their phone (`guest` of `chrysty/app`). They need no account. */
  async join(code: string, name: string): Promise<string> { return (await this.ask<{ token: string }>('POST', '/v1/players', { code, name })).token; }
  /** Everything your app can do for a person, from your server: they write to your bot, and it answers. */
  as(user: string): App { return new App(() => this.token(user), this.#at); }

  // ── Your users and what you sold ──
  async users(): Promise<User[]> { return (await this.ask<{ users: User[] }>('GET', '/v1/users')).users; }
  /** Forgets all of them: what they made, wrote and connected. Their devices wait for a next owner. */
  async forget(user: string): Promise<void> { await this.ask('DELETE', `/v1/users/${encodeURIComponent(user)}`); }
  /**
   * For a product that children use: this user, a grown-up, has agreed that it talks with their child; or no longer.
   * Before that, nobody can talk with theirs. How you make sure of it is yours.
   */
  async consent(user: string, agrees: boolean): Promise<void> { await this.ask('PUT', `/v1/users/${encodeURIComponent(user)}/consent`, { agrees }); }
  /** Every token made before now opens nothing any more. */
  async signOut(user: string): Promise<void> { await this.ask('DELETE', `/v1/users/${encodeURIComponent(user)}/tokens`); }
  /** A device is theirs without a code: you know who bought it. */
  async give(user: string, device: string, name?: string): Promise<Device> { return (await this.ask<{ device: Device }>('POST', `/v1/users/${encodeURIComponent(user)}/devices`, { device, ...(name ? { name } : {}) })).device; }
  async units(): Promise<Unit[]> { return (await this.ask<{ units: Unit[] }>('GET', '/v1/units')).units; }
  /** The device key: the same one goes into every device you sell. A new one ends the old one, for new devices only. */
  async deviceKey(): Promise<{ key: string; line: string }> { return this.ask('POST', '/v1/device-key'); }

  // ── Your product, for all of them ──
  product(): Promise<Product> { return this.ask('GET', '/v1/product'); }
  /** What you changed reaches people now: a few first, then all; or back to what they had before. */
  release(to: 'few' | 'all' | 'back', how: { users?: string[]; most?: number } = {}): Promise<{ version: number; now: number; users: number }> { return this.ask('POST', '/v1/release', { to, ...how }); }
  /** What people want to share with the others, when you look at it first. */
  async reviews(status: Review['status'] = 'waiting'): Promise<Review[]> { return (await this.ask<{ creations: Review[] }>('GET', `/v1/reviews?status=${status}`)).creations; }
  async review(id: string, allow: boolean, why = ''): Promise<void> { await this.ask('POST', `/v1/reviews/${id}`, { allow, ...(why ? { why } : {}) }); }
  async reports(): Promise<Report[]> { return (await this.ask<{ problems: Report[] }>('GET', '/v1/reports')).problems; }
  async reply(report: string, answer: string, closed = true): Promise<void> { await this.ask('POST', `/v1/reports/${report}`, { answer, closed }); }

  // ── What happens ──
  /** Where your server listens. Keep the secret it gives back: it is said once. */
  async listen(url: string): Promise<string> { return (await this.ask<{ secret: string }>('PUT', '/v1/webhook', { url })).secret; }
  webhook(): Promise<{ url: string | null; last: { type: string; at: string; answer: string }[] }> { return this.ask('GET', '/v1/webhook'); }
  async deaf(): Promise<void> { await this.ask('DELETE', '/v1/webhook'); }
  /** An event that came to that address, once it is sure that it is from Chrysty. `body`: exactly as it came, not parsed. */
  event(body: string | Uint8Array, headers: Headers_, secret = this.#secret): Event {
    const header = (name: string) => { const value = headers instanceof Headers ? headers.get(name) : headers[name]; return (Array.isArray(value) ? value[0] : value) ?? ''; };
    const [id, at, signatures] = ['webhook-id', 'webhook-timestamp', 'webhook-signature'].map(header);
    const text = typeof body === 'string' ? body : new TextDecoder().decode(body);
    const right = signature(secret, id, at, text);
    const signed = signatures.split(' ').some((one) => {
      const given = Buffer.from(one.replace(/^v1,/, ''), 'base64');
      return given.length === right.length && timingSafeEqual(given, right);
    });
    if (!signed) throw new ChrystyError('bad_signature', 'This did not come from Chrysty, or its body was changed on the way: give event() the body exactly as it came.', 401);
    if (Math.abs(Date.now() / 1_000 - Number(at)) > OLD_S) throw new ChrystyError('too_old', 'This event is too old: somebody may have sent it again.', 401);
    return JSON.parse(text) as Event;
  }
  /**
   * An event like ours, signed with your secret: send it to your own route, to try it before Chrysty can reach your
   * server. Any secret will do for that, the same on both sides: `CHRYSTY_WEBHOOK_SECRET=whsec_dHJ5`.
   */
  example(type: Event['type'], data: Body, secret = this.#secret): { headers: Record<string, string>; body: string } {
    const [id, at, body] = [randomUUID(), String(Math.floor(Date.now() / 1_000)), JSON.stringify({ type, timestamp: new Date().toISOString(), data })];
    return { headers: { 'Content-Type': 'application/json', 'webhook-id': id, 'webhook-timestamp': at, 'webhook-signature': `v1,${signature(secret, id, at, body).toString('base64')}` }, body };
  }
}
