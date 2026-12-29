"""The parts on the pins of a Raspberry Pi or a Jetson, as their project in Chrysty says it. Nobody writes code for them.

    chrysty pins --code YOUR-CODE

The line sends what is wired, one part a line with a tab between its words (wiresOf in cloud/brain/wires.ts), and they stay
beside its key. The numbers are those of a Raspberry Pi's pins, GPIO5 is 5; on a Jetson, the ones at the same place:

    can     light   Turn the reading lamp on or off   switch    5          stays=1
    can     arm     Turn the arm, 0 to 180 degrees    servo     12         follows=0,low=0,high=100
    reads   damp    Humidity of the air, in %         bme280    2,3        address=119,which=1
    tells   bell    Somebody rang the bell            button    4
    screen                                            gc9a01    11,10,25,8,27

It does the same as the ready-made program of a small board (chrysty/ready/Ready), number for number: tests/test_pins.py
compares them. `Pins` is what the parts do. How a wire is reached is the business of a `Board`: `Linux` (pins_linux.py), or
`Pretend`, which has no hardware and remembers what each wire was told. Sensors: pins_senses.py. Screens: pins_screens.py.
Its camera, microphone and loudspeaker are those of the computer, as for every product (own.py, senses.py)."""

import argparse
import heapq
import math
import os
import signal
import sys
import threading
import time

from . import own
from .device import Journal, LineRefused, PairError, __version__, journal_path
from .pins_senses import AGAIN, ON_ITS_OWN, ON_TWO_WIRES, ON_VOLTS, QUICK, NotDone, near, on_volts, sensor_on, within
from .product import Product, _Look, _option, key_file

READY = 2  # the words of cloud/brain/wires.ts that this file knows (READY there): the line sends `wires` to a program that says so
LIB = f"ready/{READY}/python/{__version__}"
PROGRAM = "chrysty pins"  # one computer is one device, however it is started

# What its parts can do: how many pins, and what each is told ("?": it may be left out).
MOVES = {"switch": (1, "on", "bool"), "level": (1, "percent", "number"), "lights": (1, "color", "text"), "servo": (1, "degrees", "number"),
         "motor": (2, "speed", "number"), "wheels": (4, "way", "text")}
WAYS = ["forward", "backward", "left", "right", "roam"]
HELD = 560.0  # seconds that something moves at most: one call may take ten minutes
REST = 0.05  # and as long as a button trembles after each change
DARKER = (100, 50, 20, 5)
COLORS = {"red": 0xFF0000, "green": 0x00FF00, "blue": 0x0000FF, "white": 0xFFFFFF, "yellow": 0xFFD000, "orange": 0xFF7000, "purple": 0x9000FF,
          "violet": 0x7000FF, "pink": 0xFF50A0, "cyan": 0x00FFFF, "turquoise": 0x20E0C0, "warm": 0xFFA040, "black": 0, "off": 0, "on": 0xFFFFFF}


def _number(value, otherwise=0.0):
    try:
        number = float(value)
        return number if math.isfinite(number) else otherwise
    except (TypeError, ValueError):
        return otherwise


class Part:
    """One line of the wiring, and what the part does now."""

    def __init__(self, line):
        self.line = line
        self.what, self.name, self.about, self.kind, pins, more = (line.split("\t") + [""] * 6)[:6]
        self.pins = [int(_number(one)) for one in pins.split(",") if one.strip()][:8]
        self.more = {name: _number(value) for name, _, value in (one.partition("=") for one in more.split(",")) if name}
        self.flip, self.stays = bool(self.of("flip")), bool(self.of("stays"))
        self.rest = self.of("still")  # where it is still, or dark: 0, and 90 degrees for a servo that turns round and round
        self.now, self.last = self.rest, None  # what it does, and what it did when it was on the last time
        self.bright, self.darker = None, 0  # "dim": what it had before it was made darker, and how many steps ago
        self.ends, self.before = None, 0.0  # what goes on for a time, a light for one minute; and how it was before
        self.went = self.looked = self.moved = None  # what goes with a sensor: so many percent on its way, and when
        self.pressed, self.since = False, -math.inf  # a button
        self.number, self.every = None, 2.0  # a sensor: what it says now, and how often it is asked
        self.why = ""  # it can't be on these pins
        self.gone = False  # its wiring was changed: it does nothing any more

    def of(self, name, otherwise=0.0):
        return self.more.get(name, otherwise)

    def has(self, name):
        return name in self.more

    @property
    def turns(self):
        """It goes on moving until it is told to be still. An arm that stands where it was told doesn't."""
        return self.kind != "servo" or self.has("still")


