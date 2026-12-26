// Its face on the screen of its computer: a window of the browser that is there already (the whole screen on a small board),
// or, with no desktop, the screen itself (/dev/fb0). Loaded when face() is called with nothing, and only then.
import child from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';

import { drawing, type Log, type Shown } from './screen.ts';

const PAGE = `<!doctype html><meta charset="utf-8"><title>@</title><style>html,body{margin:0;height:100%;overflow:hidden;background:#101116;cursor:none}canvas{display:block;width:100vw;height:100vh}</style><canvas></canvas><script type="module">
import { Drawn, FRAME } from './face.js';
const canvas = document.querySelector('canvas'), pen = canvas.getContext('2d'), now = { does: 'idle', feels: 'neutral', loud: 0, at: 0, look: null };
let drawn, picture, before = Date.now();
const size = () => {
  const times = Math.max(1, Math.min(Math.ceil(innerWidth / 480), Math.ceil(innerHeight / 360)));
  [canvas.width, canvas.height] = [Math.max(60, Math.floor(innerWidth / times)), Math.max(45, Math.floor(innerHeight / times))];
  drawn = new Drawn(canvas.width, canvas.height);
  if (now.look) drawn.look(now.look);
  picture = pen.createImageData(canvas.width, canvas.height);
};
addEventListener('resize', size);
size();
new EventSource('./news').onmessage = ({ data }) => {
  const told = JSON.parse(data);
  if ('loud' in told) told.at = Date.now();
  Object.assign(now, told);
  if (told.look) drawn.look(told.look);
};
setInterval(() => {
  const seconds = Math.min(0.2, (Date.now() - before) / 1000);
  before = Date.now();
  drawn.live(seconds, now.does, now.feels, now.does === 'speaking' && before - now.at < 150 ? now.loud : 0);
  if (!drawn.draw()) return;
  for (let i = 0, j = 0; i < drawn.dots.length; i += 3, j += 4) picture.data.set([drawn.dots[i], drawn.dots[i + 1], drawn.dots[i + 2], 255], j);
  pen.putImageData(picture, 0, 0);
}, FRAME);
</script>`;

function browserHere(): string | null {
  const { ProgramFiles = '', LOCALAPPDATA = '', PATH = '' } = process.env;
  const older = process.env['ProgramFiles(x86)'] ?? '';
  const all = process.platform === 'win32'
    ? [ProgramFiles, older, LOCALAPPDATA].filter(Boolean).flatMap((folder) => [path.join(folder, 'Google/Chrome/Application/chrome.exe'), path.join(folder, 'Microsoft/Edge/Application/msedge.exe')])
    : process.platform === 'darwin' ? ['Google Chrome', 'Microsoft Edge', 'Chromium'].map((name) => `/Applications/${name}.app/Contents/MacOS/${name}`)
      : PATH.split(path.delimiter).flatMap((folder) => ['chromium', 'chromium-browser', 'google-chrome', 'microsoft-edge'].map((name) => path.join(folder, name)));
  return all.find((path) => fs.existsSync(path)) ?? null;
}

