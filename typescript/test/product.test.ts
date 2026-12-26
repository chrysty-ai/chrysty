// The kit against a pretend Studio and a pretend line (pretend.ts):   npm test
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { PassThrough } from 'node:stream';
import { afterEach, beforeEach, test } from 'node:test';

import { NotConnected, Product } from '../src/index.ts';
import { KEY, NEW_KEY, pretend } from './pretend.ts';

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
let there: Awaited<ReturnType<typeof pretend>>;
let said: string[];
let made: Product[];
let keys = '';
beforeEach(async () => {
  there = await pretend();
  said = [];
  made = [];
  process.env.CHRYSTY_HOME = mkdtempSync(path.join(os.tmpdir(), 'chrysty-kit-'));
  keys = path.join(process.env.CHRYSTY_HOME, 'products');
});
afterEach(async () => {
  for (const product of made) product.close();
  await there.close();
});
const product = (program?: string) => {
  const one = new Product('A home robot with wheels', { log: (text) => said.push(text), program });
  made.push(one);
  return one;
};
const start = async (robot: Product) => {
  await robot.start({ studio: there.url });
  return there.next('hello');
};
const ask = async (name: string, args: Record<string, unknown> = {}) => {
  there.send({ t: 'do', id: '1', name, args });
  return there.next('done');
};

// ── Connecting ──

test('the first time the Studio gives its key, then it is kept', async () => {
  const robot = product();
  const hello = await start(robot);
  assert.equal(robot.name, 'Nora');
  assert.equal(hello.about, 'A home robot with wheels');
  assert.equal(there.asked[0].about, 'A home robot with wheels');
  const [file] = readdirSync(keys);
  assert.deepEqual(JSON.parse(readFileSync(path.join(keys, file), 'utf8')), { line: there.url, key: KEY });
  robot.close();
  await start(product());
  assert.deepEqual([there.asked.length, there.paired.length], [1, 1], 'the same program is the same product');
  await start(product('the arm'));
  assert.equal(readdirSync(keys).length, 2, 'a second product of the same file has a key of its own');
});

test('one that people buy: it shows its code, takes a key of its own for its owner, and its reset button gives it back', async () => {
  there.claim = 'MLPN-3867-QMN9';
  const factory = { code: 'the-factory-code', line: there.url };
  // Its key: neither its rules, nor a file that it is still writing (".tmp").
  const itsKey = () => path.join(keys, readdirSync(keys).find((file) => file.endsWith('.json') && !file.includes('rules'))!);
  const kept = () => JSON.parse(readFileSync(itsKey(), 'utf8'));
  const until = async (look: () => boolean) => { for (let i = 0; !look(); i += 1) { assert.ok(i < 150, said.join('\n')); await wait(20); } };
  const shown: (string | null)[] = [];
  let robot = product().tells('stuck', 'It can\'t move').onUnclaimed((code) => shown.push(code));
  await robot.start(factory);
  assert.deepEqual([shown, robot.connected, kept()], [[there.claim], false, { line: there.url, key: KEY, claim: there.claim }]);
  robot.happened('stuck');
  there.owner(true);
  await until(() => robot.connected);
  assert.deepEqual(shown, [there.claim, null]);
  await until(() => kept().key === NEW_KEY && !kept().next);
  assert.deepEqual(there.keys, [KEY, KEY, NEW_KEY]);
  await wait(50);
  assert.equal(there.heard.some((one) => one.t === 'e'), false, 'what happened while nobody had it is told to nobody');
  // It starts again: still theirs, and paired once.
  robot.close();
  robot = product().onUnclaimed((code) => shown.push(code));
  await robot.start(factory);
  assert.deepEqual([there.keys.at(-1), there.paired.length, shown.length], [NEW_KEY, 1, 3]);
  assert.equal(await robot.reset(), true);
  await until(() => shown.length === 4);
  assert.deepEqual([shown.at(-1), there.resets], [there.claim, [NEW_KEY]]);
  assert.equal(await robot.reset(), false, 'nobody had it');
  // The line has forgotten its new key, and knows the one before.
  robot.close();
  there.badKeys.push(NEW_KEY);
  writeFileSync(itsKey(), JSON.stringify({ line: there.url, key: KEY, claim: there.claim, next: NEW_KEY }));
  await product().start(factory);
  assert.deepEqual(there.keys.slice(-2), [NEW_KEY, KEY]);
  // One from the Studio is no such thing.
  there.claim = '';
  const mine = product('the arm');
  await start(mine);
  await assert.rejects(mine.reset(), /device key/);
});

