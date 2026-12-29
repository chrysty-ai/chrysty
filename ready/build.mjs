// Builds the ready-made program for each chip, in the parts that go on a board:
//
//   node build.mjs [<folder for them>]
//
// It needs arduino-cli with Espressif's boards ("esp32", 4.0 or later) and the libraries of libraries.txt. Another
// arduino-cli than the one your terminal finds: its address in ARDUINO_CLI. More of what to give it, in ARDUINO_CLI_MORE:
// --config-file ….
import { execFileSync } from 'node:child_process';
import { cpSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const HERE = import.meta.dirname;
const KIT = path.dirname(HERE);
const to = path.resolve(process.argv[2] ?? path.join(HERE, 'build/parts'));
/** The name of a chip as it says it itself, and how its board is said to the compiler. */
const CHIPS = {
  ESP32: 'esp32:esp32:esp32:PartitionScheme=huge_app',
  'ESP32-S3': 'esp32:esp32:esp32s3:PartitionScheme=huge_app,CDCOnBoot=cdc,USBMode=hwcdc,FlashMode=dio,PSRAM=enabled',
};
const only = process.env.CHIP;
const more = (process.env.ARDUINO_CLI_MORE ?? '').split('|').filter(Boolean);

rmSync(to, { recursive: true, force: true });
const made = {
  version: JSON.parse(readFileSync(path.join(KIT, 'typescript/package.json'), 'utf8')).version,
  knows: Number(/^#define KNOWS "(\d+)"/m.exec(readFileSync(path.join(HERE, 'Ready/Ready.ino'), 'utf8'))[1]), chips: {},
};
for (const [chip, board] of Object.entries(CHIPS)) {
  if (only && only !== chip) continue;
  const name = chip.toLowerCase();
  const build = path.join(HERE, 'build', name);
  mkdirSync(build, { recursive: true });
  console.log(`${chip}…`);
  try {
    execFileSync(process.env.ARDUINO_CLI ?? 'arduino-cli', ['compile', ...more, '-b', board, '--library', KIT, '--build-path', build, path.join(HERE, 'Ready')], { stdio: ['ignore', 'inherit', 'inherit'] });
  } catch (error) {
    const named = readFileSync(path.join(HERE, 'libraries.txt'), 'utf8').split(/\r?\n/).map((one) => one.replace(/#.*/, '').trim()).filter(Boolean);
    throw new Error(`The program for ${chip} wasn't built. Is a library missing? Then once: arduino-cli lib install ${named.map((one) => `"${one}"`).join(' ')}`, { cause: error });
  }
  mkdirSync(path.join(to, name), { recursive: true });
  // "0x1000 Ready.ino.bootloader.bin": where each part goes on the board. Its settings (0x9000) are never one of them.
  const parts = [...readFileSync(path.join(build, 'flash_args'), 'utf8').matchAll(/^(0x[0-9a-f]+) (\S+\.bin)/gim)];
  if (parts.length !== 4) throw new Error(`flash_args names ${parts.length} parts, not 4`);
  made.chips[chip] = parts.map(([, at, file]) => {
    const part = `${name}/${file.replace(/^Ready\.ino\./, '').replace(/^bin$/, 'program.bin')}`;
    cpSync(path.join(build, file), path.join(to, part));
    return { at: Number(at), file: part, bytes: statSync(path.join(to, part)).size };
  });
}
writeFileSync(path.join(to, 'ready.json'), `${JSON.stringify(made, null, 2)}\n`);
console.log(`Ready in ${to}`);
