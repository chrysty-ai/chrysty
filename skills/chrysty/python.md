# Chrysty in Python

`pip install "chrysty[senses] @ https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl"`, with Python 3.9 or newer: the kit, and what it hears, speaks and sees with on a computer.
It needs none of the three, or this can't be installed on its board? `pip install https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl`, with Python 3.8 or newer. Then
nothing else comes with it.

```python
from chrysty import Product

robot = Product("A home robot with wheels and a camera")  # what it is, in a sentence


@robot.can("Drive to a room: kitchen, living room or bedroom")
def drive(room):
    wheels.go_to(room)  # your own code
    return "arrived"


@robot.can("Open the front door", risky=True, moves=False)
def open_door():
    if not lock.open():
        raise RuntimeError("the lock is stuck")


@robot.can("Clean a room: kitchen or bedroom", limit=600)
def clean(room):
    for spot in path(room):
        if robot.stopping.is_set():  # someone pressed Stop
            return
        brush.go(spot)


@robot.reads("Battery left, in %")
def battery():
    return power.level()  # a number, True or False, a short text, or None


@robot.sees
def look():
    return camera.capture()  # one photo: the bytes of a JPEG, a PNG or a WebP


# People talk with it where it stands: the microphone and the loudspeaker of its computer.
robot.hears()
robot.speaks()


@robot.on_stop
def halt():
    wheels.stop()


robot.tells("stuck", "It can't move any more")
bumper.when_pressed = lambda: robot.happened("stuck", where="hallway")

robot.start()  # stays connected until Ctrl+C
```

- **The function's name** is its name in Chrysty, and its parameters are what Chrysty gives it. A type makes them exact:
  `speed: float`, `slowly: bool = False` (it can be left out).
- **One of a few values**: `drink: Literal["espresso", "latte", "hot_water"]`. "Hot water" reaches it as `"hot_water"`,
  and nothing else ever does. `size: Literal["small", "big"] = "small"` can be left out.
- **`moves=False`**: for what may go on when the connection is lost: a light, a song, a lock.
- **Its photo**: 512 KB at most; 1,024 pixels wide is plenty. With OpenCV:
  `return cv2.imencode(".jpg", frame)[1].tobytes()`. With ROS 2, keep the newest `CompressedImage`, and
  `return bytes(image.data)`. A picture made with Pillow works as it is.
- **`async def`** works too. Inside an async program: `robot.start(wait=False)`.
- **A loop of your own**: `robot.start(wait=False)` comes back at once, and `robot.close()` ends it.
  ROS 2, for example: `robot.start(wait=False)`, then `rclpy.spin(node)`.
- **A new value right now**: `robot.now("battery", 81)`.
- **It moves by itself** (a patrol): `robot.moving(True)`, then `robot.moving(False)`. In between, a lost connection calls
  `on_stop`. Someone who says stop always does.
- **One that people buy** shows a code to its owner: [your own app](app.md).
- **It notices things by itself** ("count my squats out loud"), with `chrysty[senses]` and what it `sees` and `hears`:
  [on-device detection](senses.md).
- **Two products in one program**: `Product("A robot arm", program="arm")`.

## Its microphone, its loudspeaker, its face

`robot.hears()`, `robot.speaks()` and `robot.sees()` with nothing in the brackets take the ones of its computer. A name or a
number takes another one: `robot.hears("USB")`. Somebody says its name, or "Hey Chrysty" while it has none, or presses Enter
in the terminal. For any other hardware, write each above a function of yours:

```python
@robot.hears
def listen(count):
    return microphone.read(count)  # so many samples: 16 bits, 16,000 a second, one channel


@robot.speaks
def play(sound):
    loudspeaker.write(sound)  # bytes, the same kind


@robot.face
def show(does, feels):
    screen.show(f"{does}, {feels}")  # "speaking, happy"


button.when_pressed = robot.talk  # or a wake word that it has already
```

- **`talk()`** is one button for all: it begins a talk. While it speaks, it stops and listens. While it listens, it is over.
- **Its face on a screen** is designed in the Studio, and the kit draws it: it blinks, and moves its mouth with its voice.
  `robot.face()` shows it on the screen of its computer. `@robot.face(240, 240)`, with the size of a small screen on wires,
  stands above a function that gets the whole picture each time it changes, three bytes a dot: with Pillow
  `Image.frombytes("RGB", (240, 240), picture)`.
- **Lights, or a face of theirs**: `@robot.face` above a function with two parameters, as here.
  `does` is `idle`, `listening`, `thinking` or `speaking`. `feels` is `neutral`, `happy`, `laughing`, `loving`, `sad`,
  `angry`, `surprised`, `confused`, `sleepy` or `winking`.
- **`robot.hears(interrupt=True)`**: for a microphone that takes its own voice out of what it hears. People can speak over it.
- **With `pip install https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl` alone** it talks too, by Enter or `talk()`: `arecord` and `aplay` on Linux
  (`sudo apt install alsa-utils`), SoX on a Mac or on Windows; a photo with `rpicam-jpeg` or `ffmpeg`.

## A board

For a board that is plugged into this computer (an Uno, a Pico…), with `pip install pyserial`. An ESP32 needs no
computer: [a sketch](arduino.md).

```python
import threading

import serial
from chrysty import Product

port = serial.Serial("/dev/ttyUSB0", 115200, timeout=2)  # "COM3" on Windows
one = threading.Lock()


def ask(words):
    with one:  # what it can do and what it reads use the same port
        port.write(f"{words}\n".encode())
        return port.readline().decode().strip()


lamp = Product("A reading lamp")


@lamp.can("Set the light, from 0 (off) to 100", moves=False)
def light(level: int):
    ask(f"light {level}")


@lamp.reads("Warmth of the room, in °C")
def warmth():
    return float(ask("warmth"))


lamp.start()
```
