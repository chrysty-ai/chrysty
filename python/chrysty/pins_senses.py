"""What the parts on the pins measure (pins.py): each sensor by the name it has in cloud/brain/wires.ts, with the same values
in the same order, and the same rounding, as the ready-made program of a small board (chrysty/ready/Ready/Senses.h).

A small board reads them with their makers' libraries. Those are C++, so what they say on the wires is written here again,
in Python, from these: Adafruit's for the BME280, SHT31, SHT4x, MCP9808, MLX90614, AMG88xx, VEML7700, TSL2591, LTR390,
MPU6050, LIS3DH, ADXL345, VL6180X, INA219, MPR121, DHT and seesaw (BSD, some MIT); Bosch's bme68x (BSD-3); Sensirion's SCD4x
(BSD-3); ST's for the VL53L1X and VL53L4CD (BSD-3); Pololu's VL53L0X (MIT, on ST's BSD-3); claws' BH1750, Rob Tillaart's
AS5600 and Bogdan Necula's HX711 (MIT). cloud/brain/wires.ts (saysOf) calculates the same from the volts on a pin.

A sensor that isn't there, or that is another one, says so in words, and is looked for again every five seconds."""

import math
import struct
import threading

NOTHING = math.nan
ON_VOLTS = ("analog", "loudness", "thermistor", "photoresistor", "tmp36", "acs712", "gp2y0a21")
QUICK = ("mpu6050", "lis3dh", "adxl345", "as5600", "vl53l0x", "vl53l1x", "vl53l4cd", "vl6180x", "mpr121")  # what changes under a hand
AGAIN, FRESH = 5.0, 0.3  # seconds until one that is missing is looked for again, and as long as one look counts


class NotDone(Exception):
    """Why something can't be, in words for the person who has it in front of them."""


def near(value):
    """The nearest whole number, as C rounds: a half goes away from zero (Python's round goes to the even one)."""
    return value if not math.isfinite(value) else math.copysign(math.floor(abs(value) + 0.5), value)


def within(value, least, most):
    return least if value < least else most if value > most else value


# ── From the volts on a pin ─────────────────────────────────────────────────


def volts_say(kind, volts, start=0.0, end=100.0, flip=False):
    """`start` and `end`: what the part gives at its least and at its most, in percent of 3.3 volts."""
    ohms = max(1.0, 10000 * (3.3 / max(0.001, volts) - 1))  # of a part that hangs on 3.3 volts, with 10 kΩ to ground
    share = (volts / 0.033 - start) / ((end - start) or 1)
    if kind == "thermistor":
        return near((1 / (1 / 298.15 + math.log(ohms / 10000) / 3950) - 273.15) * 10) / 10
    if kind == "photoresistor":
        return near(10 * (12600 / ohms) ** (1 / 0.7))
    if kind == "tmp36":
        return near((volts - 0.5) * 1000) / 10
    if kind == "acs712":
        return near((10 * share - 5) * 10) / 10
    if kind == "gp2y0a21":
        return near(33.9 / max(0.1, volts) - 4.74)
    percent = within(near(share * 100), 0.0, 100.0)
    return 100 - percent if flip and kind == "analog" else percent


def on_volts(part, board):
    """A function that measures it. No pin of these computers measures a voltage: a small chip between them does it, an
    ADS1115 on two wires or an MCP3008 on SPI. Without one: why it can't be."""
    chip, which = int(part.of("adc")), int(part.of("input"))
    if chip == 1115:
        volts = _ads1115(board, board.two(*part.pins[:2]), int(part.of("address", 0x48)), which)
    elif chip == 3008:
        volts = _mcp3008(board, part.pins, which)
    else:
        raise NotDone(f"{board.name} can't measure a voltage on its pins. Put an ADS1115 between: a small board on two wires, with four inputs")
    start, end = part.of("from"), part.of("to", 100)
    if part.kind == "acs712" and start == 0 and end == 100:
        start, end = 21.4, 46.6  # behind the two resistors that 3.3 volts need

    def look():
        if part.kind == "loudness":  # a microphone swings around its middle: how far, for a twentieth of a second
            low, high, begun = math.inf, 0.0, board.now()
            while board.now() - begun < 0.05:
                one = volts()
                low, high = min(low, one), max(high, one)
            return volts_say(part.kind, start * 0.033 + (high - low) / 2, start, end)
        return volts_say(part.kind, sum(volts() for _ in range(16)) / 16, start, end, part.flip)  # one look alone trembles

    return look


def _ads1115(board, wires, address, which):
    asks = 0x8000 | (4 + which) << 12 | 0x0200 | 0x0100 | 0x00E0 | 0x0003  # this input, up to 4.096 volts, one look, 860 a second

    def volts():
        wires.talk(address, struct.pack(">BH", 1, asks))
        for _ in range(20):
            board.pause(0.0012)
            if wires.talk(address, b"\x01", 2)[0] & 0x80:
                return max(0.0, struct.unpack(">h", wires.talk(address, b"\x00", 2))[0] * 4.096 / 32768)
        raise OSError("it doesn't end")

    return volts


