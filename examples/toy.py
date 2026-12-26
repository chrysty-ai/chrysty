"""A soft toy with no hardware: its nose and its ears are printed here, and it talks through the Studio's page.

Write in the Studio: "Call it Luna. Every morning at 7, wake me with a sentence in Spanish, listen to me and correct me."
Then: "Do it now, I want to hear it." And a rule: "When someone hugs it, its nose goes red." Press Enter here to hug it.
"""
import threading
from typing import Literal

from chrysty import Product

toy = Product("A soft toy rabbit with a nose that lights up")


@toy.can("Light its nose in a colour, or turn it off", moves=False)
def nose(colour: Literal["red", "green", "blue", "yellow", "off"]):
    print(f"Its nose: {colour}")  # your own code: led.show(colour)


@toy.can("Wiggle its ears")
def wiggle():
    print("Its ears wiggle")  # your own code: ears.wiggle()


toy.tells("hugged", "Someone hugs it")


def hugs():
    while True:
        try:
            input()
        except EOFError:  # nobody can press Enter here
            return
        print("A hug!")
        toy.happened("hugged")  # your own code calls this when it feels one


threading.Thread(target=hugs, daemon=True).start()
print("Press Enter to hug it.")
toy.start()
