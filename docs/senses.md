# On-device detection

"Count my squats out loud." "When the baby cries, tell me." Your device notices such things by itself: no picture and no sound leaves it, it costs nothing, and it works with the Wi-Fi off.

Try it in [the simulator](environments.md) first, with no camera: press **Show me** on its card, or write "Show me ten
squats", and see what your project does then.

On your device it needs the lines for its [camera](sees.md) and its [microphone](face.md), which the program from **Code** has already:

```python
robot.sees()
robot.hears()
robot.speaks()
```

> [!NOTE]
> This part is in Python (3.9 or newer), on a computer: a Raspberry Pi 5, an NVIDIA Jetson, a mini PC, a laptop. Not on an
> ESP32 or an Arduino, and not in the other languages yet.

## 1. Install it on your board

Once, on the device's own computer:

**Any board**

```bash
pip install "chrysty[senses] @ https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl"
```

**NVIDIA**

```bash
pip install "chrysty[senses-nvidia] @ https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl"
```

**Windows graphics**

```bash
pip install "chrysty[senses-directml] @ https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl"
```

**Intel**

```bash
pip install "chrysty[senses-intel] @ https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl"
```

**Qualcomm**

```bash
pip install "chrysty[senses-qualcomm] @ https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl"
```

One of them, never two.

## 2. Let it find the quickest way

```bash
chrysty senses
```

It gets the models (about 220 MB), tries what your board has (its processor, its graphics chip, its AI chip), prints how
quick each sense is, and keeps the quickest way.

## 3. Write what it should notice

In the Playground, never in the code. So can whoever has your device, in your app:

| Somebody writes | What happens then |
| --- | --- |
| "Count my squats out loud, and at ten say well done" | It counts each one, and says so |
| "When I fall asleep on the sofa, turn the light off" | Its eyes see it, and it calls your `light` |
| "When someone shows a thumb up, take their order" | An agent begins |
| "When the baby cries, tell me" | A message comes |
| "When someone says 'lights off', turn them off" | It hears the words, and calls your `light` |

It sees a body, hands, a face, and 80 sorts of things, like a dog or a cup. It hears 527 sounds and any English words.

## Say its name

With a microphone and a loudspeaker, nobody needs a phone or a button. Somebody says its name, and it listens. It answers
through its own loudspeaker, and can be interrupted. It ends when they say goodbye, or after 20 quiet seconds.

A name with two syllables or more is heard best. It has no name yet? Say "Hey Chrysty". Or
[give it other words](#more-control).

## With no internet

What it notices and its rules go on anyway. With [`offline=True`](#more-control) it also goes on **talking**, with a small
AI on the device itself. Install [Ollama](https://ollama.com), then:

```bash
ollama pull qwen3:1.7b
```

The board needs about 8 GB of memory. It answers, tells what it reads, and does what is safe. "Open the front door" waits
until the internet is back, and it says so. A device [for children](children.md) doesn't talk without the internet.

## More control

One line in the place of those three sets everything:

```python
# Before robot.start(), and only what it really has.
robot.senses(camera=0, microphone=True, speaker=True, called="hey jarvis")
```

| | |
| --- | --- |
| `camera` | Its number (`0`), `"pi"` for a Raspberry Pi's own, an address (`"rtsp://…"`), or a function of yours that returns the newest picture: a JPEG, a PNG, or as OpenCV has it |
| `microphone` | `True` for the computer's own, a name or a number of another one, or a function that returns the samples |
| `speaker` | The same, or a function that plays the samples |
| `voice` | Which of its ten voices, 0 to 9. It speaks 31 languages |
| `called` | What it answers to. `True`: its name in the Studio. `False`: only a button of yours begins a talk |
| `offline` | `True`: it goes on talking when the internet is gone |

To try it with nobody in front of it, a film and a sound file take their place, and what it says goes to a file:

```python
robot.senses(camera="squats.mp4", microphone="hello.wav", speaker="said.wav")
```

Your own code can use them, too:

```python
senses = robot.senses(camera=0, microphone=True, speaker=True)

senses.value("body.knee")  # the knee's angle now
senses.say("Hello")        # in its own voice
senses.talk()              # somebody pressed the button of your robot
```

## How quick it is

On the processor of a laptop (AMD Ryzen 5 5600H): a body 32 looks a second, a face 56, hands 13, things 20. With no
internet, an answer after 2.7 seconds. We have not measured a Raspberry Pi or a Jetson yet: run `chrysty senses` there,
and it says.

## What it can't notice

It says so when somebody asks for it:

- **Who somebody is.** It sees a person, never which one.
- **What somebody feels, or their health.** A smile is a smile, not happiness. Never sell it as something that watches
  over a person's life.
- **How a thing is**: whether a glass is full. For that, an agent can take a photo now and then, and ask an AI.

## In a device that people buy

- **Its camera is asked about once.** "May I use my camera to count your squats?" Until their yes it stays closed.
- **No download on the first day**: run `chrysty senses` on one device, then copy its folder `~/.chrysty/models` to each
  of them.
- **The models have makers.** [Who they are, and what their licences ask](licences.md).