test('a code from another computer, and one that doesn\'t work', async () => {
  await product().start({ code: 'ABC-234', line: there.url });
  assert.deepEqual([there.asked.length, there.paired[0].code], [0, 'ABC-234']);
  // Its key is kept: the code has done its work. Another code connects it anew.
  made[0].close();
  await product().start({ code: 'abc 234', line: there.url });
  assert.equal(there.paired.length, 1);
  made[1].close();
  await product().start({ code: 'XYZ-789', line: there.url });
  assert.deepEqual(there.paired.map((one) => one.code), ['ABC-234', 'XYZ-789']);
  there.codes = false;
  await assert.rejects(product('another').start({ code: 'ABC-234', line: there.url }), (error) => error instanceof NotConnected && error.why === 'bad_code');
  await assert.rejects(product('sold').start({ code: 'DNQBL-4SP5T-X7K2M-9PQRS', line: there.url }), /^Error: That device key didn't work\. Make a new one/);
  there.codes = 'full';
  await assert.rejects(product('another').start({ code: 'ABC-234', line: there.url }), (error) => error instanceof NotConnected && error.why === 'full' && /as many devices as it may have/.test(error.message));
});

test('in a terminal it asks for the code, and again when it was mistyped', async () => {
  const [typed, shown] = [new PassThrough(), [] as string[]];
  const [stdin, stdout] = (['stdin', 'stdout'] as const).map((name) => Object.getOwnPropertyDescriptor(process, name)!);
  Object.defineProperty(process, 'stdin', { configurable: true, value: Object.assign(typed, { isTTY: true }) });
  Object.defineProperty(process, 'stdout', { configurable: true, value: { isTTY: true, write: (text: string) => shown.push(text) } });
  const print = console.log;
  console.log = (text: string) => { shown.push(text); };
  const asked = async (times: number) => { for (let i = 0; shown.filter((one) => one.startsWith('chrysty: Type the code')).length < times; i += 1) { assert.ok(i < 300, shown.join('\n')); await wait(20); } };
  try {
    const robot = new Product('A home robot with wheels');
    made.push(robot);
    const started = robot.start({ studio: 'http://127.0.0.1:9', line: there.url });
    await asked(1);
    typed.write('\n');
    await asked(2);
    there.codes = false;
    typed.write('ABC-243\n');
    await asked(3);
    there.codes = true;
    typed.write('ABC-234\n');
    await started;
    assert.deepEqual([shown.filter((one) => !one.includes('Type the code')), there.paired.map((one) => one.code)], [['chrysty: That code didn\'t work: it works once, for ten minutes. Get a new one in the Studio.', 'chrysty: connected as Nora'], ['ABC-243', 'ABC-234']]);
    // Closed while it asks: it lets go of the terminal.
    robot.close();
    const other = new Product('Another', { program: 'another' });
    void other.start({ studio: 'http://127.0.0.1:9' }).catch(() => {});
    await asked(4);
    other.close();
    await wait(30);
    assert.equal(typed.listenerCount('data'), 0);
  } finally {
    console.log = print;
    Object.defineProperty(process, 'stdin', stdin);
    Object.defineProperty(process, 'stdout', stdout);
  }
});

test('it waits for a Studio that opens later, and says it once', async () => {
  const port = Number(new URL(there.url).port);
  await there.close();
  const started = product().start({ studio: `http://127.0.0.1:${port}` });
  await wait(1_800);
  assert.equal(said.length, 1, said.join('\n'));
  assert.match(said[0], /It needs the code from the Studio \(https:\/\/intelligence\.chrysty\.dev\/studio: Connect a device\): give it once, CHRYSTY_CODE=/);
  there = await pretend(port);
  await started;
});

test('a key that opens nothing any more is replaced', async () => {
  await start(product());
  made[0].close();
  const file = path.join(keys, readdirSync(keys)[0]);
  const old = `cdk1.${'cd'.repeat(16)}.${'O'.repeat(43)}`;
  mkdirSync(keys, { recursive: true });
  writeFileSync(file, JSON.stringify({ line: there.url, key: old }));
  there.badKeys.push(old);
  await product().start({ studio: there.url });
  assert.equal(there.asked.length, 2);
  assert.equal(JSON.parse(readFileSync(file, 'utf8')).key, KEY);
});

test('removed in the Studio, it stops and forgets its key', async () => {
  there.refuse = 4004;
  await assert.rejects(product().start({ studio: there.url }), /removed in the Studio: connect it again with a new code/);
  assert.deepEqual(readdirSync(keys), []);
});

// ── What it can do ──

test('one of a few values: said to Chrysty, and never another one', async () => {
  const robot = product();
  const drinks: unknown[] = [];
  robot.can('make', 'Make a drink: espresso, latte or hot water', { drink: ['espresso', 'latte', 'hot_water'], cups: [1, 2, undefined] }, ({ drink, cups }) => {
    const known: 'espresso' | 'latte' | 'hot_water' = drink; // its type knows them too
    drinks.push([known, cups]);
  });
  robot.can('look', 'Look to a side: Left or right', { side: ['left', 'right'] }, () => {});
  robot.can('tilt', 'Tilt by 30 or 60 degrees', { degrees: ['30', '60'] }, () => {});
  const commands = (await start(robot)).commands as { about: string; kinds: string[]; values: object }[];
  assert.deepEqual(commands.slice(0, 2).map(({ about, kinds, values }) => [about, kinds, values]), [
    ['Make a drink: espresso, latte or hot water', ['text', 'number?'], { drink: ['espresso', 'latte', 'hot_water'], cups: [1, 2] }],
    ['Look to a side: Left or right', ['text'], { side: ['left', 'right'] }],
  ]);
  await ask('make', { drink: 'hot_water', cups: 2 });
  await ask('make', { drink: 'Hot water', cups: null });
  assert.deepEqual(await ask('make', { drink: 'tea' }), { t: 'done', id: '1', ok: false, err: 'drink: one of espresso, latte, hot_water' });
  assert.deepEqual(await ask('make', { drink: 'latte', cups: -1 }), { t: 'done', id: '1', ok: false, err: 'cups: one of 1, 2' });
  assert.deepEqual(drinks, [['hot_water', 2], ['hot_water', undefined]]);
  assert.equal((await ask('tilt', { degrees: 30 })).ok, true);
  for (const degrees of [-30, '-30', 3]) assert.equal((await ask('tilt', { degrees })).err, 'degrees: one of 30, 60');
});

test('can runs your function', async () => {
  const ran: unknown[] = [];
  const robot = product();
  robot.can('drive', 'Drive to a room', { room: 'text', slowly: 'yes/no?' }, async ({ room, slowly }, { by }) => {
    ran.push(room, slowly, by);
    return 'arrived';
  });
  robot.can('open_door', 'Open the front door', () => { throw new Error('the lock is stuck'); }, { risky: true, moves: false, limit: 5 });
  robot.can('say', 'Say something', ['words'], ({ words }) => words);
  const hello = await start(robot);
  assert.deepEqual(hello.commands, [
    { name: 'drive', about: 'Drive to a room', args: ['room', 'slowly'], kinds: ['text', 'bool?'], risky: null, moves: true },
    { name: 'open_door', about: 'Open the front door', args: [], kinds: [], risky: true, moves: false, limit: 5 },
    { name: 'say', about: 'Say something', args: ['words'], kinds: ['any'], risky: null, moves: true },
  ]);
  there.send({ t: 'do', id: '7', name: 'drive', args: { room: 'kitchen', other: 1 }, by: 'Maya' });
  assert.equal((await there.next('ack')).id, '7');
  assert.deepEqual(await there.next('done'), { t: 'done', id: '7', ok: true, v: 'arrived' });
  assert.deepEqual(ran, ['kitchen', undefined, 'Maya']);
  assert.equal((await ask('open_door')).err, 'the lock is stuck');
  assert.equal((await ask('say', { words: 'hello' })).v, 'hello');
  assert.equal((await ask('fly')).err, 'unknown_command');
});

test('a name or a kind that can\'t be one is said at once', () => {
  const robot = product();
  assert.throws(() => robot.can('goTo', 'Go', () => {}), /small letters/);
  assert.throws(() => robot.can('go', 'Go', { room: 'string' as 'text' }, () => {}), /not a kind of value/);
  for (const room of [[], [''], ['x'.repeat(61)], Array.from({ length: 101 }, (_, i) => i)]) assert.throws(() => robot.can('go', 'Go', { room }, () => {}), /can "go", room: 1 to 100 values, each at most 60 characters/);
  assert.throws(() => robot.reads('Battery', 'x', () => 1), /small letters/);
});

test('one thing at a time, in the order asked', async () => {
  const ran: string[] = [];
  const robot = product();
  robot.can('go', 'Go somewhere', { place: 'text' }, async ({ place }) => {
    ran.push(`to the ${place}`);
    await wait(40);
    ran.push(`at the ${place}`);
  });
  await start(robot);
  for (const place of ['kitchen', 'hall']) there.send({ t: 'do', id: place, name: 'go', args: { place } });
  assert.equal((await there.next('done')).id, 'kitchen');
  assert.equal((await there.next('done')).id, 'hall');
  assert.deepEqual(ran, ['to the kitchen', 'at the kitchen', 'to the hall', 'at the hall']);
});

// ── What it reads ──

test('reads is sent when it changes', async () => {
  let level = 82;
  const robot = product();
  robot.reads('battery', 'Battery left, in %', () => level, { unit: '%', every: 0.2 });
  robot.reads('noisy', 'Its sensor', () => { throw new Error('not plugged in'); }, { every: 0.2 });
  robot.reads('doing', 'What it does now');
  const hello = await start(robot);
  assert.deepEqual(hello.readings, [
    { name: 'battery', about: 'Battery left, in %', unit: '%', health: false }, { name: 'noisy', about: 'Its sensor', unit: '', health: false }, { name: 'doing', about: 'What it does now', unit: '', health: false }]);
  assert.deepEqual((await there.next('r')).r, { battery: 82 });
  await wait(500);
  level = 81;
  assert.deepEqual((await there.next('r')).r, { battery: 81 }, 'nothing between: it hadn\'t changed');
  robot.now('doing', 'resting');
  assert.deepEqual((await there.next('r')).r, { doing: 'resting' });
  assert.deepEqual(said.filter((text) => text.includes('noisy')), ['reads "noisy": not plugged in'], 'said once');
  robot.tells('stuck', 'It can\'t move any more').happened('stuck', { where: 'hallway' });
  assert.deepEqual(await there.next('e'), { t: 'e', n: 'stuck', d: { where: 'hallway' } });
});

// ── Stopping ──

const driving = async () => {
  const stops: string[] = [];
  const robot = product().onStop((why) => stops.push(why));
  robot.can('drive', 'Drive around', async (_, { stopping }) => { await new Promise((resolve) => stopping.addEventListener('abort', resolve)); }, { limit: 1 });
  await start(robot);
  there.send({ t: 'do', id: '1', name: 'drive', args: {}, limit: 60 });
  await there.next('moving');
  return { robot, stops };
};

test('sees gives one photo, when it is asked for one', async () => {
  const jpeg = Buffer.from([0xff, 0xd8, 0xff, 0xe0, 1, 2, 3]);
  let photo: unknown = jpeg;
  const robot = product();
  robot.sees(async () => photo as Buffer);
  const hello = await start(robot);
  assert.deepEqual((hello.commands as { name: string; risky: boolean; moves: boolean }[]).map(({ name, risky, moves }) => [name, risky, moves]), [['snap', false, false]]);
  await wait(100);
  assert.equal(there.photos.length, 0, 'nobody asked: no photo leaves');
  assert.equal((await ask('snap')).ok, true);
  assert.deepEqual([there.photos[0].header, there.photos[0].bytes], [{ t: 'photo', type: 'image/jpeg' }, jpeg]);
  photo = new Blob([Buffer.from('RIFF....WEBPVP8 ')]);
  await ask('snap');
  assert.equal(there.photos[1].header.type, 'image/webp');
  for (const [wrong, why] of [[null, /its camera gave no photo/], [Buffer.from('hello'), /no JPEG, PNG or WebP/], [Buffer.concat([jpeg, Buffer.alloc(600_000)]), /too big \(586 KB, at most 512\)/]] as const) {
    photo = wrong;
    const { ok, err } = await ask('snap');
    assert.equal(ok, false);
    assert.match(String(err), why);
  }
  assert.equal(there.photos.length, 2);
  // What it sees is asked while it drives: the photo doesn't wait for the end of the way.
  photo = jpeg;
  let there_now = () => {};
  robot.can('drive', 'Drive', () => new Promise<void>((resolve) => { there_now = resolve; }));
  there.send({ t: 'do', id: '2', name: 'drive' });
  assert.equal((await ask('snap')).id, '1');
  assert.equal(there.photos.length, 3);
  there_now();
  assert.equal((await there.next('done')).id, '2');
});

test('Stop reaches your code, and what waited is dropped', async () => {
  const { stops } = await driving();
  there.send({ t: 'do', id: '2', name: 'drive', args: {} });
  await there.next('ack');
  there.send({ t: 'stop' });
  assert.deepEqual([(await there.next('done')).id, (await there.next('done')).id].sort(), ['1', '2']);
  assert.deepEqual(stops, ['stop']);
});

test('without news from the line for two seconds, it stops by itself', async () => {
  const { stops } = await driving();
  const from = Date.now();
  there.silent = true;
  while (!stops.length && Date.now() - from < 4_000) await wait(5);
  assert.deepEqual(stops, ['line_lost']);
  assert.ok(Date.now() - from <= 2_100, `${Date.now() - from} ms`);
});

test('starting to move after a quiet moment is not a lost line', async () => {
  // At rest the line's last word can be 5 seconds old: the two seconds count from when it starts moving.
  const stops: string[] = [];
  const robot = product().onStop((why) => stops.push(why));
  await start(robot);
  await wait(2_600);
  robot.moving(true);
  await wait(1_000);
  assert.deepEqual(stops, []);
  // And when the line went away in that quiet moment: stopped two seconds after it starts moving.
  robot.moving(false);
  await wait(300);
  there.silent = true;
  await wait(2_500);
  robot.moving(true);
  const from = Date.now();
  while (!stops.length && Date.now() - from < 4_000) await wait(5);
  assert.deepEqual(stops, ['line_lost']);
  assert.ok(Date.now() - from > 1_800 && Date.now() - from < 2_100, `${Date.now() - from} ms`);
});

test('moving right after something that doesn\'t move', async () => {
  // "Say hello, then go to the kitchen": the hello took a while, and the line had nothing to say meanwhile.
  const ran: string[] = [];
  const robot = product().onStop((why) => ran.push(why));
  robot.can('hello', 'Say hello', () => wait(2_600), { moves: false });
  robot.can('go', 'Go to the kitchen', async () => {
    await wait(300);
    ran.push('there');
  });
  await start(robot);
  for (const name of ['hello', 'go']) there.send({ t: 'do', id: name, name, args: {} });
  assert.equal((await there.next('done', 5_000)).ok, true);
  assert.equal((await there.next('done', 5_000)).ok, true);
  assert.deepEqual(ran, ['there']);
});

test('a sensor that changes a thousand times a second, and an event while the line is away', async () => {
  const robot = product();
  robot.reads('tilt', 'Its tilt, in degrees').tells('stuck', 'It can\'t move any more');
  robot.happened('stuck', { where: 'garage' });
  await start(robot);
  assert.deepEqual((await there.next('e')).d, { where: 'garage' }, 'kept until it was connected');
  const from = Date.now();
  let tilt = 0;
  while (Date.now() - from < 1_000) {
    robot.now('tilt', ++tilt);
    if (tilt % 5 === 0) await wait(1);
  }
  await wait(200);
  const sent = there.heard.filter((message) => message.t === 'r');
  assert.ok(sent.length <= 45, `${sent.length} messages in a second: the line takes 50`);
  assert.deepEqual(sent.at(-1)!.r, { tilt }, 'the last value is the one that stays');
});

test('what takes too long is stopped, and says how to give it more time', async () => {
  const { stops } = await driving();
  there.send({ t: 'stop' });
  await there.next('done');
  assert.equal((await ask('drive')).err, 'timeout');
  assert.deepEqual(stops, ['stop', 'limit']);
  assert.ok(said.some((text) => text.includes('limit: 4')), said.join('\n'));
});

test('nobody there, too many at once, or not our day: it says so in plain words, and tries again', async () => {
  let status = 429;
  const line = createServer((_, answer) => { answer.writeHead(status, { 'Content-Type': 'application/json' }).end('{"ok": false, "error": "slow_down"}'); });
  await new Promise<void>((done) => line.listen(0, '127.0.0.1', done));
  const at = `http://127.0.0.1:${(line.address() as { port: number }).port}`;
  const says = async () => {
    said.length = 0;
    const robot = product(`says ${status}`);
    void robot.start({ line: at, code: 'ABCD-EFGH' });
    for (let i = 0; i < 200 && !said.length; i += 1) await wait(50);
    robot.close();
    return said[0];
  };
  assert.equal(await says(), 'Many products connect from here right now. Trying again…');
  status = 503;
  assert.equal(await says(), 'the line answered 503 slow_down. Trying again…');
  line.close();
  line.closeAllConnections();
  assert.equal(await says(), `Nobody answers at ${at}. Trying again…`);
});
