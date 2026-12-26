# Examples

Whole programs to start from. Most need no hardware: they print what a motor would do, and you talk to them in the Studio.

## Thermostat

A rule that stays on the device: "Under 18 degrees, heat to 20." It works with the Wi-Fi off, too.

[thermostat.py](../examples/thermostat.py)

## Toy

A soft toy that wakes you with a sentence in Spanish, and whose nose goes red when somebody hugs it.

[toy.py](../examples/toy.py)

## Coffee machine

It asks who is there, remembers how you like your coffee, and brews only what it has.

[coffee.ts](../examples/coffee.ts)

## Kitchen screen

It shows recipes and pictures on a page of its own, and suggests three dinners every Friday.

[olive.ts](../examples/olive.ts)

## Gym robot

It has [on-device detection](senses.md): it sees your squats and counts them, also with the Wi-Fi off. It needs a camera.

[coach.py](../examples/coach.py)

## Reachy Mini

A robot that somebody else made, or its own simulator. Forty lines give it a voice and games.

[reachy.py](../examples/reachy.py)

## Arduino

Sketches for an ESP32: a lamp, a toy, a robot on two wheels, a plant, a kitchen scale, a camera at the door. `Talk` has [a
voice of its own](face.md), and `Face` a face too, on the screen of an M5Stack: the one you design in the Playground.

[Lamp.ino](../examples/arduino/Lamp/Lamp.ino)

[Toy.ino](../examples/arduino/Toy/Toy.ino)

[Robot.ino](../examples/arduino/Robot/Robot.ino)

[Plant.ino](../examples/arduino/Plant/Plant.ino)

[Scale.ino](../examples/arduino/Scale/Scale.ino)

[Camera.ino](../examples/arduino/Camera/Camera.ino)

[Talk.ino](../examples/arduino/Talk/Talk.ino)

[Face.ino](../examples/arduino/Face/Face.ino)

## Your own app

A device, a server and a page: the three parts of an [app for your users](app.md). Start the server, and open its page.

[robot.mjs](../examples/your-app/robot.mjs)

[server.mjs](../examples/your-app/server.mjs)

[index.html](../examples/your-app/index.html)

[package.json](../examples/your-app/package.json)

## A game on a TV

A TV and its phones in a window on your computer. [How games on a TV work](tv.md).

[server.mjs](../examples/tv/server.mjs)

[tv.html](../examples/tv/tv.html)

[phone.html](../examples/tv/phone.html)

[package.json](../examples/tv/package.json)
