"""chrysty: the few lines that connect your robot or your device to Chrysty.

    from chrysty import Product

    robot = Product("A home robot with wheels and a camera")

    @robot.can("Drive to a room: kitchen, living room or bedroom")
    def drive(room):
        wheels.go_to(room)          # your own code

    @robot.reads("Battery left, in %")
    def battery():
        return power.level()        # your own code

    robot.start()
"""

from .device import DEFAULT_LINE, LIB, Device, LineRefused, PairError, __version__
from .product import Product

__all__ = ["Product", "Device", "PairError", "LineRefused", "DEFAULT_LINE", "LIB", "__version__"]