function inWindow(title: string, log: Log): Shown {
  const secret = crypto.randomUUID();
  const listeners = new Set<http.ServerResponse>();
  const now: Record<string, unknown> = {};
  let program: child.ChildProcess | null = null;
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'chrysty-face-'));
  const server = http.createServer((asked, answer) => {
    const what = asked.url?.startsWith(`/${secret}/`) ? asked.url.slice(secret.length + 2) : null;
    if (what === '') answer.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }).end(PAGE.replace('@', () => title.replace(/[<&]/g, ' ')));
    else if (what === 'face.js') answer.writeHead(200, { 'content-type': 'text/javascript' }).end(fs.readFileSync(new URL(import.meta.url.endsWith('.ts') ? '../dist/face.js' : './face.js', import.meta.url)));
    else if (what === 'news') {
      answer.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-store' });
      answer.write(`data: ${JSON.stringify(now)}\n\n`);
      listeners.add(answer);
      asked.on('close', () => listeners.delete(answer));
    } else answer.writeHead(404).end();
  });
  const tell = (what: Record<string, unknown>) => { for (const one of listeners) one.write(`data: ${JSON.stringify(what)}\n\n`); };
  return {
    shows(does, feels) {
      Object.assign(now, { does, feels });
      tell({ does, feels });
      if (server.listening) return;
      server.listen(0, '127.0.0.1', () => {
        const url = `http://127.0.0.1:${(server.address() as { port: number }).port}/${secret}/`;
        const browser = browserHere();
        if (!browser) return log(`its face is at ${url}: open it in a browser of this computer`);
        const small = process.platform === 'linux' && /^arm/.test(os.arch());
        program = child.spawn(browser, [`--app=${url}`, `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check', small ? '--kiosk' : '--window-size=480,400'], { stdio: 'ignore' });
        program.on('error', () => log(`its face is at ${url}: open it in a browser of this computer`));
      });
      server.unref();
    },
    look(look) {
      now.look = look;
      tell({ look });
    },
    loud: (level) => tell({ loud: level }),
    close() {
      program?.kill();
      for (const one of listeners) one.end();
      server.close();
      setTimeout(() => { try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* the browser still has it: the system clears it away */ } }, 500).unref();
    },
  };
}

/** The screens of a small board that has no desktop, the smallest first: the one that was added to it. */
export function bareScreens(folder = '/sys/class/graphics', devices = '/dev'): { path: string; wide: number; high: number; bits: number; stride: number }[] {
  let names: string[] = [];
  try { names = fs.readdirSync(folder).filter((name) => /^fb\d+$/.test(name)); } catch { /* not a Linux */ }
  return names.flatMap((name) => {
    try {
      const said = (what: string) => fs.readFileSync(path.join(folder, name, what), 'ascii').trim();
      const [[wide, high], bits, stride] = [said('virtual_size').split(',').map(Number), Number(said('bits_per_pixel')), Number(said('stride'))];
      return [16, 24, 32].includes(bits) && wide > 0 && high > 0 && wide <= 4_096 && high <= 4_096 ? [{ path: path.join(devices, name), wide, high, bits, stride }] : [];
    } catch { return []; }
  }).sort((one, other) => one.wide * one.high - other.wide * other.high);
}

export function onBare(screen: { path: string; wide: number; high: number; bits: number; stride: number }, log: Log): Shown {
  const file = fs.openSync(screen.path, 'r+');
  // A big screen: fewer dots, each of them so many times bigger.
  const times = Math.max(1, Math.min(Math.ceil(screen.wide / 480), Math.ceil(screen.high / 360)));
  const [wide, high, bytes] = [Math.floor(screen.wide / times), Math.floor(screen.high / times), screen.bits / 8];
  const row = new Uint8Array(wide * times * bytes);
  const face = drawing(wide, high, (picture, { from, to }) => {
    for (let y = from; y < to; y += 1) {
      for (let x = 0, at = 0; x < wide; x += 1) {
        const [r, g, b] = picture.subarray((y * wide + x) * 3, (y * wide + x) * 3 + 3);
        const dot = bytes === 2 ? [((g & 0x1c) << 3) | (b >> 3), (r & 0xf8) | (g >> 5)] : bytes === 3 ? [b, g, r] : [b, g, r, 255];
        for (let k = 0; k < times; k += 1, at += bytes) row.set(dot, at);
      }
      for (let k = 0; k < times; k += 1) fs.writeSync(file, row, 0, row.length, (y * times + k) * screen.stride);
    }
  }, log);
  return { ...face, close: () => { face.close(); fs.closeSync(file); } };
}

const crc = (data: Uint8Array): number => {
  let sum = -1;
  for (const byte of data) {
    sum ^= byte;
    for (let k = 0; k < 8; k += 1) sum = (sum >>> 1) ^ (0xedb88320 & -(sum & 1));
  }
  return ~sum >>> 0;
};
function png(wide: number, high: number, dots: Uint8Array): Buffer {
  const part = (name: string, data: Buffer) => {
    const [body, ends] = [Buffer.concat([Buffer.from(name), data]), Buffer.alloc(8)];
    ends.writeUInt32BE(data.length, 0), ends.writeUInt32BE(crc(body), 4);
    return Buffer.concat([ends.subarray(0, 4), body, ends.subarray(4)]);
  };
  const [head, rows] = [Buffer.from([0, 0, 0, 0, 0, 0, 0, 0, 8, 2, 0, 0, 0]), Buffer.alloc((wide * 3 + 1) * high)];
  head.writeUInt32BE(wide, 0), head.writeUInt32BE(high, 4);
  for (let y = 0; y < high; y += 1) rows.set(dots.subarray(y * wide * 3, (y + 1) * wide * 3), y * (wide * 3 + 1) + 1);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), part('IHDR', head), part('IDAT', zlib.deflateSync(rows, { level: 1 })), part('IEND', Buffer.alloc(0))]);
}
/** A picture file in the place of a screen: to try it with nobody there. Five times a second is enough. */
const kept = (path: string, log: Log): Shown => drawing(320, 240, async (dots) => {
  fs.writeFileSync(`${path}.new`, png(320, 240, dots));
  fs.renameSync(`${path}.new`, path);
  await new Promise((done) => { setTimeout(done, 200).unref(); });
}, log);

/**
 * On the screen of its computer; or, before that, CHRYSTY_SCREEN: "off", another one of its screens ("/dev/fb1"), or a file
 * in its place ("face.png"). Null: it has none, and goes on without.
 */
export function onScreen(title: string, log: Log): Shown | null {
  const given = process.env.CHRYSTY_SCREEN?.trim() ?? '';
  if (given.toLowerCase() === 'off') return null;
  if (given.toLowerCase().endsWith('.png')) return kept(given, log);
  if (!given && (process.platform !== 'linux' || process.env.DISPLAY || process.env.WAYLAND_DISPLAY)) return inWindow(title, log);
  const screen = bareScreens().find(({ path }) => !given || path === given);
  if (!screen) {
    log(`face: ${given ? `there is no screen ${given}` : 'this computer has no screen'}. Or give face() the size of its screen and your own function`);
    return null;
  }
  try { fs.accessSync(screen.path, fs.constants.W_OK); } catch {
    log(`face: ${screen.path} may not be used yet: sudo usermod -aG video $USER, then start it again`);
    return null;
  }
  return onBare(screen, log);
}
