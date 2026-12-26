---
name: chrysty
description: Adds Chrysty to the code of a robot, a toy, a machine or any device, so that it hears, speaks, sees and acts when people talk to it; and to the app its maker gives to the people who buy it. Use it when someone says "add Chrysty to my robot", wants to talk to something they built, writes an app for the owners of such a product, or has code that uses chrysty. Also when a product with a camera or a microphone must count, recognise or hear something by itself, with no internet.
---

# Chrysty: talk to what you built

Someone built a robot, a toy, a coffee machine, and it works. Chrysty gives it a voice and a mind. You add a few lines
that say what it **can** do and what it **reads**, and which parts it has: a microphone, a loudspeaker, a camera, a face.
The rest of the code stays theirs. Its name, its voice, its models and how it talks are not in the code: the builder writes
them to the chat of the Studio.

| They ask for | You read |
| --- | --- |
| Their device talks, listens, does and knows things | This page, then the one of its language |
| An app, a page or a server for the people who buy it; games on a TV; a message on their phone | [Your own app](app.md) |
| Anything that children use | [Children](children.md), then the page of what you write |
| It counts, recognises or hears something by itself | [On-device detection](senses.md) |

## What you do

1. **Read their code.** Where does the program start? Which functions make the device do something? What does it
   measure? What stops it?
   Did they build a project in the Studio already? With the `chrysty` MCP, the tool `code` gives its whole program in their
   language: each function that the simulator has, with a place for theirs. Begin with it.
