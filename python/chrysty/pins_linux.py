"""The pins of a Raspberry Pi or a Jetson, for the parts on them (pins.py), with nothing but Python and Linux itself.

    a pin, and buttons         /dev/gpiochipN, the version of Linux 5.10 and newer (include/uapi/linux/gpio.h)
    two wires (I²C)            /dev/i2c-N, the message I2C_RDWR (include/uapi/linux/i2c-dev.h and i2c.h)
    quick wires (SPI)          /dev/spidevN.M (include/uapi/linux/spi/spidev.h); rows of small lights on its data pin, too
    how bright, how fast       /sys/class/pwm where a pin has that; else the package lgpio, where it is; else a thread here
    a DS18B20                  /sys/bus/w1, the kernel's own way to it

`Kernel` is all that touches the computer: the tests have a pretend one, which takes the same bytes. What isn't switched on
is said with the command that does it. A Raspberry Pi's pins have the numbers of its chip (GPIO5 is 5). On a Jetson they are
the ones at the same place of its forty pins, and its lines come from NVIDIA's own table: github.com/NVIDIA/jetson-gpio,
lib/python/Jetson/GPIO/gpio_pin_data.py (MIT, Copyright (c) 2018-2025, NVIDIA CORPORATION)."""

import ctypes
import errno
import os
import struct
import threading
import time

from .pins import Board
from .pins_senses import NotDone

CONFIG = "/boot/firmware/config.txt"
AGAIN = "Then start this again"

# The numbers of the kernel's own headers.
CHIP_INFO, LINE_INFO, LINE_REQUEST = 0x8044B401, 0xC100B405, 0xC250B407
SET_CONFIG, GET_VALUES, SET_VALUES = 0xC110B40D, 0xC010B40E, 0xC010B40F
INPUT, OUTPUT, RISING, FALLING, OPEN_DRAIN, PULL_UP, PULL_DOWN = 1 << 2, 1 << 3, 1 << 4, 1 << 5, 1 << 6, 1 << 8, 1 << 9
EVENT = struct.Struct("=QIIII24x")  # when (billionths of a second), up (1) or down (2), the line, two counters
I2C_RDWR, I2C_READ = 0x0707, 1
SPI_MESSAGE, SPI_MODE, SPI_BITS, SPI_SPEED, SPI_NO_CS = 0x40206B00, 0x40016B01, 0x40016B03, 0x40046B04, 0x40


def line_config(flags, values=None, debounce=0, lines=1):
    """struct gpio_v2_line_config: what the lines are, what they give at once, and how long a button may tremble."""
    every = (1 << lines) - 1
    more = ([struct.pack("=IIQQ", 2, 0, values, every)] if values is not None else []) + ([struct.pack("=IIIIQ", 3, 0, debounce, 0, every)] if debounce else [])
    return struct.pack("=QI20x240s", flags, len(more), b"".join(more))


def line_request(lines, config, events=0):
    """struct gpio_v2_line_request. The kernel writes the number of an open file into its last four bytes."""
    return bytearray(struct.pack("=256s32s272sII20xi", struct.pack(f"={len(lines)}I", *lines), b"chrysty", config, len(lines), events, 0))


