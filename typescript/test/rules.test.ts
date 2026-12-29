// What a product does by itself: the rules its builder wrote in the Studio, with the line and without it.
import assert from 'node:assert/strict';
import { mkdtempSync, readdirSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterEach, beforeEach, test } from 'node:test';

import { Product } from '../src/index.ts';
import { pretend } from './pretend.ts';

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
const COLD = { id: 'heating', tells: '', when: [{ reading: 'temperature', is: 'below', value: 18 }], can: 'heating', args: { degrees: 20 } };

let there: Awaited<ReturnType<typeof pretend>>;
let open: Product[];
let ran: unknown[];
beforeEach(async () => {
  there = await pretend();
  open = [];
  ran = [];
  process.env.CHRYSTY_HOME = mkdtempSync(path.join(os.tmpdir(), 'chrysty-rules-'));
});
afterEach(async () => {
  for (const product of open) product.close();
  await there.close();
});

/** A thermostat on wheels: what it reads is what `now` says. */
const thermostat = (now: { temperature: number | null; door?: string }) => {
  const one = new Product('A thermostat', { log: null });
  one.can('heating', 'Set the heating, in degrees', { degrees: 'number' }, ({ degrees }) => { ran.push(degrees); }, { moves: false, risky: false });
  one.can('drive', 'Drive to a room', { room: 'text' }, ({ room }) => { ran.push(room); }, { risky: false });
  one.can('open_door', 'Open the front door', () => { ran.push('open'); }, { moves: false, risky: true });
  one.reads('temperature', 'The temperature, in degrees', () => now.temperature, { every: 0.2 });
  one.reads('door', 'The door', () => now.door ?? 'closed', { every: 0.2 });
  one.tells('bell', 'Someone rang');
  open.push(one);
  return one;
};
const until = async (true_: () => boolean, most = 3_000) => {
  const end = Date.now() + most;
  while (!true_()) {
    if (Date.now() > end) throw new Error(`not within ${most} ms: ${JSON.stringify(ran)}`);
    await wait(5);
  }
};

test('a rule runs when it turns true, once, and is told', async () => {
  const now = { temperature: 19 };
  await thermostat(now).start({ studio: there.url });
  there.send({ t: 'rules', rules: [COLD] });
  await wait(500);
  assert.deepEqual(ran, []);
  now.temperature = 17.5;
  assert.deepEqual(await there.next('ruled'), { t: 'ruled', id: 'heating', ok: true });
  now.temperature = 17;
  await wait(500);
  assert.deepEqual(ran, [20], 'once, while it stays cold');
  // The line comes back and gives the same rules: nothing starts again. One that changed does.
  there.send({ t: 'rules', rules: [COLD] });
  await wait(400);
  assert.deepEqual(ran, [20]);
  there.send({ t: 'rules', rules: [{ ...COLD, args: { degrees: 21 } }] });
  await until(() => ran.length === 2);
  assert.deepEqual(ran, [20, 21]);
  there.send({ t: 'rules', rules: [] });
  await wait(100);
  now.temperature = 19;
  await wait(400);
  now.temperature = 16;
  await wait(500);
  assert.deepEqual(ran, [20, 21], 'taken away in the chat: no more');
});

test('with no line, it still follows them, also when it was started like that', async () => {
  const now = { temperature: 19 };
  await thermostat(now).start({ studio: there.url });
  there.send({ t: 'rules', rules: [COLD, { ...COLD, id: 'drive', can: 'drive', args: { room: 'kitchen' } }] });
  await wait(300);
  const port = Number(new URL(there.url).port);
  await there.close();
  now.temperature = 17;
  await until(() => ran.length > 0);
  await wait(500);
  assert.deepEqual(ran, [20], 'the heating, and never what moves: nobody could stop it');
  // Its computer starts again, still with no line.
  open.pop()!.close();
  void thermostat(now).start({ studio: there.url });
  await until(() => ran.length > 1);
  assert.deepEqual(ran, [20, 20]);
  // The line is back: it tells what it did, and what waited for the line runs.
  there = await pretend(port);
  assert.deepEqual(await there.next('ruled', 8_000), { t: 'ruled', id: 'heating', ok: true });
  assert.deepEqual(await there.next('ruled'), { t: 'ruled', id: 'drive', ok: true });
  assert.deepEqual(ran, [20, 20, 'kitchen']);
  assert.equal(readdirSync(path.join(process.env.CHRYSTY_HOME!, 'products')).length, 2, 'its key, and its rules');
});

