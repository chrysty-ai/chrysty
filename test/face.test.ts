// The face a maker designs is the same on every screen: each kit draws it by itself, and here they are laid on each other.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';

import { Drawn } from '../typescript/src/face.ts';
import { compile } from './compile.ts';

const FEELS = ['neutral', 'happy', 'laughing', 'loving', 'sad', 'angry', 'surprised', 'confused', 'sleepy', 'winking'];
const SIZE = 160 * 120;
const here = import.meta.dirname;
const file = path.join(here, 'face.json');
const look = JSON.parse(readFileSync(file, 'utf8')) as { inks: string[]; feels: Record<string, number[][]> };
const out = path.join(mkdtempSync(path.join(os.tmpdir(), 'chrysty-face-')), 'drawn');

const ours = FEELS.map((feels) => {
  const drawn = new Drawn(160, 120);
  drawn.look({ inks: look.inks, feels: { neutral: look.feels[feels] } });
  assert.deepEqual(drawn.draw(), [0, 120], 'the whole screen, the first time');
  return drawn.dots;
});
/** How many dots are clearly another colour: none. The soft ends of a line may differ by a little. */
const others = (theirs: (i: number) => number[]) => ours.map((picture, k) => {
  let count = 0;
  for (let i = 0; i < SIZE; i += 1) {
    const dot = theirs(k * SIZE + i);
    if (dot.some((one, c) => Math.abs(one - picture[i * 3 + c]!) > 40)) count += 1;
  }
  return count;
});

test('each feeling is another picture', () => {
  assert.equal(new Set(ours.map((picture) => Buffer.from(picture).toString('base64'))).size, FEELS.length);
});

test('C draws the face of TypeScript', (t) => {
  const program = compile(path.join(here, 'face.c'), { alone: true });
  if (!program) return t.skip('no C compiler on this computer');
  assert.equal(spawnSync(program, [file, out]).status, 0);
  const dots = readFileSync(out);
  assert.equal(dots.length, SIZE * FEELS.length * 2);
  assert.deepEqual(others((i) => {
    const dot = dots.readUInt16LE(i * 2);
    return [((dot >> 11) * 255) / 31, (((dot >> 5) & 63) * 255) / 63, ((dot & 31) * 255) / 31];
  }), FEELS.map(() => 0));
});

test('Python draws it too', (t) => {
  const python = [['py', '-3'], ['python3'], ['python']].find(([name, ...more]) => spawnSync(name, [...more, '--version'], { stdio: 'ignore' }).status === 0);
  if (!python) return t.skip('no Python on this computer');
  const { status, stderr } = spawnSync(python[0], [...python.slice(1), path.join(here, 'face.py'), path.join(here, '../python'), file, out], { encoding: 'utf8' });
  assert.equal(status, 0, stderr);
  const dots = readFileSync(out);
  assert.equal(dots.length, SIZE * FEELS.length * 3);
  assert.deepEqual(others((i) => [dots[i * 3]!, dots[i * 3 + 1]!, dots[i * 3 + 2]!]), FEELS.map(() => 0));
});
