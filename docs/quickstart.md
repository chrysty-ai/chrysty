# Quickstart

From a new project to your own device that listens, answers and acts. The first two steps need no hardware.

Your coding agent can do steps 3 to 5. Paste this into Claude Code, Codex or Cursor, in the folder of your device's code:

```text Prompt
Add Chrysty to this project, so that people can talk to my device and it acts.
Read https://intelligence.chrysty.dev/docs/guide/SKILL.md first, then the page of my language that it names.
Call the functions I already have, and leave my safety checks as they are.
Then tell me what my device can do now, and a first thing to say to it.
```

## 1. Create a project

Open [the Studio](https://intelligence.chrysty.dev/studio), and press **New project**. Say what you want to build, and
choose where you try it: at home, on a street, on a desk, or a custom device that you describe.
[What is in each](environments.md).

## 2. Build it in the Playground

Press **Talk**, and say "Go to the kitchen". The simulated robot goes there. Then write to the chat what it should be:

| You write | What you get |
| --- | --- |
| "Call it Nora, with a calm voice" | A name, and a voice that fits |
| "Under 20 % battery, go to the charger" | A rule. It does so by itself |
| "Every evening at 8, tell the children a story" | An agent. It speaks first, and listens to the answer |
| "Undo that" | It is as it was before |

Open **Code**: there is the program for your device, with all of this in it. [More about the Playground](playground.md).

## 3. Install the kit

On the computer in your device, in the folder of its program:

**Python**

```bash
pip install "chrysty[senses] @ https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl"
```

**TypeScript**

```bash
npm install https://intelligence.chrysty.dev/kit/chrysty-1.0.0.tgz
```

**C++**

```bash
curl -O https://intelligence.chrysty.dev/kit/Chrysty.h
curl -O https://intelligence.chrysty.dev/kit/chrysty.c
```

**C**

```bash
curl -O https://intelligence.chrysty.dev/kit/Chrysty.h
curl -O https://intelligence.chrysty.dev/kit/chrysty.c
```

**Arduino**

```bash
curl -O https://intelligence.chrysty.dev/kit/Chrysty.zip
# Then in the Arduino IDE: Sketch, Include Library, Add .ZIP Library
```

In Python this brings what it hears, speaks and sees with. The others use programs that a computer has already, or gets in
one line: [what your computer needs](face.md#what-your-computer-needs).

## 4. Add the code

Download the program from **Code**, and put your own code into each function. Or write a few lines into the program that
you already have. It is the same either way:

**Python**

```python
from chrysty import Product

robot = Product("A home robot with wheels")

@robot.can("Drive to a room: kitchen, living room or bedroom")
def drive(room):
    wheels.go_to(room)  # your own code

@robot.reads("Battery left, in %")
def battery():
    return power.level()  # your own code

robot.hears()   # its microphone
robot.speaks()  # its loudspeaker

@robot.on_stop
def halt():
    wheels.stop()  # your own code

robot.start()
```

**TypeScript**

```ts
import { Product } from 'chrysty';

const robot = new Product('A home robot with wheels');

robot.can('drive', 'Drive to a room: kitchen, living room or bedroom',
  { room: 'text' }, async ({ room }) => {
    await wheels.goTo(room); // your own code
  });

robot.reads('battery', 'Battery left, in %', () => power.level());

robot.hears(); // its microphone
robot.speaks(); // its loudspeaker

robot.onStop(() => wheels.stop());

await robot.start();
```

**C++**

```cpp
#include <Chrysty.h>

int main() {
  chrysty::Product robot("A home robot with wheels");

  robot.can("drive", "Drive to a room: kitchen, living room or bedroom",
            {"room"}, [&](chrysty::Call& call) {
    wheels.goTo(call.text("room"));  // your own code
  });

  robot.reads("battery", "Battery left, in %", [&] { return power.level(); });

  robot.hears();   // its microphone
  robot.speaks();  // its loudspeaker

  robot.onStop([&] { wheels.stop(); });

  robot.start();
}
```

**C**

```c
#include <Chrysty.h>

static void drive(ChrystyCall *call, void *data) {
  wheels_go_to(chrysty_text(call, "room"));  // your own code
}
static double battery(void *data) { return power_level(); }
static void halt(const char *why, void *data) { wheels_stop(); }

int main(void) {
  Chrysty *robot = chrysty_product("A home robot with wheels");
  chrysty_can(robot, "drive",
              "Drive to a room: kitchen, living room or bedroom",
              "room", drive, NULL);
  chrysty_reads(robot, "battery", "Battery left, in %", battery, NULL);
  chrysty_hears(robot, NULL, NULL);   // its microphone
  chrysty_speaks(robot, NULL, NULL);  // its loudspeaker
  chrysty_on_stop(robot, halt, NULL);
  chrysty_start(robot);
}
```

**Arduino**

```cpp
#include <WiFi.h>
#include <Chrysty.h>

chrysty::Product lamp("A bedside lamp");

void setup() {
  WiFi.begin("my wifi", "my password");

  lamp.can("light", "Set its light, from 0 (off) to 255", {"level:number"},
           [](chrysty::Call& call) {
    analogWrite(5, call.number("level"));  // your own code: its light is on pin 5
  }).moves(false);

  lamp.code("YOUR-CODE");  // the code from step 5
  lamp.start();
}

void loop() {}
```

- [**`can`**](can.md) is a function: something people may ask it to do. A model reads the sentence to choose it.
- [**`reads`**](reads.md) is a sensor: something people may want to know.
- [**`hears`** and **`speaks`**](face.md) are its microphone and its loudspeaker: people talk with it where it stands. It has
  none? Leave them out.
- [**`on_stop`**](stop.md) is what already stops it. You need it as soon as something moves, turns or heats.

Its voice, its rules and its models aren't in there. They come with the project, and you change them in the chat.

## 5. Start it

In the Playground, press **Connect a device**. For an ESP32 or a new Raspberry Pi it does steps 3 to 5 by itself:
[Hardware](boards.md). For the program you have just written, choose **By hand**, and create a code. Give it to its first
start:

**Linux, macOS**

```bash
CHRYSTY_CODE=K7Q-29F python3 robot.py
```

**Windows**

```bash
$env:CHRYSTY_CODE = "K7Q-29F"; python robot.py
```

**Terminal**

```text
chrysty: connected as Nora
```

The code works once, for ten minutes. Then your device has a key of its own, and starts as always: `python3 robot.py`.

A small chip has no terminal. It gets its program, with the code in it, [through its USB cable](boards.md#a-small-chip).

## 6. Talk to it

Say its name, wait for two short notes, and speak. In TypeScript, C++ and C, press Enter in its terminal instead: later
[a button or a wake word](face.md#begin-a-talk) does it.

> Come and help me cook.

It drives to the kitchen. Your sentence named that room, so the model knew. Then ask:

> Do you need to charge?

It looks at the battery, and answers.

It has no microphone? The Playground shows your own device now, in place of the simulated one. Press **Talk** there, or
[talk from your app](app.md).

What you change in the chat from now on reaches it by itself. Write "Speak a bit slower", and it does: no new upload.

## Next steps

- [Functions](can.md "hand"): Numbers, choices, answers, and what asks for a yes first.
- [Voice and face](face.md "mic"): A button, a small chip, a screen with eyes.
- [Stop and safety](stop.md "octagon-x"): What happens when the Wi-Fi is gone, and what you must write for it.
- [Your app](app.md "smartphone"): What the people get who buy your device.
- [Troubleshooting](problems.md "circle-help"): The code didn't work? It answers, and does nothing?
