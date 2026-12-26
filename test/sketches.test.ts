// The sketches, with no board: compiled for this computer with stand-ins for a board's own headers (arduino/), and started
// against a pretend Studio. What only a real chip shows, its Wi-Fi, its pins, its memory, is not tested here.
import assert from 'node:assert/strict';
import { spawn, type ChildProcess } from 'node:child_process';
import { mkdtempSync, readdirSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, before, test } from 'node:test';

import { pretend } from '../typescript/test/pretend.ts';
import { compile } from './compile.ts';

const EXAMPLES = path.join(import.meta.dirname, '../examples/arduino');
const names = readdirSync(EXAMPLES).sort();
const started = new Set<ChildProcess>();
let program: string | null = null;

// All of them in one program, each in a room of its own: its name says which one runs.
before(() => {
  const folder = mkdtempSync(path.join(os.tmpdir(), 'chrysty-sketches-'));
  const file = path.join(folder, 'sketches.cpp');
  writeFileSync(file, [
    ...readdirSync(path.join(import.meta.dirname, 'arduino')).map((name) => `#include <${name}>`), '#include <Chrysty.h>',
    ...names.map((name) => `namespace of_${name} {\n#include "${path.join(EXAMPLES, name, `${name}.ino`).replaceAll('\\', '/')}"\n}`),
    'int main(int, char** given) {', '  const std::string name = given[1];',
    ...names.map((name) => `  if (name == "${name}") for (of_${name}::setup();;) of_${name}::loop();`), '}',
  ].join('\n'));
  program = compile(file, { sketch: true, also: ['-DCHRYSTY_ONE_PORT=1'] });  // as on a chip
});
after(() => { for (const one of started) one.kill(); });

/** What each of them tells the Studio: its functions, its sensors, its events, and whether people talk with it. */
const HAS: Record<string, { commands: string[]; readings?: string[]; events?: string[]; live?: true }> = {
  Camera: { commands: ['snap'] },
  Face: { commands: ['senses: talks, face'], live: true },
  Lamp: { commands: ['light', 'blink'], readings: ['warmth'], events: ['pressed'] },
  Plant: { commands: ['water'], readings: ['soil'] },
  Robot: { commands: ['go', 'turn'], events: ['bumped'] },
  Scale: { commands: ['zero'], readings: ['weight'] },
  Talk: { commands: ['senses: talks'], live: true },
  Toy: { commands: ['nose', 'wiggle'], events: ['hugged'] },
};

for (const name of names) {
  test(`${name}: it connects, and has what it says`, async (t) => {
    if (!program) return t.skip('no C compiler on this computer');
    const there = await pretend();
    const sketch = spawn(program, [name], { env: { ...process.env, CHRYSTY_LINE: there.url, CHRYSTY_STUDIO: there.url, CHRYSTY_HOME: mkdtempSync(path.join(os.tmpdir(), 'chrysty-kit-')) }, stdio: ['ignore', 'pipe', 'ignore'] });
    started.add(sketch);
    let said = '';
    sketch.stdout.on('data', (data) => { said += data; });
    try {
      const hello = await there.next('hello') as unknown as { lib: string; commands: { name: string; about: string }[]; readings: { name: string }[]; events: { name: string }[]; live?: boolean };
      const its = (list: { name: string }[]) => list.map((one) => one.name);
      assert.match(hello.lib, /^arduino\//);
      assert.equal(there.paired[0]!.code, 'YOUR-CODE');
      assert.deepEqual({ commands: hello.commands.map((one) => (one.name === 'senses' ? `senses: ${one.about}` : one.name)), readings: its(hello.readings), events: its(hello.events), live: hello.live }, { readings: [], events: [], live: undefined, ...HAS[name] });
      if (name === 'Camera') {
        there.send({ t: 'do', id: 'one', name: 'snap', args: {} });
        assert.equal((await there.next('done')).ok, true);
        assert.equal(there.photos.length, 1);
      }
      if (!hello.live) return;
      // Somebody calls it: it listens, speaks, and shows what it does.
      there.send({ t: 'do', id: 'one', name: 'senses', args: { at: `${there.url.replace('http', 'ws')}/v1/talks/77aa/sound` } });
      await there.until('its sound is here', () => there.sound);
      there.tell({ t: 'ready' });
      there.speak(1, 300);
      await there.until('it is heard', () => there.sounds.length > 20);
      if (name === 'Face') {
        await there.until('its mouth opens', () => [...said.matchAll(/its mouth: (\d+)/g)].some(([, dots]) => Number(dots) > 1_000));
        assert.doesNotMatch(said, /a wrong picture/);
      }
    } finally {
      sketch.kill();
      await there.close();
    }
  });
}