2. **Install the kit and write the lines**, where the program starts. Their language has its own page:
   [Python](python.md), [TypeScript and JavaScript](typescript.md), [C++](cpp.md), [C](c.md), [a sketch](arduino.md)
   for a small chip.
   - `can`: one for each thing a person would ask it for, out loud: "go to the kitchen", "make me a latte". It calls the
     function they already have.
   - `reads`: one for each thing a person would want to know: "how much battery is left?"
   - `sees`: when it has a camera: the function that takes one photo. Chrysty asks for one only when a question needs it
     ("what is wrong with this plant?"), and only that photo leaves the device. When their own loop uses the camera
     already, give its newest picture: a camera is rarely opened twice.
   - `hears` and `speaks`: when it has a microphone and a loudspeaker. People then talk with it where it stands. Without the
     two they talk with it on the builder's page or app. On a computer the two lines are enough. On other hardware give each
     a function, as you do for the camera: [its own microphone and loudspeaker](#its-own-microphone-and-loudspeaker).
   - `face`: when it has a screen, or a light. The kit draws the face that the builder designs in the Studio: `face()` on the
     screen of a computer, or with the size of its screen and a function that puts the picture there. For lights the
     function gets what it does now (`listening`, `speaking`…) and how it feels (`happy`, `sad`…).
   - `on_stop`: always, when something moves, turns or heats. It calls what already stops it.
   - `tells`: what it says by itself while someone talks with it: "I'm stuck". Not what a function already answers. Send
     it once, when it happens: a check in a loop sends it when the answer changes, not at every turn. What happens before
     it is connected waits, and is told then. To say it out loud when nobody talks with it, the project needs an agent for
     it: the MCP's `agent`, or one sentence in the Studio's chat.
3. **Start it**, unless starting their program makes the device move: then the builder starts it. The first start needs
   [a code from the Studio](#its-code-and-where-it-runs). It prints `connected as …`. With `hears()` in it a microphone opens
   too: ask the builder first, or start it with `CHRYSTY_MICROPHONE=off CHRYSTY_SPEAKER=off`. A small chip gets its program
   through its USB cable: [the page about sketches](arduino.md), "Upload it".
4. **Check the words.** With the `chrysty` MCP: `show` says what the Studio sees, and `try_it` plays what a person would
   say. It shows which of your functions is called, and with what: "Go to the kitchen" must reach your `drive` with
   `room: kitchen`. Your code doesn't run for it, nothing real moves, and its camera stays closed. Several sentences are
   one talk: "Let him in", then "Yes", plays the question and its yes.
   Their program can't start yet (a chip, or it would move)? Give `try_it` the lines you wrote, in `lines`: then it plays
   with those.
   Without the MCP the builder does it, in the chat of the Studio: "What happens when I say: go to the kitchen?"
5. **Tell the builder**, in two or three short sentences: what it can do now, and a first thing to say to it. It says
   `connected as Your product`? Then it has no name yet: "Call it Nora", in the chat of the Studio, gives it one.

## Write it well

Your sentences are all that Chrysty reads to choose what to do. It never sees the code.

| You write | A person says | It does |
| --- | --- | --- |
| "Drive to a room: kitchen, living room or bedroom" | "Come and help me cook" | `drive(room="kitchen")`: the sentence names the values |
| "Make a coffee: espresso or latte, small or large" | "A big latte, please" | `make(drink="latte", size="large")` |
| "Set the warmth, from 5 to 28 degrees", and it `reads` the warmth | "A bit warmer" | `warmth(degrees=21.5)`: the sentence says the limits, and the reading where it is now |
| "Open the front door", risky | "Let him in" | It asks "Shall I open the front door?" and waits for the yes |
| An error, "the beans are empty" | "An espresso" | It says so, in its own voice and in the person's language |

- **A wish, not a motor**: `drive(room)`, never `set_left_wheel(speed)`. Five to fifteen are enough for most products.
- **Names**: small letters, digits and `_`, starting with a letter.
- **One of a few** (a drink, a mode, a room): give the exact words their code knows, as the language's page shows. They
  may have spaces ("red cube"). "Hot water" then reaches it as `hot_water`, and nothing else ever does.
- **Risky**: yes for what can hurt, break, cost money, open something or never be undone. No for what needs no question
  (a light, a dance). You don't say? Then Chrysty reads the sentence and decides, and it asks first until then.
- **What the function returns** is told to the person: a few words, or nothing. When it doesn't work, give an error in
  plain words.
- **Moves**: yes for what must not go on alone: wheels, an arm, a pump, a heater, a vacuum. When the connection is lost,
  it is stopped. No for what may stay on: a light, a song. You don't say? Then it is yes.
- **Time**: 30 seconds each, then it is stopped, as when someone says stop. A long one gets more, 600 at most. Longer
  still (a washing programme, a print): the function starts it and comes back at once, a `reads` says how far it is, and
  a `tells` that it is done.
- **Stop**: it calls `on_stop`, and a function that works in a loop looks at `stopping` in it, and ends. One that calls
  several of theirs, one after the other, looks between them: the stop ended the first, and the next would begin.
- **Beside their code**: what it can do runs one after the other on a thread of its own, what it reads and what it sees
  beside it, and their own loop goes on (a ROS 2 node, a server). A serial port, a camera or a cable that they share
  needs a lock.

## Its own microphone and loudspeaker

Look for what the device has, in their code and in the page of their board, and write only that.

- **A computer** (a Raspberry Pi, a Jetson, a PC): `hears()` and `speaks()` with nothing in the brackets, and `sees()` for a
  camera that their code doesn't use already.
- **Anything else** (a sound chip on wires, a board with its own library): two short functions of yours, one that gives the
  sound of the microphone and one that plays. In every language the sound is the same: 16 bits, 16,000 samples a second, one
  channel. The library of the board knows its parts: call that, and invent no pins.
- **How a talk begins**: in Python with `chrysty[senses]` somebody says its name. Everywhere, `talk()` begins one: put it
  behind a button, a touch on its screen, or a wake word that they have already. It is one button for all: while it speaks it
  stops and listens, while it listens the talk is over.
- **Its own voice** would come back through its microphone, so it doesn't listen while it speaks. A board or a speakerphone
  that takes it out by itself? Say so (`interrupt`), and people can speak over it.
- **To try it** with nobody there: `CHRYSTY_MICROPHONE`, `CHRYSTY_SPEAKER`, `CHRYSTY_CAMERA` and `CHRYSTY_SCREEN` are a file
  (`hello.wav`, `said.wav`, `photo.jpg`, `face.png`), another one's name, or `off`. Look at `face.png`: that is what its
  screen shows. Never open a microphone, a camera or a loudspeaker of the builder without asking.

## A picture on its screen, music on its loudspeaker

A picture, a film or music that somebody asked for reaches the device by itself, when the code has a function for it.
Its name says which: `show`, `play_video` or `play`. The first argument is the address of the file:

```python
@robot.can("Show a picture on the screen")
def show(picture):
    screen.load(picture)  # "https://…/fox.png"
```

"Draw a fox that reads a book": the project's model makes the picture, and `show` gets it. Which model that is, the builder
chooses in the Studio. It is never in the code.

## What it does by itself

"Under 18 degrees, the heating goes to 20": the builder writes such a rule to the chat of the Studio, never in the code.
The device keeps it and follows it, with no internet too. A rule uses only what you wrote: something it `reads` or
`tells` starts it, something it `can` do is what runs. So give a `reads` for each measure a rule could look at.

- What is risky never runs by itself: nobody is there to say yes.
- What moves waits for the connection: without it, nobody could stop it.

## On-device detection

"Count my squats out loud", "when the baby cries, tell me": in Python on a Raspberry Pi 5, a Jetson or a computer, its
`sees()` and its `hears()` are enough, with `pip install "chrysty[senses] @ https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl"`. It happens on the device itself, with no
internet. Never write such a thing in the code: the builder writes the wish to the chat. [That page](senses.md) has more.

## Their safety checks

What you add runs beside their code, so look at each of their checks again:

- **A check in their loop** ("closer than 20 cm: brake") is undone a moment later by a drive that goes on beside it. The
  drive must look too, or be ended by the check. Make it so, and tell the builder.
- **A loop that starts moving again** by itself after Stop (a patrol, back to the dock): leave it, and tell the builder.

## An app for the people who buy it

Only when the builder asks for it: their customers get the same in the builder's **own** app. They talk to it, write to
it, and make games and agents for it. [That page](app.md) has the kit for an app, the one for a server, and games on a TV
with phones as the buttons; [this one](endpoints.md) has every endpoint. The screens are the builder's: Chrysty brings none.

## When children use it

A toy, a reading friend, a night light: [that page](children.md) before anything else. One sentence to the chat of the
Studio protects all of them ("It is for children from 5"), and the grown-up of each one says yes first.

## Never

- Never invent something the product can't do. A function is missing? Leave it out, and say which one.
- Never take away or loosen a safety check of theirs. Chrysty is never the part that keeps people safe: when the
  connection is lost, what moves is stopped after two seconds, on top of their own checks.
- Never write a key, a name or a voice in the project. A code only in a sketch: a chip has no other place for it.
- Never move the real device to test your work. `try_it` is enough; the first real try is the builder's.

## Its code, and where it runs

The first start of a program needs a code from the Studio. You can't make one up, and `YOUR-CODE` on these pages is none.

- **With the `chrysty` MCP**: its tool `guide` gives you a real one for this program, each time you call it.
- **Without it**: write your lines first, then ask the builder for one. It is in the Studio, under "Connect a device", "By hand".

The program finds it in `CHRYSTY_CODE`, or asks for it in the terminal: `CHRYSTY_CODE=YOUR-CODE python robot.py`. It works
once, within ten minutes. Then the program has its key, in the folder of whoever started it, and starts as always. Another
code connects it anew.

- **On a computer, also the robot's own** (a Raspberry Pi…): install the kit there, and start it there.
- **On a small chip** (an ESP32): in the sketch itself, [as this page shows](arduino.md).
- **On another board** (an Uno, a Pico): a small Python program on the computer it is plugged into has the `can` and the
  `reads`, and speaks to its serial port: [the Python page](python.md), "A board".
- **In another language** (Rust, Go, Swift, Java…): call [the two C files](c.md) when it can, or write a small Python program
  beside theirs.