def color_of(said):
    """A color as #rrggbb, or by its name: the same names as in the Playground (cloud/design/play.ts). None: it is none."""
    said = str(said).strip().lower()
    if said in COLORS:
        return COLORS[said]
    digits = said[2:] if said.startswith("0x") else said[1:] if said.startswith("#") else said
    if said.startswith("#") and len(digits) == 3:
        digits = "".join(one * 2 for one in digits)
    return int(digits, 16) if len(digits) == 6 and all(one in "0123456789abcdef" for one in digits) else None


def pulse_for(degrees):
    """The pulse that says an angle to a servo, in millionths of a second."""
    return 544 + within(degrees, 0, 180) * (2400 - 544) / 180


def full(part):
    """All the way on."""
    return 0xFFFFFF if part.kind == "lights" else (180 if part.has("still") else 90) if part.kind == "servo" else 100


def over(part):
    """"toggle": what it does next."""
    return part.rest if part.now != part.rest else full(part) if part.last is None else part.last


class Roaming:
    """"roam": it drives around by itself, and turns away from what its distance sensors see, in centimetres; None: nothing is
    seen there, or no sensor looks there. The same as on a board (Moves.h) and in the simulator."""

    def __init__(self):
        self.turn = 0  # 1 to the right, -1 to the left, 0 straight on
        self.since = 0.0  # for so many seconds
        self.back = 0.0  # so many seconds more backward
        self.last = -1  # which way it turned before
        self.least = 0.2  # so long it turns at least
        self.same = 0.0  # for so many seconds it drives, and what it sees stays the same: it is caught on a carpet's edge
        self.saw = (0, 0, 0)

    def roams(self, front, left, right, sides, passed):
        """What the two wheels do now, from -1 to 1."""
        ahead, l, r = (one if one is not None and one >= 0 else 400 for one in (front, left, right))
        self.since += passed
        if self.back > 0:
            self.back -= passed
            if self.back <= 0:
                self.since = 0.0
            return -0.5, -0.5
        if self.turn:
            # It goes on turning until there is room: longer than four seconds, and it is caught in a corner.
            if ahead > 45 and l > 24 and r > 24 and self.since >= self.least:
                self.turn, self.since, self.least, self.same = 0, 0.0, 0.2, 0.0
            elif self.since > 4:
                self.back, self.turn, self.since = 0.4, -self.turn, 0.0
            if self.back > 0:
                return -0.5, -0.5
            if self.turn:
                return 0.5 * self.turn, -0.5 * self.turn
        if ahead < 30 or l < 20 or r < 20:
            self.turn = self.last = (1 if l < r else -1) if sides and l != r else -self.last
            self.since = self.same = 0.0
            return 0.0, 0.0
        # It drives, so what it sees has to change. A sensor trembles by some of what it says, the more the farther.
        if any(abs(one - was) > 4 + 0.03 * one for one, was in zip((ahead, l, r), self.saw)):
            self.saw, self.same = (ahead, l, r), 0.0
        elif front is not None and front >= 0:
            self.same += passed
            if self.same > 2.5:
                self.turn = self.last = (1 if l < r else -1) if sides and abs(l - r) > 10 else -self.last
                self.back, self.least, self.same = 0.8, 1.0, 0.0
                return -0.5, -0.5
        speed = 0.5 if ahead < 70 else 0.7
        lean = 1 if l < 24 and l <= r else -1 if r < 24 else 0
        return speed * 0.4 if lean < 0 else speed, speed * 0.4 if lean > 0 else speed


def _each(color, change):
    """A color, with each of its three lights changed."""
    return sum(change(int(color) >> at & 0xFF) << at for at in (16, 8, 0))


