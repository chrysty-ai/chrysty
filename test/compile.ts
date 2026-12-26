// Compiles a C or C++ program with the kit, the way the guide says it. Null when this computer has no compiler.
// CHRYSTY_CC and CHRYSTY_CXX choose another one ("zig cc", "zig c++").
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const source = path.join(import.meta.dirname, '../src');
const windows = process.platform === 'win32';
const works = (command: string[]) => spawnSync(command[0], [...command.slice(1), '--version'], { stdio: 'ignore' }).status === 0;
const compiler = (setting: string, ...usual: string[]) => (process.env[setting] ? [process.env[setting]!.split(' ')] : usual.map((one) => [one])).find(works);

/** What was compiled goes again when the tests are over: each program is a few megabytes. */
const folders: string[] = [];
process.on('exit', () => {
  for (const folder of folders) try { rmSync(folder, { recursive: true, force: true, maxRetries: 3 }); } catch { /* Its program still runs. */ }
});

/**
 * `strict`: false for code that leaves a parameter unused, as an example may. `also`: more words for the kit's own file.
 * `sketch`: one for Arduino, with stand-ins for what a board has (arduino/). `alone`: it has the kit's file in itself.
 */
export function compile(program: string, { strict = true, also = [] as string[], sketch = false, alone = false } = {}): string | null {
  const cc = compiler('CHRYSTY_CC', 'cc', 'gcc', 'clang');
  const cxx = compiler('CHRYSTY_CXX', 'c++', 'g++', 'clang++');
  if (!cc || !cxx) return null;
  const folder = mkdtempSync(path.join(os.tmpdir(), 'chrysty-c-'));
  folders.push(folder);
  const library = path.join(folder, 'chrysty.o');
  const made = path.join(folder, `${path.parse(program).name}${windows ? '.exe' : ''}`);
  const run = (command: string[], ...more: string[]) => {
    const { status, stderr } = spawnSync(command[0], [...command.slice(1), '-Wall', ...(strict ? ['-Wextra'] : []), ...more], { encoding: 'utf8' });
    if (status !== 0 || /warning/.test(stderr)) throw new Error(stderr);
  };
  if (!alone) run(cc, '-std=c99', ...also, '-c', path.join(source, 'chrysty.c'), '-o', library);
  const plain = program.endsWith('.c');
  const board = sketch ? ['-DARDUINO=10819', `-I${path.join(import.meta.dirname, 'arduino')}`] : [];
  run(plain ? cc : cxx, plain ? '-std=c99' : sketch ? '-std=c++17' : '-std=c++11', ...board, `-I${source}`, program, ...(alone ? [] : [library]), '-o', made, ...(windows ? ['-lws2_32'] : ['-pthread', '-ldl']));
  return made;
}
