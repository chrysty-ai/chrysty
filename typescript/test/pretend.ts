// A pretend Studio and a pretend line in one, on this computer: what the kit's tests talk to.
import { readFileSync } from 'node:fs';
import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import { createServer as createSealed } from 'node:https';
import type { AddressInfo } from 'node:net';

import { WebSocketServer, type WebSocket } from 'ws';

// Never the Studio that is really open on this computer: at this address nobody listens.
process.env.CHRYSTY_STUDIO = 'http://127.0.0.1:9';

export const KEY = `cdk1.${'ab'.repeat(16)}.${'K'.repeat(43)}`;
/** What one that people buy gets for its owner's time. */
export const NEW_KEY = `cdk1.${'ab'.repeat(16)}.${'N'.repeat(43)}`;
export type Message = Record<string, unknown> & { t: string };

const read = async (request: IncomingMessage) => {
  let text = '';
  for await (const piece of request) text += piece;
  return JSON.parse(text || '{}') as Record<string, unknown>;
};

/** `sealed`: with this key and certificate it is an https line. */
export async function pretend(port = 0, sealed?: { key: string; cert: string }) {
  const heard: Message[] = [];
  const here = {
    url: '', heard,
    /** The photos it sent: what came with each, and its bytes. */
    photos: [] as { header: Message; bytes: Buffer }[],
    /** What asked for a code, and what paired with one. */
    asked: [] as Record<string, unknown>[], paired: [] as Record<string, unknown>[],
    codes: true as boolean | 'full', silent: false, badKeys: [] as string[], refuse: 0,
    /** One that people buy: the code for its owner, and whether somebody has it. The keys it came with, in order. */
    claim: '', owned: false, keys: [] as string[], resets: [] as string[],
    /** Somebody adds it with its code (4012), or it is nobody's any more (4013): it is told by the end of its line. */
    owner(some: boolean) {
      here.owned = some;
      here.socket!.close(some ? 4012 : 4013, some ? 'claimed' : 'released');
    },
    socket: null as WebSocket | null,
    /** A talk with its own microphone: why there is none, where it came, what it said, and its sound. */
    noTalk: '', sound: null as WebSocket | null, soundAt: '', told: [] as Message[], sounds: [] as Buffer[],
    /** So many thousandths of a second of its voice, all at once. */
    speak(id: number, ms: number, level = 8_000) {
      const piece = Buffer.alloc(8 + Math.round(ms * 16) * 2);
      piece.writeUInt32LE(id, 0);
      piece.writeUInt32LE(16_000, 4);
      for (let at = 8; at < piece.length; at += 2) piece.writeInt16LE(level, at);
      here.sound!.send(piece);
    },
    /**
     * A sentence of a second, as it comes: a good part of it at once, a moment of nothing, the rest bit by bit. False when
     * this computer was too busy for that: then its rest came too late, and a silence in the middle is right.
     */
    async sentence(id: number) {
      const [from, pause] = [Date.now(), (ms: number) => new Promise((resolve) => { setTimeout(resolve, ms); })];
      here.speak(id, 600);
      await pause(100);
      for (let i = 0; i < 8; i += 1) {
        here.speak(id, 50);
        await pause(20);
      }
      const took = Date.now() - from;
      if (took < 400) return true;
      await pause(1_500);
      return false;
    },
    tell: (message: object) => here.sound!.send(JSON.stringify(message)),
    /** Until something is so, or a failed test. */
    async until(what: string, so: () => unknown, most = 4_000) {
      for (const end = Date.now() + most; !so();) {
        if (Date.now() > end) throw new Error(`not within ${most} ms: ${what}`);
        await new Promise((resolve) => setTimeout(resolve, 5));
      }
    },
    send: (message: object) => here.socket!.send(JSON.stringify(message)),
    /** The next message of a kind, or a failed test. */
    async next(kind: string, most = 3_000): Promise<Message> {
      const end = Date.now() + most;
      for (;;) {
        const at = heard.findIndex((message) => message.t === kind);
        if (at >= 0) return heard.splice(0, at + 1).at(-1)!;
        if (Date.now() > end) throw new Error(`no "${kind}" within ${most} ms`);
        await new Promise((resolve) => setTimeout(resolve, 5));
      }
    },
    async close() {
      for (const socket of sockets.clients) socket.terminate();
      sockets.close();
      server.closeAllConnections();
      await new Promise((resolve) => server.close(resolve));
    },
  };
  const answers = async (request: IncomingMessage, response: ServerResponse) => {
    const body = await read(request);
    const answer = (status: number, given: object) => response.writeHead(status, { 'Content-Type': 'application/json' }).end(JSON.stringify(given));
    if (request.url === '/api/connect') {
      here.asked.push(body);
      return answer(200, { ok: true, line: here.url, code: 'K7Q-29F' });
    }
    if (request.url === '/v1/reset') {
      const key = String(request.headers.authorization).replace('Bearer ', '');
      here.resets.push(key);
      if (here.badKeys.includes(key)) return answer(401, { ok: false, error: 'bad_key' });
      if (!here.claim) return answer(403, { ok: false, error: 'not_unit' });
      const released = here.owned;
      answer(200, { ok: true, released });
      return void (released && here.owner(false));
    }
    here.paired.push(body);
    return here.codes === true ? answer(200, { ok: true, key: KEY, name: body.name, ...(here.claim ? { unit: true, claim: here.claim } : {}) }) : answer(403, { ok: false, error: here.codes || 'bad_code' });
  };
  const server = sealed ? createSealed(sealed, answers) : createServer(answers);
  const sockets = new WebSocketServer({ server, handleProtocols: () => 'chrysty.v1' });
  sockets.on('connection', (socket, request) => {
    if (request.url?.startsWith('/v1/talks/')) {
      [here.sound, here.soundAt] = [socket, request.url];
      socket.on('message', (data, binary) => { if (binary) here.sounds.push(data as Buffer); else here.told.push(JSON.parse(String(data)) as Message); });
      return;
    }
    here.socket = socket;
    // A program's key comes in either place (a browser can't set headers).
    const key = request.headers.authorization?.replace('Bearer ', '') ?? String(request.headers['sec-websocket-protocol']).split(/,\s*/).find((one) => one.startsWith('key.'))?.slice(4) ?? '';
    socket.on('message', (data, binary) => {
      if (here.silent) return;
      if (binary) {
        const [frame, length] = [data as Buffer, (data as Buffer).readUInt32BE(0)];
        const header = JSON.parse(frame.subarray(4, 4 + length).toString()) as Message;
        here.photos.push({ header, bytes: frame.subarray(4 + length) });
        return void heard.push(header);
      }
      const text = String(data);
      if (text === 'ping') return socket.send('pong');
      const message = JSON.parse(text) as Message;
      heard.push(message);
      if (message.t === 'live?') {
        const { id } = message;
        socket.send(JSON.stringify(here.noTalk ? { t: 'live', id, state: 'failed', why: here.noTalk } : { t: 'live', id, state: 'ready', url: `${here.url.replace('http', 'ws')}/v1/talks/5a90/sound`, token: '' }));
      }
      if (message.t !== 'hello') return;
      here.keys.push(key);
      if (here.badKeys.includes(key)) return socket.close(4003, 'bad_key');
      if (here.refuse) return socket.close(here.refuse, 'refused');
      if (here.claim && !here.owned) return socket.send(JSON.stringify({ t: 'unclaimed' }));
      if (here.claim && key === KEY) return socket.send(JSON.stringify({ t: 'key', key: NEW_KEY }));
      socket.send(JSON.stringify({ t: 'welcome', v: 1, name: 'Nora', limits: {} }));
    });
  });
  await new Promise<void>((resolve) => server.listen(port, sealed ? 'localhost' : '127.0.0.1', resolve));
  here.url = `${sealed ? 'https://localhost' : 'http://127.0.0.1'}:${(server.address() as AddressInfo).port}`;
  return here;
}

/** How long each sound in a file is, in samples: silence is between two. */
export function runs(file: string): number[] {
  let bytes = Buffer.alloc(0);
  try { bytes = readFileSync(file); } catch { /* nothing yet */ }
  const lengths = [0];
  for (let at = 0; at + 1 < bytes.length; at += 2) if (Math.abs(bytes.readInt16LE(at)) > 1_000) lengths[lengths.length - 1]! += 1; else if (lengths.at(-1)) lengths.push(0);
  return lengths.filter(Boolean);
}