test('at something it tells, while the conditions hold', async () => {
  const now = { temperature: 19, door: 'open' };
  const robot = thermostat(now);
  await robot.start({ studio: there.url });
  there.send({ t: 'rules', rules: [{ id: 'bell', tells: 'bell', when: [{ reading: 'door', is: 'equal', value: 'closed' }], can: 'heating', args: { degrees: 22 } }] });
  await wait(400);
  robot.happened('bell');
  await wait(300);
  assert.deepEqual(ran, []);
  now.door = 'closed';
  await wait(400);
  assert.deepEqual(ran, [], 'the door closing is not what it waits for');
  robot.happened('bell');
  await until(() => ran.length === 1);
  // Each press counts, soon after the last one too; what bounces doesn't.
  robot.happened('bell');
  await wait(350);
  assert.equal(ran.length, 1);
  robot.happened('bell');
  await until(() => ran.length === 2);
});

test('what a button starts doesn\'t start again while it goes on', async () => {
  const robot = new Product('A robot', { log: null });
  open.push(robot);
  robot.can('wave', 'Wave', async () => { ran.push('wave'); await wait(800); }, { moves: false });
  robot.tells('bell', 'Someone rang');
  await robot.start({ studio: there.url });
  there.send({ t: 'rules', rules: [{ id: 'bell', tells: 'bell', when: [], can: 'wave', args: {} }] });
  await wait(300);
  robot.happened('bell');
  await until(() => ran.length === 1);
  await wait(400);
  robot.happened('bell');
  assert.deepEqual(await there.next('ruled'), { t: 'ruled', id: 'bell', ok: true });
  await wait(200);
  assert.deepEqual(ran, ['wave'], 'a child that presses ten times doesn\'t let it wave for a minute');
  robot.happened('bell');
  await until(() => ran.length === 2);
});

test('never what a person must say yes to, nor what it can\'t read', async () => {
  const now = { temperature: null };
  await thermostat(now).start({ studio: there.url });
  there.send({ t: 'rules', rules: [{ ...COLD, can: 'open_door', when: [{ reading: 'door', is: 'equal', value: 'closed' }] }, COLD, { ...COLD, id: 'x', can: 'fly' }, { id: 'y' }, 'nonsense', null] });
  await wait(600);
  assert.deepEqual(ran, []);
});

test('what fails says why, and Stop stops it', async () => {
  const robot = new Product('A fan', { log: null });
  open.push(robot);
  robot.can('blow', 'Blow', () => { throw new Error('the fan is stuck'); }, { moves: false });
  robot.can('turn', 'Turn', () => wait(300));
  robot.reads('hot', 'Is it hot?', () => true);
  await robot.start({ studio: there.url });
  const hot = [{ reading: 'hot', is: 'equal', value: true }];
  there.send({ t: 'rules', rules: [{ id: 'blow', tells: '', when: hot, can: 'blow', args: {} }, { id: 'turn', tells: '', when: hot, can: 'turn', args: {} }] });
  assert.deepEqual(await there.next('ruled'), { t: 'ruled', id: 'blow', ok: false, err: 'the fan is stuck' });
  there.send({ t: 'stop' });
  assert.deepEqual(await there.next('ruled'), { t: 'ruled', id: 'turn', ok: false, err: 'stopped' });
});