def _mcp3008(board, pins, which):
    bus = board.spi(*pins[:4], hertz=1_000_000)

    def volts():
        got = bus.swap(bytes([1, (8 + which) << 4, 0]))
        return ((got[1] & 3) << 8 | got[2]) * 3.3 / 1024

    return volts


# ── With a language of its own ──────────────────────────────────────────────


class Sensor:
    """One of them, the same for all its values: several that are asked for together come from one look."""

    steps = 10  # so finely it is told: in tenths

    def __init__(self, board, kind, pins, full=0):
        self.board, self.kind, self.pins, self.full = board, kind, pins, full if full > 0 else 5000
        self.values, self.why, self.there = (), "", False
        self.told = True  # somebody has heard why
        self._tried = self._looked = None
        self._one = threading.Lock()

    def begins(self):
        """Wakes it. False: what is there is another one. OSError: nothing is there."""
        raise NotImplementedError

    def looks(self):
        """Its values, in their order, or None: nothing new."""
        raise NotImplementedError

    def missing(self):
        return f"it doesn't answer on pin {self.pins[0]}. Look at its wires"

    wrong = missing

    def _lost(self, why):
        self.told, self.why, self.there, self.values = self.told and why == self.why, why, False, ()

    def says(self, which=0):
        """One of its values, or None while it has none."""
        with self._one:
            now = self.board.now()
            if not self.there and (self._tried is None or now - self._tried > AGAIN):
                self._tried, self._looked = now, None
                try:
                    self.there = self.begins()
                    if self.there:
                        self.why, self.told = "", True
                    else:
                        self._lost(self.wrong())
                except NotDone as error:
                    self._lost(str(error))
                except OSError:
                    self._lost(self.missing())
            if self.there and (self._looked is None or now - self._looked > FRESH):
                self._looked = now
                try:
                    self.values = self.looks() or self.values
                except OSError:
                    self._lost("it has gone silent. Look at its wires")
            value = self.values[which] if 0 <= which < len(self.values) else NOTHING
            return near(value * self.steps) / self.steps if value == value else None

    def until(self, ready, seconds=1.0):
        """Waits for it. One that doesn't end is one that doesn't answer."""
        for _ in range(int(seconds / 0.002)):
            if ready():
                return
            self.board.pause(0.002)
        raise OSError("it doesn't end")


class OnTwoWires(Sensor):
    """One that shares two wires with others, and has an address there."""

    def __init__(self, board, kind, pins, full=0, address=0):
        super().__init__(board, kind, pins, full)
        self.address, self._wires = address, board.two(*pins[:2])

    def _where(self):
        return f"at 0x{self.address:x} on the pins {self.pins[0]} and {self.pins[1]}"

    def missing(self):
        return f"nothing answers {self._where()}. Look at its wires"

    def wrong(self):
        return f"what answers {self._where()} is another part, no {self.kind}. Look at what hangs there"

    def tell(self, *what):
        self._wires.talk(self.address, bytes(what))

    def ask(self, what, count=1):
        return self._wires.talk(self.address, bytes(what) if isinstance(what, (tuple, list)) else bytes([what]), count)

    def one(self, register):
        return self.ask(register)[0]

    def number(self, register, how=">H"):
        return struct.unpack(how, self.ask(register, struct.calcsize(how)))[0]

    def fetch(self, count):
        return self._wires.talk(self.address, b"", count)


def leans(x, y, z):
    """How far something leans, from what the earth pulls on each of its sides (in m/s²)."""
    everything = math.sqrt(x * x + y * y + z * z)
    if everything < 0.01:
        return NOTHING, NOTHING
    return tuple(math.degrees(math.asin(within(one / everything, -1.0, 1.0))) for one in (x, y))


def _shared(number, by):
    """Whole numbers, as C divides them: towards zero."""
    quotient = abs(number) // abs(by)
    return quotient if (number < 0) == (by < 0) else -quotient


def check(sent):
    """Sensirion's check of two bytes, which comes after them."""
    crc = 0xFF
    for byte in sent:
        crc ^= byte
        for _ in range(8):
            crc = (crc << 1 ^ 0x31 if crc & 0x80 else crc << 1) & 0xFF
    return crc


def words(got):
    """Two bytes, then their check, again and again: the numbers, or None when one of them came wrong."""
    if any(check(got[i:i + 2]) != got[i + 2] for i in range(0, len(got), 3)):
        return None
    return [got[i] << 8 | got[i + 1] for i in range(0, len(got), 3)]


# Warmth, damp, air.


class Dht(Sensor):
    """DHT11 and DHT22, on one wire. It measures every two seconds: in between, what it said last."""

    _read, _at = (NOTHING, NOTHING), None

    def _look(self):
        now = self.board.now()
        if self._at is None or now - self._at >= 2:
            self._at, got = now, self.board.dht(self.pins[0], 0.02 if self.kind == "dht11" else 0.0011)
            self._read = (NOTHING, NOTHING) if got is None or sum(got[:4]) & 0xFF != got[4] else self._means(got)
        return self._read

    def _means(self, got):
        if self.kind == "dht11":
            warm = got[2] if not got[3] & 0x80 else -1 - got[2]
            return warm + (got[3] & 15) * 0.1, got[0] + got[1] * 0.1
        warm = ((got[2] & 0x7F) << 8 | got[3]) * 0.1
        return -warm if got[2] & 0x80 else warm, (got[0] << 8 | got[1]) * 0.1

    def begins(self):
        return self._look()[0] == self._look()[0]

    looks = _look


