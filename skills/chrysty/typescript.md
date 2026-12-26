# Chrysty in TypeScript and JavaScript

`npm install https://intelligence.chrysty.dev/kit/chrysty-1.0.0.tgz`, with Node 22 or newer. Nothing else comes with it.

```ts
import { Product } from 'chrysty';

// What it is, in a sentence.
const robot = new Product('A home robot with wheels and a camera');

robot.can('drive', 'Drive to a room: kitchen, living room or bedroom',
  { room: 'text' }, async ({ room }) => {
    await wheels.goTo(room); // your own code
    return 'arrived';
  });

robot.can('open_door', 'Open the front door', async () => {
  if (!(await lock.open())) throw new Error('the lock is stuck');
}, { risky: true, moves: false });

robot.can('clean', 'Clean a room: kitchen or bedroom',
  { room: 'text' }, async ({ room }, { stopping }) => {
    for (const spot of path(room)) {
      if (stopping.aborted) return; // someone pressed Stop
      await brush.go(spot);
    }
  }, { limit: 600 });

// A number, true or false, a short text, or null.
robot.reads('battery', 'Battery left, in %', () => power.level());

// One photo: the bytes of a JPEG, a PNG or a WebP.
robot.sees(() => camera.jpeg());

// People talk with it where it stands: the microphone and the loudspeaker of its computer.
robot.hears();
robot.speaks();

robot.onStop(() => wheels.stop());

robot.tells('stuck', 'It can\'t move any more');
bumper.on('hit', () => robot.happened('stuck', { where: 'hallway' }));

await robot.start(); // connected, and it stays so until robot.close()
```

- **What it needs**, by name and kind: `text`, `number`, `yes/no` or `any`, with a `?` when it can be left out:
  `{ room: 'text', speed: 'number?', slowly: 'yes/no?' }`. Needs nothing: leave it out.
- **One of a few values**: `{ drink: ['espresso', 'latte', 'hot_water'] }`. "Hot water" reaches your function as
  `'hot_water'`, and nothing else ever does. With `undefined` in the list it can be left out:
  `{ size: ['small', 'big', undefined] }`, then `({ size = 'small' }) => …`.
- **`moves: false`**: for what may go on when the connection is lost: a light, a song, a lock.
- **Its photo**: 512 KB at most; 1,024 pixels wide is plenty. A `Buffer`, a `Uint8Array` or a `Blob`, now or as a promise.
- **A loop of your own**: nothing special, the program goes on after `start()`.
- **A new value right now**: `robot.now('battery', 81)`.
- **It moves by itself** (a patrol): `robot.moving(true)`, then `robot.moving(false)`. In between, a lost connection calls
  `onStop`. Someone who says stop always does.
- **One that people buy** shows a code to its owner: [your own app](app.md).
- **Two products in one program**: `new Product('A robot arm', { program: 'arm' })`.
- **With `require`**: `const { Product } = require('chrysty');` works too (Node 22.12 or newer).

## Its microphone, its loudspeaker, its face

`robot.hears()`, `robot.speaks()` and `robot.sees()` with nothing in the brackets take the ones of its computer, with a
program that is there: `arecord` and `aplay` on Linux (`sudo apt install alsa-utils`), SoX on a Mac (`brew install sox`) or on
Windows; a photo with `rpicam-jpeg` or `ffmpeg`. A name takes another one: `robot.hears('plughw:1')`. For any other hardware,
give each a function of yours:

```ts
// 16 bits, 16,000 a second, one channel.
robot.hears(() => microphone.stream()); // its sound, piece by piece
robot.speaks((sound) => loudspeaker.write(sound)); // an Int16Array
robot.face((does, feels) => screen.show(`${does}, ${feels}`)); // "speaking, happy"
button.on('press', () => robot.talk()); // or a wake word that it has already
```

- **`talk()`** is one button for all: it begins a talk. While it speaks, it stops and listens. While it listens, it is over.
  In a terminal, Enter does it.
- **Its face on a screen** is designed in the Studio, and the kit draws it: it blinks, and moves its mouth with its voice.
  `robot.face()` shows it on the screen of its computer, in a window of its browser. On a small screen on wires:
  `robot.face(240, 240, (picture) => screen.draw(picture))`, with its size. It gets the whole picture each time it changes,
  a `Uint8Array` with three bytes a dot.
- **Lights, or a face of theirs**: one function with two parameters, as here.
  `does` is `idle`, `listening`, `thinking` or `speaking`. `feels` is `neutral`, `happy`, `laughing`, `loving`, `sad`,
  `angry`, `surprised`, `confused`, `sleepy` or `winking`.
- **`robot.hears(…, { interrupt: true })`**: for a microphone that takes its own voice out of what it hears. People can speak
  over it.
