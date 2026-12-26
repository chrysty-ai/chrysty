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

`pip install "chrysty[senses] @ https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl"` brings what it hears, speaks and sees with (Python 3.9 or newer). `pip install https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl` alone
installs nothing else (Python 3.8 or newer).

- [Every word of `Product`](https://intelligence.chrysty.dev/docs/python), with a board on a serial port.
- [Eyes, ears and a voice of its own](https://intelligence.chrysty.dev/docs/senses): it counts squats, hears a baby cry and answers to its
  name, with no internet.
- [The kit in full](https://github.com/chrysty-ai/chrysty/blob/main/docs/python.md): `Device`, photos, live talk, cameras, Home Assistant, ROS 2, and the commands
  `chrysty start`, `check`, `sim` and `doctor`.

MIT licence. Questions: support@chrysty.dev.
