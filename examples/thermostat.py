"""A thermostat with no hardware: its room is pretended, so you can try a rule on your laptop.

Write in the Studio: "Under 18 degrees, heat to 20." Then press Enter here: a window opens, and it gets cold. The heating
comes on by itself. Turn off the Wi-Fi, or close the Studio, and it still does: the rule stays in this program.
"""
import threading
import time

from chrysty import Product

warmth, wanted, window_open = 20.0, 16.0, False

thermostat = Product("A thermostat in the living room")


@thermostat.can("Set the temperature of the living room, from 5 to 28 degrees", moves=False)
def heat(degrees: float):
    global wanted
    wanted = min(28.0, max(5.0, degrees))
    print(f"Heating to {wanted:g} °C")  # your own code: boiler.heat_to(wanted)


@thermostat.reads("Temperature of the living room, in °C")
def temperature():
    return round(warmth, 1)  # your own code: sensor.read()


@thermostat.reads("The temperature it heats to, in °C")
def heats_to():
    return wanted


def room():
    """The pretended room, second by second: the cold comes in, and the heating works against it."""
    global warmth
    while True:
        warmth += ((5 if window_open else 19) - warmth) * 0.04
        if warmth < wanted:
            warmth += 0.9
        time.sleep(1)


def window():
    global window_open
    while True:
        try:
            input()
        except EOFError:  # nobody can press Enter here
            return
        window_open = not window_open
        print(f"The window is {'open: it gets cold' if window_open else 'closed'} ({warmth:.1f} °C)")


threading.Thread(target=room, daemon=True).start()
threading.Thread(target=window, daemon=True).start()
print("Press Enter to open or close the window.")
thermostat.start()
