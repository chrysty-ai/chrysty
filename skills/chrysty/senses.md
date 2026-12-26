# On-device detection

"Count my squats out loud." "When the baby cries, tell me." The device notices such things **by itself**: its camera and its
microphone are read on the device, no picture and no sound leaves it for this, it costs nothing each time, and it goes on
with the Wi-Fi off.

In Python (3.9 or newer), on a computer that runs a system: a Raspberry Pi 5, an NVIDIA Jetson, a mini PC, a laptop. Not
on an ESP32 or an Arduino, and not in the other languages yet.

`robot.sees()`, `robot.hears()` and `robot.speaks()` are all that it needs. To set more (`called`, `voice`, `offline`: "Its
parts"), one line takes the place of those three:

```python
# Before robot.start(), and only what it really has.
robot.senses(camera=0, microphone=True, speaker=True)
```

Once, on the device's own computer:

```bash
pip install "chrysty[senses]>=1"
chrysty senses                 # gets the models, about 220 MB
```

`chrysty senses` tries what the board has (its processor, its graphics chip, its AI chip), prints how quick each sense is,
says in plain words why a chip isn't used, and keeps the quickest way. A Linux without a desktop lacks a few parts of its
system for this: `sudo apt install libportaudio2 libegl1 libgles2 libgl1 libglib2.0-0`.

## What it notices is never in the code

Write no counting, no angles and no limits. The builder writes the wish to the chat of the Studio, and so can whoever has
the product:

| Someone writes | What happens then |
| --- | --- |
| "Count my squats out loud, and at ten say well done" | It counts each one, and says so |
| "When I fall asleep on the sofa, turn the light off" | Its eyes see it, and it calls your `light` |
| "When someone shows a thumb up, take their order" | An agent begins |
| "When the baby cries, tell me" | A message comes |
| "When someone says 'lights off', turn them off" | It hears the words, and calls your `light` |

It sees a body, hands, a face, and 80 sorts of things (a person, a dog, a cup). It hears 527 sounds and any English words.
Its rules, its agents and the games people make can all wait for what it notices. The same camera answers "what is wrong
with this plant?".

What it counts is something it reads from then on, with a name of its own: the Studio shows it. Write no `robot.reads` for
it. Your code needs the number too? `senses.value("squats")`.

## Its parts

| | |
| --- | --- |
| `camera` | Its number (`0`), `"pi"` for a Raspberry Pi's own, an address (`"rtsp://…"`), or a function of yours that returns the newest picture (the bytes of a JPEG or a PNG, or as OpenCV has it): for a camera that your code uses already |
| `microphone` | `True` for the computer's own, a name or a number of another one, or `fn(samples)`: returns that many samples, 16 bits, 16,000 a second |
| `speaker` | The same, or `play(samples, rate)`, 16 bits |
| `voice` | Which of its ten voices, 0 to 9. It speaks 31 languages |
| `called` | What it answers to. `True`: its name in the Studio. Your own words: `"hey jarvis"`, or a list. `False`: only a button of yours begins a talk |
| `offline` | `True`: it goes on talking when the internet is gone |

**To try it with nobody in front of it**, a film and a sound file take their place, each at its own pace, and what it says
goes to a file. So no camera, no microphone and no loudspeaker of this computer is opened:

```python
robot.senses(camera="squats.mp4", microphone="hello.wav", speaker="said.wav")
```

What comes back is for your own code, when it needs it:

```python
senses = robot.senses(camera=0, microphone=True, speaker=True)

senses.want("body")          # look for it, also when nothing is to be noticed
senses.value("body.knee")    # the knee's angle now; None while nobody is seen
senses.say("Hello")          # in its own voice
senses.talk()                # someone pressed the button of the robot
```

Every name is in `signals.json`, in the folder of the installed kit.

## People talk with it by its own microphone

Someone says its name ("Hey Chrysty" while it has none). Rising notes: it listens. "Turn the light blue." It answers through its own loudspeaker, and can be
interrupted. It ends when they say goodbye, or after 20 quiet seconds: falling notes. A name of two syllables or more is
heard best.

## With no internet

What it notices, what it says then, and its rules go on anyway. With `offline=True` it also goes on **talking**, with a
small AI on the product: install [Ollama](https://ollama.com), then `ollama pull qwen3:1.7b` (another model: write its name
in place of `True`). The board needs about 8 GB of memory. A product [that children use](children.md) doesn't.

It answers, tells what it reads, and does what is safe: what doesn't move and needs no yes. "Open the front door" waits: it
says that it can't until the internet is back.

## Any board

| The board | Install |
| --- | --- |
| A Raspberry Pi 5, a laptop, a mini PC, a Mac | `"chrysty[senses]>=1"` |
| NVIDIA: a Jetson with JetPack 7, a PC with a graphics card | `"chrysty[senses-nvidia]>=1"` |
| Windows, with any graphics card | `"chrysty[senses-directml]>=1"` |
| Intel | `"chrysty[senses-intel]>=1"` |
| Qualcomm | `"chrysty[senses-qualcomm]>=1"` |

One of them, never two: they take each other's place. Leave `>=1` there: without it pip may take a kit from before `Product`. An older NVIDIA driver (CUDA 12) needs one line more:
`pip install "onnxruntime-gpu[cuda,cudnn]==1.26.*"`.

Measured by `chrysty senses` on the processor of a laptop (AMD Ryzen 5 5600H): a body 32 looks a second, a face 56, hands
13, things 20; a second of its own voice made in half a second; and with no internet, an answer after 2.7 seconds. Not
measured yet on a Raspberry Pi or a Jetson: run it there, and it says.

## What it can't notice

It says so when someone asks for it:

- **Who somebody is.** It sees a person, never which one.
- **What somebody feels, or their health.** A smile is a smile, not happiness; closed eyes for a while, not a diagnosis.
  Never sell it as something that watches over a person's life.
- **How a thing is**: whether a door is open or a glass is full. For that, an agent can look through its camera and ask an
  AI, every few minutes: "Every ten minutes, look whether the door is open."

## In a product that people buy

- **Its camera is asked about once.** The first time something needs it, its owner reads the question in the maker's app:
  "May I use my camera to count your squats?" Until their yes it stays closed. They can take the yes back.
- **No download on the first day**: run `chrysty senses` on one product, then put a copy of its folder `~/.chrysty/models`
  in each of them (`CHRYSTY_MODELS` names another place).
- **Who made the models**, and what their licences ask of a product that is sold: `chrysty senses --licences`.
