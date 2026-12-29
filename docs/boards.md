# Hardware

Chrysty runs where your program runs: on a computer inside the device, on a small chip, or on a computer that a board is plugged into.

| Your device has | Use | [Its own voice](face.md) | [On-device detection](senses.md) |
| --- | --- | --- | --- |
| A Raspberry Pi, a Jetson, a mini PC, a laptop | [Python](../skills/chrysty/python.md), [TypeScript](../skills/chrysty/typescript.md), [C++](../skills/chrysty/cpp.md) or [C](../skills/chrysty/c.md) | Yes | Yes, in Python |
| An ESP32 or an ESP32-S3 | [Its USB cable](#a-small-chip): no program to write. Or a sketch of yours | Yes | No |
| Another small chip: S2, C3, C6 | [Arduino or PlatformIO](../skills/chrysty/arduino.md) | Yes | No |
| An Uno, a Pico, an STM32 | A small Python program on the computer it is plugged into | On that computer | On that computer |
| A TV from LG or Samsung, from 2020 on | [A page of yours](tv.md) | No | No |

It works on Linux, Mac and Windows. Your board isn't here? Give your coding agent the page of its maker: "Connect this board
to Chrysty."

## A Raspberry Pi or a Jetson

Plug in its microphone, its loudspeaker and its camera. Then press **Connect a device**, choose **A computer**, and paste the
one line that you see into its terminal:

```bash
curl -fsSL https://intelligence.chrysty.dev/v1/start/YOUR-LINE | sh
```

It makes a folder, installs the kit there, gets the program of your project, and starts it. It asks whether the program
should start by itself, each time the device is switched on. For Windows there is a line, too.

On a Raspberry Pi take the 64-bit system: the 32-bit one has no [on-device detection](senses.md).

**Lights, motors, sensors, buttons and screens on its pins need no code.** Put them on the table in **Design**, or write
"A Raspberry Pi 5 with a lamp and a button" to the chat. Then the same line starts Chrysty's ready-made program for them. When
you change the circuit, it follows. By hand, without that line:

```bash
pip install "chrysty>=1"
chrysty pins --code YOUR-CODE
```

`chrysty pins --pretend` tries it on any computer, with nothing wired.

Your own code goes into that program. Do you have one already? Install the kit beside it, and give the code from **By hand**
to its first start:

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install "chrysty[senses]>=1"
CHRYSTY_CODE=YOUR-CODE .venv/bin/python robot.py
```

From then on it starts as always: `.venv/bin/python robot.py`.

## A small chip

An ESP32 or an ESP32-S3 needs no program from you. Press **Connect a device**, in Chrome or Edge on a computer:

1. **Plug it in** with its USB cable, and press **Find my board**. Some cables only charge: take one that carries data.
2. **Install.** Chrysty goes onto it.
3. **Give it your Wi-Fi.** The password goes from the page to your board, and nowhere else. Most chips need a Wi-Fi of
   2.4 GHz.

It is connected now, and stands in the **Preview**. Then say in the chat what is wired to it. It works at once, with nothing
to upload:

| You write | What it does |
| --- | --- |
| "The lamp is on pin 5" | "Switch the lamp on" |
| "A servo on pin 18 opens the lid" | "Open the lid" |
| "A button on pin 4" | It tells when somebody presses it |
| "The button switches the lamp on, and off again" | Each press changes it over, with no internet too |
| "A round screen, GC9A01: SCK 12, MOSI 11, DC 9, CS 10" | [The face you design](face.md) is on it |
| "Microphone SCK 14, WS 15, SD 13. Amplifier BCLK 18, LRC 21, DIN 5" | You talk with it where it stands |

A board of M5Stack brings its screen, its microphone and its loudspeaker: they work by themselves.

**It moves to another Wi-Fi?** No cable needed. Hold its button for five seconds, and choose **Bluetooth** in the same window.

**The program itself learns more?** Then the Playground says that your board has an older one. Plug it in once more, and it has
the new one. What is wired to it stays as you said it.

### With a sketch of yours

Your own code, or a chip that has no ready-made program: a sketch does it. **By hand** leads you through it, and
[a coding agent](coding-agents.md) writes it for you.

1. **Plug it into your computer** with its USB cable.
2. **Get Arduino ready.** Under Tools, Board, Boards Manager: install "esp32" by Espressif Systems. Then add the Chrysty
   library.
3. **Write your Wi-Fi in the program.** A chip has no keyboard, so the name, the password and your code stand in the sketch.
   Most chips need a Wi-Fi of 2.4 GHz.
4. **Upload it.** Choose your board and its port, and press Upload. It stays at "Connecting"? Hold the button BOOT until it
   goes on.

**Lamp.ino**

```cpp
WiFi.begin("my wifi", "my password");
lamp.code("YOUR-CODE");  // from the Playground: Connect a device
lamp.start();            // it comes back at once, and loop() is yours
```

The code works once, within ten minutes. Then the chip has a key of its own, and keeps it, also when you upload a new sketch.
From now on the cable only gives it power.

About 100 KB of its memory stay with Chrysty while it is connected. For [a voice of its own](face.md#any-other-hardware) take
a board with PSRAM, which has room for it.

[Eight sketches to start from](examples.md#arduino): a lamp, a toy, a robot on two wheels, a plant, a kitchen scale, a camera
at the door, one that talks, one with a face.

## A board on a cable

An Uno or a Pico can't reach the internet alone. A few lines of Python on the computer it is plugged into speak for it:
[a board](../skills/chrysty/python.md#a-board).

## ROS 2

Start Chrysty beside your node. It has a thread of its own:

**Python**

```python
robot.start(wait=False)
rclpy.spin(node)
```

**C++**

```cpp
robot.startInBackground();
rclcpp::spin(node);
```

## Another language

Rust, Go, Swift, Java: most of them can call [the two C files](../skills/chrysty/c.md). Or let a small Python program run
beside yours. Or speak to the line yourself: [every message](protocol.md) is written down.

## No hardware yet

- [The simulator](environments.md) in the Studio: a home, a street, a desk, or a device that you describe.
- [The examples](examples.md) run on your computer, and print what a motor would do.
- A simulator of your own, like Gazebo, MuJoCo or Webots: put the kit into the program that drives your robot there.
  [Reachy Mini](examples.md#reachy-mini) has one, too.
