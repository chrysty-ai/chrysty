// A talk by the product's own microphone and loudspeaker, its face and its camera. Everything here is a function or a
// file: no real microphone, loudspeaker or camera is ever opened.
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterEach, beforeEach, test } from 'node:test';

import { Product } from '../src/index.ts';
import { programs, reached } from '../src/own.ts';
import { pretend, runs } from './pretend.ts';

let there: Awaited<ReturnType<typeof pretend>>;
let robot: Product | null = null;
let home = '';
const said: string[] = [];
const wait = (ms: number) => new Promise((resolve) => { setTimeout(resolve, ms); });

beforeEach(async () => {
  there = await pretend();
  home = mkdtempSync(path.join(os.tmpdir(), 'chrysty-own-'));
  Object.assign(process.env, { CHRYSTY_HOME: home, CHRYSTY_STUDIO: there.url, CHRYSTY_MICROPHONE: 'off', CHRYSTY_SPEAKER: 'off', CHRYSTY_CAMERA: 'off' });
  said.length = 0;
});
afterEach(async () => {
  robot?.close();
  robot = null;
  await there.close();
});

/** Yours, never this computer's. */
const own = () => { for (const name of ['CHRYSTY_MICROPHONE', 'CHRYSTY_SPEAKER', 'CHRYSTY_CAMERA']) delete process.env[name]; };
/** Somebody speaks all the time. */
async function* loud(over: AbortSignal) {
  while (!over.aborted) {
    yield new Int16Array(320).fill(5_000);
    await wait(20);
  }
}
const isQuiet = (piece: Buffer) => piece.every((byte) => byte === 0);