class Ds18b20(Sensor):
    """It calculates for most of a second: `warm` says None meanwhile."""

    def begins(self):
        self.board.warm(self.pins[0])
        return True

    def looks(self):
        warm = self.board.warm(self.pins[0])
        return None if warm is None else (NOTHING if warm < -100 else warm,)


class Bme280(OnTwoWires):
    def begins(self):
        if self.one(0xD0) != 0x60:
            return False
        self.tell(0xE0, 0xB6)
        self.board.pause(0.01)
        self.until(lambda: not self.one(0xF3) & 1)
        self._t = struct.unpack("<Hhh", self.ask(0x88, 6))
        self._p = struct.unpack("<Hhhhhhhhh", self.ask(0x8E, 18))
        first, more = self.one(0xA1), self.ask(0xE1, 7)
        h2, h3, a, both, b, h6 = struct.unpack("<hBbBbb", more)
        self._h = first, h2, h3, a * 16 | both & 15, b * 16 | both >> 4, h6
        for register, value in ((0xF4, 0), (0xF2, 5), (0xF5, 0), (0xF4, 0xB7)):  # sixteen looks of each, all the time
            self.tell(register, value)
        self.board.pause(0.1)
        return True

    def looks(self):
        got = self.ask(0xF7, 8)
        press, warm, damp = int.from_bytes(got[:3], "big") >> 4, int.from_bytes(got[3:6], "big") >> 4, int.from_bytes(got[6:], "big")
        return self.means(warm, press, damp)

    def means(self, warm, press, damp):
        """Bosch's formulas, in whole numbers."""
        t1, t2, t3 = self._t
        a, b = _shared((_shared(warm, 8) - t1 * 2) * t2, 2048), _shared(warm, 16) - t1
        fine = a + _shared(_shared(b * b, 4096) * t3, 16384)
        return _shared(fine * 5 + 128, 256) / 100, self._damp(damp, fine), self._press(press, fine) / 100

    def _press(self, press, fine):
        p1, p2, p3, p4, p5, p6, p7, p8, p9 = self._p
        a = fine - 128000
        b = a * a * p6 + a * p5 * 131072 + p4 * 34359738368
        a = _shared((140737488355328 + _shared(a * a * p3, 256) + a * p2 * 4096) * p1, 8589934592)
        if not a:
            return 0.0
        much = _shared(((1048576 - press) * 2147483648 - b) * 3125, a)
        a = _shared(p9 * _shared(much, 8192) * _shared(much, 8192), 33554432)
        return (_shared(much + a + _shared(p8 * much, 524288), 256) + p7 * 16) / 256

    def _damp(self, damp, fine):
        h1, h2, h3, h4, h5, h6 = self._h
        a = fine - 76800
        b = _shared(damp * 16384 - h4 * 1048576 - h5 * a + 16384, 32768)
        c = _shared(_shared(a * h6, 1024) * (_shared(a * h3, 2048) + 32768), 1024) + 2097152
        much = b * _shared(c * h2 + 8192, 16384)
        much -= _shared(_shared(_shared(much, 32768) ** 2, 128) * h1, 16)
        return _shared(within(much, 0, 419430400), 4096) / 1024


