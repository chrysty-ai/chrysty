# Chrysty Intelligence 🤖

**Chrysty Intelligence is an open-source kit that gives powerful AI to the robot or device you already built.**

[![The Playground: a chat on the left, a robot in a simulated home on the right](docs/images/playground.webp)](https://intelligence.chrysty.dev/#film)

▶️ [**Watch the film**](https://intelligence.chrysty.dev/#film), a minute and a half: a few lines of code, one chat, and people talk to it.

You have a robot, a toy or a coffee machine, and it works. Write what it can do, what it reads and what it sees. Then
people talk to it, and it acts.

| You write | Someone says | It does |
| --- | --- | --- |
| "Drive to a room: kitchen, living room or bedroom" | "Come and help me cook" | It drives to the kitchen |
| "Battery left, in %" | "Do you need to charge?" | It looks, and answers |
| "Open the front door", risky | "Let him in" | It asks first: "Shall I open the front door?" |
| One line for its camera | "What is wrong with this plant?" | It takes a photo, and answers |
| The same line, and one for its microphone | "Count my squats out loud" | It counts them, with no internet too |

### ⚡️ Add it to your device

```python
from chrysty import Product

robot = Product("A home robot with wheels")

@robot.can("Drive to a room: kitchen, living room or bedroom")
def drive(room):
    wheels.go_to(room)      # your own code

@robot.reads("Battery left, in %")
def battery():
    return power.level()    # your own code

robot.hears()               # its microphone
robot.speaks()              # its loudspeaker

robot.start()
```

People talk with it where it stands, with no phone. Another microphone, a small chip, a screen with eyes? Give each a function
of yours: [voice and face](docs/face.md).

Its first start asks for a code: [the Studio](https://intelligence.chrysty.dev/studio) shows it, under **Connect a device**.
Then write the rest to its chat: *"Call it Nora, with a calm voice."* *"It can make pictures."* *"Under 18 degrees, heat to
20."* You see which model does it and what it costs, you can choose another, and your device has it at once.

**An ESP32 needs no code.** Under **Connect a device**, plug it in and click **Install**. Then say what is wired to it:
*"The lamp is on pin 5."* 👉 [**How**](docs/boards.md#a-small-chip)

👉 [**Quickstart**](docs/quickstart.md) · [the Playground](docs/playground.md) · [how it works](docs/how-it-works.md)

**Choose your language:**

| 🐍 Python | 🟦 TypeScript | ⚙️ C++ | 🔩 C | 🔌 Arduino |
| :---: | :---: | :---: | :---: | :---: |
| 👉 [**Go to Python**](skills/chrysty/python.md) | 👉 [**Go to TypeScript**](skills/chrysty/typescript.md) | 👉 [**Go to C++**](skills/chrysty/cpp.md) | 👉 [**Go to C**](skills/chrysty/c.md) | 👉 [**Go to a small chip**](skills/chrysty/arduino.md) |

> ⚡ **Pro tip:** no hardware yet? Every project starts in a simulator: a home, a street, a desk, or a device that you
> describe. Its **Code** tab has the program for your own device, in each language, and it changes as you build. You can
> also run [the thermostat](examples/thermostat.py), [the toy](examples/toy.py), [the coffee machine](examples/coffee.ts)
> or [the kitchen screen](examples/olive.ts): they print what a motor would do. Or give a game to
> [Reachy Mini](examples/reachy.py), a robot that somebody else made: it has a simulator of its own.

### 👀 On-device detection

```python
robot.sees()                # its camera
```

With that and its microphone, write to the chat: *"When the baby cries, tell me."* *"When I fall asleep, turn the light off."* Your device looks
and listens by itself: no picture and no sound leaves it for this, and it goes on with the Wi-Fi off. Say its name, and it
answers. On a Raspberry Pi 5, a Jetson, or any computer: `chrysty senses` finds the quickest way on yours.
👉 [**Go to on-device detection**](skills/chrysty/senses.md)

### 📱 Your own app

The people who use your device can do the same with theirs, in **your own app**: talk to it, write to it, make games and
agents for it. You design the app, Chrysty gives you the endpoints and a kit for them. What a person makes is private: it
works on all of their own devices, and only you decide whether people may share it with others who have the same device.
👉 [**Go to your own app**](skills/chrysty/app.md) · [a small one that works](examples/your-app)

**With a screen, or a TV:** *"Make a quiz about space for the four of us."* A minute later it is on the TV, and your phones
are the buttons. 👉 [**Go to the TV**](examples/tv)

**For children:** write *"It is for children from 5"* to the chat. Then only AI models that may talk with children do, only
the grown-up sets things up, and nothing that a child says is kept. 👉 [**What changes then**](skills/chrysty/children.md)

### 🤖 AI-assisted development

Do you use Claude Code, Codex or Cursor? The Studio has the line that connects yours, under **Connect a device**. Then
say, in the folder of your device's code:

> *Connect my device to Chrysty.*

The agent reads [the guide](skills/chrysty/SKILL.md), takes what you built in the Playground, writes the lines around your
own functions and tries them. It builds with you. It can never move your device.

### 🛠 Hardware overview

- **Any computer inside your device** (a Raspberry Pi, a Jetson, a mini PC, a laptop): in Python, TypeScript, C++ or C.
  On-device detection: in Python.
- **A small chip (ESP32):** [through its USB cable](docs/boards.md#a-small-chip), with no code. Or in
  [a sketch](skills/chrysty/arduino.md), with Arduino or PlatformIO. It can have a voice and a face of its own, too.
- **Another board (an Uno, a Pico):** plugged into a computer, with [a small Python program](skills/chrysty/python.md#a-board).

### 🔒 Safe by design

- Someone presses Stop, or the connection is lost: what moves is stopped, at the latest two seconds later.
- What can hurt, break or open something is asked first, out loud.
- It takes a photo only when a question needs one, and only that photo leaves your device. What it detects by itself is
  worked out on the device. It never says who somebody is.
- Whoever uses your device is asked once before its camera is used, and can take that yes back.
- It never sends, deletes, buys or shares anything of somebody without their yes.
- Your device's own limits stay in charge. Chrysty comes on top of them.
- A key is never in your project: it is kept in your own folder, `~/.chrysty`.

### 📂 The folders

```text
docs/                the pages of intelligence.chrysty.dev/docs: begin with quickstart.md
examples/            a home robot in each language, a thermostat, a toy, a coffee machine, a kitchen screen, a gym robot that
                     counts, Reachy Mini, an app of your own, a TV and its phones, and eight sketches for a small chip
python/              the Python kit
skills/              the guide, for you, Claude and Codex
src/                 the C and C++ kit, for computers and small chips
test/                the tests of C and C++
typescript/          the TypeScript kit
AGENTS.md            what an AI agent reads first
CMakeLists.txt       what a C or C++ project needs
library.properties   what Arduino needs
RELEASE.md           what changed in each version
```

### License

MIT. You can use the kit in a product that you sell. On-device detection uses open-source models of others:
[who made them, and what they ask](docs/licences.md).
