"""Reachy Mini, the small robot by Pollen Robotics, or its simulator: a robot that somebody else made.

    pip install https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl pillow "reachy-mini[mujoco]"
    reachy-mini-daemon --sim        # its simulator, in a window. With the robot itself: nothing to start
    python reachy.py

Write in the Studio: "Call it Mo. Make a game: you show a feeling, and I guess it." And: "When I say good night, look
sleepy and tell me one good thing about today."
"""

from typing import Literal

from chrysty import Product
from reachy_mini import ReachyMini
from reachy_mini.io.protocol import StopMoveCmd
from reachy_mini.utils import create_head_pose

mini = ReachyMini()
robot = Product("Reachy Mini, a small robot on a table: it moves its head and two antennas. It can't walk or hold a thing")

# Seconds, its right and left antenna (radians), its head (up in millimetres; roll, pitch and yaw in degrees).
FEELINGS = {
    "happy": [(0.3, (0.6, -0.6), {"up": 10}), (0.3, (-0.6, 0.6), {"up": 10})] * 2,
    "sad": [(1.2, (-2.4, 2.4), {"up": -15, "pitch": 25})],
    "surprised": [(0.25, (0, 0), {"up": 14, "pitch": -12})],
    "curious": [(0.6, (0.2, -0.9), {"roll": 20, "yaw": 10})],
    "angry": [(0.3, (-0.9, 0.9), {"pitch": 12, "yaw": 12}), (0.3, (-0.9, 0.9), {"pitch": 12, "yaw": -12})] * 2,
    "sleepy": [(1.5, (-1.5, 1.5), {"pitch": 20}), (0.8, (-1.5, 1.5), {"pitch": 8}), (1.5, (-2.2, 2.2), {"pitch": 25})],
}


def move(seconds, antennas=(-0.17, 0.17), up=0, **head):
    if not robot.stopping.is_set():  # someone pressed Stop: no further movement
        mini.goto_target(create_head_pose(z=up, mm=True, **head), antennas=list(antennas), duration=seconds)


@robot.can("Show a feeling with its head and its antennas, without a word")
def show(feeling: Literal["happy", "sad", "surprised", "curious", "angry", "sleepy"]):
    for seconds, antennas, head in FEELINGS[feeling]:
        move(seconds, antennas, **head)


@robot.can("Look somewhere: to its left, to its right, up, down, or straight ahead with a calm face")
def look(where: Literal["left", "right", "up", "down", "ahead"]):
    move(0.7, **{"left": {"yaw": 35}, "right": {"yaw": -35}, "up": {"pitch": -20}, "down": {"pitch": 20}, "ahead": {}}[where])


@robot.can("Say yes or no with its head")
def nod(answer: Literal["yes", "no"]):
    turn = "pitch" if answer == "yes" else "yaw"
    for degrees in (12, -12, 12, 0):
        move(0.25, **{turn: degrees})


@robot.on_stop
def halt():
    mini.client.send_command(StopMoveCmd())  # what it is doing now ends halfway


@robot.sees
def photo():
    picture = mini.media.get_frame()  # None while its camera is off
    return None if picture is None else picture[..., ::-1]  # from blue-green-red to red-green-blue


robot.start()
