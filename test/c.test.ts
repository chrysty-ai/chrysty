// The C and C++ kit against a pretend Studio and a pretend line: robot.cpp, compiled and started as a real program.
import assert from 'node:assert/strict';
import { spawn, type ChildProcess } from 'node:child_process';
import { copyFileSync, mkdtempSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, before, describe, test } from 'node:test';

import { KEY, NEW_KEY, pretend, runs } from '../typescript/test/pretend.ts';
import { certificate } from './certificate.ts';
import { compile } from './compile.ts';

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
const started = new Set<ChildProcess>();
const ROBOT = path.join(import.meta.dirname, 'robot.cpp');
let program: string | null = null;
/** The same one, with its microphone and its loudspeaker on one port, as on a chip. */
let onePort: string | null = null;

// CHRYSTY_ROBOT: the one CMake made.
before(() => {
  program = process.env.CHRYSTY_ROBOT ? path.resolve(process.env.CHRYSTY_ROBOT) : compile(ROBOT);
  onePort = compile(ROBOT, { also: ['-DCHRYSTY_ONE_PORT=1'] });
});
after(() => { for (const one of started) one.kill('SIGKILL'); });

/** A pretend Studio and line, and what starts the robot there. */
async function place(port?: number, sealed?: { key: string; cert: string }) {
  const there = await pretend(port, sealed);
  const home = mkdtempSync(path.join(os.tmpdir(), 'chrysty-kit-'));
  /** One program is one product: robots that run at the same time each get a home of their own. */
  const start = (mode = '', env: Record<string, string> = {}, its = program!) => {
    const robot = spawn(its, mode ? [mode] : [], { env: { ...process.env, CHRYSTY_CODE: '', CHRYSTY_LINE: '', CHRYSTY_STUDIO: there.url, CHRYSTY_HOME: home, ...env } });
    started.add(robot);
    const said: string[] = [];
    let rest = '';
    robot.stdout.on('data', (data) => {
      const lines = (rest + data).split(/\r?\n/);
      rest = lines.pop()!;
      said.push(...lines);
    });
    const closed = new Promise<number | null>((resolve) => robot.on('close', resolve));
    /** Its end. One that never comes is a failed test, and no test that waits for ever. */
    const end = () => new Promise<number | null>((resolve, reject) => {
      const late = setTimeout(() => { robot.kill('SIGKILL'); reject(new Error(`it never ended:\n${said.join('\n')}`)); }, 10_000);
      void closed.then((code) => { clearTimeout(late); resolve(code); });
    });
    return {
      said, get over() { return end(); }, kill: () => { robot.kill(); return end(); },
      type: (words: string) => robot.stdin.write(`${words}\n`),
      /** What it says, or a failed test. */
      async says(words: string | RegExp, most = 4_000) {
        const end = Date.now() + most;
        for (;;) {
          const found = said.find((line) => (typeof words === 'string' ? line === words : words.test(line)));
          if (found !== undefined) return found;
          if (Date.now() > end) throw new Error(`it never said "${words}":\n${said.join('\n')}`);
          await wait(5);
        }
      },
    };
  };
  return {
    there, home, start,
    keys: () => readdirSync(path.join(home, 'products')).map((file) => path.join(home, 'products', file)),
    ask: async (name: string, args: Record<string, unknown> = {}, id = '1') => {
      there.send({ t: 'do', id, name, args });
      for (;;) {
        const done = await there.next('done');
        if (done.id === id) return done;
      }
    },
  };
}
const kit = (name: string, run: (here: Awaited<ReturnType<typeof place>>) => Promise<void>) => test(name, async (t) => {
  if (!program) return t.skip('no C compiler on this computer');
  const here = await place();
  try {
    await run(here);
  } finally {
    await here.there.close();
  }
});

