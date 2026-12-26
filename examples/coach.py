"""A gym robot that sees you, hears you and talks, also with the Wi-Fi off. Python 3.9 or newer.

    pip install "chrysty[senses] @ https://intelligence.chrysty.dev/kit/chrysty-1.0.0-py3-none-any.whl"
    chrysty senses                  # once: gets the models, and keeps the quickest way this board has
    python coach.py

Write in the Studio: "Count my squats out loud." Then: "At ten, shine green and say well done." "When I say Coach, stop,
turn your light off." "When I have sat for an hour, tell me to get up." No line of this file changes for any of them.

No camera here? A film of someone does it too: python coach.py --camera squats.mp4
"""

import argparse
from typing import Literal

from chrysty import Product

asked = argparse.ArgumentParser()
asked.add_argument("--camera", default="0", help='its number, "pi", an address, or a film')
asked.add_argument("--microphone", default=True, help='a name or number of another one, a WAV file, or "none"')
asked.add_argument("--speaker", default=True, help='a name or number of another one, a WAV file, or "none"')
given = asked.parse_args()


def which(one):
    return None if one == "none" else int(one) if str(one).isdigit() else one


coach = Product("A gym robot that stands in front of you, with a light and a screen")


@coach.can("Shine its light in a colour, or turn it off", moves=False, risky=False)
def light(colour: Literal["green", "blue", "yellow", "red", "off"]):
    print("Its light:", colour)  # your own code: led.show(colour)


@coach.can("Show a short text on its screen", moves=False, risky=False)
def screen(text: str):
    print("Its screen:", text)  # your own code: display.write(text)


coach.senses(camera=which(given.camera), microphone=which(given.microphone), speaker=which(given.speaker))
coach.start()
