// Its face on a screen: one that a function of yours fills, the one of a small board, a picture file in its place. No
// window is ever opened here.
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterEach, beforeEach, test } from 'node:test';
import { crc32, inflateSync } from 'node:zlib';

import { Drawn } from '../src/face.ts';
import { Product } from '../src/index.ts';
import { bareScreens, onBare, onScreen } from '../src/window.ts';
import { pretend } from './pretend.ts';

// A blue box in the middle, on white; and a red spot when it is happy.
const DESIGNED = { inks: ['ffffff', '0000ff', 'ff0000'], feels: { neutral: [[1, 0, 1, 60, 45, 40, 40, 0, 0]], happy: [[0, 3, 2, 20, 20, 20, 20, 0, 0]] } };
const [WHITE, BLUE, RED, FIRST_BACK, FIRST_EYES] = ['ffffff', '0000ff', 'ff0000', '101116', 'a4f7e6'];
const dot = (picture: Uint8Array, x: number, y: number, wide = 120) => Buffer.from(picture.subarray((y * wide + x) * 3, (y * wide + x) * 3 + 3)).toString('hex');

let there: Awaited<ReturnType<typeof pretend>>;
let robot: Product;
let home = '';
const said: string[] = [];
beforeEach(async () => {
  there = await pretend();
  home = mkdtempSync(path.join(os.tmpdir(), 'chrysty-face-'));
  Object.assign(process.env, { CHRYSTY_HOME: home, CHRYSTY_STUDIO: there.url, CHRYSTY_SCREEN: 'off' });
  said.length = 0;
  robot = new Product('A toy', { log: (text) => said.push(text) });
});
afterEach(async () => {
  robot.close();
  await there.close();
});

/** The dots of a PNG that the kit wrote: how wide, how high, and three bytes each. */
function opened(file: string): { wide: number; high: number; dots: Buffer } {
  const every = readFileSync(file);
  const parts: Record<string, Buffer> = {};
  for (let at = 8; at < every.length;) {
    const [size, name] = [every.readUInt32BE(at), every.toString('ascii', at + 4, at + 8)];
    parts[name] = every.subarray(at + 8, at + 8 + size);
    assert.equal(every.readUInt32BE(at + 8 + size), crc32(every.subarray(at + 4, at + 8 + size)), name);
    at += 12 + size;
  }
  const [wide, high, rows] = [parts.IHDR!.readUInt32BE(0), parts.IHDR!.readUInt32BE(4), inflateSync(parts.IDAT!)];
  return { wide, high, dots: Buffer.concat(Array.from({ length: high }, (_, y) => rows.subarray(y * (wide * 3 + 1) + 1, (y + 1) * (wide * 3 + 1)))) };
}

test('a screen of yours shows the face that was designed', async () => {
  let shown = new Uint8Array();
  const rows: string[] = [];
  robot.face(120, 90, (picture, { from, to }) => { [shown] = [picture.slice()], rows.push(`${from}-${to}`); });
  await robot.start();
  const hello = await there.next('hello');
  assert.deepEqual((hello.commands as { about: string }[]).map(({ about }) => about), ['face']);
  await there.until('the first face', () => shown.length);
  assert.deepEqual([shown.length, dot(shown, 0, 0), dot(shown, 39, 38), rows[0]], [120 * 90 * 3, FIRST_BACK, FIRST_EYES, '0-90']);
  // Its maker designs another one in the Studio: the line sends it with the rules.
  there.send({ t: 'rules', rules: [], look: DESIGNED });
  await there.until('the new face', () => dot(shown, 0, 0) === WHITE && dot(shown, 60, 45) === BLUE);
  there.send({ t: 'do', id: 'one', name: 'senses', args: { feels: 'happy' } });
  await there.until('it is happy', () => dot(shown, 20, 20) === RED && dot(shown, 60, 45) === WHITE);
});

test('the face it had is there before the line is', async () => {
  robot.face(120, 90, () => {});
  await robot.start();
  await there.next('hello');
  there.send({ t: 'rules', rules: [], look: DESIGNED });
  await new Promise((done) => { setTimeout(done, 200); });
  robot.close();
  await there.close();
  let shown = new Uint8Array();
  robot = new Product('A toy', { log: () => {} });
  robot.face(120, 90, (picture) => { shown = picture.slice(); });
  void robot.start().catch(() => {});
  await there.until('the designed one, with no line', () => shown.length && dot(shown, 60, 45) === BLUE);
});

test('a function that fails is said once, and a size is two numbers', async () => {
  robot.face(12, 9, () => { throw new Error('no cable'); });
  await robot.start();
  await there.until('it says so', () => said.includes('face: no cable'));
  there.send({ t: 'rules', rules: [], look: DESIGNED });
  await new Promise((done) => { setTimeout(done, 200); });
  assert.equal(said.filter((one) => one.includes('no cable')).length, 1);
  for (const size of [[240, 0], [2.5, 240], [240, 'x']] as [number, number][]) assert.throws(() => robot.face(...size, () => {}), /how many dots/);
});