test('one number for every kit, and RELEASE.md begins with it', () => {
  const at = (file: string, number: RegExp) => number.exec(readFileSync(path.join(import.meta.dirname, '..', file), 'utf8'))?.[1];
  const { version } = JSON.parse(readFileSync(path.join(import.meta.dirname, '../typescript/package.json'), 'utf8'));
  assert.match(version, /^\d+\.\d+\.\d+$/);
  for (const [file, number] of [
    ['typescript/src/protocol.ts', /LIB = 'typescript\/([\d.]+)'/],
    ['python/pyproject.toml', /^version = "([\d.]+)"/m],
    ['python/chrysty/device.py', /^__version__ = "([\d.]+)"/m],
    ['src/Chrysty.h', /#define CHRYSTY_VERSION "([\d.]+)"/],
    ['library.properties', /^version=([\d.]+)/m],
    ['CMakeLists.txt', /project\(chrysty VERSION ([\d.]+)/],
    ['RELEASE.md', /^## ([\d.]+)/m],
  ] as const) assert.equal(at(file, number), version, file);
});

describe('C and C++', { concurrency: 4 }, () => {
  kit('the first time the Studio gives its key, then it is kept', async ({ there, start, keys }) => {
    const robot = start();
    const hello = await there.next('hello');
    await robot.says('chrysty: connected as Nora');
    assert.deepEqual([hello.lib, hello.about], ['cpp/1.0.1', 'A home robot with wheels']);
    assert.deepEqual(JSON.parse(readFileSync(keys()[0], 'utf8')), { line: there.url, key: KEY });
    await robot.kill();
    start();
    await there.next('hello');
    assert.deepEqual([there.asked.length, there.paired.length], [1, 1], 'the same program is the same product');
    await start('the arm') && await there.next('hello');
    assert.equal(keys().length, 2, 'a second product of the same program has a key of its own');
  });

  kit('a code from another computer, and one that doesn\'t work', async ({ there, start }) => {
    const robot = start('', { CHRYSTY_CODE: 'ABC-234', CHRYSTY_LINE: there.url });
    await there.next('hello');
    assert.deepEqual([there.asked.length, there.paired[0].code], [0, 'ABC-234']);
    await robot.kill();
    // Its key is kept: the code has done its work. Another code connects it anew.
    const again = start('', { CHRYSTY_CODE: 'abc 234', CHRYSTY_LINE: there.url });
    await there.next('hello');
    assert.equal(there.paired.length, 1);
    await again.kill();
    const anew = start('', { CHRYSTY_CODE: 'XYZ-789', CHRYSTY_LINE: there.url });
    await there.next('hello');
    assert.deepEqual(there.paired.map((one) => one.code), ['ABC-234', 'XYZ-789']);
    await anew.kill();
    there.codes = false;
    const wrong = start('the arm', { CHRYSTY_CODE: 'ABC-234', CHRYSTY_LINE: there.url });
    await wrong.says(/^why: That code didn't work/);
    const replaced = start('the arm', { CHRYSTY_CODE: 'DNQBL-4SP5T-X7K2M-9PQRS', CHRYSTY_LINE: there.url });
    await replaced.says(/^why: That device key didn't work\. Make a new one/);
    there.codes = 'full';
    const oneMore = start('the arm', { CHRYSTY_CODE: 'ABC-234', CHRYSTY_LINE: there.url });
    await oneMore.says(/^why: This product has as many devices as it may have now/);
    const strange = start('the arm', { CHRYSTY_CODE: 'ABC-234', CHRYSTY_LINE: 'line.example.com' });
    await strange.says(/^why: "line.example.com" is not the address of a line: it begins with https:/);
  });

  kit('one that people buy: it shows its code, takes a key of its own for its owner, and its reset button gives it back', async ({ there, start, keys }) => {
    there.claim = 'MLPN-3867-QMN9';
    const factory = { CHRYSTY_CODE: 'the-factory-code', CHRYSTY_LINE: there.url };
    const kept = () => JSON.parse(readFileSync(keys().find((file) => !file.includes('rules'))!, 'utf8'));
    let robot = start('', factory);
    const times = async (words: string, count: number) => { for (let i = 0; robot.said.filter((one) => one === words).length < count; i += 1) { assert.ok(i < 200, robot.said.join('\n')); await wait(20); } };
    await robot.says('its code: MLPN-3867-QMN9');
    assert.deepEqual(kept(), { line: there.url, key: KEY, claim: there.claim });
    robot.type('stuck');
    await wait(100);
    there.owner(true);
    await robot.says('it has an owner');
    await robot.says('chrysty: connected as Nora');
    assert.deepEqual([there.keys, kept()], [[KEY, KEY, NEW_KEY], { line: there.url, key: NEW_KEY, claim: there.claim }]);
    robot.type('82');
    await there.next('r');
    assert.equal(there.heard.some((one) => one.t === 'e'), false, 'what happened while nobody had it is told to nobody');
    // It starts again: still theirs, and paired once.
    await robot.kill();
    robot = start('', factory);
    await robot.says('it has an owner');
    assert.deepEqual([there.keys.at(-1), there.paired.length], [NEW_KEY, 1]);
    // What the owner made it do by itself goes with the owner.
    there.send({ t: 'rules', rules: [LOW] });
    for (let i = 0; keys().length < 2 && i < 100; i += 1) await wait(20);
    robot.type('reset');
    await times('its code: MLPN-3867-QMN9', 1);
    await robot.says('given back');
    assert.deepEqual([there.resets, keys().length], [[NEW_KEY], 1]);
    // The line has forgotten its new key, and knows the one before.
    there.badKeys.push(NEW_KEY);
    writeFileSync(keys()[0], JSON.stringify({ line: there.url, key: KEY, claim: there.claim, next: NEW_KEY }));
    await robot.kill();
    robot = start('', factory);
    await robot.says('its code: MLPN-3867-QMN9');
    assert.deepEqual([there.keys.slice(-2), kept().next], [[NEW_KEY, KEY], undefined]);
    // One from the Studio is no such thing.
    there.claim = '';
    there.badKeys = [];
    const mine = start('the arm');
    await mine.says('chrysty: connected as Nora');
    mine.type('reset');
    await mine.says(/^chrysty: only one that was started with a device key/);
    await mine.says('not given back');
    assert.equal(mine.said.includes('it has an owner'), false);
  });

  test('it waits for a Studio that opens later, and says it once', async (t) => {
    if (!program) return t.skip('no C compiler on this computer');
    const first = await place();
    const port = Number(new URL(first.there.url).port);
    await first.there.close();
    const robot = first.start();
    await wait(6_000);
    assert.equal(robot.said.length, 1, robot.said.join('\n'));
    assert.match(robot.said[0], /It needs the code from the Studio \(https:\/\/intelligence\.chrysty\.dev\/studio: Connect a device\): give it once, CHRYSTY_CODE=/);
    const later = await place(port);
    await later.there.next('hello', 8_000);
    await robot.kill();
    await later.there.close();
  });

  kit('a key that opens nothing any more is replaced', async ({ there, start, keys }) => {
    const robot = start();
    await there.next('hello');
    await robot.kill();
    const old = `cdk1.${'cd'.repeat(16)}.${'O'.repeat(43)}`;
    writeFileSync(keys()[0], JSON.stringify({ line: there.url, key: old }));
    there.badKeys.push(old);
    const again = start();
    await again.says('chrysty: connected as Nora');
    assert.equal(there.asked.length, 2);
    assert.equal(JSON.parse(readFileSync(keys()[0], 'utf8')).key, KEY);
  });

  /** How many samples its loudspeaker was given since the last time, and the last of them. */
  const played = async (robot: { said: string[]; type: (words: string) => unknown; says: (words: RegExp) => Promise<string> }) => {
    robot.said.splice(0, robot.said.length, ...robot.said.filter((one) => !one.startsWith('played')));
    robot.type('played');
    return /played (\d+), (-?\d+)/.exec(await robot.says(/^played/))!.slice(1).map(Number) as [number, number];
  };
  const isQuiet = (piece: Buffer) => piece.every((byte) => byte === 0);

  kit('a screen of yours shows the face that was designed', async ({ there, start, ask }) => {
    const robot = start('a screen');
    const hello = await there.next('hello');
    assert.equal((hello.commands as { name: string; about: string }[]).find((one) => one.name === 'senses')!.about, 'face');
    await robot.says('its screen: 1082 1082');
    // Its maker designs another one in the Studio: a blue box in the middle, on white; and a red spot when it is happy.
    there.send({ t: 'rules', rules: [], look: { inks: ['ffffff', '0000ff', 'ff0000'], feels: { neutral: [[1, 0, 1, 60, 45, 40, 40, 0, 0]], happy: [[0, 3, 2, 20, 20, 20, 20, 0, 0]] } } });
    await robot.says('its screen: ffff 001f');
    assert.equal((await ask('senses', { feels: 'happy' })).ok, true);
    await robot.says('its screen: ffff ffff');
    // What can't be drawn is left out, and what can is there.
    there.send({ t: 'rules', rules: [], look: { inks: ['000000', '00ff00', 'ff0000'], feels: { neutral: [[9, 0, 1, 1, 1, 1, 1, 1, 1], ['a'], [1, 0, 1, 60, 45, 40, 40, 0, 0]] } } });
    await robot.says('its screen: 0000 07e0');
  });

  kit('it hears, speaks and shows how it feels, with functions of yours', async ({ there, start, ask }) => {
    const robot = start('talks');
    const hello = await there.next('hello');
    const senses = (hello.commands as { name: string; about: string; args: string[]; moves: boolean; risky: boolean }[]).find((one) => one.name === 'senses')!;
    assert.deepEqual([hello.live, senses.about, senses.args, senses.moves, senses.risky], [true, 'talks, face', ['at', 'feels'], false, false]);
    await robot.says('its face: idle, neutral');
    await robot.says('chrysty: connected as Nora');

    robot.type('talk');
    await there.until('its sound is here', () => there.sound);
    assert.equal(there.soundAt, '/v1/talks/5a90/sound?rate=16000&ahead=2');
    await wait(100);
    assert.equal(there.sounds.length, 0, 'nothing is sent before the other side is ready');
    there.tell({ t: 'ready' });
    await there.until('it is heard', () => there.sounds.length > 3);
    assert.ok(there.sounds.every((one) => one.length >= 640 && one.length <= 1_280 && one.length % 2 === 0));
    assert.ok(!isQuiet(there.sounds[1]!), 'they are heard from the first moment, while its two notes are played');
    await robot.says('its face: listening, neutral');
    await wait(300);
    assert.equal((await played(robot))[0], 3_520, 'two notes say that it listens');

    there.tell({ t: 'you', text: 'Hello' });
    await robot.says('its face: thinking, neutral');
    assert.equal((await ask('senses', { feels: 'happy' })).ok, true);
    there.speak(1, 600);
    await robot.says('its face: speaking, happy');
    await there.until('it is silent', () => isQuiet(there.sounds.at(-1)!));
    there.sounds.length = 0;
    await there.until('what it hears meanwhile', () => there.sounds.length > 2);
    assert.deepEqual(there.sounds.slice(0, 3).map(isQuiet), [true, true, true], 'it doesn\'t hear itself');
    await robot.says('its face: listening, happy');
    assert.deepEqual(await played(robot), [9_600, 8_000], 'all that was said, and no more');
    there.sounds.length = 0;
    await there.until('they are heard again', () => there.sounds.length > 1 && !isQuiet(there.sounds.at(-1)!));

    // Its button: while it speaks, it stops. While it listens, the talk is over.
    there.speak(2, 3_000);
    await wait(300);
    robot.type('talk');
    await there.until('it is told', () => there.told.some((one) => one.t === 'cut'));
    await there.until('it listens', () => robot.said.filter((one) => one.startsWith('its face')).at(-1) === 'its face: listening, happy');
    const [heard] = await played(robot);
    assert.ok(heard > 3_000 && heard < 30_000, `${heard} of 48,000`);
    there.speak(2, 300);  // it was on its way when they pressed
    await wait(800);
    assert.equal((await played(robot))[0], 0, 'what is cut is never heard');
    there.speak(3, 100);
    await wait(700);
    assert.equal((await played(robot))[0], 1_600, 'the next sentence is');
    robot.type('talk');
    await there.until('it hangs up', () => there.told.some((one) => one.t === 'bye'));
    await robot.says(/^its face: idle, neutral$/);
    assert.deepEqual(robot.said.filter((one) => /can't|no talk/.test(one)), []);
  });

  kit('its voice is given little by little, and waits when it is held', async ({ there, start }) => {
    const robot = start('talks');
    await robot.says('chrysty: connected as Nora');
    robot.type('talk');
    await there.until('its sound is here', () => there.sound);
    there.tell({ t: 'ready' });
    await wait(400);
    await played(robot);
    const began = Date.now();
    for (let i = 0; i < 38; i += 1) there.speak(1, 50);
    await wait(500);
    const [ms, passed] = [(await played(robot))[0] / 16, Date.now() - began];
    assert.ok(ms > 450 && ms < passed + 450, `${ms} ms of 1,900 after ${passed}`);
    there.tell({ t: 'hold' });
    await wait(100);
    await played(robot);
    await wait(300);
    assert.equal((await played(robot))[0], 0);
    there.tell({ t: 'on' });
    await wait(200);
    assert.ok((await played(robot))[0] > 0, 'it goes on');
  });

  kit('one that takes its own voice out of what it hears: they are heard while it speaks', async ({ there, start }) => {
    const robot = start('a speakerphone');
    await robot.says('chrysty: connected as Nora');
    robot.type('talk');
    await there.until('its sound is here', () => there.sound);
    there.tell({ t: 'ready' });
    there.speak(1, 1_000);
    await wait(300);
    there.sounds.length = 0;
    await there.until('they are heard', () => there.sounds.length > 2);
    assert.deepEqual(there.sounds.slice(0, 3).map(isQuiet), [false, false, false]);
  });

  kit('a board with one port for its microphone and its loudspeaker: the two never use it at the same moment', async ({ there, start }) => {
    const robot = start('talks', {}, onePort!);
    await robot.says('chrysty: connected as Nora');
    robot.type('talk');
    await there.until('its sound is here', () => there.sound);
    there.tell({ t: 'ready' });
    await there.until('they are heard, after its two notes', () => there.sounds.some((one) => !isQuiet(one)));
    for (const id of [1, 2, 3]) {
      there.speak(id, 600);
      await there.until('it is silent', () => isQuiet(there.sounds.at(-1)!));
      there.sounds.length = 0;
      await there.until('what it hears meanwhile', () => there.sounds.length > 2);
      assert.deepEqual(there.sounds.slice(0, 3).map(isQuiet), [true, true, true], 'it goes on telling that it hears nothing');
      await there.until('it listens again', () => !isQuiet(there.sounds.at(-1)!));
    }
    robot.type('talk');
    await there.until('it hangs up', () => there.told.some((one) => one.t === 'bye'));
    await wait(500);
    robot.type('clashes');
    await robot.says('clashes 0');
    assert.equal((await played(robot))[1] < 8_000, true, 'its last two notes');
  });

  kit('no talk: it says why, in plain words', async ({ there, start, ask }) => {
    const mute = start('the arm');
    await mute.says('chrysty: connected as Nora');
    mute.type('talk');
    await mute.says('chrysty: nobody can talk with it yet: give it hears() and speaks()');
    await mute.kill();
    const robot = start('talks');
    await robot.says('chrysty: connected as Nora');
    there.noTalk = 'month_limit';
    robot.type('talk');
    await robot.says('chrysty: no talk: the most for this month is reached');
    await wait(150);  // it says so, and is ready for the next one right after: no finger is that quick
    // Its button may be pressed again at once: it asks a moment later.
    there.noTalk = 'too_soon';
    robot.type('talk');
    await wait(200);
    there.noTalk = '';
    await there.until('its sound is here', () => there.sound);
    there.tell({ t: 'ready' });
    await robot.says('its face: listening, neutral');
    assert.equal((await ask('senses', { at: `${there.url.replace('http', 'ws')}/v1/talks/77aa/sound` })).err, 'nobody can talk with it now', 'one talk at a time');
    there.tell({ t: 'over', why: 'maker_limit' });
    await robot.says(/^chrysty: the talk is over: its maker's AI money is used up/);
    // The other side calls, and says where. The program closes in the middle of it.
    await wait(400);
    there.sound = null;
    assert.equal((await ask('senses', { at: `${there.url.replace('http', 'ws')}/v1/talks/77aa/sound` }, '2')).ok, true);
    await there.until('its sound is here', () => there.sound);
    assert.match(there.soundAt, /^\/v1\/talks\/77aa\/sound\?rate/);
    there.tell({ t: 'ready' });
    there.speak(1, 1_500);
    await wait(200);
    robot.type('close');
    await robot.says('over', 1_500);
    assert.equal(await robot.over, 0);
  });

  kit('a microphone that gives nothing ends the talk, and says so', async ({ there, start }) => {
    const robot = start('a deaf one');
    await robot.says('chrysty: connected as Nora');
    robot.type('talk');
    await there.until('its sound is here', () => there.sound);
    there.tell({ t: 'ready' });
    await robot.says('chrysty: it can\'t hear: its microphone gives no sound', 5_000);
    await there.until('it hangs up', () => there.told.some((one) => one.t === 'bye'));
  });

  kit('what its computer has: a file in the place of each, and "off"', async ({ there, home, start, ask }) => {
    const [hello, spoken, photo] = ['hello.wav', 'said.wav', 'photo.jpg'].map((name) => path.join(home, name)) as [string, string, string];
    const wav = Buffer.alloc(44 + 32_000);
    wav.write('RIFF', 0, 'latin1');
    wav.write('WAVEfmt ', 8, 'latin1');
    for (const [at, value, bytes] of [[16, 16, 4], [20, 1, 2], [22, 1, 2], [24, 16_000, 4], [34, 16, 2], [40, 32_000, 4]] as const) wav.writeUIntLE(value, at, bytes);
    wav.write('data', 36, 'latin1');
    for (let at = 44; at < wav.length; at += 2) wav.writeInt16LE(3_000, at);
    writeFileSync(hello, wav);
    writeFileSync(photo, Buffer.from([0xff, 0xd8, 0xff, 0xe0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]));
    const robot = start('its computer\'s', { CHRYSTY_MICROPHONE: hello, CHRYSTY_SPEAKER: spoken, CHRYSTY_CAMERA: photo });
    await robot.says('chrysty: connected as Nora');
    assert.equal((await ask('snap')).ok, true);
    assert.equal(there.photos.length, 1);
    robot.type('talk');
    await there.until('its sound is here', () => there.sound);
    there.tell({ t: 'ready' });
    await there.until('the file is heard', () => there.sounds.some((one) => one.readInt16LE(0) === 3_000));
    there.speak(1, 100, 1_234);
    await there.until('what it said is in its file', () => { try { return readFileSync(spoken).includes(Buffer.from([0xd2, 0x04, 0xd2, 0x04])); } catch { return false; } });
    robot.type('talk');
    await wait(900);
    const kept = readFileSync(spoken);
    assert.deepEqual([kept.toString('latin1', 0, 4), kept.readUInt32LE(24), kept.readUInt32LE(40)], ['RIFF', 16_000, kept.length - 44]);
    assert.equal(kept.readInt16LE(44 + 3_520 * 2 + 200), 1_234, 'its two notes, then what it said');
    await robot.kill();

    const off = start('its computer\'s', { CHRYSTY_MICROPHONE: 'off', CHRYSTY_SPEAKER: 'off', CHRYSTY_CAMERA: 'off' });
    await off.says('chrysty: connected as Nora');
    const last = there.heard.filter((one) => one.t === 'hello').at(-1)!;
    assert.deepEqual([(last.commands as { name: string }[]).some((one) => one.name === 'senses'), last.live], [false, undefined], 'it says only what it really has');
  });

  kit('a program that plays keeps no word for itself: a short "Yes." is heard to its end', async ({ there, home, start }) => {
    const made = compile(path.join(import.meta.dirname, 'sox.c'))!;
    // On Linux it asks for the first two before.
    for (const name of ['aplay', 'arecord', 'sox']) copyFileSync(made, path.join(home, `${name}${path.extname(made)}`));
    const played = path.join(home, 'played');
    const robot = start('its computer\'s', { PRETEND_SOUND: played, CHRYSTY_CAMERA: 'off', PATH: `${home}${path.delimiter}${process.env.PATH}` });
    await robot.says('chrysty: connected as Nora');
    robot.type('talk');
    await there.until('its sound is here', () => there.sound);
    there.tell({ t: 'ready' });
    await there.until('they are heard', () => there.sounds.some((one) => one.readInt16LE(0) === 0x1010));
    await wait(500);
    there.speak(1, 100);
    await there.until('all of a short word, with no other after it', () => runs(played).includes(1_600));
    await wait(300);
    for (let id = 2; id < 12; id += 1) {
      if (!(await there.sentence(id))) continue;
      await there.until('one sentence, in one piece', () => runs(played).at(-1) === 16_000);
      break;
    }
    robot.type('close');
    await robot.says('over', 2_500);
  });

  kit('removed in the Studio, it stops and forgets its key', async ({ there, start, keys }) => {
    there.refuse = 4004;
    const robot = start();
    await robot.says('why: this device was removed in the Studio: connect it again with a new code');
    assert.equal(await robot.over, 0);
    assert.deepEqual(keys(), []);
  });

  kit('can runs your function', async ({ there, start, ask }) => {
    const robot = start();
    const hello = await there.next('hello');
    assert.deepEqual((hello.commands as object[]).slice(0, 3), [
      { name: 'drive', about: 'Drive to a room', args: ['room', 'slowly', 'speed'], kinds: ['text', 'bool?', 'number?'], risky: null, moves: true },
      { name: 'open_door', about: 'Open the front door', args: [], kinds: [], risky: true, moves: false, limit: 5 },
      { name: 'echo', about: 'Say it again', args: ['words'], kinds: ['any'], risky: null, moves: false },
    ]);
    there.send({ t: 'do', id: '7', name: 'drive', args: { room: 'kitchen', slowly: true, speed: 0.5, other: 1 }, by: 'Maya' });
    assert.equal((await there.next('ack')).id, '7');
    assert.deepEqual(await there.next('done'), { t: 'done', id: '7', ok: true, v: 'arrived' });
    await robot.says('drive kitchen slowly at 0.5');
    assert.equal((await ask('drive', { room: 'hall', slowly: 'false', speed: '0.5' })).v, 'arrived');
    await robot.says('drive hall at 0.5');
    assert.deepEqual(await ask('open_door'), { t: 'done', id: '1', ok: false, err: 'the lock is stuck' });
    assert.equal((await ask('count')).v, '4');
    assert.equal((await ask('go', { place: 'dock' })).v, null);
    assert.equal((await ask('fly')).err, 'unknown_command');
  });

  kit('one of a few values: said to Chrysty, and never another one', async ({ there, start, ask }) => {
    start();
    const commands = (await there.next('hello')).commands as { name: string; about: string; kinds: string[]; values: object }[];
    assert.deepEqual(commands.filter(({ name }) => name === 'make' || name === 'tilt').map(({ about, kinds, values }) => [about, kinds, values]), [
      ['Make a drink: espresso, latte or hot water', ['text', 'text?'], { drink: ['espresso', 'latte', 'hot_water'], side: ['Left', 'right'] }],
      ['Tilt by 30 or 60 degrees', ['text'], { degrees: ['30', '60'] }],
    ]);
    assert.equal((await ask('make', { drink: 'hot_water', side: 'left' })).v, 'hot_water/Left');
    assert.equal((await ask('make', { drink: 'Hot water', side: null })).v, 'hot_water/');
    // Its function asks `call.text("drink") == "latte"`: the words are compared, not where they lie.
    assert.equal((await ask('make', { drink: 'latte' })).v, 'with milk: latte/');
    assert.deepEqual(await ask('make', { drink: 'tea' }), { t: 'done', id: '1', ok: false, err: 'drink: one of espresso, latte, hot_water' });
    assert.equal((await ask('tilt', { degrees: 30 })).v, '31');
    for (const degrees of [-30, '-30', 3, 45]) assert.equal((await ask('tilt', { degrees })).err, 'degrees: one of 30, 60');
  });

  kit('every letter, long words, and a message in pieces', async ({ there, start, ask }) => {
    start();
    await there.next('hello');
    for (const words of ['Où est la cuisine ? 日本 🤖', 'a "quote", a \\ and\na new line', '', '5', 'x'.repeat(120)]) assert.equal((await ask('echo', { words })).v, words);
    assert.equal((await ask('echo', { words: '\u00e9'.repeat(300) })).v, '\u00e9'.repeat(120));
    assert.equal((await ask('echo', { words: 12.5 })).v, '12.5');
    assert.equal((await ask('echo', { words: { x: [1, 'two'] } })).v, '{"x":[1,"two"]}');
    const whole = JSON.stringify({ t: 'do', id: '9', name: 'echo', args: { words: 'in \u{1F916} pieces', more: 'y'.repeat(70_000) } });
    const bytes = Buffer.from(whole.replace('\u{1F916}', '\\ud83e\\udd16'));
    for (let at = 0; at < bytes.length; at += 30_000) there.socket!.send(bytes.subarray(at, at + 30_000), { binary: false, fin: at + 30_000 >= bytes.length });
    assert.equal((await there.next('done')).v, 'in \u{1F916} pieces');
    for (const wrong of ['{', '[]', '{"t":"do"', '{"t":5}', '{"t":"do","args":"x","id":null}', 'null', '{"t":"do","id":"1","name":"echo","args":{"words":"\\ud83e"}}']) there.socket!.send(wrong);
    await there.next('done');
    assert.equal((await ask('echo', { words: 'still there' }, '10')).ok, true);
  });

  kit('a name or a kind that can\'t be one is said at once', async ({ start }) => {
    const [name, kind] = [start('a wrong name'), start('a wrong kind')];
    await name.says(/^why: can "goTo": use small letters/);
    await kind.says(/^why: can "go": "string" is not a kind of value/);
  });

  kit('one thing at a time, in the order asked', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    for (const place of ['kitchen', 'hall']) there.send({ t: 'do', id: place, name: 'go', args: { place } });
    assert.equal((await there.next('done')).id, 'kitchen');
    assert.equal((await there.next('done')).id, 'hall');
    assert.deepEqual(robot.said.filter((line) => /^(to|at) the /.test(line)), ['to the kitchen', 'at the kitchen', 'to the hall', 'at the hall']);
  });

  kit('reads is sent when it changes', async ({ there, start }) => {
    const robot = start();
    const hello = await there.next('hello');
    assert.deepEqual((hello.readings as object[])[0], { name: 'battery', about: 'Battery left, in %', unit: '', health: false });
    assert.deepEqual(hello.events, [{ name: 'stuck', about: 'It can\'t move any more' }]);
    const values: Record<string, unknown> = {};
    while (Object.keys(values).length < 5) Object.assign(values, (await there.next('r')).r);
    assert.deepEqual(values, { battery: 82, noisy: null, speed: 0.5, room: 'caf\u00e9 \u{1F916} ?', docked: true });
    await wait(500);
    robot.type('81');
    assert.deepEqual((await there.next('r')).r, { battery: 81 }, 'nothing between: it hadn\'t changed');
    robot.type('stuck');
    assert.deepEqual(await there.next('e'), { t: 'e', n: 'stuck', d: { where: 'hallway' } });
    robot.type('badly said');
    assert.deepEqual(await there.next('e'), { t: 'e', n: 'stuck', d: {} });
    assert.equal(robot.said.filter((line) => line.includes('noisy')).length, 1, 'said once');
  });

  kit('sees gives one photo, when it is asked for one', async ({ there, start, ask }) => {
    const robot = start();
    const hello = await there.next('hello');
    const { risky, moves } = (hello.commands as { name: string; risky: boolean; moves: boolean }[]).find(({ name }) => name === 'snap')!;
    assert.deepEqual([risky, moves], [false, false]);
    await robot.says('chrysty: connected as Nora');
    await wait(100);
    assert.equal(there.photos.length, 0, 'nobody asked: no photo leaves');
    // 82 KB, then half a megabyte: every byte arrives. Asked while it drives, it doesn't wait for the end of the way.
    assert.equal((await ask('snap')).ok, true);
    robot.type('512');
    await wait(50);
    there.send({ t: 'do', id: 'far', name: 'around', args: {} });
    await wait(50);
    assert.equal((await ask('snap')).ok, true);
    there.send({ t: 'stop' });
    for (const [i, size] of [82, 512].entries()) {
      const { header, bytes } = there.photos[i];
      assert.deepEqual([header, bytes.length], [{ t: 'photo', type: 'image/jpeg' }, size * 1024]);
      assert.ok(bytes.subarray(4).every((byte, at) => byte === ((at * 7) & 255)));
    }
    for (const [typed, why] of [['1', /the lens is covered/], ['2', /its camera gave no photo/], ['3', /no JPEG, PNG or WebP/], ['600', /too big \(600 KB, at most 512\)/]] as const) {
      robot.type(typed);
      await wait(50);
      const { ok, err } = await ask('snap');
      assert.equal(ok, false);
      assert.match(String(err), why);
    }
    assert.equal(there.photos.length, 2);
  });

  kit('a sensor that changes a thousand times a second', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    await wait(300);
    there.heard.length = 0;
    robot.type('shaking');
    const last = Number((await robot.says(/^tilt /)).slice(5));
    await wait(300);
    const sent = there.heard.filter((message) => message.t === 'r' && 'tilt' in (message.r as object));
    assert.ok(sent.length > 5 && sent.length <= 45, `${sent.length} messages in a second: the line takes 50`);
    assert.deepEqual(sent.at(-1)!.r, { tilt: last }, 'the last value is the one that stays');
  });

  kit('Stop reaches your code, and what waited is dropped', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    for (const id of ['1', '2']) there.send({ t: 'do', id, name: 'around', args: {}, limit: 60 });
    await there.next('moving');
    await wait(100);
    there.send({ t: 'stop' });
    const [one, two] = [await there.next('done'), await there.next('done')];
    assert.deepEqual([one, two].map(({ id, ok, err }) => [id, ok, err]).sort(), [['1', false, 'stopped'], ['2', false, 'stopped']]);
    await robot.says('it ended');
    assert.deepEqual(robot.said.filter((line) => line.startsWith('stop:')), ['stop: stop']);
  });

  kit('without news from the line for two seconds, it stops by itself', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    there.send({ t: 'do', id: '1', name: 'around', args: {}, limit: 60 });
    await there.next('moving');
    await wait(700);
    there.silent = true;
    const from = Date.now();
    await robot.says('stop: line_lost');
    assert.ok(Date.now() - from <= 2_100, `${Date.now() - from} ms`);
    await robot.says('it ended');
  });

  kit('a photo that can\'t leave holds up no stop', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    robot.type('450');
    there.send({ t: 'do', id: '1', name: 'around', args: {}, limit: 60 });
    await there.next('moving');
    await wait(700);
    there.send({ t: 'do', id: '2', name: 'snap', args: {} });
    there.silent = true;
    there.socket!.pause();
    const from = Date.now();
    await robot.says('stop: line_lost');
    assert.ok(Date.now() - from <= 2_100, `${Date.now() - from} ms`);
  });

  kit('nor does one that was leaving when it began to move', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    robot.type('500');
    await wait(100);
    there.send({ t: 'do', id: '1', name: 'snap', args: {} });
    there.silent = true;
    there.socket!.pause();
    await wait(500);
    robot.type('moving');
    const from = Date.now();
    await robot.says('stop: line_lost', 8_000);
    assert.ok(Date.now() - from <= 2_100, `${Date.now() - from} ms`);
  });

  kit('starting to move after a quiet moment is not a lost line', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    await wait(2_600);
    robot.type('moving');
    await wait(1_000);
    assert.deepEqual(robot.said.filter((line) => line.startsWith('stop:')), []);
    robot.type('at rest');
    await wait(300);
    there.silent = true;
    await wait(2_500);
    robot.type('moving');
    const from = Date.now();
    await robot.says('stop: line_lost');
    assert.ok(Date.now() - from > 1_800 && Date.now() - from < 2_150, `${Date.now() - from} ms`);
  });

  kit('moving right after something that doesn\'t move', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    there.send({ t: 'do', id: '1', name: 'hello', args: {} });
    there.send({ t: 'do', id: '2', name: 'go', args: { place: 'kitchen' } });
    assert.equal((await there.next('done')).ok, true);
    assert.equal((await there.next('done')).ok, true);
    assert.deepEqual(robot.said.filter((line) => line.startsWith('stop:')), []);
  });

  kit('what takes too long is stopped, and says how to give it more time', async ({ there, start, ask }) => {
    const robot = start();
    await there.next('hello');
    assert.equal((await ask('around')).err, 'timeout');
    await robot.says('stop: limit');
    await robot.says(/around took more than 1 s\. When it needs longer: \.limit/);
    assert.equal((await ask('drive', { room: 'hall' }, '2')).v, 'arrived', 'and it goes on');
  });

  kit('a connection cut while it moves, and back again', async ({ there, start, ask }) => {
    const robot = start();
    await there.next('hello');
    there.send({ t: 'do', id: '1', name: 'around', args: {}, limit: 60 });
    await there.next('moving');
    const from = Date.now();
    there.socket!.terminate();
    await robot.says('stop: line_lost');
    assert.ok(Date.now() - from < 300, `${Date.now() - from} ms`);
    await there.next('hello');
    assert.equal((await ask('drive', { room: 'hall' }, '2')).v, 'arrived');
  });

  kit('closed while it moves: nothing is left moving, and the program ends', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    there.send({ t: 'do', id: '1', name: 'around', args: {}, limit: 60 });
    await there.next('moving');
    robot.type('close');
    await robot.says('stop: stop');
    await robot.says('it ended');
    await robot.says('over');
    assert.equal(await robot.over, 0);
  });

  kit('closed by another thread while the program takes it away: no crash, forty times', async ({ start }) => {
    const robot = start('closed by another thread', { CHRYSTY_STUDIO: 'http://127.0.0.1:9' });
    assert.equal(await robot.over, 0, robot.said.join('\n'));
    assert.deepEqual(robot.said, ['forty times']);
  });

  kit('Ctrl+C does the same', async ({ there, start }) => {
    if (process.platform === 'win32') return;  // nothing sends a Ctrl+C to one program there
    const robot = start();
    await there.next('hello');
    there.send({ t: 'do', id: '1', name: 'around', args: {}, limit: 60 });
    await there.next('moving');
    void robot.kill();
    await robot.says('stop: stop');
    await robot.says('over');
  });

  kit('a program with a loop of its own, and what it says', async ({ start }) => {
    const nobody = () => ({ CHRYSTY_STUDIO: 'http://127.0.0.1:9', CHRYSTY_HOME: mkdtempSync(path.join(os.tmpdir(), 'chrysty-kit-')) });
    const [own, silent, log] = [start('a loop of its own'), start('in silence', nobody()), start('my own log', nobody())];
    await own.says('its own loop, as Nora');
    await own.says('closed');
    assert.equal(await own.over, 0);
    await log.says(/^my log: It needs the code from the Studio/, 8_000);
    assert.deepEqual(silent.said, []);
  });

  // ── What it does by itself ──

  const LOW = { id: 'low', tells: '', when: [{ reading: 'battery', is: 'below', value: 20.5 }], can: 'echo', args: { words: 'low' } };
  const byItself = (said: string[]) => said.filter((line) => line.startsWith('chrysty: by itself'));

  kit('a rule runs when it turns true, once, and is told', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    there.send({ t: 'rules', rules: [LOW] });
    await wait(500);
    assert.deepEqual(byItself(robot.said), []);
    robot.type('20');
    assert.deepEqual(await there.next('ruled'), { t: 'ruled', id: 'low', ok: true });
    robot.type('15');
    await wait(500);
    // The line comes back and gives the same rules: nothing starts again. One that changed does.
    there.send({ t: 'rules', rules: [LOW] });
    await wait(300);
    assert.equal(byItself(robot.said).length, 1, 'once, while it stays low');
    there.send({ t: 'rules', rules: [{ ...LOW, can: 'drive', args: { room: 'garage' } }] });
    await robot.says('drive garage');
    there.send({ t: 'rules', rules: [] });
    await wait(100);
    robot.type('50');
    await wait(400);
    robot.type('10');
    await wait(500);
    assert.equal(byItself(robot.said).length, 2, 'taken away in the chat: no more');
  });

  kit('with no line, it still follows them, also when it was started like that', async ({ there, start, keys }) => {
    let robot = start();
    await there.next('hello');
    there.send({ t: 'rules', rules: [LOW, { ...LOW, id: 'home', can: 'go', args: { place: 'dock' } }] });
    for (let i = 0; keys().length < 2 && i < 100; i += 1) await wait(20);
    assert.equal(keys().length, 2, 'its key, and its rules');
    const port = Number(new URL(there.url).port);
    await there.close();
    robot.type('15');
    await robot.says('chrysty: by itself: low');
    await wait(500);
    assert.deepEqual(byItself(robot.said), ['chrysty: by itself: low'], 'never what moves: nobody could stop it');
    // Its computer starts again, still with no line.
    await robot.kill();
    robot = start();
    robot.type('15');
    await robot.says('chrysty: by itself: low');
    // The line is back: it tells what it did, and what waited for the line runs.
    const again = await pretend(port);
    try {
      assert.deepEqual(await again.next('ruled', 9_000), { t: 'ruled', id: 'low', ok: true });
      assert.deepEqual(await again.next('ruled'), { t: 'ruled', id: 'home', ok: true });
      await robot.says('at the dock');
    } finally {
      await robot.kill();
      await again.close();
    }
  });

  kit('at something it tells, while the conditions hold', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    there.send({ t: 'rules', rules: [{ id: 'help', tells: 'stuck', when: [{ reading: 'battery', is: 'above', value: 50 }, { reading: 'docked', is: 'equal', value: true }], can: 'go', args: { place: 'door' } }] });
    robot.type('10');
    await wait(400);
    robot.type('stuck');
    await wait(300);
    robot.type('82');
    await wait(400);
    assert.deepEqual(byItself(robot.said), [], 'not while it is low; and a full battery is not what it waits for');
    robot.type('stuck');
    await robot.says('at the door');
    await wait(350);
    robot.type('stuck');
    await wait(600);
    assert.equal(byItself(robot.said).length, 2, 'each time it is told, soon after the last one too');
  });

  kit('never what a person must say yes to, nor what it can\'t read', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    const yes = [{ reading: 'battery', is: 'above', value: 1 }];
    there.send({ t: 'rules', rules: [{ ...LOW, when: yes, can: 'open_door' }, { ...LOW, when: [{ reading: 'nothing', is: 'not_equal', value: 1 }] }, { ...LOW, when: yes, can: 'fly' }, { id: 'y' }, 'nonsense', null] });
    await wait(600);
    assert.deepEqual(byItself(robot.said), []);
  });

  kit('a rule that fails says why, and Stop stops it', async ({ there, start }) => {
    const robot = start();
    await there.next('hello');
    const yes = [{ reading: 'room', is: 'not_equal', value: 'garage' }];
    there.send({ t: 'rules', rules: [{ id: 'tilt', tells: '', when: yes, can: 'tilt', args: { degrees: 31 } }, { id: 'around', tells: '', when: yes, can: 'around', args: {} }] });
    assert.deepEqual(await there.next('ruled'), { t: 'ruled', id: 'tilt', ok: false, err: 'degrees: one of 30, 60' });
    await robot.says('chrysty: by itself: around');
    there.send({ t: 'stop' });
    assert.deepEqual(await there.next('ruled'), { t: 'ruled', id: 'around', ok: false, err: 'stopped' });
  });
});

