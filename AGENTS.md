# For AI agents

## You add Chrysty to someone's product

Read [the guide](skills/chrysty/SKILL.md), then the page of their language. It is all you need: the rest of this
project is the kit's own code.

## You change the kit itself

- **The same words in every language**: `can`, `reads`, `sees`, `hears`, `speaks`, `face`, `talk`, `tells`, `on_stop`,
  `start`. A change is made in the four of them, in the guide and in [the protocol](docs/protocol.md), together.
- **Nothing comes with it**: Python's standard library, no package for TypeScript, two files for C and C++. Its computer's
  microphone, loudspeaker and camera are reached by programs that are there. Only `chrysty[senses]` brings more.
- **No test opens a real microphone, camera, loudspeaker or window**: `CHRYSTY_MICROPHONE`, `CHRYSTY_SPEAKER`,
  `CHRYSTY_CAMERA` and `CHRYSTY_SCREEN` are `off` or a file there, or a pretend program takes their place.
- **What moves stops** two seconds after the line went quiet, or at once when someone presses Stop. Each language has
  its tests for it. Never loosen them.
- **Messages people read** are in plain words, and say what to do.
- `src/chrysty.c` and `src/Chrysty.h` are plain ASCII, C99, and valid C++ too: old compilers read them.

| Tests | From | Command |
| --- | --- | --- |
| Python | `python/` | `python -m unittest discover -s tests -t .` |
| TypeScript | `typescript/` | `npm install`, then `npm test` |
| C and C++ | here | `node --experimental-strip-types --test test/c.test.ts` (after TypeScript's `npm install`) |
| The sketches, with stand-ins for a board | here | `node --experimental-strip-types --test test/sketches.test.ts` |
| A sketch, for a real board | here | `arduino-cli compile -b esp32:esp32:esp32 --library . examples/arduino/Lamp` |

They need no key and no internet: a pretend line runs on this computer.

**A new version**: one number for every kit, in `typescript/package.json`, `typescript/src/protocol.ts`,
`python/pyproject.toml`, `python/chrysty/device.py`, `src/Chrysty.h`, `library.properties` and `CMakeLists.txt`, and what
changed in `RELEASE.md`. A test compares them. The tag `v1.2.3` then publishes it (`.github/workflows/publish.yml`).
