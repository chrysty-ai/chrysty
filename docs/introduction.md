# Introduction

Chrysty Intelligence gives robots and devices a voice, eyes and a mind. You describe what yours should do in a chat, try it in a simulator, and run it on your own hardware.

![The Playground. On the left a chat, on the right a robot in a simulated home, and below it each function that it called.](images/playground.webp)

You built a robot, and it drives. With Chrysty, somebody says "Come and help me cook", and it drives to the kitchen.
Nobody wrote a command for that sentence. A model understood it, and called your own function:

**robot.py**

```python
from chrysty import Product

robot = Product("A home robot with wheels")

@robot.can("Drive to a room: kitchen, living room or bedroom")
def drive(room):
    wheels.go_to(room)  # your own code

robot.hears()   # its microphone
robot.speaks()  # its loudspeaker
robot.start()
```

## How it goes

1. **Build** in the [Playground](playground.md). Write what you want: a voice, a rule, an agent, a new skill.
2. **Try it** in an [environment](environments.md): a home, a street, a desk, or a device that you describe.
3. **Take the code.** The Code tab has the program of your project, with everything that you built.
4. **Connect** [your device](quickstart.md#5-start-it). The same project runs on it from then on.

## Start here

- [Quickstart](quickstart.md "rocket"): From a new project to your own device that answers.
- [Coding agents](coding-agents.md "terminal"): Claude Code, Codex or Cursor adds it to your code.
- [How it works](how-it-works.md "list-checks"): The chat, the code and the device: what is where.
- [Your app](app.md "smartphone"): Endpoints for your own app and server.

## Choose your language

- [Python](../skills/chrysty/python.md "logo:python")
- [TypeScript](../skills/chrysty/typescript.md "logo:typescript")
- [C++](../skills/chrysty/cpp.md "logo:cplusplus")
- [C](../skills/chrysty/c.md "logo:c")
- [Arduino](../skills/chrysty/arduino.md "logo:arduino")

It runs where your program runs: any computer inside your device, or a small chip. See [hardware](boards.md).

## What people build

| Device | Somebody says | What happens |
| --- | --- | --- |
| A home robot | "Come and help me cook" | It drives to the kitchen |
| A delivery robot | "Bring this to the pharmacy" | It drives there, and waits at the red light |
| A toy | "Teach me ten words of Spanish" | A short lesson, with a small game at the end |
| A thermostat | "Under 18 degrees, heat to 20" | A rule. It works with the Wi-Fi off, too |
| A gym robot | "Count my squats out loud" | It sees them, and counts |
| A coffee machine | "A big latte, please" | Your `make("latte", "large")` runs |

## What you get

- **Conversation.** People interrupt it, change their mind, change the language. It follows.
- **Any model.** Hundreds of them, each with its name and its price. You choose, or let the chat choose.
- **Automations.** Rules, agents and games, each one from a sentence.
- **On-device detection.** It notices a fall, a baby that cries or a squat by itself, with no internet.
- **Stop.** What moves stops when somebody says so, or when the connection is lost.
- **Your name on it.** Your device, your app, your price. Nobody sees ours.

You pay only for the AI that your devices use: [pricing](https://intelligence.chrysty.dev/docs/price). The kit on your
device is open source, under the [MIT licence](licences.md).
