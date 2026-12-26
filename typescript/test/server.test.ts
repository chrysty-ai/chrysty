// The part for a maker's own server: where it asks, and that an event is really from Chrysty.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, test } from 'node:test';

import { ChrystyError, server } from '../src/server.ts';

const real = globalThis.fetch;
let asked: string[] = [];
beforeEach(() => {
  asked = [];
  delete process.env.CHRYSTY_STUDIO;
  globalThis.fetch = async (at) => { asked.push(String(at)); return Response.json({ ok: true }); };
});
afterEach(() => { globalThis.fetch = real; delete process.env.CHRYSTY_STUDIO; });

test('a key says where Chrysty is: the Studio on this computer, or online', async () => {
  await server('chrysty_sk_local_1').ask('GET', '/v1/users');
  await server('chrysty_sk_1').ask('GET', '/v1/users');
  assert.deepEqual(asked, ['http://127.0.0.1:4747/v1/users', 'https://intelligence.chrysty.dev/v1/users']);
});

test('and what you say yourself wins', async () => {
  process.env.CHRYSTY_STUDIO = 'http://127.0.0.1:5000';
  await server('chrysty_sk_local_1').ask('GET', '/v1/users');
  await server('chrysty_sk_1', { at: 'http://192.168.1.4:4747/' }).ask('GET', '/v1/users');
  assert.deepEqual(asked, ['http://127.0.0.1:5000/v1/users', 'http://192.168.1.4:4747/v1/users']);
});

test('no key, or another one, says so before anything is asked', () => {
  for (const key of [undefined, 'chrysty_ut_1']) assert.throws(() => server(key), (why) => why instanceof ChrystyError && why.code === 'no_key');
  assert.deepEqual(asked, []);
});

test('an example is signed as ours are, and a changed one is refused', () => {
  const mine = server('chrysty_sk_1', { secret: 'whsec_dHJ5' });
  const { body, headers } = mine.example('question', { user: 'u_1' });
  assert.equal(mine.event(body, headers).type, 'question');
  assert.throws(() => mine.event(body.replace('u_1', 'u_2'), headers), (why) => why instanceof ChrystyError && why.code === 'bad_signature');
});