def dimmed(part):
    """"dim": all of it, then half, a fifth, a twentieth, and all of it again. What is off goes on."""
    part.bright = full(part) if part.bright is None else part.bright
    part.darker = 0 if part.now == part.rest else (part.darker + 1) % 4
    share = DARKER[part.darker]
    if part.kind != "lights":
        return part.bright * share / 100
    return _each(part.bright, lambda one: max(1, (one * share + 50) // 100) if one else 0)


def followed(part, percent):
    """What goes with a sensor, "the knob sets the colour": what it does at so many percent. A light goes from red by green
    to blue and violet; or, with glow=1, gets as bright."""
    if part.kind == "servo":
        return near(percent * 1.8)
    if part.kind != "lights":
        return percent
    if part.of("glow"):
        part.bright = full(part) if part.bright is None else part.bright
        return _each(part.bright, lambda one: (one * percent + 50) // 100)
    turn = percent * 3
    less = 255 * (60 - abs(turn % 120 - 60)) // 60
    red = 255 if turn < 60 else less if turn < 120 else 0 if turn < 240 else less
    green = less if turn < 60 else 255 if turn < 180 else less if turn < 240 else 0
    blue = 0 if turn < 120 else less if turn < 180 else 255
    return red << 16 | green << 8 | blue


# ── The wires ───────────────────────────────────────────────────────────────


class Board:
    """What `Pins` needs of the computer it runs on. A pin is its number. What can't be raises NotDone, in words; a part that
    doesn't answer, OSError."""

    name = "this computer"

    def now(self):
        return time.monotonic()

    def pause(self, seconds):
        time.sleep(seconds)

    def waits(self, seconds, stopping):
        """Waits so long; False when somebody said stop."""
        return not stopping.wait(seconds)

    def takes(self, part):
        """Its pins are this part's from now on, dark and still. What somebody should know of it, in words, or ""."""
        raise NotImplementedError

    def free(self, part):
        """They are nobody's again."""

    def out(self, pin, on):
        """3.3 volts, or none."""

    def duty(self, pin, much):
        """So much of the time, from 0 to 255."""

    def pulse(self, pin, long):
        """So many millionths of a second, fifty times a second. 0: none."""

    def colors(self, pin, sent):
        """Small lights in a row: three bytes each, green first."""

    def level(self, pin):
        raise NotImplementedError

    def changes(self, seconds):
        """Waits so long for a button, or until `wake`: what changed meanwhile, as (when, pin, level)."""
        raise NotImplementedError

    def wake(self):
        pass

    def echo(self, asks, hears):
        """How long an ultrasonic sensor hears nothing of its own sound: millionths of a second, or None."""
        raise NotImplementedError

    def dht(self, pin, low):
        """The five bytes of a DHT, asked with its wire held low for so many seconds; None when they didn't come whole."""
        raise NotImplementedError

    def weighs(self, data, clock):
        """24 bits of an HX711, with their sign; None when it was held up."""
        raise NotImplementedError

    def warm(self, pin):
        """The degrees of the DS18B20 on this pin; None while it calculates."""
        raise NotImplementedError

    def two(self, sda, scl):
        """The two wires that parts share: talk(address, bytes, count) says the bytes, then reads so many."""
        raise NotImplementedError

    def spi(self, clock, sends, hears, chosen, hertz):
        """The quick wires: swap(bytes) gives as many as it sends. `hears` may be None."""
        raise NotImplementedError

    def sounds(self, part):
        """What to do so that it hears and speaks through these pins, or "": it does already."""
        return ""

    def close(self):
        pass


class Pretend(Board):
    """No hardware: it remembers what each wire was told, and plays what you give it. For tests, and for `chrysty pins
    --pretend`. With `clock`, time goes on only while something waits: at(5, fn) does something in its fifth second."""

    name = "a pretend board"

    def __init__(self, clock=None, say=None):
        self.clock, self._say = clock, say
        self.told, self.on = [], {}  # (when, pin, how, what), and what each pin has now
        self.levels, self.echoes, self.damp, self.weight, self.degrees = {}, {}, {}, {}, {}  # what its parts answer
        self.chips = {}  # on two wires, (sda, scl): {address: one with talk(bytes, count)}
        self.quick = {}  # on SPI, the pin that chooses it: a function of what it is sent
        self.broken, self.taken = {}, {}  # pins that can't be, and why; whose each pin is
        self._later, self._count, self._heard = [], 0, []
        self._change = threading.Condition()

    def at(self, when, fn):
        self._count += 1
        heapq.heappush(self._later, (when, self._count, fn))

    def now(self):
        return time.monotonic() if self.clock is None else self.clock

    def goes_on(self, seconds, stopping=None):
        end = self.clock + seconds
        while self._later and self._later[0][0] <= end:
            self.clock, _, fn = heapq.heappop(self._later)
            fn()
            if stopping is not None and stopping.is_set():
                return False
        self.clock = end
        return True

    def pause(self, seconds):
        if self.clock is None:
            time.sleep(seconds)
        else:
            self.goes_on(seconds)

    def waits(self, seconds, stopping):
        return super().waits(seconds, stopping) if self.clock is None else not stopping.is_set() and self.goes_on(seconds, stopping)

    def takes(self, part):
        for pin in part.pins:
            if pin in self.broken:
                raise NotDone(self.broken[pin])
            self.taken[pin] = part
        return ""

    def free(self, part):
        for pin in part.pins:
            if self.taken.get(pin) is part:
                del self.taken[pin]

    def _tell(self, pin, how, what):
        if self._say and self.on.get(pin) != (how, what):
            self._say(f"pin {pin}: {how} {what.hex() if isinstance(what, bytes) else what}")
        self.on[pin] = how, what
        self.told.append((self.now(), pin, how, what))

    def out(self, pin, on):
        self._tell(pin, "out", bool(on))

    def duty(self, pin, much):
        self._tell(pin, "duty", much)

    def pulse(self, pin, long):
        self._tell(pin, "pulse", long)

    def colors(self, pin, sent):
        self._tell(pin, "colors", bytes(sent))

    def level(self, pin):
        part = self.taken.get(pin)
        return self.levels.get(pin, not (part and part.kind == "button" and part.flip))  # nobody presses it

    def press(self, pin, level):
        """A wire that changes."""
        with self._change:
            self.levels[pin] = level
            self._heard.append((self.now(), pin, level))
            self._change.notify_all()

    def changes(self, seconds):
        with self._change:
            if self.clock is None and not self._heard:
                self._change.wait(seconds)
            heard, self._heard = self._heard, []
        return heard

    def wake(self):
        with self._change:
            self._change.notify_all()

    def echo(self, asks, hears):
        return self.echoes.get(hears)

    def dht(self, pin, low):
        return self.damp.get(pin)

    def weighs(self, data, clock):
        return self.weight.get(data)

    def warm(self, pin):
        if pin not in self.degrees:
            raise OSError("nobody answers")
        return self.degrees[pin]

    def two(self, sda, scl):
        return _PretendWires(self, (sda, scl))

    def spi(self, clock, sends, hears, chosen, hertz):
        return _PretendQuick(self, chosen)


class _PretendWires:
    def __init__(self, board, pins):
        self._board, self._pins = board, pins

    def talk(self, address, sent=b"", count=0):
        chip = self._board.chips.get(self._pins, {}).get(address)
        if chip is None:
            raise OSError("nobody answers")
        return chip.talk(bytes(sent), count)


class _PretendQuick:
    def __init__(self, board, chosen):
        self._board, self._chosen = board, chosen

    def swap(self, sent, hears=True):
        answers = self._board.quick.get(self._chosen)
        return answers(bytes(sent)) if answers else bytes(len(sent))


# ── What the parts do ───────────────────────────────────────────────────────


class Pins:
    """The parts of a project, on a board, for a product: what each can do, what it reads and what it tells. Its product
    learns them when the line says what is wired, also when that changes while it runs."""

    def __init__(self, product, board):
        self.product, self.board, self.parts = product, board, []
        self._body = product.device
        self._moving = threading.RLock()  # one at a time tells a part what to do
        self._learning = threading.Lock()
        self._text, self._wanted, self._began, self._look = "", None, False, None
        self._names, self._sensors, self._screen, self._thread = set(), {}, None, None
        self._says, self._lost_at, self._said = False, -math.inf, ""
        self._body.lib = LIB
        self._body.on_rules = self._heard
        product.on_stop(self.still)

    # What is wired.

    def _heard(self, message):
        """What the line says, or what was kept of it. The first time it is learned at once, so its first hello has it all."""
        self._look = message.get("look") or self._look
        if message and "wires" not in message:
            return  # nothing new about them
        self._wanted = str(message.get("wires") or "")
        if self._began:
            return self.board.wake()
        self._began = True
        self.learn()

    def learn(self, wires=None):
        """Another wiring: the parts that are the same go on as they were."""
        with self._learning:
            if wires is not None:
                self._wanted = wires
            text = self._wanted  # the line may say another one meanwhile: the next look sees that it isn't this one
            if text is None or text == self._text:
                return
            self._text, old = text, {part.line: part for part in self.parts}
            parts = [old.pop(line, None) or Part(line) for line in text.split("\n") if line.strip()]
            if self.parts and self._body._armed():
                self._body._stop("stop")  # nothing goes on moving while its wires are changed
            with self._moving:
                for part in old.values():
                    self._leaves(part)
                new = [part for part in parts if part not in self.parts]
                self.parts = parts
                for part in parts:
                    part.went = None
            for part in new:
                self._begins(part)
            self._offers()

    def _leaves(self, part):
        part.gone = True
        if part.what == "can" and not part.why:
            self._quietly(self.hold, part)
        if part.what == "screen" and self._screen:
            self._screen.close()
            self._screen = self._body.face = None
        self._quietly(self.board.free, part)
        self._sensors = {key: one for key, one in self._sensors.items() if not (key[0] == part.kind and list(key[1]) == part.pins[:len(key[1])])}

    def _quietly(self, fn, part):
        """What goes wrong with one part never holds up the others."""
        try:
            return fn(part)
        except (NotDone, OSError) as error:
            self._body._log(f"{part.name or part.what}: {error}")

    def _begins(self, part):
        try:
            if part.what == "sound":
                note = self.board.sounds(part)
            elif part.what in ("can", "reads", "tells", "screen"):
                note = getattr(self, f"_begins_{part.what}")(part)
            else:
                raise NotDone(NEWER)
            if note:
                self._body._log(f"{part.name or part.what}: {note}")
        except (NotDone, OSError) as error:
            part.why = str(error) or type(error).__name__
            self._body._log(f"{part.name or part.what}: {part.why}")

    def _takes(self, part, pins):
        if len(part.pins) < pins:
            raise NotDone("it isn't wired to its end: look at the wires in the Studio")
        return self.board.takes(part)

    def _begins_can(self, part):
        if part.kind not in MOVES:
            raise NotDone(NEWER)
        note = self._takes(part, MOVES[part.kind][0])
        if part.kind not in ("servo", "wheels"):  # a servo stands where it stands until it is told more
            self.put(part, 0)
        return note

    def _begins_tells(self, part):
        if part.kind != "button":
            raise NotDone(NEWER)
        return self._takes(part, 1)

    def _begins_reads(self, part):
        kind = part.kind
        if kind not in ON_ITS_OWN and kind not in ON_TWO_WIRES and kind not in ON_VOLTS and kind not in ("button", "distance"):
            raise NotDone(NEWER)
        if kind in ON_VOLTS:
            note = self.board.takes(part) if part.has("adc") else ""
            part.number, part.every = on_volts(part, self.board), 2.0
            return note
        note = self._takes(part, 2 if kind in ON_TWO_WIRES or kind in ("distance", "hx711") else 1)
        if kind == "button":
            part.every = 0.2
        elif kind == "distance":
            part.number, part.every = lambda: self._far(part), 0.5
        else:
            sensor, which = sensor_on(self.board, part, self._sensors), int(part.of("which"))
            part.number, part.every = lambda: self._measures(part, sensor, which), 0.5 if kind in QUICK else 2.0
        return note

    def _begins_screen(self, part):
        from .pins_screens import Wired

        if part.kind not in Wired.KINDS:
            raise NotDone(NEWER)
        note = self._takes(part, 2 if part.kind in Wired.SMALL else 4)
        self._screen = self._body.face = Wired(part, self.board, self._body._log)
        if self._look:
            self._screen.look(self._look)
        self._screen.shows()
        return note

    def _far(self, part):
        """In cm: how long its sound takes there and back."""
        took = self.board.echo(*part.pins[:2])
        return near(took / 58) if took else None

    def _measures(self, part, sensor, which):
        value = sensor.says(which)
        if sensor.why and not sensor.told:
            sensor.told = True
            self._body._log(f'reads "{part.name}": {sensor.why}')
        return value

    def _asked(self, part):
        """What a sensor says now, corrected: "the scale says 480, but 500 grams lie on it" counts from then on. A share stays
        between 0 and `most`, and an angle begins anew after a whole turn."""
        value = part.number()
        if value is None or value != value:
            return None
        if part.has("by") or part.has("plus"):
            value, most, steps = value * part.of("by", 1.0) + part.of("plus"), part.of("most"), 1000 if part.kind == "ina219" else 10
            if most > 0:
                value = within(value, 0.0, most)
            if part.kind == "as5600":
                value %= 360
            value = near(value * steps) / steps
        return value

    def _offers(self):
        """What the line hears of it. It is written on a sheet of its own, and laid in the place of the old one at once: the
        line's own thread reads there."""
        sheet, body = Product(log=False, program=PROGRAM), self._body
        for part in self.parts:
            try:
                if part.what == "can":
                    self._can(sheet.device, part)
                elif part.what == "reads":
                    sheet.device.declare_reading(part.name, about=part.about)
                    look = (lambda one=part: one.why) if part.why else (lambda one=part: self._down(one)) if part.kind == "button" else lambda one=part: self._asked(one)
                    sheet._looks[part.name] = _Look(part.name, look, 60.0 if part.why else part.every)
                elif part.what == "tells":
                    sheet.device.declare_event(part.name, about=part.about)
            except ValueError as error:
                body._log(f"{part.name}: {error}")
        old, self._names = self._names, set(sheet.device._commands) | set(sheet._looks)
        body._commands = {**sheet.device._commands, **{name: one for name, one in body._commands.items() if name not in old}}
        body._declared, body._declared_readings, self.product._looks = sheet.device._declared, sheet.device._declared_readings, sheet._looks
        with body._wake:  # what it no longer measures is forgotten
            for name in (old - set(sheet._looks)) & set(body._readings):
                body._readings.pop(name)
                body._unsent.pop(name, None)
        if body.senses:
            body.senses.offer()
        elif body.face:
            body.senses = own.Own(self.product, None, None)
        if body.started:
            body.again()

    # What it is told.

    def _can(self, body, part):
        _, arg, takes = MOVES.get(part.kind, (0, "", ""))
        seconds, wheels = part.of("seconds"), part.kind == "wheels"
        does, args, kinds, values = self._told, (arg, "seconds"), (takes, "number?"), None
        if part.why:
            does, args, kinds = self._cannot, (), ()
        elif wheels:
            does, values = self._drives, {"way": WAYS}
        elif part.kind == "servo" and part.has("to"):
            does, args, kinds = self._there_and_back, (), ()
        elif seconds:
            does, args, kinds = self._for_a_time, (), ()
        limit = 600 if wheels else within(int(seconds) + 30, 90, 600) if seconds else 600
        body.command(part.name, about=part.about, risky=True if part.of("asks") else None, moves=not part.stays or wheels, limit=limit,
                     args=args, kinds=kinds, values=values)(lambda **given: does(part, **given))

    def _cannot(self, part):
        raise NotDone(part.why)

    def _may(self, part):
        """Somebody may have said stop, or changed its wires, just before it is told."""
        if part.gone:
            raise NotDone("its wires have just been changed. Say it again")
        return part.stays and part.kind != "wheels" or not self.product.stopping.is_set()

    def _told(self, part, seconds=None, **given):
        """What it is told each time, and for how long, when somebody says so: then it is as it was before. What moves waits
        here for its end, and Stop ends it; a light goes on by itself."""
        value, seconds = given.get(MOVES[part.kind][1]), within(_number(seconds), 0.0, 1e6)
        with self._moving:
            if not self._may(part):
                return
            before = part.now if part.ends is None else part.before
            if value == "toggle":
                self.put(part, over(part), True)
            elif value == "dim" and part.kind in ("lights", "level"):
                self.put(part, dimmed(part), True)
            else:
                self.put(part, self._means(part, value))
            part.ends = None
            if seconds and part.stays:
                part.before, part.ends = before, self.board.now() + seconds
                self.board.wake()
        if seconds and not part.stays and self.board.waits(min(seconds, HELD), self.product.stopping):
            self._then(part, before, True)

    def _means(self, part, value):
        if part.kind == "lights":
            color = color_of("" if value is None else value)
            if color is None:
                raise NotDone("the color is said as #rrggbb, like #ff8800")
            return color
        if part.kind == "switch":
            return float(value.strip().lower() == "true" if isinstance(value, str) else bool(value))
        return _number(value)

    def _then(self, part, value, turns=False):
        with self._moving:
            if self._may(part):
                self.put(part, value, turns)

    def _drives(self, part, way=None, seconds=None):
        way, speed = _option("way", WAYS, way), part.of("speed", 70)
        if way == "roam":
            return self._roams(part, speed / 0.7, within(_number(seconds, 570.0), 0.1, 570.0))
        with self._moving:
            if not self._may(part):
                return
            self.drive(part, -speed if way in ("backward", "left") else speed, -speed if way in ("backward", "right") else speed)
        self.board.waits(within(_number(seconds, 1.0), 0.1, 60.0), self.product.stopping)
        with self._moving:
            if not part.gone:
                self.drive(part, 0, 0)

    def _roams(self, part, fast, seconds):
        """It drives around by itself until its time is over, or somebody says stop. Its eyes are asked one after the other:
        each waits for its own echo."""
        eyes = {int(one.of("side") or 0): one for one in self.parts if one.what == "reads" and one.number and not one.why}
        if 1 not in eyes:
            raise NotDone("it has no distance sensor that looks to the front")
        state, begun = Roaming(), self.board.now()
        last = begun
        while self.board.now() - begun < seconds:
            far = [self._asked(eyes[side]) if side in eyes else None for side in (1, 2, 3)]
            now = self.board.now()
            left, right = state.roams(*far, 2 in eyes and 3 in eyes, now - last)
            last = now
            with self._moving:
                if not self._may(part):
                    break
                self.drive(part, left * fast, right * fast)
            if not self.board.waits(0.05, self.product.stopping):
                break
        with self._moving:
            if not part.gone:
                self.drive(part, 0, 0)

    def _there_and_back(self, part):
        """There, and back when it has a time."""
        seconds = part.of("seconds")
        self._then(part, part.of("to", 90))
        goes_on = self.board.waits(seconds or 0.5, self.product.stopping)
        if seconds and (goes_on or part.stays):
            self._then(part, part.of("from", part.rest))
            self.board.waits(0.5, self.product.stopping)

    def _for_a_time(self, part):
        seconds = part.of("seconds")
        with self._moving:
            if not self._may(part):
                return
            self.put(part, full(part))
            if part.stays:  # it goes off by itself, and meanwhile the others go on. Called again, its time begins anew
                part.before, part.ends = part.rest, self.board.now() + seconds
                return self.board.wake()
        self.board.waits(min(seconds, HELD), self.product.stopping)  # a pump, a wheel that gives out food
        with self._moving:
            if not part.gone:
                self.put(part, part.rest)

    # How it is told.

    def put(self, part, value, turns=False):
        """`turns`: "toggle" or "dim" says it, so what it was told before still counts."""
        pins, flip, board = part.pins, part.flip, self.board
        if part.kind == "switch":
            board.out(pins[0], (value != 0) != flip)
        elif part.kind == "level":
            board.duty(pins[0], within(int((100 - value if flip else value) * 2.55), 0, 255))
        elif part.kind == "servo":
            board.pulse(pins[0], pulse_for(180 - value if flip else value))
        elif part.kind == "motor":
            self.turn(*pins[:2], -value if flip else value)
        elif part.kind == "lights":  # all of them the same: they take green first
            color = int(value)
            board.colors(pins[0], bytes([color >> 8 & 0xFF, color >> 16, color & 0xFF]) * int(within(part.of("count", 1), 1, 300)))
        part.now = value
        if value != part.rest:
            part.last = value
            if not turns:
                part.bright, part.darker = value, 0
        self._moves()

    def turn(self, one, other, speed):
        """How a motor turns: 0 is still, 100 full speed, and less than 0 the other way. Its driver takes two pins."""
        much = within(int(abs(speed) * 2.55), 0, 255)
        for pin, on in ((one, speed > 0), (other, speed < 0)):
            self.board.duty(pin, much if on else 0)

    def drive(self, part, left, right):
        way = -1 if part.flip else 1
        part.now = 1.0 if left or right else 0.0
        self._moves()
        self.turn(*part.pins[:2], left * way)
        self.turn(*part.pins[2:4], right * way)

    def hold(self, part):
        """Somebody said stop, or the line is gone. An arm holds what it holds; what turns round and round stops."""
        if part.kind == "wheels":
            self.drive(part, 0, 0)
        elif part.turns:
            self.put(part, part.rest)

    def still(self, why="stop"):
        with self._moving:
            if why == "line_lost":
                self._lost_at = time.monotonic()
            for part in self.parts:
                if part.what == "can" and not part.stays and not part.why:
                    part.went = part.moved = None
                    self._quietly(self.hold, part)

    def _moves(self):
        """What goes on moving after it was told, a motor that turns, an arm that goes with a knob, is stopped as well when the
        line goes quiet: so the device has to know it."""
        now = self.board.now()
        on = any(part.what == "can" and not part.gone and not part.why and (part.kind == "wheels" or not part.stays)
                 and (part.now != part.rest if part.turns else part.moved is not None and now - part.moved < 2) for part in self.parts)
        if on != self._says:
            self._says = on
            self.product.moving(on)

    # What goes by itself.

    def follow(self, part, value):
        """The sensor says this now. As it is switched on nothing moves: it goes with what changes. A knob at rest trembles."""
        low, high = part.of("low"), part.of("high", 100)
        if value is None or value != value or low == high:
            return
        percent, was = int(near(100 * within((value - low) / (high - low), 0.0, 1.0))), part.went
        if was is None:
            part.went = percent
        if was is None or percent == was or (abs(percent - was) < 2 and percent not in (0, 100)):
            return
        part.went, part.ends, part.moved = percent, None, self.board.now()
        self.put(part, followed(part, percent), bool(part.of("glow")))

    def _goes_with(self, part, now):
        """"The knob turns the arm": a knob is looked at twenty times a second, the weather now and then. What moves does it
        only while the line is there, where Stop works. Seconds until its next look."""
        if not part.stays and not (self.product.connected and self._body._last_news > self._lost_at):
            part.went = None
            return 0.25
        measured, at = [one for one in self.parts if one.what == "reads"], int(part.of("follows"))
        by = measured[at] if 0 <= at < len(measured) else None
        if not by or by.why or not by.number or part.why:
            return 1.0
        every = 0.05 if by.kind in ON_VOLTS else by.every
        if part.looked is not None and now - part.looked < every:
            return every - (now - part.looked)
        part.looked = now
        value = self._quietly(self._asked, by)
        with self._moving:
            if not part.gone and (part.stays or self._body._last_news > self._lost_at):
                self._quietly(lambda one: self.follow(one, value), part)
        return every

    def _down(self, part):
        return self.board.level(part.pins[0]) == part.flip

    def _hears(self, part, at, pressed):
        """A button, at the moment it is pressed: once, however much it trembles."""
        if at - part.since < REST or pressed == part.pressed:
            return
        part.pressed, part.since = pressed, at
        if pressed:
            self.product.happened(part.name)

    def turn_once(self, changes=()):
        """One look at everything that goes by the clock, after what the buttons did. Seconds until the next one."""
        if self._wanted not in (None, self._text):
            self.learn()
        now, wait = self.board.now(), 1.0
        for part in self.parts:
            if part.ends is not None:
                with self._moving:
                    if part.ends is not None and now >= part.ends:
                        part.ends = None
                        self._quietly(lambda one: self.put(one, one.before, True), part)
                    wait = wait if part.ends is None else min(wait, part.ends - now)
            if part.what == "can" and part.has("follows"):
                wait = min(wait, self._goes_with(part, now))
            if part.what == "tells" and not part.why:
                for at, pin, level in changes:
                    if pin == part.pins[0]:
                        self._hears(part, at, level == part.flip)
                self._hears(part, now, self._down(part))
                if now - part.since < REST:
                    wait = min(wait, REST - (now - part.since))
        with self._moving:
            self._moves()
        return max(0.0, wait)

    def start(self):
        self._thread = threading.Thread(target=self._run, name="chrysty-pins", daemon=True)
        self._thread.start()
        return self

    def _run(self):
        wait = 0.0
        while not self._body.over.is_set():
            try:
                wait = self.turn_once(self.board.changes(wait))
            except Exception as error:  # said once, and it goes on: the lights that have a time still go off
                wait, words = AGAIN / 10, f"{type(error).__name__}: {error}"
                if words != self._said:
                    self._said = words
                    self._body._log(words)

    def close(self):
        """Its program ends: nothing is left on, or moving, behind it."""
        if self._thread and self._thread is not threading.current_thread():
            self.board.wake()
            self._thread.join(2.0)
        with self._moving:
            for part in self.parts:
                if part.what == "can" and not part.why and not part.gone:
                    if part.kind in ("servo", "wheels"):
                        self._quietly(self.hold, part)
                    else:
                        self._quietly(lambda one: self.put(one, one.rest), part)
                part.gone = True
        self.board.close()


NEWER = "this version doesn't know such a part. Get the newest one: pip install -U chrysty"


# ── chrysty pins ────────────────────────────────────────────────────────────


def device(board, about="", log=None):
    """The product and its pins, ready to start."""
    product = Product(about or f"{board.name[:1].upper()}{board.name[1:]}", log=log)
    body = product.device
    body.program, body.key_file = PROGRAM, key_file(PROGRAM)
    body.journal = Journal(journal_path(body.key_file))
    return product, Pins(product, board)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="chrysty pins", description="The parts on the pins of this Raspberry Pi or Jetson, as your project in the Studio "
                                     "says what is wired. Its camera, microphone and loudspeaker too, when it has them.")
    parser.add_argument("--code", help="the code from the Studio (Connect a device): the first time only")
    parser.add_argument("--line", help="the line's address, when the Studio says another one")
    parser.add_argument("--about", default="", help="what it is, in a sentence")
    parser.add_argument("--face", action="store_true", help="its face on the screen of this computer (one that is wired shows it by itself)")
    parser.add_argument("--senses", action="store_true", help='it notices things by itself, all the time: pip install "chrysty[senses]>=1", then chrysty senses')
    parser.add_argument("--offline", action="store_true", help='it goes on talking without internet: pip install "chrysty[senses]>=1", then chrysty senses')
    parser.add_argument("--no-camera", action="store_true", help="it doesn't see")
    parser.add_argument("--no-voice", action="store_true", help="it doesn't hear or speak")
    parser.add_argument("--pretend", action="store_true", help="on any computer: nothing is wired, it says what each pin would do")
    args = parser.parse_args(argv)
    if args.pretend:
        board, has = Pretend(say=lambda text: print(f"chrysty: {text}", flush=True)), {}
    else:
        from .pins_linux import Linux, computer_has

        try:
            board, has = Linux(), computer_has()
        except NotDone as error:
            return f"chrysty pins: {error}"
    product, pins = device(board, args.about)
    camera = None if args.no_camera else has.get("camera")
    talks = not args.no_voice and has.get("microphone") and has.get("speaker")
    try:
        if args.senses and not args.offline and (talks or camera is not None):
            product.senses(camera=camera, microphone=has.get("microphone") if talks else None, speaker=has.get("speaker") if talks else None)
        elif args.offline:
            if not talks:
                return "chrysty pins: --offline needs a microphone and a loudspeaker. Plug them in, or start it without --offline"
            product.senses(camera=camera, microphone=has["microphone"], speaker=has["speaker"], offline=True)
        else:
            if camera is not None:
                product.sees(camera)
            if talks:
                product.hears(has["microphone"])
                product.speaks(has["speaker"])
        if args.face:
            product.face()
        its = [word for word, on in (("its camera", camera is not None), ("its microphone and its loudspeaker", talks)) if on]
        if its:
            product.device._log(f"it uses {' and '.join(its)}. Without: --no-camera, --no-voice")
        # Stopped by the system (a service, a shutdown): it is over in the same way as with Ctrl+C, so nothing stays on.
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        pins.start()
        product.start(code=args.code or os.environ.get("CHRYSTY_CODE"), line=args.line)
    except (PairError, LineRefused) as error:
        return f"chrysty pins: {error}"
    finally:
        product.close()
        pins.close()
    return 0