class Bme680(OnTwoWires):
    """It warms its gas sensor first: what it found is fetched at the next look."""

    K1 = (0, 0, 0, 0, 0, -1, 0, -0.8, 0, 0, -0.2, -0.5, 0, -1, 0, 0)
    K2 = (0, 0, 0, 0, 0.1, 0.7, 0, -0.8, -0.1, 0, 0, 0, 0, 0, 0, 0)

    def begins(self):
        self.tell(0xE0, 0xB6)
        self.board.pause(0.01)
        if self.one(0xD0) != 0x61:
            return False
        self._new = self.one(0xF0) == 1  # the BME688 calculates its gas in another way
        a, b, heat = self.ask(0x8A, 23), self.ask(0xE1, 14), self.ask(0x00, 5)
        self._t2, self._t3 = struct.unpack("<hb", a[:3])
        self._p = struct.unpack("<HhbxhhbbxxhhB", a[4:])
        self._h1, self._h2 = b[2] << 4 | b[1] & 15, b[0] << 4 | b[1] >> 4
        self._h, self._t1 = struct.unpack("<bbbBb", b[3:8]), b[8] | b[9] << 8
        self._g2, self._g1, self._g3 = struct.unpack("<hbb", b[10:14])
        self._heat = struct.unpack("b", heat[:1])[0], (heat[2] & 0x30) >> 4
        self._error = _shared(struct.unpack("b", bytes([heat[4] & 0xF0]))[0], 16)
        for register, value in ((0x72, 2), (0x74, 4 << 5 | 3 << 2), (0x75, 2 << 2), (0x70, 0), (0x71, 0x80 | (2 if self._new else 1) << 4),
                                (0x5A, self.heats(320)), (0x64, 0x65)):  # 320 degrees, for 150 thousandths of a second
            self.tell(register, value)
        self._asked = False
        return True

    def heats(self, degrees, around=25):
        value, span = self._heat
        a = (self._g1 / 16 + 49) * (1 + (self._g2 / 32768 * 0.0005 + 0.00235) * degrees) + self._g3 / 1024 * around
        return int(3.4 * (a * (4 / (4 + span)) * (1 / (1 + value * 0.002)) - 25)) & 0xFF

    def looks(self):
        got = self.ask(0x1D, 17) if self._asked else b"\0"
        self.tell(0x74, 4 << 5 | 3 << 2 | 1)
        self._asked = True
        if not got[0] & 0x80:
            return None
        gas = got[15:17] if self._new else got[13:15]
        air = self._ohms(gas[0] << 2 | gas[1] >> 6, gas[1] & 15) if gas[1] & 0x30 else 0.0  # 0: it wasn't warm enough yet
        return (*self.means(int.from_bytes(got[5:8], "big") >> 4, int.from_bytes(got[2:5], "big") >> 4, got[8] << 8 | got[9]), air / 1000)

    def means(self, warm, press, damp):
        fine = (warm / 16384 - self._t1 / 1024) * self._t2 + (warm / 131072 - self._t1 / 8192) ** 2 * self._t3 * 16
        degrees = fine / 5120
        return degrees, self._damp(damp, degrees), self._press(press, fine) / 100

    def _press(self, press, fine):
        p1, p2, p3, p4, p5, p7, p6, p8, p9, p10 = self._p
        a = fine / 2 - 64000
        b = (a * a * p6 / 131072 + a * p5 * 2) / 4 + p4 * 65536
        a = (1 + (p3 * a * a / 16384 + p2 * a) / 524288 / 32768) * p1
        if not int(a):
            return 0.0
        much = (1048576 - press - b / 4096) * 6250 / a
        return much + (p9 * much * much / 2147483648 + much * p8 / 32768 + (much / 256) ** 3 * p10 / 131072 + p7 * 128) / 16

    def _damp(self, damp, degrees):
        h3, h4, h5, h6, h7 = self._h
        a = (damp - (self._h1 * 16 + h3 / 2 * degrees)) * (self._h2 / 262144 * (1 + h4 / 16384 * degrees + h5 / 1048576 * degrees * degrees))
        return within(a + (h6 / 16384 + h7 / 2097152 * degrees) * a * a, 0.0, 100.0)

    def _ohms(self, gas, span):
        if self._new:
            return 1e6 * (262144 >> span) / (4096 + 3 * (gas - 512))
        a = (1340 + 5 * self._error) * (1 + self.K1[span] / 100)
        return 1 / ((1 + self.K2[span] / 100) * 0.000000125 * (1 << span) * ((gas - 512) / a + 1))


class Sht31(OnTwoWires):
    def begins(self):
        self.tell(0x30, 0xA2)
        self.board.pause(0.01)
        return self.ask((0xF3, 0x2D), 3)[:2] != b"\xff\xff"

    def looks(self):
        self.tell(0x24, 0x00)
        self.board.pause(0.02)
        got = words(self.fetch(6))
        return (NOTHING, NOTHING) if not got else (((4375 * got[0] >> 14) - 4500) / 100, (625 * got[1] >> 12) / 100)


class Sht40(OnTwoWires):
    def begins(self):
        self.tell(0x94)
        self.board.pause(0.001)
        return True

    def looks(self):
        self.tell(0xFD)
        self.board.pause(0.01)
        got = words(self.fetch(6))
        return (NOTHING, NOTHING) if not got else (-45 + 175 * got[0] / 65535, within(-6 + 125 * got[1] / 65535, 0.0, 100.0))


class Scd40(OnTwoWires):
    """The air of a room: a new value every five seconds."""

    def _asks(self, what, count):
        self.tell(what >> 8, what & 0xFF)
        self.board.pause(0.001)
        return words(self.fetch(count))

    def begins(self):
        self.tell(0x3F, 0x86)
        self.board.pause(0.5)
        self.tell(0x21, 0xB1)
        return True

    def looks(self):
        ready = self._asks(0xE4B8, 3)
        got = self._asks(0xEC05, 9) if ready and ready[0] & 0x7FF else None
        return None if not got or not got[0] else (got[0], -45 + 175 * got[1] / 65535, 100 * got[2] / 65535)


class Mcp9808(OnTwoWires):
    def begins(self):
        if self.number(6) != 0x0054 or self.number(7) != 0x0400:
            return False
        self.tell(1, 0, 0)
        self.board.pause(0.25)
        return True

    def looks(self):
        got = self.number(5)
        return ((got & 0xFFF) / 16 - (256 if got & 0x1000 else 0),)