def i2c_message(address, sent, room):
    """struct i2c_rdwr_ioctl_data, and what it points at, which has to stay as long as it is used."""
    messages = b""
    for flags, one in ((0, sent), (I2C_READ, room)):
        if one:
            messages += struct.pack("@HHHP", address, flags, len(one), ctypes.addressof(one))
    messages = ctypes.create_string_buffer(messages, len(messages))
    return bytearray(struct.pack("@PI0P", ctypes.addressof(messages), len(messages) // struct.calcsize("@HHHP"))), messages


def spi_transfer(sent, got, hertz):
    """struct spi_ioc_transfer."""
    return bytearray(struct.pack("=QQIIHBBBBBB", ctypes.addressof(sent), ctypes.addressof(got), len(sent), hertz, 0, 8, 0, 0, 0, 0, 0))


def lights_on_spi(sent):
    """What small lights in a row (WS2812) understand, as SPI sends it at 2.4 MHz: three bits for each of theirs, 110 for a
    one and 100 for a zero, so 0.83 or 0.42 millionths of a second high. Around it the wire is low: 300 millionths of a
    second and more say that this was all."""
    return b"\0" + b"".join(THREE[one] for one in sent) + bytes(100)


THREE = [int("".join("110" if one >> at & 1 else "100" for at in range(7, -1, -1)), 2).to_bytes(3, "big") for one in range(256)]


# A Jetson, by the name of its module: the chip of its lines, each pin's line (~n: line n of its second chip, "-aon"), the
# pins with a pulse of their own (which device, which channel), and its two wires (which bus).
JETSONS = {
    "p3767": ("tegra234-gpio", {  # Orin Nano, Orin NX
        4: 144, 5: 105, 6: 106, 7: 137, 8: 136, 9: 134, 10: 135, 11: 133, 12: 41, 13: 43, 16: 113, 17: 112, 18: 50, 19: 53, 20: 52, 21: 51, 22: 85, 23: 126,
        24: 125, 25: 123, 26: 124, 27: 122}, {22: ("3280000.pwm", 0), 12: ("32e0000.pwm", 0), 13: ("32c0000.pwm", 0)}, 7),
    "p3701": ("tegra234-gpio", {  # AGX Orin
        4: 106, 5: ~1, 6: ~0, 7: 137, 8: 136, 9: 134, 10: 135, 11: 133, 12: ~8, 13: ~2, 16: 113, 17: 112, 18: 50, 19: 53, 20: 52, 21: 51, 22: 85, 23: ~9,
        24: 43, 25: 96, 26: ~3, 27: 108}, {27: ("32f0000.pwm", 0), 22: ("3280000.pwm", 0), 24: ("32c0000.pwm", 0)}, 8),
    "p3668": ("tegra194-gpio", {  # Xavier NX
        4: 118, 5: 105, 6: 106, 7: 164, 8: 163, 9: 161, 10: 162, 11: 160, 12: 108, 13: 84, 16: 113, 17: 112, 18: 127, 19: 130, 20: 129, 21: 128, 22: ~16,
        23: 153, 24: 152, 25: 150, 26: 151, 27: 149}, {22: ("c340000.pwm", 0), 12: ("32f0000.pwm", 0), 13: ("3280000.pwm", 0)}, 8),
    "p2972": ("tegra194-gpio", {  # AGX Xavier
        4: 106, 5: ~3, 6: ~2, 7: 164, 8: 163, 9: 161, 10: 162, 11: 160, 12: ~9, 13: ~0, 16: 113, 17: 112, 18: 51, 19: 54, 20: 53, 21: 52, 22: 84, 23: ~8,
        24: 44, 25: 101, 26: ~1, 27: 108}, {27: ("32f0000.pwm", 0), 22: ("3280000.pwm", 0), 24: ("32c0000.pwm", 0)}, 8),
    "p3834": ("tegra264-gpio", {  # AGX Thor
        4: 86, 5: ~1, 6: ~0, 7: 75, 8: 74, 9: 72, 10: 73, 11: 71, 12: ~22, 13: ~2, 16: 93, 17: 92, 18: 21, 19: 24, 20: 23, 21: 22, 22: 127, 23: ~21, 24: 14,
        25: 7, 26: ~3, 27: 88}, {27: ("810c610000.pwm", 0), 22: ("810c5e0000.pwm", 0), 24: ("810c600000.pwm", 0)}, None),
}
PI_CHIPS = ("pinctrl-rp1", "pinctrl-bcm2711", "pinctrl-bcm2835")
PI_PULSES = {12: (0, 4), 18: (0, 2), 13: (1, 4), 19: (1, 2)}  # the channel, and the function that brings it to the pin
PI5_PULSES = {12: 0, 13: 1, 14: 2, 15: 3, 18: 2, 19: 3}
SPI = {(11, 10): (0, {8: 0, 7: 1}), (21, 20): (1, {18: 0, 17: 1, 16: 2})}  # clock and data: which bus, and the pins that choose a part


class Kernel:
    """Everything here that touches the computer."""

    def open(self, path):
        return os.open(path, os.O_RDWR)

    def close(self, file):
        os.close(file)

    def ioctl(self, file, what, about):
        import fcntl

        fcntl.ioctl(file, what, about, *(() if isinstance(about, int) else (True,)))

    def read(self, file, most):
        return os.read(file, most)

    def write(self, file, sent):
        return os.write(file, sent)

    def pipe(self):
        return os.pipe()

    def ready(self, files, seconds):
        import select

        waits = select.poll()
        for file in files:
            waits.register(file, select.POLLIN)
        return [file for file, _ in waits.poll(max(0.0, seconds) * 1000)]

    def data(self, path):
        """What is in a small file, or b""."""
        try:
            with open(path, "rb") as file:
                return file.read()
        except OSError:
            return b""

    def put(self, path, text):
        with open(path, "w", encoding="ascii") as file:
            file.write(text)

    def list(self, path):
        try:
            return sorted(os.listdir(path))
        except OSError:
            return []

    def real(self, path):
        return os.path.realpath(path)

    def lgpio(self):
        try:
            import lgpio

            return lgpio
        except ImportError:
            return None


def _words(data):
    return data.decode("utf-8", "replace").rstrip("\0\n")


def _cells(data):
    """Numbers, as a device tree keeps them."""
    return struct.unpack(f">{len(data) // 4}I", data[:len(data) // 4 * 4])


class Linux(Board):
    """This computer."""

    def __init__(self, kernel=None):
        self._k = kernel or Kernel()
        self.name, tree = "", "/proc/device-tree/"
        model, kinds = _words(self._k.data(tree + "model")), _words(self._k.data(tree + "compatible")).split("\0")
        self._pi = any(one.startswith("raspberrypi,") for one in kinds)
        self._pi5 = "brcm,bcm2712" in kinds
        self._jetson = None if self._pi else next((JETSONS[name] for name in JETSONS if any(name in one for one in kinds)), None)
        if not self._pi and not self._jetson:
            raise NotDone("this computer has no pins that it knows. It runs on a Raspberry Pi and on a Jetson: Orin, Xavier or Thor. "
                          "To try your project without one: chrysty pins --pretend")
        self.name = f"a {model.split(' Rev ')[0]}" if model else "a Raspberry Pi" if self._pi else "a Jetson"
        self._chips, self._lines, self._ways, self._buttons = {}, {}, {}, {}
        self._whose, self._buses, self._quicks, self._rows, self._warmth = {}, {}, {}, {}, {}
        self._lgpio = None
        self._ears, self._bell = self._k.pipe()
        self._guard = threading.RLock()
        self._find_chips()

    # ── One pin ──

    def _find_chips(self):
        wanted = PI_CHIPS if self._pi else (self._jetson[0], self._jetson[0] + "-aon")
        refused = None
        for name in self._k.list("/dev"):
            if not name.startswith("gpiochip"):
                continue
            try:
                file, about = self._k.open(f"/dev/{name}"), bytearray(68)
            except PermissionError as error:
                refused = error
                continue
            self._k.ioctl(file, CHIP_INFO, about)
            label = _words(bytes(about[32:64]).split(b"\0")[0])
            if label in wanted and label not in self._chips:
                self._chips[label] = file, int(name[len("gpiochip"):])
            else:
                self._k.close(file)
        if refused and not self._chips:
            raise NotDone("you may not use the pins of this computer yet. Run: sudo usermod -aG gpio $USER, then sign in again")
        if not self._chips:
            raise NotDone(f"the pins of {self.name} aren't there: is this its own Linux, and not a container?")

    def _where(self, pin):
        """Its chip (the open file, and its number) and its line there."""
        if self._pi:
            if 0 <= pin <= 27:
                return (*next(iter(self._chips.values())), pin)
        else:
            line, second = self._jetson[1].get(pin), False
            if line is not None and line < 0:
                line, second = ~line, True
            chip = self._chips.get(self._jetson[0] + ("-aon" if second else ""))
            if line is not None and chip:
                return (*chip, line)
        raise NotDone(f"{self.name} has no pin {pin} for this. Take another one")

    def _asks(self, pins, flags, values=None, debounce=0, events=0):
        where = [self._where(pin) for pin in pins]
        if len({one[0] for one in where}) > 1:
            raise NotDone(f"the pins {' and '.join(map(str, pins))} belong to two chips. Take two others")
        about = line_request([one[2] for one in where], line_config(flags, values, debounce, len(where)), events)
        try:
            self._k.ioctl(where[0][0], LINE_REQUEST, about)
        except OSError as error:
            if error.errno == errno.EBUSY:
                raise NotDone(f"pin {pins[0]} is in use on this computer already{self._user(where[0])}. Take another one, or switch that off") from None
            if error.errno in (errno.EINVAL, errno.ENOTTY):
                raise NotDone(f"the Linux of this computer can't do that with pin {pins[0]}: it needs version 5.10 or newer") from None
            raise NotDone(f"pin {pins[0]} can't be used: {error.strerror or error}") from None
        return struct.unpack("=i", about[-4:])[0]

    def _user(self, where):
        about = bytearray(256)
        struct.pack_into("=I", about, 64, where[2])
        try:
            self._k.ioctl(where[0], LINE_INFO, about)
        except OSError:
            return ""
        user = _words(bytes(about[32:64]).split(b"\0")[0])
        return f" ({user})" if user else ""

    def _output(self, pin, on=False):
        self._lines[pin] = self._asks([pin], OUTPUT, int(on))

    def out(self, pin, on):
        self._k.ioctl(self._lines[pin], SET_VALUES, bytearray(struct.pack("=QQ", int(bool(on)), 1)))

    def _get(self, file, mask=1):
        about = bytearray(struct.pack("=QQ", 0, mask))
        self._k.ioctl(file, GET_VALUES, about)
        return struct.unpack("=Q", about[:8])[0] & mask

    def level(self, pin):
        return bool(self._get(self._lines[pin]))

    # ── Whose a pin is ──

    def _mine(self, part, pins, shared=""):
        for pin in pins:
            how, its = self._whose.get(pin, (shared, []))
            if its and part not in its and not (shared and how == shared):
                raise NotDone(f"pin {pin} is taken already, by {its[0].name or its[0].what}. Give one of the two another pin")
        for pin in pins:
            self._whose.setdefault(pin, (shared, []))[1].append(part)

    def takes(self, part):
        try:
            return self._takes(part) or ""
        except (NotDone, OSError):
            self.free(part)
            raise

    def _takes(self, part):
        kind, pins = part.kind, part.pins
        if part.what == "screen" and len(pins) >= 4:
            self._mine(part, pins[:2], "spi")
            self._mine(part, pins[2:6])
            for pin in pins[2:3] + pins[4:6]:  # what it is told, its reset, and its light. SPI chooses it by itself
                self._output(pin, True)
        elif part.of("adc") == 3008:  # its eight inputs share one pin that chooses it
            self._mine(part, pins[:3], "spi")
            self._mine(part, pins[3:4], "adc")
        elif part.what == "screen" or part.what == "reads" and len(pins) == 2 and kind not in ("distance", "hx711"):
            self._mine(part, pins, "i2c")
            self.two(*pins)
        elif kind == "ds18b20":
            self._mine(part, pins[:1], kind)
            self._on_one_wire(pins[0])
        else:  # one sensor may say two things, a DHT how warm and how damp; and one button may be read, and tell
            self._mine(part, pins, "" if part.what == "can" else kind)
            return self._takes_alone(part, kind, pins)
        return ""

    def _takes_alone(self, part, kind, pins):
        if pins[0] in self._lines:  # another part of the same kind has it already
            if part.what == "tells":
                self._buttons[self._lines[pins[0]]] = pins[0]
                self.wake()
            return ""
        if part.what == "can":
            if kind == "switch":
                return self._output(pins[0], part.flip)
            if kind == "lights":
                self._rows[pins[0]] = self._row(pins[0])
                return "" if self._pi5 or not self._pi or pins[0] != 10 else (
                    f"if their colors flicker, put the line {'core_freq_min=500' if 'pinctrl-bcm2711' in self._chips else 'core_freq=250'} into {CONFIG}, and restart it")
            notes = [self._way(pin, kind == "servo") for pin in pins]
            return next((note for note in notes if note), "")
        if kind == "button":
            tells = part.what == "tells"
            self._lines[pins[0]] = self._asks([pins[0]], INPUT | RISING | FALLING | (PULL_DOWN if part.flip else PULL_UP), debounce=10_000, events=16)
            if tells:
                self._buttons[self._lines[pins[0]]] = pins[0]
                self.wake()
            return "" if self._pi else ("the pins of a Jetson have no resistor of their own: put one of 10 kΩ between this pin and "
                                        + ("ground" if part.flip else "3.3 volts"))
        if kind == "distance":
            self._output(pins[0])
            self._lines[pins[1]] = self._asks([pins[1]], INPUT | RISING | FALLING, events=16)
        elif kind == "hx711":
            self._lines[pins[0]] = self._asks([pins[0]], INPUT)
            self._output(pins[1])
        else:  # a DHT: its wire is high until somebody asks
            self._lines[pins[0]] = self._asks([pins[0]], INPUT | PULL_UP | RISING | FALLING, events=128)
        return None

    def free(self, part):
        for pin, (_, its) in list(self._whose.items()):
            if part not in its:
                continue
            its.remove(part)
            if its:
                continue  # others share it still
            del self._whose[pin]
            for one in (self._ways.pop(pin, None), self._rows.pop(pin, None)):
                if one:
                    one.close()
            with self._guard:
                for shared in (self._buses, self._quicks):
                    for key in [key for key in shared if pin in key[:-1 if shared is self._quicks else None]]:
                        shared.pop(key).close()
            file = self._lines.pop(pin, None)
            if file is not None:
                self._buttons.pop(file, None)
                self._k.close(file)

    def close(self):
        for one in [*self._ways.values(), *self._rows.values(), *self._buses.values(), *self._quicks.values()]:
            one.close()
        for file in [*self._lines.values(), *(chip[0] for chip in self._chips.values())]:
            self._k.close(file)
        self._ways, self._rows, self._buses, self._quicks, self._lines, self._chips, self._buttons = {}, {}, {}, {}, {}, {}, {}

    # ── Buttons ──

    def _events(self, file):
        """What was heard on a line, and hasn't been read yet: when, in seconds, and whether it went up."""
        heard = []
        while self._k.ready([file], 0):
            got = self._k.read(file, EVENT.size * 64)
            if not got:
                break
            heard += [(when / 1e9, how == 1) for when, how, *_ in EVENT.iter_unpack(got[:len(got) // EVENT.size * EVENT.size])]
        return heard

    def changes(self, seconds):
        heard = []
        for file in self._k.ready([self._ears, *self._buttons], seconds):
            if file == self._ears:
                self._k.read(file, 64)
            elif file in self._buttons:
                heard += [(when, self._buttons[file], up) for when, up in self._events(file)]
        return sorted(heard)

    def wake(self):
        self._k.write(self._bell, b"!")

    # ── How bright, how fast, and where an arm stands ──

    def _pulses(self):
        """The pins that Linux gives a pulse of their own now: {pin: (the folder of its chip, its channel)}."""
        found, base = {}, "/sys/class/pwm/"
        for chip in self._k.list(base):
            node = f"{base}{chip}/device/of_node/"
            kinds = _words(self._k.data(node + "compatible")).split("\0")
            if "pwm-gpio" in kinds or "raspberrypi,pwm-pio-rp1" in kinds:
                found.update({pin: (base + chip, i) for i, pin in enumerate(_cells(self._k.data(node + "gpios"))[1::3])})
            elif self._pi:
                table = PI5_PULSES if self._pi5 else {pin: channel for pin, (channel, _) in PI_PULSES.items()}
                found.update({pin: (base + chip, table[pin]) for pin in self._set_for(node) if pin in table})
            else:
                real = self._k.real(base + chip)
                found.update({pin: (base + chip, channel) for pin, (name, channel) in self._jetson[2].items() if name in real})
        return found

    def _set_for(self, node):
        """The pins that a device of a Raspberry Pi has now, in their order: they are named in the part of the device tree that
        it points at."""
        wanted = _cells(self._k.data(node + "pinctrl-0"))
        for chip in self._k.list("/sys/bus/gpio/devices"):
            here = f"/sys/bus/gpio/devices/{chip}/of_node/"
            for name in self._k.list(here) if wanted else ():
                if _cells(self._k.data(f"{here}{name}/phandle")) == wanted[:1]:
                    named = _words(self._k.data(f"{here}{name}/pins")).split("\0")
                    return list(_cells(self._k.data(f"{here}{name}/brcm,pins"))) or [int(one[4:]) for one in named if one.startswith("gpio") and one[4:].isdigit()]
        return []

    def _way(self, pin, servo):
        where, line = self._pulses().get(pin), self._where(pin)
        if where:
            self._ways[pin] = _Own(self._k, *where)
            return ""
        lgpio = self._k.lgpio()
        if lgpio:
            if self._lgpio is None:
                self._lgpio = {}
            if line[1] not in self._lgpio:
                self._lgpio[line[1]] = lgpio.gpiochip_open(line[1])
            self._ways[pin] = _Lgpio(lgpio, self._lgpio[line[1]], line[2])
        else:
            self._output(pin)
            self._ways[pin] = _Timed(lambda on: self.out(pin, on))
        if self._pi5:
            better = f"put the line dtoverlay=pwm-pio,gpio={pin} into {CONFIG}, and restart it"
        elif self._pi and pin in PI_PULSES:
            better = f"put the line dtoverlay=pwm,pin={pin},func={PI_PULSES[pin][1]} into {CONFIG}, and restart it"
        elif self._pi:
            better = f"put the line dtoverlay=pwm-gpio,gpio={pin} into {CONFIG}, and restart it"
        else:
            better = f"hang it on one of the pins {', '.join(map(str, sorted(self._jetson[2])))}, and switch its PWM on: sudo /opt/nvidia/jetson-io/jetson-io.py"
        if servo:
            return f"its pulses are timed by a program, so it may tremble. For a quiet one: {better}"
        return "" if lgpio else f"a program switches it on and off a hundred times a second, so a light may flicker. Without: {better}"

    def duty(self, pin, much):
        self._ways[pin].gives(1000, much / 255)

    def pulse(self, pin, long):
        self._ways[pin].gives(50, long / 20000)

    # ── Small lights in a row ──

    def _row(self, pin):
        if pin == 10:
            bus = self.spi(11, 10, None, 8, 2_400_000)
            return _Row(lambda sent: bus.swap(lights_on_spi(sent), False))
        there = [name for name in self._k.list("/proc/device-tree") if "raspberrypi,ws2812-pio-rp1" in _words(self._k.data(f"/proc/device-tree/{name}/compatible"))]
        for i, name in enumerate(there):
            if _cells(self._k.data(f"/proc/device-tree/{name}/leds-gpios"))[1:2] == (pin,):
                count = _cells(self._k.data(f"/proc/device-tree/{name}/rpi,num-leds"))[0]
                return _Row(lambda sent: self._shines(f"/dev/leds{i}", sent, count))
        raise NotDone("small lights in a row need the data pin of SPI: hang them on pin 10"
                      + (f". Or, on this one, put the line dtoverlay=ws2812-pio,gpio={pin},num_leds=300 into {CONFIG}, and restart it" if self._pi5 else ""))

    def _shines(self, path, sent, count):
        """The kernel's own way to them, on a Raspberry Pi 5: red, green, blue and nothing for each."""
        for what in (b"\0", b"".join(bytes((sent[i + 1], sent[i], sent[i + 2], 0)) for i in range(0, min(len(sent), count * 3), 3))):
            file = self._k.open(path)  # one byte alone: as bright as they are told, with no correction
            try:
                self._k.write(file, what)
            finally:
                self._k.close(file)

    def colors(self, pin, sent):
        self._rows[pin].shows(bytes(sent))

    # ── Two wires ──

    def two(self, sda, scl):
        with self._guard:
            if (sda, scl) not in self._buses:
                self._buses[sda, scl] = self._bus(sda, scl)
            return self._buses[sda, scl]

    def _bus(self, sda, scl):
        number = None
        for name in self._k.list("/sys/class/i2c-dev"):
            node = f"/sys/class/i2c-dev/{name}/device/of_node/"
            by_hand = _cells(self._k.data(node + "gpios")) if "i2c-gpio" in _words(self._k.data(node + "compatible")).split("\0") else ()
            if (list(by_hand[1::3]) if by_hand else self._set_for(node) if self._pi else []) == [sda, scl]:
                number = int(name[4:])
        if number is None and (sda, scl) == (2, 3):
            number = 1 if self._pi else self._jetson[3]
        if number is None:
            return _ByHand(self, sda, scl)
        try:
            return _Wires(self._k, self._k.open(f"/dev/i2c-{number}"))
        except PermissionError:
            raise NotDone("you may not use I²C on this computer yet. Run: sudo usermod -aG i2c $USER, then sign in again") from None
        except OSError:
            raise NotDone(f"I²C is off. Run: sudo raspi-config nonint do_i2c 0. {AGAIN}" if self._pi else
                          f"I²C is off. Run: sudo /opt/nvidia/jetson-io/jetson-io.py, and choose i2c. {AGAIN}") from None

    # ── The quick wires ──

    def spi(self, clock, sends, hears, chosen, hertz):
        with self._guard:
            key = clock, sends, chosen, hertz
            if key not in self._quicks:
                self._quicks[key] = self._quick(clock, sends, chosen, hertz)
            return self._quicks[key]

    def _quick(self, clock, sends, chosen, hertz):
        bus, chooses = SPI.get((clock, sends), (None, {}))
        if bus is None or bus and not self._pi:
            raise NotDone("it needs the pins of SPI: its clock on pin 11, its data on pin 10, and what chooses it (CS) on pin 8 or 7. Move its wires")
        try:
            file = self._k.open(f"/dev/spidev{bus}.{chooses.get(chosen, 0)}")
        except PermissionError:
            raise NotDone("you may not use SPI on this computer yet. Run: sudo usermod -aG spi $USER, then sign in again") from None
        except OSError:
            raise NotDone(f"SPI is off. Put the line dtoverlay=spi1-3cs into {CONFIG}, and restart it" if bus else
                          f"SPI is off. Run: sudo raspi-config nonint do_spi 0. {AGAIN}" if self._pi else
                          f"SPI is off. Run: sudo /opt/nvidia/jetson-io/jetson-io.py, and choose spi1. {AGAIN}") from None
        if chosen not in chooses:
            self._lines[chosen] = self._asks([chosen], OUTPUT, 1)
        return _Quick(self._k, file, hertz, None if chosen in chooses else lambda on: self.out(chosen, not on))

    # ── Parts that need an exact time ──

    def echo(self, asks, hears):
        file = self._lines[hears]
        self._events(file)
        self.out(asks, True)
        self.pause(0.00001)
        self.out(asks, False)
        begun, up = time.monotonic(), None
        while time.monotonic() - begun < 0.06:
            if not self._k.ready([file], 0.03):
                return None
            for when, rises in self._events(file):  # the kernel says when: how busy Python is doesn't matter
                if rises:
                    up = when
                elif up is not None:
                    return (when - up) * 1e6 if when - begun < 0.025 else None
        return None

    def dht(self, pin, low):
        file, heard = self._lines[pin], []
        self._k.ioctl(file, SET_CONFIG, bytearray(line_config(OUTPUT, 0)))
        self.pause(low)
        self._k.ioctl(file, SET_CONFIG, bytearray(line_config(INPUT | PULL_UP | RISING | FALLING)))
        end = time.monotonic() + 0.03
        while time.monotonic() < end and self._k.ready([file], 0.01):
            heard += self._events(file)
        # Each bit is low for 50 millionths of a second, then high for 27 (a zero) or for 70 (a one). The last forty are its five bytes.
        lows = [(up - down, after - up) for (down, a), (up, b), (after, c) in zip(heard, heard[1:], heard[2:]) if not a and b and not c][-40:]
        bits = "".join("1" if high > before else "0" for before, high in lows)
        return int(bits, 2).to_bytes(5, "big") if len(bits) == 40 else None

    def weighs(self, data, clock):
        value, slow, tell, line, now = 0, False, self._k.ioctl, self._lines[clock], time.perf_counter
        up, down = bytearray(struct.pack("=QQ", 1, 1)), bytearray(struct.pack("=QQ", 0, 1))
        for i in range(25):  # one more than its bits: it measures the same way again
            begun = now()
            tell(line, SET_VALUES, up)
            tell(line, SET_VALUES, down)
            slow = slow or now() - begun > 0.00006  # high for longer than that, it falls asleep, and this is wrong
            value = value << 1 | self.level(data) if i < 24 else value  # it stays until the next one
        return None if slow else value - (1 << 24 if value >> 23 else 0)

    def _on_one_wire(self, pin):
        """The folder of the kernel's one-wire on this pin. It says which pins have one, but not which folder is whose."""
        tree, base = "/proc/device-tree/", "/sys/bus/w1/devices/"
        on = [_cells(self._k.data(f"{tree}{one}/gpios"))[1:2] for one in self._k.list(tree) if "w1-gpio" in _words(self._k.data(f"{tree}{one}/compatible")).split("\0")]
        masters = [one for one in self._k.list(base) if one.startswith("w1_bus_master")]
        if (pin,) in on and len(on) == len(masters) == 1:
            return base + masters[0]
        if (pin,) in on and masters:
            raise NotDone("more than one pin of this computer has 1-Wire, and Linux doesn't say which sensor hangs on which. Leave one of them, "
                          "and take a sensor on two wires for the others: an SHT40, a BME280")
        raise NotDone(f"1-Wire is off for pin {pin}. Put the line dtoverlay=w1-gpio,gpiopin={pin} into {CONFIG}, and restart it" if self._pi else
                      "a DS18B20 needs 1-Wire, which a Jetson doesn't have by itself. Take a sensor on two wires: an SHT40, a BME280")

    def warm(self, pin):
        """It calculates for most of a second: a thread waits for it."""
        folder = self._on_one_wire(pin)
        its = next((one for one in self._k.list(folder) if one[:3] in ("28-", "22-", "10-")), None)
        if its is None:
            raise OSError(errno.ENODEV, "nobody answers")
        waits = self._warmth.setdefault(pin, _Aside())
        return waits.does(lambda: self._degrees(f"{folder}/{its}/w1_slave"))

    def _degrees(self, path):
        said = _words(self._k.data(path)).split()  # ...crc=57 YES 91 01 ... t=25062
        if "YES" not in said:
            raise OSError(errno.EIO, "it gave no answer")
        return int(said[-1].partition("=")[2]) / 1000

    def sounds(self, part):
        """A microphone and an amplifier on wires are a sound card for Linux, on pins of its own choice."""
        if computer_has(self._k)["speaker"]:
            return ""
        if not self._pi:
            return "for a microphone and a loudspeaker on a Jetson, plug in a USB one: this program finds it by itself"
        return (f"put the line dtoverlay=googlevoicehat-soundcard into {CONFIG}, and restart it. Its wires: clock (BCLK, SCK) on pin 18, WS and LRC on 19, "
                "the microphone's SD on 20, the amplifier's DIN on 21")


class _Aside:
    """Something slow, in a thread: None while it goes on, then what it gave, once."""

    def __init__(self):
        self._thread, self._gave = None, None

    def does(self, fn):
        if self._thread and self._thread.is_alive():
            return None
        gave, self._gave = self._gave, None

        def run():
            try:
                self._gave = fn()
            except OSError as error:
                self._gave = error

        self._thread = threading.Thread(target=run, name="chrysty-warm", daemon=True)
        self._thread.start()
        if isinstance(gave, OSError):
            raise gave
        return gave


class _Own:
    """A pin with a pulse of its own: the computer's hardware, or the kernel, makes it."""

    def __init__(self, kernel, chip, channel):
        self._k, self._chip, self._channel, self._at = kernel, chip, channel, f"{chip}/pwm{channel}/"
        self._long = 0
        if f"pwm{channel}" not in kernel.list(chip):
            self._put(f"{chip}/export", channel)
        self.gives(50, 0)
        self._put(self._at + "enable", 1)

    def _put(self, path, value):
        for left in range(40, -1, -1):  # just made, it isn't ours yet for a moment
            try:
                return self._k.put(path, str(int(value)))
            except PermissionError:
                if not left:
                    raise NotDone("you may not use PWM on this computer yet. Run: sudo usermod -aG gpio $USER, then sign in again") from None
                time.sleep(0.05)
            except OSError as error:
                raise NotDone(f"Linux refuses its pulses: {error.strerror or error}") from None

    def gives(self, hertz, share):
        long = 1_000_000_000 // hertz
        if long != self._long:
            if self._k.data(self._at + "period").strip() not in (b"", b"0"):
                self._put(self._at + "duty_cycle", 0)  # it is never longer than the time it is a part of
            self._put(self._at + "period", long)
            self._long = long
        self._put(self._at + "duty_cycle", long * share + 0.5)

    def close(self):
        self.gives(50, 0)
        self._put(self._at + "enable", 0)
        self._put(f"{self._chip}/unexport", self._channel)


class _Lgpio:
    """Timed by the package lgpio, which Raspberry Pi OS has: exact to some millionths of a second."""

    def __init__(self, lgpio, chip, line):
        self._lgpio, self._chip, self._line = lgpio, chip, line
        lgpio.gpio_claim_output(chip, line, 0)

    def gives(self, hertz, share):
        self._lgpio.tx_pwm(self._chip, self._line, min(hertz, 400), 100 * share)

    def close(self):
        self.gives(50, 0)
        self._lgpio.gpio_free(self._chip, self._line)


class _Timed:
    """Timed here, by a thread: good enough for a light or a motor, shaky for a servo. On a busy computer its turn comes some
    thousandths of a second late, each time. So a pulse counts from when it really began, and is never cut short to catch up:
    a light at 40 % would be dark then, or all the way on. What it lit too long, it is dark longer, and the other way round."""

    def __init__(self, out):
        self._out, self._hertz, self._share, self._over = out, 50, 0.0, False
        self._change = threading.Condition()
        self._thread = threading.Thread(target=self._run, name="chrysty-pulse", daemon=True)
        self._thread.start()

    def gives(self, hertz, share):
        with self._change:
            self._hertz, self._share = min(hertz, 100), share
            self._change.notify_all()

    def _run(self):
        steady, owed, early = None, 0.0, 0.00025  # owed: by how much its dark times were too long until now
        while not self._over:
            long, share = 1 / self._hertz, self._share
            if share <= 0 or share >= 1:
                if steady != (share > 0):
                    steady = share > 0
                    self._out(steady)
                with self._change:
                    if self._share == share and not self._over:
                        self._change.wait(1.0)
                owed = 0.0
                continue
            steady = None
            self._out(True)
            up = time.monotonic()
            self._until(up + long * share, early)
            self._out(False)
            down = time.monotonic()
            wanted = (down - up) * (1 / share - 1) - owed
            gap = 0 if self._hertz > 50 else long / 2  # a servo reads each pulse: two never run together
            dark = min(max(wanted, gap), 2 * long)  # longer, and it blinks: the rest comes with the next ones
            self._until(down + dark)
            was = time.monotonic() - down
            owed = min(max(was - wanted, -4 * long), 2 * long)  # held up: it doesn't hurry after what it missed
            if dark > 0:
                early = min(max(0.00025, was - dark, 0.9 * early), 0.002)

    def _until(self, when, early=0.00025):
        """The last quarter of a thousandth of a second is counted, not slept: a sleep ends too late by some of it. On a busy
        computer by more: then up to two thousandths of a pulse are counted, and a weak light and a servo stay right."""
        left = when - time.monotonic()
        if left > early + 0.00005:
            time.sleep(left - early)
        while time.monotonic() < when:
            pass

    def close(self):
        with self._change:
            self._over = True
            self._change.notify_all()
        self._thread.join(1.0)
        self._out(False)


class _Row:
    """Small lights in a row: dark at its end, as many as there were."""

    def __init__(self, sends):
        self._sends, self._most = sends, 0

    def shows(self, sent):
        self._most = max(self._most, len(sent))
        self._sends(sent)

    def close(self):
        self._sends(bytes(self._most))


class _Wires:
    """Two wires that parts share, through the kernel."""

    def __init__(self, kernel, file):
        self._k, self._file, self._one = kernel, file, threading.Lock()

    def talk(self, address, sent=b"", count=0):
        out, room = (ctypes.create_string_buffer(bytes(sent), len(sent)) if sent else None), (ctypes.create_string_buffer(count) if count else None)
        about, messages = i2c_message(address, out, room)
        with self._one:
            self._k.ioctl(self._file, I2C_RDWR, about)
        del messages
        return room.raw if room else b""

    def close(self):
        self._k.close(self._file)


class _ByHand:
    """The same on any two pins, bit by bit: slower, and it needs nothing switched on. Each wire is only ever pulled low or let
    go; a part that needs a moment holds the clock low, and is waited for."""

    def __init__(self, board, sda, scl):
        self._board, self._k, self._one = board, board._k, threading.Lock()
        self._file = board._asks([sda, scl], OUTPUT | OPEN_DRAIN | PULL_UP, 3)

    def _set(self, sda=None, scl=None):
        mask = (1 if sda is not None else 0) | (2 if scl is not None else 0)
        self._k.ioctl(self._file, SET_VALUES, bytearray(struct.pack("=QQ", (1 if sda else 0) | (2 if scl else 0), mask)))

    def _up(self):
        self._set(scl=True)
        for _ in range(2000):
            if self._board._get(self._file, 2):
                return
        raise OSError(errno.ETIMEDOUT, "the clock is held low")

    def _bit(self, one):
        self._set(sda=one)
        self._up()
        got = self._board._get(self._file, 1)
        self._set(scl=False)
        return got

    def _says(self, byte):
        for at in range(7, -1, -1):
            self._bit(byte >> at & 1)
        if self._bit(1):
            raise OSError(errno.ENXIO, "nobody answers")

    def _hears(self, more):
        got = 0
        for _ in range(8):
            got = got << 1 | self._bit(1)
        self._bit(not more)
        return got

    def _begins(self):
        self._set(sda=True)
        self._up()
        self._set(sda=False)
        self._set(scl=False)

    def talk(self, address, sent=b"", count=0):
        with self._one:
            try:
                got = []
                if sent or not count:
                    self._begins()
                    for byte in (address << 1, *sent):
                        self._says(byte)
                if count:
                    self._begins()
                    self._says(address << 1 | 1)
                    got = [self._hears(i < count - 1) for i in range(count)]
                return bytes(got)
            finally:
                self._set(sda=False)
                self._set(scl=True)
                self._set(sda=True)

    def close(self):
        self._k.close(self._file)


class _Quick:
    """The quick wires, for one part on them."""

    MOST = 4096  # bytes that the kernel takes at once

    def __init__(self, kernel, file, hertz, chooses=None):
        self._k, self._file, self._hertz, self._chooses, self._one = kernel, file, hertz, chooses, threading.Lock()
        kernel.ioctl(file, SPI_MODE, bytearray([SPI_NO_CS if chooses else 0]))
        kernel.ioctl(file, SPI_BITS, bytearray([8]))
        kernel.ioctl(file, SPI_SPEED, bytearray(struct.pack("=I", hertz)))

    def swap(self, sent, hears=True):
        got = []
        with self._one:
            if self._chooses:
                self._chooses(True)
            for at in range(0, len(sent), self.MOST):
                piece = bytes(sent[at:at + self.MOST])
                out, room = ctypes.create_string_buffer(piece, len(piece)), ctypes.create_string_buffer(len(piece))
                self._k.ioctl(self._file, SPI_MESSAGE, spi_transfer(out, room, self._hertz))
                if hears:
                    got.append(room.raw)
            if self._chooses:
                self._chooses(False)
        return b"".join(got)

    def close(self):
        self._k.close(self._file)


# ── What this computer has ──────────────────────────────────────────────────


def _cards(kernel):
    """Its sound cards, as [(its name for Linux, whether it hears, whether it speaks)]. A screen's own loudspeaker doesn't
    count: most have none, and nobody would hear why. Nor does what is always there, with nothing on it (a Jetson's own)."""
    found = []
    for line in _words(kernel.data("/proc/asound/pcm")).splitlines():  # 01-00: USB Audio : USB Audio : playback 1 : capture 1
        where, _, about = line.partition(":")
        card, _, device = where.partition("-")
        if not (card.isdigit() and device.isdigit()):
            continue
        known = f"{about} {_words(kernel.data(f'/proc/asound/card{int(card)}/id'))}".lower()
        if not any(word in known for word in ("hdmi", "loopback", "admaif")):
            found.append((f"plughw:{int(card)},{int(device)}", "capture" in about, "playback" in about))
    return found


def _sound(kernel):
    """The microphone and the loudspeaker: True for the usual ones of this computer, else the name of the right one, else
    False. A desktop finds what was plugged in by itself; without one, Linux takes the first card, whatever it is."""
    cards, user = _cards(kernel), getattr(os, "getuid", lambda: 0)()
    settles = {"pipewire-0", "pulse"} & {*kernel.list(f"/run/user/{user}")} or kernel.data("/etc/asound.conf") or kernel.data(os.path.expanduser("~/.asoundrc"))
    hears = next((name for name, one, _ in cards if one), False)
    # A loudspeaker that can hear, too, is one for talking; and a Raspberry Pi has a socket for headphones, with nothing in it.
    speaks = next((name for name, one, two in cards if one and two), None) or next((name for name, _, two in reversed(cards) if two), False)
    return tuple(one and (True if settles or one == "plughw:0,0" else one) for one in (hears, speaks))


def computer_has(kernel=None):
    """Its camera, its microphone and its loudspeaker, as robot.sees(), hears() and speaks() take them: what is plugged in now."""
    kernel = kernel or Kernel()
    hears, speaks = _sound(kernel)
    has = {"microphone": hears, "speaker": speaks, "camera": None}
    for name in kernel.list("/sys/class/video4linux"):
        if name.startswith("video") and kernel.real(f"/sys/class/video4linux/{name}/device/driver").endswith("uvcvideo"):
            has["camera"] = int(name[len("video"):])  # one on USB
            break
    if has["camera"] is None and any(_words(kernel.data(f"/sys/class/video4linux/{name}/name")).split(" ")[0] in SENSORS for name in kernel.list("/sys/class/video4linux")):
        has["camera"] = "pi"
    return has


# A Raspberry Pi's own cameras, by the chip that sees: the kernel names each one that it found.
SENSORS = ("ov5647", "imx219", "imx477", "imx500", "imx708", "imx296", "imx290", "imx378", "imx519", "ov9281", "ov64a40")


def looks_at_pins(kernel=None):
    """For `chrysty doctor`: what is ready here for parts on pins, as (ok, words)."""
    try:
        board = Linux(kernel)
    except NotDone as error:
        return [(False, str(error))]
    found = [(True, f"{board.name}: its pins can be used")]
    for words, tries in (("I²C is on, on the pins 2 and 3", lambda: board.two(2, 3)), ("SPI is on, on the pins 10 and 11", lambda: board.spi(11, 10, None, 8, 1_000_000))):
        try:
            tries()
            found.append((True, words))
        except NotDone as error:
            found.append((False, f"{error}. Only parts on these wires need it"))
    board.close()
    return found