test('it hears, speaks and shows how it feels, with your own functions', async () => {
  own();
  const played: number[] = [];
  const faces: string[] = [];
  robot = new Product('A toy', { log: (text) => said.push(text) });
  robot.hears(loud).speaks((sound) => { played.push(...sound); }).face((does, feels) => { faces.push(`${does}, ${feels}`); });
  await robot.start();
  const hello = await there.next('hello');
  assert.equal(hello.live, true);
  assert.deepEqual(faces, ['idle, neutral'], 'its face is there from the start');
  assert.deepEqual((hello.commands as { name: string; about: string; args: string[] }[]).map(({ name, about, args }) => ({ name, about, args })), [{ name: 'senses', about: 'talks, face', args: ['at', 'feels'] }]);

  robot.talk();
  await there.until('its sound is here', () => there.sound);
  assert.equal(there.soundAt, '/v1/talks/5a90/sound?rate=16000&ahead=2');
  assert.equal(there.sounds.length, 0, 'nothing is sent before the other side is ready');
  there.tell({ t: 'ready' });
  await there.until('it is heard', () => there.sounds.length > 3);
  assert.equal(there.sounds[0]!.length, 1_280);
  assert.ok(!isQuiet(there.sounds[1]!), 'they are heard from the first moment, while its two notes are played');
  assert.ok(played.length > 3_000, 'two notes say that it listens');

  there.tell({ t: 'you', text: 'Hello' });
  await there.until('it thinks', () => faces.at(-1) === 'thinking, neutral');
  there.send({ t: 'do', id: 'one', name: 'senses', args: { feels: 'happy' } });
  assert.equal((await there.next('done')).ok, true);
  there.speak(1, 600);
  await there.until('it speaks', () => faces.at(-1) === 'speaking, happy');
  await there.until('it is silent', () => isQuiet(there.sounds.at(-1)!));
  there.sounds.length = 0;
  await there.until('what it hears meanwhile', () => there.sounds.length > 2);
  assert.deepEqual(there.sounds.slice(0, 3).map(isQuiet), [true, true, true], 'it doesn\'t hear itself');
  await there.until('it listens again', () => faces.at(-1) === 'listening, happy');
  there.sounds.length = 0;
  await there.until('they are heard again', () => there.sounds.length > 1);
  assert.ok(!isQuiet(there.sounds.at(-1)!));

  // Its button: while it speaks, it stops. While it listens, the talk is over.
  played.length = 0;
  there.speak(2, 1_500);
  await there.until('it speaks', () => faces.at(-1) === 'speaking, happy');
  robot.talk();
  await there.until('it is told', () => there.told.some((one) => one.t === 'cut'));
  assert.equal(faces.at(-1), 'listening, happy');
  const shown = faces.length;
  there.speak(2, 300); // it was on its way when they pressed
  await wait(800);
  assert.deepEqual(faces.slice(shown), [], 'nothing more of that sentence is heard');
  there.speak(3, 100);
  await there.until('the next one is', () => faces.slice(shown).join() === 'speaking, happy,listening, happy');
  robot.talk();
  await there.until('it hangs up', () => there.told.some((one) => one.t === 'bye'));
  assert.equal(faces.at(-1), 'idle, neutral');
  assert.deepEqual(said.filter((one) => /can't|no talk/.test(one)), []);
});

test('its voice is given little by little, and what is cut is never heard', async () => {
  own();
  let given = 0;
  robot = new Product('A toy', { log: null }).hears(loud).speaks((sound) => { given += sound.length / 16; });
  await robot.start();
  robot.talk();
  await there.until('its sound is here', () => there.sound);
  there.tell({ t: 'ready' });
  await wait(300);
  given = 0;
  const began = Date.now();
  for (let i = 0; i < 60; i += 1) there.speak(1, 50);
  await wait(500);
  const [ms, passed] = [given, Date.now() - began];
  assert.ok(ms > 450 && ms < passed + 450, `${ms} ms of 3,000 after ${passed}`);
  there.tell({ t: 'hold' });
  await wait(100);
  const held = given;
  await wait(300);
  assert.equal(given, held);
  there.tell({ t: 'on' });
  await there.until('it goes on', () => given > held);
  there.tell({ t: 'cut' });
  await wait(100);
  const cut = given;
  await wait(400);
  assert.equal(given, cut);
});

test('with `interrupt`, people are heard while it speaks', async () => {
  own();
  robot = new Product('A speakerphone', { log: null }).hears(loud, { interrupt: true }).speaks(() => {});
  await robot.start();
  robot.talk();
  await there.until('its sound is here', () => there.sound);
  there.tell({ t: 'ready' });
  there.speak(1, 1_000);
  await wait(300);
  there.sounds.length = 0;
  await there.until('they are heard', () => there.sounds.length > 2);
  assert.deepEqual(there.sounds.slice(0, 3).map(isQuiet), [false, false, false]);
});

test('no talk: it says why, in plain words', async () => {
  own();
  robot = new Product('A toy', { log: (text) => said.push(text) });
  robot.talk();
  assert.match(said.at(-1)!, /give it hears\(\) and speaks\(\)/);
  robot.hears(loud).speaks(() => {});
  robot.talk();
  assert.match(said.at(-1)!, /isn't connected yet/);
  await robot.start();
  there.noTalk = 'month_limit';
  robot.talk();
  await there.until('it says why', () => said.includes('no talk: the most for this month is reached'));
  // Its button may be pressed again at once: it asks a moment later.
  there.noTalk = 'too_soon';
  robot.talk();
  await wait(200);
  there.noTalk = '';
  await there.until('its sound is here', () => there.sound);
  there.tell({ t: 'over', why: 'maker_limit' });
  await there.until('it says why', () => said.some((one) => one.startsWith('the talk is over: its maker\'s AI money is used up')));
});

test('a call: the other side says where its talk is', async () => {
  own();
  robot = new Product('A toy', { log: null }).hears(loud).speaks(() => {});
  await robot.start();
  const at = `${there.url.replace('http', 'ws')}/v1/talks/77aa/sound`;
  there.send({ t: 'do', id: 'one', name: 'senses', args: { at } });
  assert.equal((await there.next('done')).ok, true);
  await there.until('its sound is here', () => there.sound);
  assert.match(there.soundAt, /^\/v1\/talks\/77aa\/sound\?rate/);
  there.send({ t: 'do', id: 'two', name: 'senses', args: { at } });
  assert.deepEqual([(await there.next('done')).ok], [false], 'one talk at a time');
});

test('a file in the place of its microphone, its loudspeaker and its camera; and "off"', async () => {
  const [hello, spoken, photo] = ['hello.wav', 'said.wav', 'photo.jpg'].map((name) => path.join(home, name)) as [string, string, string];
  const wav = Buffer.alloc(44 + 32_000);
  wav.write('RIFF', 0, 'latin1');
  wav.write('WAVEfmt ', 8, 'latin1');
  for (const [at, value, bytes] of [[16, 16, 4], [20, 1, 2], [22, 1, 2], [24, 16_000, 4], [34, 16, 2], [40, 32_000, 4]] as const) wav.writeUIntLE(value, at, bytes);
  wav.write('data', 36, 'latin1');
  for (let at = 44; at < wav.length; at += 2) wav.writeInt16LE(3_000, at);
  writeFileSync(hello, wav);
  writeFileSync(photo, Buffer.from([0xff, 0xd8, 0xff, 0xe0, 1, 2, 3]));
  Object.assign(process.env, { CHRYSTY_MICROPHONE: hello, CHRYSTY_SPEAKER: spoken, CHRYSTY_CAMERA: photo });
  robot = new Product('A toy', { log: null }).hears().speaks().sees();
  await robot.start();
  assert.deepEqual(((await there.next('hello')).commands as { name: string }[]).map(({ name }) => name), ['snap', 'senses']);
  there.send({ t: 'do', id: 'one', name: 'snap', args: {} });
  assert.equal((await there.next('done')).ok, true);
  assert.equal(there.photos.length, 1);
  robot.talk();
  await there.until('its sound is here', () => there.sound);
  there.tell({ t: 'ready' });
  await there.until('the file is heard', () => there.sounds.some((one) => one.readInt16LE(0) === 3_000));
  there.speak(1, 100, 1_234);
  await there.until('what it said is in its file', () => { try { return readFileSync(spoken).includes(Buffer.from([0xd2, 0x04, 0xd2, 0x04])); } catch { return false; } });
  robot.close();

  Object.assign(process.env, { CHRYSTY_MICROPHONE: 'off', CHRYSTY_SPEAKER: 'off', CHRYSTY_CAMERA: 'off' });
  robot = new Product('A lamp', { log: null }).hears().speaks().sees();
  await robot.start();
  const last = await there.next('hello');
  assert.deepEqual([last.commands, last.live], [[], undefined], 'it says only what it really has');
});

test('what its computer has: a program that is there', () => {
  assert.deepEqual(programs.record('linux', '').map((one) => one[0]), ['arecord', 'sox']);
  assert.deepEqual(programs.play('linux', 'plughw:1')[0]!.slice(-2), ['-D', 'plughw:1']);
  assert.deepEqual(programs.record('darwin', '')[0]!.slice(0, 7), ['sox', '-q', '--buffer', '4096', '-t', 'coreaudio', 'default']);
  assert.deepEqual(programs.play('linux', '')[0], 'aplay -q -t raw -f S16_LE -r 16000 -c 1 -F 20000 -R 1'.split(' '), 'it begins at once');
  assert.equal(programs.photo('linux', '')[0]![0], 'rpicam-jpeg');
  assert.ok(programs.photo('linux', '/dev/video2')[0]!.includes('/dev/video2'));
});

/** A pretend SoX or aplay: like them, it plays whole blocks only, into a file. And a pretend arecord: somebody hums. */
const PLAYS = `const fs = require('node:fs'); let kept = Buffer.alloc(0);
process.stdin.on('data', (data) => { kept = Buffer.concat([kept, data]); const whole = kept.length - (kept.length % 4096); fs.appendFileSync(process.argv[1], kept.subarray(0, whole)); kept = kept.subarray(whole); });
process.stdin.on('end', () => fs.appendFileSync(process.argv[1], 'THE END.'));`;
const RECORDS = 'setInterval(() => process.stdout.write(Buffer.alloc(640, 0x10)), 20)';

test('a program that plays keeps no word for itself, and is let go when nothing is said', async (t) => {
  own();
  const played = path.join(home, 'played');
  const asked: string[] = [];
  t.mock.method(programs, 'record', () => { asked.push('record'); return [['no-such-program'], [process.execPath, '-e', RECORDS]]; });
  t.mock.method(programs, 'play', () => { asked.push('play'); return [[process.execPath, '-e', PLAYS, played]]; });
  robot = new Product('A toy', { log: (text) => said.push(text) }).hears().speaks();
  await robot.start();
  robot.talk();
  await there.until('its sound is here', () => there.sound);
  there.tell({ t: 'ready' });
  await there.until('they are heard', () => there.sounds.some((one) => one.readInt16LE(0) === 0x1010));
  await wait(500);
  there.speak(1, 100);
  await there.until('all of a short word, with no other after it', () => runs(played).includes(1_600));
  await wait(300);
  // As it comes: a good part of it at once, a moment of nothing, the rest bit by bit.
  there.speak(2, 600);
  await wait(150);
  for (let i = 0; i < 8; i += 1) {
    there.speak(2, 50);
    await wait(20);
  }
  await there.until('one sentence, in one piece', () => runs(played).at(-1) === 16_000);
  assert.deepEqual(asked, ['record', 'play']);
  robot.close();
  await there.until('its loudspeaker is let go', () => readFileSync(played).includes('THE END.'));
  assert.deepEqual(said.filter((one) => one.includes('can\'t')), []);
});

test('where its sound goes: a Studio on another computer is where its line is', () => {
  const at = 'ws://127.0.0.1:4747/v1/talks/5a90/sound';
  assert.equal(reached(at, 'http://127.0.0.1:4748'), `${at}?rate=16000&ahead=2`);
  assert.equal(reached(at, 'http://192.168.1.20:4749'), 'ws://192.168.1.20:4749/v1/talks/5a90/sound?rate=16000&ahead=2');
  assert.equal(reached('wss://intelligence.chrysty.dev/v1/talks/5a90/sound', 'https://line.example'), 'wss://intelligence.chrysty.dev/v1/talks/5a90/sound?rate=16000&ahead=2');
});
