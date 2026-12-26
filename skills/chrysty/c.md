# Chrysty in C

C99 or newer, on Linux, Mac and Windows. Two files go into the project, and nothing is installed:

```bash
curl -O https://intelligence.chrysty.dev/kit/Chrysty.h
curl -O https://intelligence.chrysty.dev/kit/chrysty.c
```

```c
#include <Chrysty.h>

static void drive(ChrystyCall *call, void *data) {
  wheels_go_to(chrysty_text(call, "room"));  // your own code
  chrysty_answer(call, "arrived");
}

static void open_door(ChrystyCall *call, void *data) {
  if (!lock_open()) chrysty_failed(call, "the lock is stuck");
}

static void clean(ChrystyCall *call, void *data) {
  // It ends when someone presses Stop.
  while (!chrysty_stopping(call) && brush_next(chrysty_text(call, "room"))) {}
}

static double battery(void *data) { return power_level(); }  // NAN when not known

static void look(ChrystyCall *call, void *data) {
  size_t length;
  // One photo: the bytes of a JPEG, a PNG or a WebP.
  const void *jpeg = camera_jpeg(&length);
  chrysty_photo(call, jpeg, length);
}

static void halt(const char *why, void *data) { wheels_stop(); }

int main(void) {
  // What it is, in a sentence.
  Chrysty *robot = chrysty_product("A home robot with wheels and a camera");

  chrysty_can(robot, "drive", "Drive to a room: kitchen, living room or bedroom",
              "room", drive, NULL);
  chrysty_can(robot, "open_door", "Open the front door", NULL, open_door, NULL);
  chrysty_risky(robot, "open_door", 1);
  chrysty_moves(robot, "open_door", 0);
  chrysty_can(robot, "clean", "Clean a room: kitchen or bedroom",
              "room", clean, NULL);
  chrysty_limit(robot, "clean", 600);

  chrysty_reads(robot, "battery", "Battery left, in %", battery, NULL);
  chrysty_sees(robot, look, NULL);
  // People talk with it where it stands: the microphone and the loudspeaker of its computer.
  chrysty_hears(robot, NULL, NULL);
  chrysty_speaks(robot, NULL, NULL);
  chrysty_on_stop(robot, halt, NULL);
  chrysty_tells(robot, "stuck", "It can't move any more");
  // When stuck: chrysty_happened(robot, "stuck", "{\"where\": \"hallway\"}");

  chrysty_start(robot);  // stays connected until Ctrl+C
  chrysty_free(robot);
  return 0;
}
```

Build it, with the two files beside `main.c`:

```bash
cc -std=c99 -I. main.c chrysty.c -pthread -ldl -o robot   # Linux, Mac
gcc -std=c99 -I. main.c chrysty.c -lws2_32 -o robot       # Windows (MinGW)
```

With CMake, copy the whole folder: `add_subdirectory(chrysty)`, then `target_link_libraries(robot PRIVATE chrysty)`.

- **What it needs**, in one text, each with its kind when it matters: `"room:text, speed:number?, slowly:yes/no?"` (a `?`
  when it can be left out; `"room"` alone is of any kind). In the function: `chrysty_text(call, "room")`,
  `chrysty_number(call, "speed", 0.5)`, `chrysty_yes_no(call, "slowly", 0)`, `chrysty_given(call, "speed")`.
- **One of a few values**: `"drink:espresso|latte|hot_water"`. "Hot water" reaches your function as `hot_water`, and
  nothing else ever does. `"size:small|big?"` can be left out.
- **`chrysty_moves(…, 0)`**: for what may go on when the connection is lost: a light, a song, a lock.
- **A text or a yes/no** to read: `chrysty_reads_text(robot, "doing", "What it is doing", doing, NULL)` with
  `const char *doing(void *data)`, and `chrysty_reads_yes_no(…)` with `int open(void *data)`.
- **News**: `chrysty_happened(robot, "stuck", NULL)`. The last value is more about it, as JSON, or `NULL`.
- **Its photo**: 512 KB at most; 1,024 pixels wide is plenty. `chrysty_photo` copies it: free yours at once.
- **A loop of your own**: `chrysty_start_background(robot)` comes back at once, and `chrysty_close(robot)` ends it.
- **A new value right now**: `chrysty_now(robot, "battery", 81)`.
- **It moves by itself** (a patrol): `chrysty_moving(robot, 1)`, then `chrysty_moving(robot, 0)`. In between, a lost
  connection calls `chrysty_on_stop`'s function. Someone who says stop always does.
- **One that people buy** shows a code to its owner: [your own app](app.md).
- **Two products in one program**: `chrysty_program(robot, "arm")` before `chrysty_start`.

## Its microphone, its loudspeaker, its face

With `NULL`, `chrysty_hears`, `chrysty_speaks` and `chrysty_sees` take the ones of its computer, with a program that is there:
`arecord` and `aplay` on Linux (`sudo apt install alsa-utils`), SoX on a Mac (`brew install sox`) or on Windows; a photo with
`rpicam-jpeg` or `ffmpeg`. `CHRYSTY_MICROPHONE`, `CHRYSTY_SPEAKER` and `CHRYSTY_CAMERA` name another one. For any other
hardware, give each a function of yours:

```c
// 16 bits, 16,000 a second, one channel.
static size_t listen(int16_t *sound, size_t count, void *data) {
  return microphone_read(sound, count);  // how many it gave
}

static void play(const int16_t *sound, size_t count, void *data) {
  loudspeaker_write(sound, count);
}

static void face(const char *does, const char *feels, void *data) {
  screen_show(feels);  // "happy", while it is "speaking"
}

// In main():
chrysty_hears(robot, listen, NULL);
chrysty_speaks(robot, play, NULL);
chrysty_face(robot, face, NULL);
```

- **`chrysty_talk(robot)`** is one button for all, or for a wake word that it has already: it begins a talk. While it speaks,
  it stops and listens. While it listens, it is over. In a terminal, Enter does it.
- **Its face on a screen** is designed in the Studio, and the kit draws it: it blinks, and moves its mouth with its voice.
  `chrysty_screen(robot, 240, 240, draw, NULL)`, with the size of its screen. `void draw(const uint16_t *dots, int y, int
  rows, void *data)` puts so many rows there, from row `y`, each as wide as the screen, 16 bits a dot (RGB565). It gets only
  those that changed.
- **Lights, or a face of theirs**: `chrysty_face`, as here.
  `does` is `idle`, `listening`, `thinking` or `speaking`. `feels` is `neutral`, `happy`, `laughing`, `loving`, `sad`,
  `angry`, `surprised`, `confused`, `sleepy` or `winking`.
- **`chrysty_interrupt(robot, 1)`**: for a microphone that takes its own voice out of what it hears. People can speak over it.