test('its mouth opens with its voice, and its eyes blink', () => {
  const drawn = new Drawn(120, 90);
  const mouth = () => {
    let count = 0;
    for (let y = 52; y < 90; y += 1) for (let x = 40; x < 80; x += 1) if (dot(drawn.dots, x, y) !== FIRST_BACK) count += 1;
    return count;
  };
  drawn.draw();
  const closed = mouth();
  assert.equal(drawn.draw(), null, 'nothing moved: its screen keeps what it shows');
  let [open, calm] = [0, 0];
  for (let i = 0; i < 150; i += 1) {
    drawn.live(0.04, 'speaking', 'neutral', 0.1);
    drawn.draw();
    open = Math.max(open, mouth());
    if (dot(drawn.dots, 39, 31) === FIRST_BACK) calm += 1; // the upper end of its left eye: closed
  }
  assert.ok(open > closed * 3, `${open} dots, and ${closed} while it is closed`);
  assert.ok(calm > 0 && calm < 75, `${calm} of 150 moments with its eyes closed`);
  for (let i = 0; i < 20; i += 1) drawn.live(0.04, 'idle', 'neutral', 0);
  drawn.draw();
  assert.equal(mouth(), closed);
});

test('what comes is checked before it is drawn', () => {
  const drawn = new Drawn(120, 90);
  for (const wrong of [null, [], {}, { inks: [], feels: {} }, { ...DESIGNED, inks: ['zz', '0000ff'] }, { ...DESIGNED, feels: { neutral: [] } }, { inks: DESIGNED.inks, feels: { happy: [] } }]) {
    drawn.look(wrong);
    drawn.draw();
    assert.equal(dot(drawn.dots, 0, 0), FIRST_BACK, JSON.stringify(wrong));
  }
  drawn.look({ ...DESIGNED, feels: { neutral: [['a'], [9, 0, 1, 1, 1, 1, 1, 1, 1], [1, 0, 1, null, 1, 1, 1, 1, 1], ...DESIGNED.feels.neutral] } });
  drawn.draw();
  assert.equal(dot(drawn.dots, 60, 45), BLUE, 'what can be drawn is');
});

test('the screens of a small board', async () => {
  const [folder, devices] = [path.join(home, 'graphics'), path.join(home, 'dev')];
  mkdirSync(devices);
  for (const [name, size, bits, stride] of [['fb0', '1920,1080', 32, 7680], ['fb1', '240,180', 16, 512], ['fb2', '240,180', 8, 240], ['fbcon', '1,1', 16, 2]]) {
    mkdirSync(path.join(folder, `${name}`), { recursive: true });
    for (const [what, words] of [['virtual_size', size], ['bits_per_pixel', bits], ['stride', stride]]) writeFileSync(path.join(folder, `${name}`, `${what}`), `${words}\n`);
  }
  const found = bareScreens(folder, devices);
  assert.deepEqual(found.map((one) => ({ ...one, path: path.basename(one.path) })), [
    { path: 'fb1', wide: 240, high: 180, bits: 16, stride: 512 }, { path: 'fb0', wide: 1_920, high: 1_080, bits: 32, stride: 7_680 },
  ], 'the small one, that was added to it, is first');
  for (const screen of found) {
    writeFileSync(screen.path, Buffer.alloc(screen.stride * screen.high));
    const face = onBare(screen, (words) => said.push(words));
    face.look(DESIGNED);
    face.shows('idle', 'neutral');
    const at = (x: number, y: number) => readFileSync(screen.path).subarray(y * screen.stride + (x * screen.bits) / 8).subarray(0, screen.bits / 8).toString('hex');
    const [white, blue] = screen.bits === 16 ? ['ffff', '1f00'] : ['ffffffff', 'ff0000ff'];
    await there.until('its face', () => at(screen.wide - 2, screen.high - 2) === white);
    assert.deepEqual([at(1, 1), at(screen.wide / 2, screen.high / 2)], [white, blue], screen.path);
    face.close();
  }
  assert.deepEqual(said, []);
});

test('a picture file in its place', async () => {
  const file = path.join(home, 'face.png');
  process.env.CHRYSTY_SCREEN = file;
  robot.face();
  await robot.start();
  await there.next('hello');
  await there.until('its first face', () => existsSync(file));
  const { wide, high, dots } = opened(file);
  assert.deepEqual([wide, high, dot(dots, 1, 1, 320)], [320, 240, FIRST_BACK]);
  there.send({ t: 'rules', rules: [], look: DESIGNED });
  await there.until('the designed one', () => dot(opened(file).dots, 160, 120, 320) === BLUE);
});

test('"off", and a screen that is not there: it goes on without', async () => {
  robot.face();
  await robot.start();
  assert.deepEqual((await there.next('hello')).commands, []);
  process.env.CHRYSTY_SCREEN = '/dev/fb7';
  assert.equal(onScreen('A toy', (words) => said.push(words)), null);
  assert.match(said.at(-1)!, /^face: there is no screen \/dev\/fb7\. Or give face\(\)/);
});
