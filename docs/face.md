# Voice and face

People talk with your device where it stands, with no phone and no app. Two lines are enough: its microphone and its loudspeaker. One more gives it [a face](#its-face) on its screen.

```python
robot.hears()   # the microphone of its computer
robot.speaks()  # its loudspeaker
```

```ts
robot.hears(); // the microphone of its computer
robot.speaks(); // its loudspeaker
```

```cpp
robot.hears();   // the microphone of its computer
robot.speaks();  // its loudspeaker
```

```c
// In main():
chrysty_hears(robot, NULL, NULL);   // the microphone of its computer
chrysty_speaks(robot, NULL, NULL);  // its loudspeaker
```

> Tell me a joke.

It listens, answers out loud, and does what it can do. The program you copy from **Code** has these lines already: take out
what your device doesn't have. A small chip, or another microphone? [Give it your own functions](#any-other-hardware).

## Begin a talk

| | |
| --- | --- |
| **Its name** | Say "Nora", or "Hey Chrysty" while it has none. In Python, with `chrysty[senses]` |
| **Enter** | In a terminal, while you try it |
| **A button** | Your code calls `talk()` |
| **A wake word of your own** | Your code calls `talk()` when it hears it |

```python
button.when_pressed = robot.talk
```

```ts
button.on('press', () => robot.talk());
```

```cpp
button.onPress([&] { robot.talk(); });
```

```c
static void on_button(Chrysty *robot) {  // your own loop calls this
  if (button_pressed()) chrysty_talk(robot);
}
```

It is one button for everything. Pressed while it speaks, it stops and listens. Pressed while it listens, the talk is over.
It also ends when they say goodbye, or after 20 quiet seconds.

## Any other hardware

A sound chip, a microphone board, a screen with everything on it: give each line your own function. The sound is the same in
every language: 16 bits, 16,000 samples a second, one channel.

```python
@robot.hears
def listen(count):
    return microphone.read(count)  # so many samples, as bytes

@robot.speaks
def play(sound):
    loudspeaker.write(sound)  # bytes
```

```ts
robot.hears(() => microphone.stream()); // its sound, piece by piece
robot.speaks((sound) => loudspeaker.write(sound)); // an Int16Array
```

```cpp
auto listen = [&](int16_t* sound, size_t count) {
  return microphone.read(sound, count);  // how many it gave
};
auto play = [&](const int16_t* sound, size_t count) {
  loudspeaker.write(sound, count);
};
robot.hears(listen);
robot.speaks(play);
```

```c
static size_t listen(int16_t *sound, size_t count, void *data) {
  return microphone_read(sound, count);  // how many it gave
}
static void play(const int16_t *sound, size_t count, void *data) {
  loudspeaker_write(sound, count);
}

// In main():
chrysty_hears(robot, listen, NULL);
chrysty_speaks(robot, play, NULL);
```

On a small chip it is the same: [`Talk.ino`](examples.md#arduino) has a microphone, an amplifier and a button on a plain
ESP32.

## Its face

One more line, and your device has a face on its screen. It blinks, looks around, moves its mouth with its voice, and shows
how it feels: somebody says "I lost my cat", and it looks sad.

```python
robot.face()  # on the screen of its computer
```

```ts
robot.face(); // on the screen of its computer
```

```cpp
auto draw = [&](const uint16_t* dots, int y, int rows) {
  screen.pushImage(0, y, 240, rows, dots);  // the rows that changed
};
robot.face(240, 240, draw);  // how many dots its screen has
```

```c
static void draw(const uint16_t *dots, int y, int rows, void *data) {
  screen_draw(0, y, 240, rows, dots);  // the rows that changed
}

// In main():
chrysty_screen(robot, 240, 240, draw, NULL);  // how many dots its screen has
```

### Design it

**Face** in the Playground opens its designer: pick a look, its colours and its sizes. Or say how it should look, there or in
the chat:

> Round glasses and a moustache.

Your device shows it at once, on a round screen, a wide one, a big one. There is nothing to upload again.

### A small screen on wires

In Python and TypeScript, your function gets the whole picture each time it changes: three bytes a dot, red, green and blue.

```python
@robot.face(240, 240)  # how many dots its screen has
def draw(picture):
    screen.draw(picture)
```

```ts
robot.face(240, 240, (picture) => screen.draw(picture));
```

Its library wants a picture of Pillow? `Image.frombytes("RGB", (240, 240), picture)`.

### Lights, or a face of your own

Your function is called each time something changes, and shows it in its own way:

```python
@robot.face
def show(does, feels):
    screen.show(f"{does}, {feels}")  # "speaking, happy"
```

```ts
robot.face((does, feels) => screen.show(`${does}, ${feels}`)); // "speaking, happy"
```

```cpp
robot.face([&](std::string does, std::string feels) {
  screen.show(does + ", " + feels);  // "speaking, happy"
});
```

```c
static void face(const char *does, const char *feels, void *data) {
  screen_show(feels);  // "happy", while it is "speaking"
}

// In main():
chrysty_face(robot, face, NULL);
```

| | It is one of |
| --- | --- |
| `does` | `idle`, `listening`, `thinking`, `speaking` |
| `feels` | `neutral`, `happy`, `laughing`, `loving`, `sad`, `angry`, `surprised`, `confused`, `sleepy`, `winking` |

One model hears, thinks and speaks at once ([a live model](models.md))? Then only what it does changes: such a model doesn't
say how it feels.

## A board with everything on it

Many small boards bring a screen, a microphone, a loudspeaker, some a camera. The library of the board knows these parts, so
your functions only call it. [`Face.ino`](examples.md#arduino) does it for an M5Stack Core2 or CoreS3: its
face is on the screen, and you touch it to talk.

You have another one? Tell your coding agent which: "My board is a UNIHIKER K10. Connect it to Chrysty." It reads
[our guide](coding-agents.md) and the page of your board, and writes the functions.

> [!NOTE]
> We ran these sketches on a computer, with stand-ins for the parts of a board. Yours does something else?
> [Write to us](mailto:support@chrysty.dev).

## Speak over it

While it speaks, it doesn't listen, or it would hear itself. Some microphones take its own voice out: a speakerphone, a
headset, some boards. Say so, and people can interrupt it:

```python
robot.hears(interrupt=True)
```

```ts
robot.hears('', { interrupt: true });
```

```cpp
robot.hears(listen, true);
```

```c
// In main():
chrysty_interrupt(robot, 1);
```

In Python with `chrysty[senses]` the kit does it itself, with any microphone.

## What your computer needs

In Python `chrysty[senses]` brings all of it: [the Quickstart](quickstart.md#3-install-the-kit) installs that one. TypeScript,
C++ and C use programs that a computer has already, or gets in one line:

| | Microphone and loudspeaker | Camera |
| --- | --- | --- |
| Linux | `sudo apt install alsa-utils`. Most have it | `sudo apt install ffmpeg`. The camera of a Raspberry Pi needs nothing |
| macOS | `brew install sox` | `brew install ffmpeg` |
| Windows | SoX | FFmpeg, and the name of your camera in `CHRYSTY_CAMERA` |

`chrysty[senses]` can't be installed on your board? `pip install "chrysty>=1"` can. It talks too, with these same programs: by
Enter or a button, not by its name.

Its face is a window on a computer, and the whole screen on a small board, with a desktop or without one. On Linux, Python
needs `sudo apt install python3-tk` for a window, and TypeScript a browser: Chromium, Chrome or Edge.

## Try it with no parts

Four settings take the place of a part, and your code stays as it is: a file, the name of another one, or `off`.

**Linux, macOS**

```bash
CHRYSTY_MICROPHONE=hello.wav CHRYSTY_SPEAKER=said.wav python3 robot.py
```

**Windows**

```bash
$env:CHRYSTY_MICROPHONE = "hello.wav"; $env:CHRYSTY_SPEAKER = "said.wav"
python robot.py
```

`CHRYSTY_CAMERA` takes a picture, and `CHRYSTY_SCREEN=face.png` keeps one of its face. A sound file is a WAV with 16,000 samples a second, 16 bits, one channel.

## Another language

Go, Rust, Swift, Java: most of them can call [the two C files](../skills/chrysty/c.md). Or speak to the line yourself: every
message [is written down](protocol.md), and so is [the sound of a talk](sound.md).