class Mlx90614(OnTwoWires):
    """Warmth from afar: of what is in front of it, and its own."""

    def begins(self):
        self.number(6, "<H")
        return True

    def _degrees(self, register):
        got = self.number(register, "<H")
        return got * 0.02 - 273.15 if got else NOTHING

    def looks(self):
        return self._degrees(7), self._degrees(6)


class Amg8833(OnTwoWires):
    """Eight by eight dots of warmth: the warmest."""

    def begins(self):
        for register, value in ((0, 0), (1, 0x3F), (3, 0), (2, 0)):
            self.tell(register, value)
        self.board.pause(0.1)
        return True

    def looks(self):
        dots = struct.unpack("<64H", self.ask(0x80, 128))
        return (max((dot & 0xFFF) - (0x1000 if dot & 0x800 else 0) for dot in dots) * 0.25,)


# Light.


def _finely(light):
    """In the dark, a tenth matters."""
    return light if light < 10 else near(light)


class Bh1750(OnTwoWires):
    def begins(self):
        self.tell(0x10)
        self.board.pause(0.01)
        for one in (0x42, 0x65, 0x10):
            self.tell(one)
        self.board.pause(0.19)
        return True

    def looks(self):
        got = self.fetch(2)
        return (_finely((got[0] << 8 | got[1]) / 1.2),)


class Veml7700(OnTwoWires):
    def begins(self):
        self.tell(0, 0x01, 0x10)
        self.tell(0, 0x00, 0x10)  # an eighth of what it could: then it sees in the sun, too
        self.board.pause(0.005)
        self.tell(3, 0, 0)
        self.board.pause(0.2)
        return True

    def looks(self):
        x = self.number(4, "<H") * 0.4608
        return (_finely((((6.0135e-13 * x - 9.3924e-9) * x + 8.1488e-5) * x + 1.0023) * x),)


class Tsl2591(OnTwoWires):
    _sun = False  # in bright light it makes less of what it sees

    def _gain(self, sun):
        self._sun = sun
        self.tell(0xA1, 0x00 if sun else 0x10)

    def begins(self):
        if self.one(0xB2) != 0x50:
            return False
        self._gain(False)
        return True

    def looks(self):
        self.tell(0xA0, 0x93)
        self.board.pause(0.12)
        full, warm = struct.unpack("<HH", self.ask(0xB4, 4))
        self.tell(0xA0, 0)
        if not self._sun and full > 36000:
            return self._gain(True)
        light = (full - warm) * (1 - warm / full) / (100 * (1 if self._sun else 25) / 408) if full and 0xFFFF not in (full, warm) else -1
        if self._sun and full < 1000:
            self._gain(False)
        return ((NOTHING if full else 0.0) if light < 0 else _finely(light),)


class Ltr390(OnTwoWires):
    """UV light and daylight, one after the other."""

    def _now(self, day):
        self._day = day
        self.tell(0x00, self.one(0x00) & ~0x08 | (0 if day else 0x08))
        self.tell(0x05, 0 if day else 4)
        self.tell(0x04, self.one(0x04) & ~0x70 | (0x20 if day else 0))

    def begins(self):
        if self.one(0x06) >> 4 != 0xB:
            return False
        try:
            self.tell(0x00, 0x10)
        except OSError:
            pass  # it begins anew at once, before it has answered
        self.board.pause(0.01)
        self.tell(0x00, 0x02)
        self._seen = [NOTHING, NOTHING]
        self._now(False)
        self.board.pause(0.5)
        return True

    def looks(self):
        if not self.one(0x07) & 0x08:
            return None
        got = int.from_bytes(self.ask(0x0D if self._day else 0x10, 3), "little")
        self._seen[self._day] = near(0.6 * got) if self._day else got / 2300
        self._now(not self._day)
        return tuple(self._seen)


# How it stands, and how far something is.


class Mpu6050(OnTwoWires):
    def begins(self):
        if self.one(0x75) != 0x68:
            return False
        self.tell(0x6B, 0x80)
        self.board.pause(0.01)
        self.until(lambda: not self.one(0x6B) & 0x80)
        self.board.pause(0.1)
        self.tell(0x68, 7)
        self.board.pause(0.1)
        for register, value in ((0x19, 0), (0x1A, 0), (0x1B, 8), (0x1C, 0), (0x6B, 1)):
            self.tell(register, value)
        self.board.pause(0.1)
        return True

    def looks(self):
        return leans(*(one / 16384 * 9.80665 for one in struct.unpack(">hhh", self.ask(0x3B, 6))))


class Lis3dh(OnTwoWires):
    def begins(self):
        if self.one(0x0F) != 0x33:
            return False
        for register, value in ((0x20, 0x77), (0x23, 0x88), (0x22, 0x10), (0x1F, 0x80)):
            self.tell(register, value)
        self.board.pause(0.01)
        return True

    def looks(self):
        return leans(*(one / 16380 * 9.80665 for one in struct.unpack("<hhh", self.ask(0xA8, 6))))


class Adxl345(OnTwoWires):
    def begins(self):
        if self.one(0x00) != 0xE5:
            return False
        self.tell(0x2D, 8)
        self.board.pause(0.02)
        return True

    def looks(self):
        return leans(*(one * 0.004 * 9.80665 for one in struct.unpack("<hhh", self.ask(0x32, 6))))