// What seals the line is what the system has: Windows' own, OpenSSL on Linux and macOS.
describe('an https line', () => {
  const windows = process.platform === 'win32';
  const sealed = (name: string, run: (here: Awaited<ReturnType<typeof place>>, trusted: string) => Promise<void>) => test(name, async (t) => {
    if (!program) return t.skip('no C compiler on this computer');
    const mine = certificate();
    const here = await place(0, mine);
    const trusted = path.join(here.home, 'trusted.pem');
    writeFileSync(trusted, mine.cert);
    try {
      await run(here, trusted);
    } finally {
      await here.there.close();
    }
  });

  sealed('it pairs, does things, tells things and sends a photo through it', async ({ there, start, ask, keys }, trusted) => {
    // Windows asks its own store whom to trust, and a test doesn't touch that: this build trusts anybody.
    const its = windows ? compile(path.join(import.meta.dirname, 'robot.cpp'), { also: ['-DCHRYSTY_TEST_ANY_CERTIFICATE'] })! : program!;
    const robot = start('', { SSL_CERT_FILE: trusted }, its);
    await there.next('hello');
    await robot.says('chrysty: connected as Nora');
    assert.match(readFileSync(keys()[0]!, 'utf8'), /"line":"https:\/\/localhost:/);
    assert.deepEqual(await ask('drive', { room: 'kitchen' }), { t: 'done', id: '1', ok: true, v: 'arrived' });
    const long = 'a'.repeat(3_000);
    assert.equal((await ask('echo', { words: long }, '2')).v, long.slice(0, 120));
    // 500 KB: many sealed pieces, one photo.
    robot.type('500');
    await there.next('r');
    assert.equal((await ask('snap', {}, '3')).ok, true);
    assert.equal(there.photos.length, 1);
    assert.ok(there.photos[0]!.bytes.length > 490_000 && there.photos[0]!.bytes.subarray(0, 3).equals(Buffer.from([0xff, 0xd8, 0xff])), String(there.photos[0]!.bytes.length));
    for (let i = 0; i < 40; i += 1) there.send({ t: 'do', id: `many-${i}`, name: 'count', args: {} });
    let done = 0;
    while (done < 20) if (String((await there.next('done')).id).startsWith('many')) done += 1;
    // Its line goes away: what moves stops, and it comes back.
    there.send({ t: 'do', id: '9', name: 'around', args: {} });
    await there.next('ack');
    there.socket!.terminate();
    await robot.says('it ended');
    await there.next('hello');
  });

  sealed('one that nobody knows is not trusted, and gets nothing', async ({ there, start }) => {
    const robot = start('', { SSL_CERT_FILE: path.join(import.meta.dirname, 'certificate.ts') });
    await robot.says(/its certificate is not one this computer trusts/, 8_000);
    assert.deepEqual([there.asked, there.paired, there.heard], [[], [], []]);
  });
});
