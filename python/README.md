# Chrysty in Python

Give powerful AI to the product you already built. Say what it can do and what it reads, and people talk to it.

```python
from chrysty import Product

robot = Product("A home robot with wheels")


@robot.can("Drive to a room: kitchen, living room or bedroom")
def drive(room):
    wheels.go_to(room)  # your own code


@robot.reads("Battery left, in %")
def battery():
    return power.level()  # your own code


robot.hears()  # its microphone
robot.speaks()  # its loudspeaker


@robot.on_stop
def halt():
    wheels.stop()  # someone pressed Stop, or the connection was lost


robot.start()
```

Its first start asks for a code: [the Studio](https://intelligence.chrysty.dev/studio) shows it. (With a Studio on the
same computer, it connects by itself.) Then say "Come and help me cook", and it drives to the kitchen.

`pip install -U "chrysty[senses]"` brings what it hears, speaks and sees with (Python 3.9 or newer). `pip install chrysty` alone
installs nothing else (Python 3.8 or newer).

- [Every word of `Product`](https://intelligence.chrysty.dev/docs/python), with a board on a serial port.
- [Eyes, ears and a voice of its own](https://intelligence.chrysty.dev/docs/senses): it counts squats, hears a baby cry and answers to its
  name, with no internet.

## With the chrysty app

You have an app of your own in [chrysty](https://chrysty.dev), and want a robot, a camera, a sensor or your Home Assistant in
it? One command does it, with the code from the app's Settings, under Devices:

```bash
pip install chrysty
chrysty start
```

[All of it](https://github.com/chrysty-ai/chrysty/blob/main/docs/python.md): `Device` for your own code, photos, live talk, cameras, ROS 2, and the commands `check`, `sim`
and `doctor`.

MIT licence. Questions: support@chrysty.dev.