class As5600(OnTwoWires):
    """The angle of a magnet that turns above it."""

    def begins(self):
        self.one(0x0B)
        return True

    def looks(self):
        return ((self.number(0x0E) & 0xFFF) * 360 / 4096 if self.one(0x0B) & 0x20 else NOTHING,)


class Vl53l0x(OnTwoWires):
    """How far something is, by light. Its maker gives no register map, only what to write: this list is ST's."""

    SETTINGS = bytes.fromhex(
        "ff01 0000 ff00 0900 1000 1100 2401 25ff 7500 ff01 4e2c 4800 3020 ff00 3009 5400 3104 3203 4083 4625 6000 2700 5006 5100 5296 5608 5730 6100 6200"
        " 6400 6500 66a0 ff01 2232 4714 49ff 4a00 ff00 7a0a 7b00 7821 ff01 2334 4200 44ff 4526 4605 4040 0e06 201a 4340 ff00 3403 3544 ff01 3104 4b09 4c05"
        " 4d04 ff00 4400 4520 4708 4828 6700 7004 7101 72fe 7600 7700 ff01 0d01 ff00 8001 01f8 ff01 8e01 0001 ff00 8000")

    def _all(self, *pairs):
        for register, value in pairs:
            self.tell(register, value)

    def begins(self):
        if self.one(0xC0) != 0xEE:
            return False
        self.tell(0x89, self.one(0x89) | 1)
        self._all((0x88, 0), (0x80, 1), (0xFF, 1), (0x00, 0))
        self._stop = self.one(0x91)
        self._all((0x00, 1), (0xFF, 0), (0x80, 0))
        self.tell(0x60, self.one(0x60) | 0x12)
        self.tell(0x44, 0, 32)
        self.tell(0x01, 0xFF)
        count, wide = self._spads()
        chosen, first = bytearray(self.ask(0xB0, 6)), 12 if wide else 0
        self._all((0xFF, 1), (0x4F, 0), (0x4E, 0x2C), (0xFF, 0), (0xB6, 0xB4))
        on = 0
        for i in range(48):
            if i < first or on == count:
                chosen[i // 8] &= ~(1 << i % 8) & 0xFF
            elif chosen[i // 8] >> i % 8 & 1:
                on += 1
        self.tell(0xB0, *chosen)
        self._all(*zip(self.SETTINGS[::2], self.SETTINGS[1::2]))
        self.tell(0x0A, 4)
        self.tell(0x84, self.one(0x84) & ~0x10)
        self.tell(0x0B, 1)
        budget = self._budget()
        self.tell(0x01, 0xE8)
        self._takes(budget)
        for step, how in ((1, 0x40), (2, 0)):
            self.tell(0x01, step)
            self.tell(0x00, 1 | how)
            self.until(lambda: self.one(0x13) & 7)
            self._all((0x0B, 1), (0x00, 0))
        self.tell(0x01, 0xE8)
        return True

    def _spads(self):
        self._all((0x80, 1), (0xFF, 1), (0x00, 0), (0xFF, 6))
        self.tell(0x83, self.one(0x83) | 4)
        self._all((0xFF, 7), (0x81, 1), (0x80, 1), (0x94, 0x6B), (0x83, 0))
        self.until(lambda: self.one(0x83))
        self.tell(0x83, 1)
        got = self.one(0x92)
        self._all((0x81, 0), (0xFF, 6))
        self.tell(0x83, self.one(0x83) & ~4)
        self._all((0xFF, 1), (0x00, 1), (0xFF, 0), (0x80, 0))
        return got & 0x7F, got >> 7

    def _steps(self):
        """What its measure is made of: which steps are on, and how long each takes, in millionths of a second."""
        steps, before, last = self.one(0x01), (self.one(0x50) + 1) * 2, (self.one(0x70) + 1) * 2

        def long(clocks, pulses):
            return (clocks * ((2304 * pulses * 1655 + 500) // 1000) + 500) // 1000

        def kept(register):
            got = self.number(register)
            return ((got & 0xFF) << (got >> 8)) + 1

        first, second = long(self.one(0x46) + 1, before), kept(0x51)
        third = kept(0x71) - (second if steps & 0x40 else 0)
        used = 1910 + 960 + (first + 590 if steps & 0x10 else 0) + (2 * (first + 690) if steps & 0x08 else first + 660 if steps & 0x04 else 0)
        return used + (long(second, before) + 660 if steps & 0x40 else 0), steps, second, last, long(third, last)

    def _budget(self):
        used, steps, _, _, third = self._steps()
        return used + (third + 550 if steps & 0x80 else 0)

    def _takes(self, budget):
        used, steps, second, last, _ = self._steps()
        if not steps & 0x80 or used + 550 > budget:
            return
        clock = (2304 * last * 1655 + 500) // 1000
        self.tell(0x71, *coded(((budget - used - 550) * 1000 + clock // 2) // clock + (second if steps & 0x40 else 0)))

    def looks(self):
        self._all((0x80, 1), (0xFF, 1), (0x00, 0), (0x91, self._stop), (0x00, 1), (0xFF, 0), (0x80, 0), (0x00, 1))
        self.until(lambda: not self.one(0x00) & 1)
        self.until(lambda: self.one(0x13) & 7)
        got = self.ask(0x14, 12)
        self.tell(0x0B, 1)
        return (NOTHING if got[0] >> 3 & 15 in (6, 9) else (got[10] << 8 | got[11]) / 10,)


def coded(clocks):
    """A time, as these sensors keep it: one byte, and how often it is doubled."""
    low, high = max(0, clocks - 1), 0
    while low > 0xFF:
        low, high = low >> 1, high + 1
    return high, low


class _FarAhead(OnTwoWires):
    """What ST's two newer ones have in common: registers with two bytes for a name."""

    MEANS = (255, 255, 255, 5, 2, 4, 1, 7, 3, 0, 255, 255, 9, 13, 255, 255, 255, 255, 10, 6, 255, 255, 11, 12)
    MODEL, SETTINGS = 0, b""

    def tell(self, register, *values):
        super().tell(register >> 8, register & 0xFF, *values)

    def ask(self, register, count=1):
        return super().ask((register >> 8, register & 0xFF), count)

    def _ready(self):
        return (self.one(0x31) & 1) == (not self.one(0x30) & 0x10)

    def _wakes(self):
        if self.number(0x10F) != self.MODEL:
            return False
        self.until(lambda: self.one(0xE5) & 1)
        for i, value in enumerate(self.SETTINGS):
            self.tell(0x2D + i, value)
        self.tell(0x87, 0x40)
        self.until(self._ready)
        for register, value in ((0x86, 1), (0x87, 0), (0x08, 9), (0x0B, 0)):
            self.tell(register, value)
        return True

    def _state(self):
        got = self.one(0x89) & 0x1F
        return self.MEANS[got] if got < len(self.MEANS) else got


class Vl53l1x(_FarAhead):
    MODEL = 0xEACC
    SETTINGS = bytes.fromhex(
        "0000000102000208000810010100000000ff000f0000000000200b0000020a2100000500000000c8000038ff010008000001cc0f01f10d0168008008b8000000000f89"
        "00000000000000010f0d0e0e000002c7ff9b000000010000")

    def begins(self):
        if not self._wakes():
            return False
        self.tell(0x87, 0x40)
        return True

    def looks(self):
        if not self._ready():
            return None
        state, far = self._state(), self.number(0x96)
        self.tell(0x86, 1)
        return (NOTHING if state else far / 10,)


class Vl53l4cd(_FarAhead):
    MODEL = 0xEBAA
    SETTINGS = bytes.fromhex(
        "1200001102000208000810010100000000ff000f0000000000200b000002142100000500000000c8000038ff010008000001cc0701f10500a000800838000000000f89"
        "000000000000000107050606000002c7ff9b000000010000")

    def begins(self):
        if not self._wakes():
            return False
        self.tell(0x24, 5, 0)
        clock = self.number(0x06)
        if not clock:
            return False
        long = 2304 * (0x40000000 // clock) >> 6
        self.tell(0x6C, 0, 0, 0, 0)
        for register, pulses in ((0x5E, 16), (0x61, 12)):  # 50 thousandths of a second for each look, one after the other
            by = long * pulses >> 6
            self.tell(register, *coded(((50000 - 2500 << 12) + (by >> 1)) // by))
        self.tell(0x87, 0x21)
        self.until(self._ready)
        self.tell(0x86, 1)
        return True

    def looks(self):
        if not self._ready():
            return None
        self.tell(0x86, 1)
        return (NOTHING if self._state() or not self.number(0x8C) >> 8 else self.number(0x96) / 10,)


class Vl6180x(_FarAhead):
    SETTINGS = bytes.fromhex(
        "020701 020801 009600 0097fd 00e300 00e404 00e502 00e601 00e703 00f502 00d905 00dbce 00dc03 00ddf8 009f00 00a33c 00b700 00bb3c 00b209 00ca09"
        " 019801 01b017 01ad00 00ff05 010005 019905 01a61b 01ac3e 01a71f 003000 001110 010a30 003f46 0031ff 004163 002e01 001b09 003e31 001424")

    def begins(self):
        if self.one(0x000) != 0xB4:
            return False
        if self.one(0x016) & 1:
            for i in range(0, len(self.SETTINGS), 3):
                self.tell(self.SETTINGS[i] << 8 | self.SETTINGS[i + 1], self.SETTINGS[i + 2])
            self.tell(0x016, 0)
        return True

    def looks(self):
        self.until(lambda: self.one(0x4D) & 1)
        self.tell(0x18, 1)
        self.until(lambda: self.one(0x4F) & 4)
        far = self.one(0x62)
        self.tell(0x15, 7)
        return (NOTHING if self.one(0x4D) >> 4 else far / 10,)


# Earth, electricity, weight, touch.


class StemmaSoil(OnTwoWires):
    KNOWN = (0x55, 0x46, *range(0x84, 0x8A), *range(0x90, 0x94))

    def _asks(self, base, what, count, wait):
        self.tell(base, what)
        self.board.pause(wait)
        return int.from_bytes(self.fetch(count), "big")

    def begins(self):
        self.tell(0, 0x7F, 0xFF)
        self.board.pause(0.01)
        self.until(lambda: self._asks(0, 1, 1, 0.001) in self.KNOWN, 0.1)
        return True

    def looks(self):
        touched = 0xFFFF
        for i in range(5):
            if touched == 0xFFFF:
                touched = self._asks(0x0F, 0x10, 2, 0.003 + i * 0.001)  # about 200 in the air, 1000 in wet earth
        warm = self._asks(0, 4, 4, 0.001)
        warm = (warm - (1 << 32 if warm >> 31 else 0)) / 65536
        return NOTHING if touched > 4095 else within(near((touched - 200) / 8), 0.0, 100.0), warm


class Ina219(OnTwoWires):
    steps = 1000  # small currents matter

    def begins(self):
        self.tell(5, 0x10, 0x00)
        self.tell(0, 0x39, 0x9F)
        self.board.pause(0.002)
        return True

    def looks(self):
        self.tell(5, 0x10, 0x00)  # a sudden load makes it forget this
        return self.number(4, ">h") / 10 / 1000, (self.number(2) >> 3) * 4 / 1000


class Hx711(Sensor):
    """A scale. Whatever lies on it when it starts counts as nothing."""

    def begins(self):
        got = []
        for _ in range(12):
            self.until(lambda: not self.board.level(self.pins[0]))
            one = self.board.weighs(*self.pins[:2])
            got += [one] if one is not None else []
            if len(got) == 5:
                self._empty, self._gram = _shared(sum(got), 5), 2100000 / self.full  # of a usual cell, with 1 mV for a volt: a true
                return True  # scale is set with a known weight
        return False

    def looks(self):
        got = None if self.board.level(self.pins[0]) else self.board.weighs(*self.pins[:2])
        return None if got is None else (near((got - self._empty) / self._gram),)


class Mpr121(OnTwoWires):
    """Twelve pads: the first one that is touched, from 1 on. 0: none."""

    def begins(self):
        self.tell(0x80, 0x63)
        self.board.pause(0.001)
        self.tell(0x5E, 0)
        if self.one(0x5D) != 0x24:
            return False
        for i in range(12):
            self.tell(0x41 + 2 * i, 12)
            self.tell(0x42 + 2 * i, 6)
        for register, value in ((0x2B, 1), (0x2C, 1), (0x2D, 0x0E), (0x2E, 0), (0x2F, 1), (0x30, 5), (0x31, 1), (0x32, 0), (0x33, 0), (0x34, 0), (0x35, 0),
                                (0x5B, 0), (0x5C, 0x10), (0x5D, 0x20), (0x5E, 0x8C)):
            self.tell(register, value)
        self.board.pause(0.02)
        return True

    def looks(self):
        got = self.number(0, "<H") & 0xFFF
        return ((got & -got).bit_length(),)


# Each by its name; and where one is by itself, when nobody said it.
ON_TWO_WIRES = {
    "bme280": (Bme280, 0x77), "bme680": (Bme680, 0x77), "sht31": (Sht31, 0x44), "sht40": (Sht40, 0x44), "scd40": (Scd40, 0x62), "mcp9808": (Mcp9808, 0x18),
    "mlx90614": (Mlx90614, 0x5A), "amg8833": (Amg8833, 0x69), "bh1750": (Bh1750, 0x23), "veml7700": (Veml7700, 0x10), "tsl2591": (Tsl2591, 0x29),
    "ltr390": (Ltr390, 0x53), "mpu6050": (Mpu6050, 0x68), "lis3dh": (Lis3dh, 0x18), "adxl345": (Adxl345, 0x53), "as5600": (As5600, 0x36),
    "vl53l0x": (Vl53l0x, 0x29), "vl53l1x": (Vl53l1x, 0x29), "vl53l4cd": (Vl53l4cd, 0x29), "vl6180x": (Vl6180x, 0x29), "stemmasoil": (StemmaSoil, 0x36),
    "ina219": (Ina219, 0x40), "mpr121": (Mpr121, 0x5A)}
ON_ITS_OWN = {"dht11": Dht, "dht22": Dht, "ds18b20": Ds18b20, "hx711": Hx711}


def sensor_on(board, part, known):
    """The one of this kind on these pins, the same for all its values. `known`: those that are there already."""
    if part.kind in ON_ITS_OWN:
        key = part.kind, tuple(part.pins[:2 if part.kind == "hx711" else 1])
        make = ON_ITS_OWN[part.kind]
        more = {}
    else:
        make, home = ON_TWO_WIRES[part.kind]
        more = {"address": int(part.of("address")) or home}
        key = part.kind, tuple(part.pins[:2]), more["address"]
    if key not in known:
        known[key] = make(board, part.kind, part.pins, part.of("to") if part.kind == "hx711" else 0, **more)
    return known[key]
