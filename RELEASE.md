# What changed in each version

One number for every kit: Python, TypeScript, C, C++ and Arduino. A change in one of them is a new version of all.

## 1.0.2

### Python

- `chrysty pins`, where a program times a light itself (a Raspberry Pi without the package `lgpio`, a Jetson's pin without PWM):
  on a busy computer the light stays as bright as you said. Before, one at 40 % could go dark, or all the way on. A servo's
  pulse is never cut short any more.

### TypeScript, C, C++ and Arduino

- The same as 1.0.1, with the new number.

## 1.0.1

### In every language

- A rule on something that your code tells starts each time, no longer once in five seconds: a lamp answers each press of its
  button. It doesn't start while its last time still waits or goes on. Rules on what your code reads are as before.

### Python

- `chrysty pins`: the lights, motors, sensors, buttons and screens on the pins of a Raspberry Pi or a Jetson, with no code.
  You say in the Studio what is wired to which pin, and it follows when you change it. `chrysty pins --pretend` tries it on any
  computer, with nothing wired. `chrysty doctor` says what the pins need.

## 1.0.0

The first version for everybody. A few lines connect what you built, and people talk to it.

### In every language

- `Product`, with `can`, `reads`, `sees`, `tells` and `on_stop`. The first start takes a code from the Studio. From then on
  the program connects by itself, and nobody copies a key.
- `hears`, `speaks` and `face`: people talk with it where it stands, and its screen shows how it feels. With nothing in the
  brackets they take the microphone and the loudspeaker of its computer, and `sees` its camera. For any other hardware give
  them functions of yours: the sound is 16 bits, 16,000 samples a second, one channel. `talk` is its button.
- One of a few values ("espresso, latte or hot water"): your function never gets another one.
- What moves stops two seconds after the connection is lost, or at once when somebody says stop.
- The rules you write in the Studio stay on the product, and work with no internet: "under 18 degrees, heat to 20".
- For products that people buy: with a device key each one gets a key of its own, and a code for its owner
  (`on_unclaimed`). `reset` is its reset button.

### Python

- `senses`: eyes, ears and a voice on the product itself, with no internet. Bodies, hands, faces, 80 things, 527 sounds and
  any English words. People say its name, and it listens. With `offline=True` it goes on talking when the internet is gone; a product for children doesn't. `chrysty senses` finds the quickest way on
  your board.
- `chrysty.server`, for the server of your own app. `example` makes a signed event like ours, to try your webhook on your own
  computer.
- `Device`, `chrysty start` and the bridges connect to the chrysty app as in 0.1.2, and your program stays as it is. Three
  things are better: a command with `beside=True` runs beside the others, a photo of more than 70 KB arrives on a slow
  connection too, and what begins to move after a quiet moment is no longer stopped too early.

### TypeScript and JavaScript

- The first version. `chrysty` is for your product, `chrysty/app` for your own app, `chrysty/server` for its server.
- Your page can be a TV: the games open there, and phones are the buttons. `chrysty/qr` draws the code to join.
- A page without a bundler takes the kit from us: `https://intelligence.chrysty.dev/kit/app.js`.
- `example` makes a signed event like ours, to try your webhook on your own computer.

### C, C++ and Arduino

- The first version for computers (Linux, Mac, Windows) and for small chips (ESP32): two files, `Chrysty.h` and
  `chrysty.c`.
- The Arduino library takes the place of 0.1.1: `chrysty::Product` instead of `ChrystyDevice`, no other library to install,
  and rules that go on without the internet.

## Before

`chrysty` 0.1 for Python and for Arduino connected a device to the [Chrysty Chat](https://chrysty.dev) app. That still
works: `Device` is part of the new Python kit.
