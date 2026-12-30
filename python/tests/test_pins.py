"""The parts on the pins of a Raspberry Pi or a Jetson (chrysty/pins.py), with no hardware:

    cd python && py -3 -m unittest tests.test_pins -v

On a pretend board: what each kind of part does, against the same numbers as the ready-made program of a small board
(cloud/test/ready-board.test.ts, ready-made.test.ts, ready.cpp), and each sensor from the bytes in its registers, with the
worked examples of its datasheet where it has one. On a pretend Linux: the bytes that go to the kernel, taken apart here
again by its own headers (include/uapi/linux/gpio.h, i2c-dev.h, spidev.h). And with a pretend line: Stop, a line that goes
quiet, and wires that change while it runs."""

import argparse
import ctypes
import errno
import math
import os
import struct
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from chrysty import Product, __version__, pins as its, pins_linux as linux, pins_screens as screens, pins_senses as senses, start  # noqa: E402
from chrysty import doctor  # noqa: E402
from chrysty.pins import Part, Pins, Pretend  # noqa: E402
from tests.test_device import FakeLine  # noqa: E402

LIGHTS = "can\tstrip\tThe strip\tlights\t10\tstays=1"


class PinsTest(unittest.TestCase):
    def setUp(self):
        patched = mock.patch.dict(os.environ, {"CHRYSTY_HOME": tempfile.mkdtemp(), "CHRYSTY_CODE": "", "CHRYSTY_LINE": "", "CHRYSTY_STUDIO": "http://127.0.0.1:9",
                                               "CHRYSTY_CAMERA": "off", "CHRYSTY_MICROPHONE": "off", "CHRYSTY_SPEAKER": "off", "CHRYSTY_SCREEN": "off"})
        patched.start()
        self.addCleanup(patched.stop)
        self.said = []

    def wired(self, *lines, board=None):
        """These parts on a pretend board, whose time goes on only while something waits."""
        self.board = board or Pretend(clock=100.0)
        self.product = Product("A lamp", log=self.said.append, program="pins")
        self.pins = Pins(self.product, self.board)
        self.addCleanup(self.product.close)
        self.pins.learn("\n".join(lines))
        return self.pins

    def do(self, name, **args):
        self.product.stopping.clear()  # as the kit does before each one
        return self.product.device._do({"name": name, "args": args})

    def does(self, name, **args):
        self.assertEqual(self.do(name, **args), {"ok": True, "v": None}, (name, args))

    def color(self):
        how, sent = self.board.on[10]
        self.assertEqual((how, sent[:3] * (len(sent) // 3)), ("colors", sent), "all of them the same")
        return bytes([sent[1], sent[0], sent[2]]).hex()

    def reads(self, name):
        return self.product._looks[name].fn()


# ── What the parts do ───────────────────────────────────────────────────────


class Moves(PinsTest):
    def test_a_switch(self):
        self.wired("can\tlamp\tThe lamp\tswitch\t5\tstays=1", "can\theater\tThe heater\tswitch\t6\tflip=1,stays=1")
        self.assertEqual([self.board.on[5], self.board.on[6]], [("out", False), ("out", True)], "dark after the start; a relay that takes a low is off with a high")
        for value, on in ((True, True), (False, False), ("toggle", True), ("toggle", False), ("true", True), (0, False)):
            self.does("lamp", on=value)
            self.does("heater", on=value)
            self.assertEqual([self.board.on[5], self.board.on[6]], [("out", on), ("out", not on)], value)

    def test_a_level_takes_the_same_steps_as_the_small_board(self):
        self.wired("can\tfan\tThe fan\tlevel\t13\t", "can\tglow\tA light\tlevel\t12\tflip=1,stays=1")
        for percent, much in ((100, 254), (50, 127), (30, 76), (1, 2), (0, 0), (140, 255), (-5, 0)):  # int(percent * 2.55), as in Moves.h
            self.does("fan", percent=percent)
            self.assertEqual(self.board.on[13], ("duty", much), percent)
        self.does("glow", percent=30)
        self.assertEqual(self.board.on[12], ("duty", 178), "the other way round: 70 %")

    def test_lights_take_a_color_and_green_comes_first(self):
        self.wired(LIGHTS + ",count=3")
        self.assertEqual(self.board.on[10], ("colors", bytes(9)), "dark after the start")
        self.does("strip", color="toggle")
        self.assertEqual(self.color(), "ffffff")
        self.does("strip", color="toggle")
        self.assertEqual(self.color(), "000000")
        self.does("strip", color="Turquoise")
        self.assertEqual(self.board.on[10], ("colors", bytes.fromhex("e020c0") * 3))
        self.does("strip", color="#f80")
        self.assertEqual(self.color(), "ff8800")
        answer = self.do("strip", color="reddish")
        self.assertFalse(answer["ok"])
        self.assertIn("#rrggbb", answer["err"])
        self.assertEqual(self.color(), "ff8800", "a color that nobody knows changes nothing")
        self.assertEqual([its.color_of(one) for one in ("0x20e0c0", "20E0C0", " red ", "#12345", "", "off")], [0x20E0C0, 0x20E0C0, 0xFF0000, None, None, 0])

    def test_dim_goes_down_in_four_steps_and_toggle_keeps_it(self):
        self.wired(LIGHTS, "can\tglow\tA light\tlevel\t12\tstays=1")
        self.does("strip", color="Turquoise")
        seen = []
        for _ in range(5):
            self.does("strip", color="dim")
            seen.append(self.color())
        self.assertEqual(seen, ["107060", "062d26", "020b0a", "20e0c0", "107060"], "the very numbers of ready-board.test.ts")
        for _ in range(2):
            self.does("strip", color="toggle")
        self.assertEqual(self.color(), "107060", "off and on again it stays as dark as it was")
        self.does("strip", color="dim")
        self.assertEqual(self.color(), "062d26")
        self.does("glow", percent=80)
        seen = []
        for _ in range(4):
            self.does("glow", percent="dim")
            seen.append(self.pins.parts[1].now)
        self.assertEqual(seen, [40, 16, 4, 80], "100, 50, 20, 5 of a hundred")
        self.does("glow", percent=0)
        self.does("glow", percent="dim")
        self.assertEqual(self.pins.parts[1].now, 80, "what is off goes on")

    def test_an_arm_stands_where_it_is_told_and_goes_back(self):
        self.wired("can\tlid\tThe lid\tservo\t12\t")
        self.assertNotIn(12, self.board.on, "it isn't moved as it starts")
        for degrees, long in ((0, 544), (90, 1472), (180, 2400), (200, 2400)):  # as the library of small boards says it
            self.does("lid", degrees=degrees)
            self.assertEqual(self.board.on[12], ("pulse", long))
        self.does("lid", degrees=120)
        for degrees in (0, 120):
            self.does("lid", degrees="toggle")
            self.assertAlmostEqual(self.board.on[12][1], 544 + degrees * 1856 / 180)
        self.product.device._stop("stop")
        self.assertAlmostEqual(self.board.on[12][1], 544 + 120 * 1856 / 180, msg="an arm holds what it holds")

    def test_one_that_turns_round_and_round_is_still_at_ninety(self):
        self.wired("can\twheel\tThe wheel\tservo\t13\tstill=90")
        self.does("wheel", degrees=180)
        self.assertEqual(self.board.on[13], ("pulse", 2400))
        self.assertTrue(self.product.device._moving, "it goes on after it was told, so the kit has to know")
        self.product.device._stop("stop")
        self.assertEqual(self.board.on[13], ("pulse", 1472))
        self.assertFalse(self.product.device._moving)
        self.does("wheel", degrees="toggle")
        self.assertEqual(self.board.on[13], ("pulse", 2400), "on again, as it was")

    def test_a_servo_with_a_time_goes_there_and_back(self):
        self.wired("can\tfeed\tGives food\tservo\t12\tseconds=1.5,to=90,from=10")
        self.does("feed")
        self.assertEqual([(when - 100, round(what)) for when, _, _, what in self.board.told], [(0, 1472), (1.5, round(544 + 10 * 1856 / 180))])

    def test_a_motor_turns_both_ways(self):
        self.wired("can\tbelt\tThe belt\tmotor\t5,6\t", "can\tback\tTurned round\tmotor\t7,8\tflip=1")
        for speed, one, other in ((60, 153, 0), (-60, 0, 153), (0, 0, 0)):
            self.does("belt", speed=speed)
            self.does("back", speed=speed)
            self.assertEqual([self.board.on[pin][1] for pin in (5, 6, 7, 8)], [one, other, other, one], speed)

    def test_two_wheels_drive_for_a_time(self):
        self.wired("can\tdrive\tDrive\twheels\t5,6,7,8\tspeed=60,asks=1")
        self.assertIs(self.product.device._commands["drive"].risky, True)
        for way, left, right in (("forward", (153, 0), (153, 0)), ("backward", (0, 153), (0, 153)), ("left", (0, 153), (153, 0)), ("right", (153, 0), (0, 153))):
            self.board.told.clear()
            begun = self.board.now()
            self.does("drive", way=way, seconds=2)
            self.assertEqual([(when - begun, pin, much) for when, pin, _, much in self.board.told],
                             [(0, 5, left[0]), (0, 6, left[1]), (0, 7, right[0]), (0, 8, right[1])] + [(2, pin, 0) for pin in (5, 6, 7, 8)], way)
        self.assertIn("one of", self.do("drive", way="up")["err"])
        self.board.told.clear()
        self.does("drive", way="forward")
        self.assertEqual(self.board.now() - self.board.told[0][0], 1.0, "a second, when nobody says")

    def test_it_drives_around_and_turns_away(self):
        self.wired("can\tdrive\tDrive\twheels\t5,6,7,8\t")
        self.assertIn("no distance sensor", self.do("drive", way="roam", seconds=1)["err"])
        self.wired("can\tdrive\tDrive\twheels\t5,6,7,8\t", "reads\teyes\tHow far\tdistance\t20,21\tside=1", "reads\tone\tHow far\tdistance\t22,23\tside=2", "reads\tother\tHow far\tdistance\t24,25\tside=3")
        begun = self.board.now()
        far = {20: lambda now: 100 if now < 1 else 20 if now < 2 else 100, 22: lambda now: 22, 24: lambda now: 200}
        self.board.echo = lambda out, back: far[out](self.board.now() - begun) * 58
        self.board.told.clear()
        self.does("drive", way="roam", seconds=3)
        ways = []
        for when, pin, _, much in self.board.told:
            ways.append((round(when - begun, 2), pin, much))
        first = {pin: much for when, pin, much in ways[:4]}
        self.assertEqual((first[5], first[7] < first[5], first[6], first[8]), (178, True, 0, 0), "the left wall is near: it leans to the right")
        turns = [when for when, pin, much in ways if pin == 8 and much > 0]
        self.assertTrue(turns and 1 <= turns[0] < 1.3, "something is in the way: it turns to the right, where there is room")
        self.assertEqual([self.board.on[pin][1] for pin in (5, 6, 7, 8)], [0, 0, 0, 0], "and at the end it stands")

    def test_what_has_a_time_stops_by_itself(self):
        self.wired("can\tpump\tThe pump\tswitch\t5\tseconds=3", "can\thall\tThe light in the hall\tswitch\t6\tseconds=60,stays=1")
        self.board.told.clear()
        self.does("pump")
        self.assertEqual([(when - 100, what) for when, _, _, what in self.board.told], [(0, True), (3, False)])
        self.does("hall")
        self.assertEqual((self.board.now(), self.board.on[6]), (103, ("out", True)), "a light: the others go on meanwhile")
        self.board.pause(40)
        self.pins.turn_once()
        self.does("hall")  # once more: its minute begins anew
        self.board.pause(59.9)
        self.assertAlmostEqual(self.pins.turn_once(), 0.1)
        self.assertEqual(self.board.on[6], ("out", True))
        self.board.pause(0.1)
        self.pins.turn_once()
        self.assertEqual(self.board.on[6], ("out", False))

    def test_for_so_many_seconds_and_then_as_it_was(self):
        self.wired(LIGHTS, "can\tfan\tThe fan\tlevel\t13\t")
        self.does("strip", color="#102030")
        self.does("strip", color="red", seconds=5)
        self.does("strip", color="blue", seconds=5)
        self.assertEqual(self.color(), "0000ff")
        self.board.pause(5)
        self.pins.turn_once()
        self.assertEqual(self.color(), "102030", "as it was before the first one")
        self.does("fan", percent=20)
        self.does("fan", percent=100, seconds=4)
        self.assertEqual((self.board.now(), self.board.on[13]), (109, ("duty", 51)))

    def test_stop_ends_what_moves_and_leaves_the_lights(self):
        self.wired("can\tpump\tThe pump\tswitch\t5\tseconds=30", "can\tfan\tThe fan\tlevel\t13\t", "can\tdrive\tDrive\twheels\t20,21,22,23\t", LIGHTS)
        self.does("strip", color="red")
        self.does("fan", percent=100)
        self.board.at(102, lambda: self.product.device._stop("stop"))
        self.does("pump")
        self.assertEqual((self.board.now(), self.board.on[5], self.board.on[13], self.color()), (102, ("out", False), ("duty", 0), "ff0000"))
        self.board.at(103, lambda: self.product.device._stop("line_lost"))
        self.does("drive", way="forward", seconds=20)
        self.assertEqual((self.board.now(), [self.board.on[pin][1] for pin in (20, 21, 22, 23)]), (103, [0, 0, 0, 0]))

    def test_what_moves_with_a_stop_just_before_it_does_nothing(self):
        self.wired("can\tfan\tThe fan\tlevel\t13\t", LIGHTS)
        self.product.stopping.set()
        for name, args in (("fan", {"percent": 100}), ("strip", {"color": "red"})):
            self.product.device._do({"name": name, "args": args})
        self.assertEqual((self.board.on[13], self.color()), (("duty", 0), "ff0000"))

    def test_at_its_end_nothing_stays_on(self):
        self.wired(LIGHTS, "can\tlamp\tThe lamp\tswitch\t5\tflip=1,stays=1", "can\tfan\tThe fan\tlevel\t13\t", "can\twheel\tThe wheel\tservo\t12\tstill=90", "can\tarm\tThe arm\tservo\t18\t")
        for name, args in (("strip", {"color": "red"}), ("lamp", {"on": True}), ("fan", {"percent": 50}), ("wheel", {"degrees": 0}), ("arm", {"degrees": 0})):
            self.does(name, **args)
        self.pins.close()
        self.assertEqual([self.board.on[pin] for pin in (10, 5, 13, 12, 18)], [("colors", bytes(3)), ("out", True), ("duty", 0), ("pulse", 1472), ("pulse", 544)])


class GoesWith(PinsTest):
    """What goes with a sensor: "the knob sets the colour"."""

    def test_a_light_goes_from_red_by_green_to_blue(self):
        self.assertEqual([f"{its.followed(Part(LIGHTS), percent):06x}" for percent in (0, 20, 40, 60, 80, 100)], ["ff0000", "ffff00", "00ff00", "00ffff", "0000ff", "ff00ff"])
        self.wired(LIGHTS + ",follows=0,low=0,high=100", "reads\tknob\tThe knob\tanalog\t2,3\tadc=1115,input=0")
        self.does("strip", color="#062d26")
        part, went = self.pins.parts[0], []
        for value in (0, 0, 20, 40, 41, 60, 80, 100, 0):
            self.pins.follow(part, value)
            went.append(self.color())
        self.assertEqual(went, ["062d26", "062d26", "ffff00", "00ff00", "00ff00", "00ffff", "0000ff", "ff00ff", "ff0000"], "the first look moves nothing, and a tremble is nothing")

    def test_only_a_part_of_it_the_other_way_round_and_only_brighter(self):
        self.wired(LIGHTS + ",follows=0,low=300,high=0,glow=1", "reads\tdawn\tThe light\tbh1750\t2,3\t")
        self.does("strip", color="#20e0c0")
        part, went = self.pins.parts[0], []
        for value in (300, 150, 0, 600, 0):
            self.pins.follow(part, value)
            went.append(self.color())
        self.assertEqual(went, ["20e0c0", "107060", "20e0c0", "000000", "20e0c0"])

    def test_an_arm_goes_with_a_knob_only_while_the_line_is_there(self):
        self.wired("can\tarm\tThe arm\tservo\t12\tfollows=0,low=0,high=360", "reads\tknob\tThe knob\tas5600\t2,3\t")
        knob = Registers({0x0B: 0x20, 0x0E: 0, 0x0F: 0})
        self.board.chips[2, 3] = {0x36: knob}

        def turned(degrees):
            knob.memory.update(zip((0x0E, 0x0F), struct.pack(">H", round(degrees * 4096 / 360))))
            self.board.pause(1)
            self.pins.turn_once()

        turned(0)
        turned(180)
        self.assertNotIn(12, self.board.on, "nobody could stop it now")
        self.product.device.connected.set()
        self.product.device._last_news = time.monotonic()
        turned(180)
        self.assertNotIn(12, self.board.on, "the first look moves nothing")
        turned(90)
        self.assertEqual(self.board.on[12], ("pulse", its.pulse_for(45)))
        self.assertTrue(self.product.device._moving, "while it goes with the knob, a quiet line stops it")
        self.board.pause(2.1)
        self.pins.turn_once()
        self.assertFalse(self.product.device._moving, "and at rest it is at rest")
        self.product.device._stop("line_lost")
        turned(270)
        self.assertEqual(self.board.on[12], ("pulse", its.pulse_for(45)), "it waits for news from the line")
        self.product.device._last_news = time.monotonic() + 1
        turned(270)
        turned(180)
        self.assertEqual(self.board.on[12], ("pulse", its.pulse_for(90)))


class Buttons(PinsTest):
    def heard(self, *presses):
        """`presses`: (when, level), as the wire has it."""
        for when, level in presses:
            self.board.at(when, lambda level=level: self.board.press(4, level))
        end, told = presses[-1][0] + 1, []
        with mock.patch.object(self.product, "happened", told.append):
            while self.board.now() < end:
                wait = self.pins.turn_once(self.board.changes(0))
                self.board.pause(max(0.001, min(0.005, wait)))
        return told

    def test_a_press_is_one_however_much_it_trembles(self):
        self.wired("tells\tbell\tSomebody rang\tbutton\t4\t")
        trembles = [(101 + i / 1000, bool(i % 2)) for i in range(9)]  # eight thousandths of a second, then it is down
        self.assertEqual(self.heard(*trembles), ["bell"])
        self.assertEqual(self.heard((103, True), (103.004, False), (103.006, True)), [], "and let go is none")
        self.assertEqual(self.heard((105, False), (105.2, True), (105.4, False), (105.6, True)), ["bell", "bell"])

    def test_one_that_gives_volts(self):
        self.wired("tells\tbell\tSomebody rang\tbutton\t4\tflip=1")
        self.assertEqual(self.heard((101, True), (101.2, False)), ["bell"])

    def test_a_press_too_short_to_see_is_heard_by_its_edges(self):
        self.wired("tells\tbell\tSomebody rang\tbutton\t4\t")
        self.pins.turn_once()
        with mock.patch.object(self.product, "happened") as told:
            self.pins.turn_once([(100.2, 4, False), (100.22, 4, True)])
        told.assert_called_once_with("bell")

    def test_one_that_is_read(self):
        self.wired("reads\tdoor\tThe door is closed\tbutton\t4\t")
        self.assertIs(self.reads("door"), False)
        self.board.levels[4] = False
        self.assertIs(self.reads("door"), True)


class Wiring(PinsTest):
    def test_it_offers_what_is_wired(self):
        self.wired("can\tlamp\tThe lamp\tswitch\t5\tstays=1", "can\tdrive\tDrive\twheels\t20,21,22,23\tasks=1", "can\tpump\tThe pump\tswitch\t6\tseconds=100", "reads\twarm\tHow warm, in °C\tds18b20\t17\t", "tells\tbell\tSomebody rang\tbutton\t4\t")
        body = self.product.device
        self.assertEqual({name: (one.args, one.moves, one.seconds if hasattr(one, "seconds") else one.limit) for name, one in body._commands.items()},
                         {"lamp": (["on", "seconds"], False, 600), "drive": (["way", "seconds"], True, 600), "pump": ([], True, 130)})
        self.assertEqual([list(body._declared), list(body._declared_readings)], [["bell"], ["warm"]])

    def test_changed_while_it_runs(self):
        self.wired("can\tlamp\tThe lamp\tswitch\t5\tstays=1", "can\tfan\tThe fan\tlevel\t13\t", "reads\twarm\tHow warm\tds18b20\t17\t")
        self.board.degrees[17] = 21.0
        self.does("lamp", on=True)
        self.does("fan", percent=100)
        self.product.now("warm", self.reads("warm"))
        lamp = self.pins.parts[0]
        self.pins.learn("can\tlamp\tThe lamp\tswitch\t5\tstays=1\ncan\tfan\tThe fan\tlevel\t12\t")
        self.assertIs(self.pins.parts[0], lamp)
        self.assertEqual([self.board.on[pin] for pin in (5, 13, 12)], [("out", True), ("duty", 0), ("duty", 0)], "the lamp stays on, the fan stops and moves over")
        self.assertEqual(sorted(self.board.taken), [5, 12])
        self.assertEqual((list(self.product._looks), self.product.device._readings), ([], {}))
        self.does("fan", percent=100)
        self.assertEqual(self.board.on[12], ("duty", 254))
        self.pins.learn("")
        self.assertEqual((self.product.device._commands, self.board.taken, self.board.on[5]), ({}, {}, ("out", False)))
        self.assertEqual(self.do("fan", percent=100), {"ok": False, "err": "unknown_command"})

    def test_a_command_that_ran_while_its_wires_went_away(self):
        self.wired("can\tpump\tThe pump\tswitch\t5\tseconds=30")
        self.board.at(102, lambda: self.pins.learn("can\tpump\tThe pump\tswitch\t6\tseconds=30"))
        self.does("pump")
        self.assertEqual([self.board.on[5], self.board.on[6]], [("out", False), ("out", False)])

    def test_one_that_cannot_be_says_why_and_the_others_work(self):
        board = Pretend(clock=0.0)
        board.broken[5] = "pin 5 is in use on this computer already"
        self.wired("can\tlamp\tThe lamp\tswitch\t5\tstays=1", "can\tlaser\tA laser\tlaser\t6\t", "can\tfan\tThe fan\tmotor\t7\t", "reads\tdamp\tHow damp\tanalog\t8\t", "reads\todd\tOdd\tcrystal\t9\t",
                   "sound\t\t\ti2s\t18,19,20\t", "smells\tnose\tA nose\tnose\t3\t", "can\tgood\tA good one\tswitch\t12\tstays=1", board=board)
        self.assertIn("pin 5 is in use", self.do("lamp", on=True)["err"])
        self.assertIn("pip install -U chrysty", self.do("laser")["err"])
        self.assertIn("isn't wired to its end", self.do("fan")["err"])
        self.assertIn("Put an ADS1115 between", self.reads("damp"))
        self.assertIn("newest", self.reads("odd"))
        self.does("good", on=True)
        self.assertEqual(board.on[12], ("out", True))
        self.assertEqual(len([one for one in self.said if "nose" in one]), 1)


class Rules(PinsTest):
    def test_its_own_rules_do_it(self):
        self.wired("can\tlamp\tThe lamp\tswitch\t5\tstays=1", "reads\twarm\tHow warm\tds18b20\t17\t", "tells\tbell\tSomebody rang\tbutton\t4\t")
        body = self.product.device
        body.on_rules = None
        body._by_itself({"rules": [{"id": "a", "can": "lamp", "args": {"on": True}, "when": [{"reading": "warm", "is": "below", "value": 18}]},
                                   {"id": "b", "can": "lamp", "args": {"on": "toggle"}, "tells": "bell", "when": []}]})
        self.board.degrees[17] = 17.5
        self.product.now("warm", self.reads("warm"))
        body.follow()
        ran = [one["name"] for one in body._queue]
        self.product.happened("bell")
        self.assertEqual((ran, [one["args"] for one in body._queue]), (["lamp"], [{"on": True}, {"on": "toggle"}]))


# ── What they measure ───────────────────────────────────────────────────────


class Registers:
    """A chip that keeps its numbers in registers: the first byte says which one, the others go in there, one after the other."""

    def __init__(self, memory, name=1):
        self.memory, self.name, self.at, self.wrote = dict(memory), name, 0, []

    def talk(self, sent, count):
        if sent:
            self.at = int.from_bytes(sent[:self.name], "big")
            for i, value in enumerate(sent[self.name:]):
                self.wrote.append((self.at + i, value))
                self.took(self.at + i, value)
        return bytes(self.says(self.at + i) & 0xFF for i in range(count))

    def took(self, at, value):
        self.memory[at] = value

    def says(self, at):
        return self.memory.get(at, 0)

    def put(self, at, data):
        self.memory.update(enumerate(data, at))
        return self


class Wide(Registers):
    """Registers of two bytes each."""

    def talk(self, sent, count):
        if sent:
            self.at = sent[0]
            if len(sent) == 3:
                self.took(self.at, sent[1] << 8 | sent[2])
        return self.memory.get(self.at, 0).to_bytes(2, "big")[:count]


class Asked:
    """One that takes an order, and has an answer to it."""

    def __init__(self, answers):
        self.answers, self.last, self.orders = answers, b"", []

    def talk(self, sent, count):
        if sent:
            self.last = sent
            self.orders.append(sent)
        return self.answers.get(self.last, b"\xff" * count)[:count] if count else b""


def summed(*values):
    """Two bytes and their check, for each number: x⁸ + x⁵ + x⁴ + 1 from 0xFF, as Sensirion's paper has it, one bit after the other."""
    out = b""
    for value in values:
        crc = 0xFF
        for bit in range(15, -1, -1):
            carry = crc >> 7 ^ value >> bit & 1
            crc = crc << 1 & 0xFF ^ (0x31 if carry else 0)
        out += value.to_bytes(2, "big") + bytes([crc])
    return out


# The numbers of Bosch's own example (BMP280 datasheet, 3.12), and of a humidity sensor of the same family.
BOSCH_T, BOSCH_P, BOSCH_H = (27504, 26435, -1000), (36477, -10685, 3024, 2855, 140, -7, 15500, -14600, 6000), (75, 362, 0, 313, 50, 30)
RAW_T, RAW_P, FINE = 519888, 415148, 128422


def bme280():
    h1, h2, h3, h4, h5, h6 = BOSCH_H
    chip = Registers({0xD0: 0x60, 0xA1: h1}).put(0x88, struct.pack("<Hhh", *BOSCH_T)).put(0x8E, struct.pack("<Hhhhhhhhh", *BOSCH_P))
    chip.put(0xE1, struct.pack("<hB", h2, h3) + bytes([h4 >> 4, h4 & 15 | (h5 & 15) << 4, h5 >> 4, h6]))
    return chip.put(0xF7, (RAW_P << 4).to_bytes(3, "big") + (RAW_T << 4).to_bytes(3, "big") + (30000).to_bytes(2, "big"))


class Measures(PinsTest):
    def look(self, kind, chip, count=1, more="", address=None, looks=1, pins="2,3"):
        """What it says, all its values, on the pins of a pretend board."""
        self.said.clear()
        board = Pretend(clock=100.0)
        if chip is not None:
            board.chips[2, 3] = {address or senses.ON_TWO_WIRES[kind][1]: chip}
        self.wired(*[f"reads\tv{i}\tA value\t{kind}\t{pins}\twhich={i}{f',address={address}' if address else ''}{more}" for i in range(count)], board=board)
        for i in range(looks):
            if i:
                board.pause(1.0)
            says = [self.reads(f"v{i}") for i in range(count)]
        return says

    # Air.

    def test_bme280_with_the_example_of_its_paper(self):
        a = FINE - 76800.0  # its paper's own formula in fractions, for what it has no example of
        damp = (30000 - (BOSCH_H[3] * 64.0 + BOSCH_H[4] / 16384.0 * a)) * (BOSCH_H[1] / 65536.0 * (1.0 + BOSCH_H[5] / 67108864.0 * a * (1.0 + BOSCH_H[2] / 67108864.0 * a)))
        damp *= 1.0 - BOSCH_H[0] * damp / 524288.0
        self.assertEqual(self.look("bme280", bme280(), 3), [25.1, round(damp, 1), 1006.5])  # 25.08 °C and 100653 Pa
        sensor = senses.Bme280(self.board, "bme280", [2, 3], address=0x77)
        sensor.begins()
        self.assertEqual([round(one, 2) for one in sensor.means(RAW_T, RAW_P, 30000)][::2], [25.08, 1006.53])

    def test_bme680(self):
        """Its bytes at 22 °C, 55 %, 990 hPa and 50 kΩ, with the numbers of a real one: from the model of cloud/design/chip/sensors.ts."""
        chip = Registers({0xD0: 0x61})
        for at, data in ((0x8A, "6e6603002c8e73d758007a1bc3ff231e000002fc30f41e"), (0xE1, "3f4d30002d14789c5b6690e8e212"), (0x00, "2800100010"), (0x1D, "8000572d5077893059bc000000d3f70000")):
            chip.put(at, bytes.fromhex(data))
        got = self.look("bme680", chip, 4, looks=2)
        for value, right, by in zip(got, (22, 55, 990, 50), (0.1, 0.2, 0.3, 1)):
            self.assertAlmostEqual(value, right, delta=by, msg=str(got))

    def test_sensirions(self):
        self.assertEqual(summed(0xBEEF), b"\xbe\xef\x92", "the example of the paper")
        self.assertEqual(senses.check(b"\xbe\xef"), 0x92)
        air = summed(0x6666, 0x8000)  # -45 + 175 · 0.4 = 25.0
        self.assertEqual(self.look("sht31", Asked({b"\x24\x00": air, b"\xf3\x2d": summed(0)}), 2), [25.0, 50.0])
        self.assertEqual(self.look("sht40", Asked({b"\xfd": air}), 2), [25.0, 56.5])  # -6 + 125 · 0.5
        # Its paper: 0x01F4 is 500 ppm, 0x6667 is 25 °C, 0x5EB9 is 37 %.
        room = summed(0x01F4, 0x6667, 0x5EB9)
        self.assertEqual((room[5], room[8]), (0xA2, 0x3C))
        self.assertEqual(self.look("scd40", Asked({b"\xe4\xb8": summed(0x8006), b"\xec\x05": room}), 3), [500, 25.0, 37.0])
        self.assertEqual(self.look("sht40", Asked({b"\xfd": air[:-1] + b"\0"}), 2), [None, None], "a byte that came wrong is no value")

    def test_mcp9808(self):
        for raw, degrees in ((0xC194, 25.25), (0x1F5E, -10.125)):
            self.assertEqual(self.look("mcp9808", Wide({6: 0x54, 7: 0x0400, 5: raw})), [senses.near(degrees * 10) / 10])

    def test_mlx90614_with_the_examples_of_its_paper(self):
        self.assertEqual(self.look("mlx90614", _Low({6: 0x27AD, 7: 0x7FFF}), 2), [382.2, -70.0])  # 382.19 and -70.01

    def test_amg8833_says_its_warmest_dot(self):
        dots = [0x050] * 64
        dots[10], dots[33] = 0x064, 0xFFC  # its paper: 25.00, and -1.00
        self.assertEqual(self.look("amg8833", Registers({}).put(0x80, struct.pack("<64H", *dots))), [25.0])

    def test_dht_with_the_examples_of_their_papers(self):
        for kind, sent, says in (("dht22", "028c015fee", [35.1, 65.2]), ("dht22", "028c806573", [-10.1, 65.2]), ("dht11", "350018004d", [24.0, 53.0])):
            board = Pretend(clock=100.0)
            board.damp[4] = bytes.fromhex(sent)
            self.wired(*(f"reads\tv{i}\tA value\t{kind}\t4\twhich={i}" for i in (0, 1)), board=board)
            self.assertEqual([self.reads("v0"), self.reads("v1")], says, sent)
        board = Pretend(clock=100.0)
        board.damp[4] = bytes.fromhex("028c015fed")
        self.wired("reads\tv0\tA value\tdht22\t4\t", board=board)
        self.assertIsNone(self.reads("v0"), "its sum is wrong")
        self.assertIn('reads "v0": it doesn\'t answer on pin 4. Look at its wires', self.said)

    # Light.

    def test_light(self):
        self.assertEqual(self.look("bh1750", Asked({b"\x10": b"\x83\x90"})), [28067], "the example of its paper")
        x = 1000 * 0.4608
        self.assertEqual(self.look("veml7700", _Low({4: 1000})), [round(6.0135e-13 * x**4 - 9.3924e-9 * x**3 + 8.1488e-5 * x**2 + 1.0023 * x)])
        self.assertEqual(self.look("tsl2591", Registers({0xB2: 0x50}).put(0xB4, struct.pack("<HH", 1000, 200))), [104])  # 800 · 0.8 / (100 · 25 / 408)
        both = Registers({0x06: 0xB2, 0x07: 0x08}).put(0x0D, (1000).to_bytes(3, "little")).put(0x10, (4600).to_bytes(3, "little"))
        self.assertEqual(self.look("ltr390", both, 2, looks=3), [2.0, 600])  # 2300 for each step of the UV index; 0.6 lux for each count

    # How it stands, how far, how much.

    def test_what_leans(self):
        class Awake(Registers):
            def took(self, at, value):
                self.memory[at] = value & 0x7F if at == 0x6B else value  # its reset is over at once

        for kind, first, one, how in (("mpu6050", {0x75: 0x68}, 16384, ">hhh"), ("lis3dh", {0x0F: 0x33}, 16380, "<hhh"), ("adxl345", {0x00: 0xE5}, 250, "<hhh")):
            at = {"mpu6050": 0x3B, "lis3dh": 0xA8, "adxl345": 0x32}[kind]
            for x, y in ((30, 0), (-45, 10), (0, 0)):
                sides = [math.sin(math.radians(x)), math.sin(math.radians(y))]
                sides.append(math.sqrt(1 - sides[0] ** 2 - sides[1] ** 2))
                got = self.look(kind, Awake(first).put(at, struct.pack(how, *(round(side * one) for side in sides))), 2)
                for value, right in zip(got, (x, y)):
                    self.assertAlmostEqual(value, right, delta=0.3, msg=f"{kind} {got}")

    def test_an_angle_and_no_magnet(self):
        self.assertEqual(self.look("as5600", Registers({0x0B: 0x20, 0x0E: 0x08, 0x0F: 0x00})), [180.0])
        self.assertEqual(self.look("as5600", Registers({0x0B: 0x00, 0x0E: 0x08, 0x0F: 0x00})), [None])

    def test_how_far(self):
        class Laser(Registers):
            def took(self, at, value):
                self.memory[at] = value & ~1 if at == 0 else value  # begun, and done

            def says(self, at):
                return 0x11 if at == 0x83 else super().says(at)

        near_ = Laser({0xC0: 0xEE, 0x13: 7, 0x92: 0x85, 0x50: 6, 0x70: 4, 0x71: 1, 0x72: 0xFE, 0x51: 0, 0x52: 0x96, 0x46: 0x26, 0x01: 0xFF}).put(0x14, bytes([0x58]) + bytes(9) + b"\x01\xd6")
        self.assertEqual(self.look("vl53l0x", near_), [47.0])
        self.assertEqual(self.look("vl53l0x", Laser({**near_.memory, 0x14: 0x30})), [None], "nothing in front of it")
        for kind, model, first in (("vl53l1x", 0xEACC, {}), ("vl53l4cd", 0xEBAA, {0x06: 1, 0x07: 0xF4, 0x8C: 0x10})):
            class Far(Registers):
                def says(self, at):
                    return (self.memory.get(0x30, 0) & 0x10) == 0 if at == 0x31 else 0x09 if at == 0x89 else self.memory.get(at, 0)  # it has always measured
            chip = Far({0x10F: model >> 8, 0x110: model & 0xFF, 0xE5: 3, 0x89: 9, **first}, name=2)
            self.look(kind, chip)
            chip.put(0x96, (1234).to_bytes(2, "big"))
            self.board.pause(1)
            self.assertEqual(self.reads("v0"), 123.4, kind)
            self.assertTrue({(0x2D + i, one) for i, one in enumerate(senses.ON_TWO_WIRES[kind][0].SETTINGS)} <= set(chip.wrote), "all its settings, with two bytes for each name")
        self.assertEqual(self.look("vl6180x", Registers({0: 0xB4, 0x16: 1, 0x4D: 1, 0x4F: 0x24, 0x62: 80}, name=2)), [8.0])
        board = Pretend(clock=100.0)
        self.wired("reads\tfar\tHow far\tdistance\t23,24\t", board=board)
        self.assertIsNone(self.reads("far"))
        board.echoes[24] = 2436  # 42 cm: sound takes 58 millionths of a second for a centimetre there and back
        self.assertEqual(self.reads("far"), 42)

    def test_earth_electricity_touch(self):
        soil = Asked({b"\x00\x01": b"\x55", b"\x0f\x10": (600).to_bytes(2, "big"), b"\x00\x04": struct.pack(">i", round(-1.5 * 65536))})
        self.assertEqual(self.look("stemmasoil", soil, 2), [50, -1.5])
        # Its paper's example has 0x5D98 for 11.98 volts; 4200 of its steps are 0.42 amps.
        self.assertEqual(self.look("ina219", Wide({2: 0x5D98, 4: 4200}), 2), [0.42, 11.98])
        for pads, says in ((0, 0), (0b1000, 4), (0b1000_0000_0001, 1)):
            self.assertEqual(self.look("mpr121", Pads(pads)), [says])

    def test_a_scale_counts_from_what_lies_on_it_at_the_start(self):
        board = Pretend(clock=100.0)
        board.levels[5], board.weight[5] = False, -8000
        self.wired("reads\tweight\tHow heavy\thx711\t5,6\tto=5000", board=board)
        self.assertEqual(self.reads("weight"), 0)
        board.weight[5] = -8000 + 480 * 420  # 2,100,000 steps for its 5000 g
        board.pause(1)
        self.assertEqual(self.reads("weight"), 480)
        board.weight[5] = None  # it was held up: what it said last
        board.pause(1)
        self.assertEqual(self.reads("weight"), 480)

    # Volts, through a small chip between them.

    def test_volts(self):
        """The numbers of ready-made.test.ts: from the volts on a pin to what it says."""
        self.assertEqual(senses.volts_say("analog", 0.33, flip=True), 90)
        for kind, volts, says in (("analog", 1.65, 50), ("tmp36", 0.73, 23.0), ("thermistor", 1.65, 25.0), ("photoresistor", 3.3 * 10000 / 22600, 10), ("gp2y0a21", 0.976, 30),
                                  ("acs712", 0.034 * 33, 0.0), ("loudness", 0.99, 30)):
            self.assertAlmostEqual(senses.volts_say(kind, volts, *((21.4, 46.6) if kind == "acs712" else ())), says, delta=0.051, msg=kind)

    def test_volts_through_an_ads1115(self):
        class Volts(Wide):
            def took(self, at, value):
                self.memory[at] = value
                if at == 1:
                    self.asked = value
                    self.memory[0] = round({4: 0.33, 6: 1.65}[value >> 12 & 7] / 4.096 * 32768)

        chip = Volts({})
        board = Pretend(clock=100.0)
        board.chips[2, 3] = {0x48: chip}
        self.wired("reads\tknob\tThe knob\tanalog\t2,3\tadc=1115,input=0,flip=1", "reads\tsoil\tThe earth\tanalog\t2,3\tadc=1115,input=2,address=72", board=board)
        self.assertEqual([self.reads("knob"), self.reads("soil")], [90, 50])
        self.assertEqual(chip.asked, 0x8000 | 6 << 12 | 1 << 9 | 1 << 8 | 7 << 5 | 3, "one look at the third input, up to 4.096 volts, 860 a second, no alarm")

    def test_volts_through_an_mcp3008(self):
        asked = []

        def chip(sent):
            asked.append(sent)
            return bytes([0, 0xFE, 0x00])  # 512 of 1024, and what comes before its ten bits is noise

        board = Pretend(clock=100.0)
        board.quick[8] = chip
        self.wired("reads\tknob\tThe knob\tanalog\t11,10,9,8\tadc=3008,input=5", board=board)
        self.assertEqual((self.reads("knob"), asked[0]), (50, bytes([1, 0xD0, 0])))

    # One that isn't there, that is another one, and that says too much.

    def test_missing_wrong_and_silent(self):
        self.assertEqual(self.look("bme280", None, 1), [None])
        self.assertIn('reads "v0": nothing answers at 0x77 on the pins 2 and 3. Look at its wires', self.said)
        self.assertEqual(self.reads("v0"), None)
        self.assertEqual(len([one for one in self.said if "nothing answers" in one]), 1, "once")
        self.board.chips[2, 3] = {0x77: Registers({0xD0: 0x58})}  # a BMP280 knows no humidity
        self.board.pause(5.1)
        self.assertIsNone(self.reads("v0"))
        self.assertIn('reads "v0": what answers at 0x77 on the pins 2 and 3 is another part, no bme280. Look at what hangs there', self.said)
        self.board.chips[2, 3] = {0x77: bme280()}
        self.board.pause(5.1)
        self.assertEqual(self.reads("v0"), 25.1, "it is found again by itself")
        self.board.chips[2, 3] = {}
        self.board.pause(1)
        self.assertIsNone(self.reads("v0"))
        self.assertIn('reads "v0": it has gone silent. Look at its wires', self.said)

    def test_the_others_go_on(self):
        self.wired("reads\tair\tWarm\tbme280\t2,3\t", "reads\twater\tWarm\tds18b20\t17\t", "can\tlamp\tThe lamp\tswitch\t5\tstays=1")
        self.board.degrees[17] = 25.0625
        self.assertEqual([self.reads("air"), self.reads("water")], [None, 25.1])
        self.does("lamp", on=True)

    def test_put_right(self):
        """The corrections of ready-board.test.ts: "the scale says 480, but 500 grams lie on it"."""
        for kind, more, said, right in (("hx711", "by=1.04167", 480, 500), ("analog", "by=1.4493,plus=-17.39,most=100", 46.5, 50), ("analog", "by=1.4493,plus=-17.39,most=100", 92, 100),
                                        ("bme280", "plus=-2", 24.5, 22.5), ("as5600", "plus=-200", 190, 350), ("ina219", "by=0.95238", 0.42, 0.4)):
            part = Part(f"reads\tv\tA value\t{kind}\t2,3\t{more}")
            part.number = lambda said=said: said
            self.wired()
            self.assertEqual(self.pins._asked(part), right, (kind, more))


class Pads(Registers):
    def __init__(self, pads):
        super().__init__({0x5D: 0x24, 0: pads & 0xFF, 1: pads >> 8})

    def took(self, at, value):
        if at > 1:
            self.memory[at] = value


class _Low(Registers):
    """Registers of two bytes each, the low one first."""

    def talk(self, sent, count):
        if sent:
            self.at = sent[0]
        return self.memory.get(self.at, 0).to_bytes(2, "little")[:count]



# ── A pretend Linux ─────────────────────────────────────────────────────────

U16, U32, U64 = ctypes.c_uint16, ctypes.c_uint32, ctypes.c_uint64


def struct_of(name, *fields):
    return type(name, (ctypes.Structure,), {"_fields_": list(fields)})


# As the kernel's headers have them.
ChipInfo = struct_of("ChipInfo", ("name", ctypes.c_char * 32), ("label", ctypes.c_char * 32), ("lines", U32))
Attribute = struct_of("Attribute", ("id", U32), ("padding", U32), ("value", U64))
ConfigAttribute = struct_of("ConfigAttribute", ("attr", Attribute), ("mask", U64))
Config = struct_of("Config", ("flags", U64), ("num_attrs", U32), ("padding", U32 * 5), ("attrs", ConfigAttribute * 10))
Request = struct_of("Request", ("offsets", U32 * 64), ("consumer", ctypes.c_char * 32), ("config", Config), ("num_lines", U32), ("event_buffer_size", U32), ("padding", U32 * 5), ("fd", ctypes.c_int32))
Values = struct_of("Values", ("bits", U64), ("mask", U64))
Info = struct_of("Info", ("name", ctypes.c_char * 32), ("consumer", ctypes.c_char * 32), ("offset", U32), ("num_attrs", U32), ("flags", U64), ("attrs", Attribute * 10), ("padding", U32 * 4))
Event = struct_of("Event", ("timestamp_ns", U64), ("id", U32), ("offset", U32), ("seqno", U32), ("line_seqno", U32), ("padding", U32 * 6))
Message = struct_of("Message", ("addr", U16), ("flags", U16), ("len", U16), ("buf", ctypes.c_void_p))
Transaction = struct_of("Transaction", ("msgs", ctypes.c_void_p), ("nmsgs", U32))
Transfer = struct_of("Transfer", ("tx_buf", U64), ("rx_buf", U64), ("len", U32), ("speed_hz", U32), ("delay_usecs", U16), ("bits_per_word", ctypes.c_uint8), ("cs_change", ctypes.c_uint8),
                     ("tx_nbits", ctypes.c_uint8), ("rx_nbits", ctypes.c_uint8), ("word_delay_usecs", ctypes.c_uint8), ("pad", ctypes.c_uint8))
IN, OUT, RISING, FALLING, DRAIN, UP, DOWN = (1 << bit for bit in (2, 3, 4, 5, 6, 8, 9))


def ioc(how, kind, number, size):
    """_IOR is 2, _IOW is 1, both 3: include/uapi/asm-generic/ioctl.h."""
    return how << 30 | size << 16 | kind << 8 | number


def cells(*numbers):
    return struct.pack(f">{len(numbers)}I", *numbers)


class FakeKernel:
    """What a Raspberry Pi 4 would answer. `lines`: what each line has; `asked`: who holds it, and how."""

    def __init__(self, model="Raspberry Pi 4 Model B Rev 1.4", kinds="raspberrypi,4-model-b\0brcm,bcm2711", label="pinctrl-bcm2711"):
        self.tree = {"/proc/device-tree/model": model.encode() + b"\0", "/proc/device-tree/compatible": kinds.encode() + b"\0", "/dev/i2c-1": b"", "/dev/spidev0.0": b"", "/dev/spidev0.1": b"", "/dev/gpiochip0": b"",
                     "/dev/gpiochip1": b""}
        self.labels = {"/dev/gpiochip0": label, "/dev/gpiochip1": "raspberrypi-exp-gpio"}
        self.files, self.next, self.refused, self.taken = {}, 10, {}, {}
        self.lines, self.asked, self.events, self.told = {}, {}, {}, []
        self.chips, self.sent, self.spi, self.answers, self.puts = {}, [], {}, None, []
        self.happens = []  # after each change of a line: fn(line, level)
        self.lg = None

    # The files.

    def open(self, path):
        if path in self.refused:
            raise self.refused[path]
        if path not in self.tree:
            raise FileNotFoundError(errno.ENOENT, "No such file or directory")
        self.next += 1
        self.files[self.next] = path
        return self.next

    def close(self, file):
        del self.files[file]
        self.asked.pop(file, None)

    def data(self, path):
        return self.tree.get(path, b"")

    def list(self, path):
        path = path.rstrip("/") + "/"
        return sorted({one[len(path):].split("/")[0] for one in self.tree if one.startswith(path)})

    def real(self, path):
        return self.tree.get(path + "@", path)

    def put(self, path, text):
        if path in self.refused:
            raise self.refused[path]
        self.puts.append((path, int(text)))
        self.tree[path] = text.encode()
        if path.endswith("/export"):
            for name in ("period", "duty_cycle", "enable"):
                self.tree[f"{path[:-7]}/pwm{text}/{name}"] = b"0\n"
        if path.endswith("duty_cycle") and (int(self.tree[path.replace("duty_cycle", "period")]) == 0 or int(text) > int(self.tree[path.replace("duty_cycle", "period")])):
            raise OSError(errno.EINVAL, "Invalid argument")  # as pwm_apply_state() says it

    def write(self, file, sent):
        if file == 2:
            self.events.setdefault(1, []).append(bytes(sent))
        else:
            self.told.append((self.files[file], bytes(sent)))
        return len(sent)

    def pipe(self):
        return 1, 2

    def ready(self, files, seconds):
        end = time.monotonic() + seconds
        while True:
            now = [file for file in files if self.events.get(file)]
            if now or time.monotonic() >= end:
                return now
            time.sleep(0.0005)

    def read(self, file, most):
        if file == 1:
            return self.events.pop(1)[0]
        heard, self.events[file] = self.events[file], []
        return b"".join(bytes(one) for one in heard)

    def lgpio(self):
        return self.lg

    # The messages.

    def ioctl(self, file, what, about):
        path = self.files.get(file)
        if path is None:
            raise OSError(errno.EBADF, "Bad file descriptor")
        kinds = {(0xB4, 1): self._chip, (0xB4, 5): self._info, (0xB4, 7): self._ask, (0xB4, 0x0D): self._config, (0xB4, 0x0E): self._get, (0xB4, 0x0F): self._set,
                 (0x07, 7): self._wires, (0x6B, 0): self._quick, (0x6B, 1): self._how, (0x6B, 3): self._how, (0x6B, 4): self._how}
        kinds[what >> 8 & 0xFF, what & 0xFF](file, path, about)

    def _chip(self, file, path, about):
        its = ChipInfo.from_buffer(about)
        its.name, its.label, its.lines = path[5:].encode(), self.labels[path].encode(), 54

    def _info(self, file, path, about):
        its = Info.from_buffer(about)
        its.consumer = self.taken.get(its.offset, "").encode()

    def _ask(self, file, path, about):
        its = Request.from_buffer(about)
        offsets = list(its.offsets)[:its.num_lines]
        held = {one for _, all_, _ in self.asked.values() for one in all_}
        if any(one in self.taken or one in held for one in offsets):
            raise OSError(errno.EBUSY, "Device or resource busy")
        assert its.consumer == b"chrysty" and not any(its.padding) and not any(its.config.padding)
        self.next += 1
        its.fd = self.next
        self.files[self.next] = "lines"
        self.asked[self.next] = [path, offsets, None]
        self._now(self.next, its.config)

    def _config(self, file, path, about):
        self._now(file, Config.from_buffer(about))

    def _now(self, file, config):
        offsets = self.asked[file][1]
        self.asked[file][2] = [int(config.flags), {int(one.attr.id): (int(one.attr.value), int(one.mask)) for one in list(config.attrs)[:config.num_attrs]}]
        if config.flags & OUT:
            for i, line in enumerate(offsets):
                self._level(line, bool(self.asked[file][2][1][2][0] >> i & 1))
        else:
            for line in offsets:
                self.lines.setdefault(line, bool(config.flags & UP))
                for fn in self.happens:
                    fn(line, None)

    def _level(self, line, level):
        self.lines[line] = level
        self.told.append((line, level))
        for fn in self.happens:
            fn(line, level)

    def _get(self, file, path, about):
        its = Values.from_buffer(about)
        its.bits = sum(1 << i for i, line in enumerate(self.asked[file][1]) if its.mask >> i & 1 and self.lines.get(line))

    def _set(self, file, path, about):
        its = Values.from_buffer(about)
        for i, line in enumerate(self.asked[file][1]):
            if its.mask >> i & 1:
                self._level(line, bool(its.bits >> i & 1))

    def file_of(self, line):
        return next(file for file, (_, offsets, _) in self.asked.items() if line in offsets)

    def edge(self, line, up, when=None):
        """A wire that changes, as the kernel tells it."""
        file = self.file_of(line)
        self.lines[line] = up
        self.events.setdefault(file, []).append(Event(timestamp_ns=int((time.monotonic() if when is None else when) * 1e9), id=1 if up else 2, offset=line))

    def _wires(self, file, path, about):
        its = Transaction.from_buffer(about)
        chip, sent, count, room = None, b"", 0, None
        for one in (Message * its.nmsgs).from_address(its.msgs):
            chip = self.chips.get(one.addr)
            if chip is None:
                raise OSError(121, "Remote I/O error")
            if one.flags & 1:
                count, room = one.len, one.buf
            else:
                sent = ctypes.string_at(one.buf, one.len)
        self.sent.append((sent, count))
        answer = chip.talk(sent, count)
        if room:
            ctypes.memmove(room, answer, count)

    def _how(self, file, path, about):
        self.spi.setdefault(path, []).append(bytes(about))

    def _quick(self, file, path, about):
        its = Transfer.from_buffer(about)
        sent = ctypes.string_at(its.tx_buf, its.len)
        self.sent.append((path, its.speed_hz, its.bits_per_word, sent))
        if self.answers:
            ctypes.memmove(its.rx_buf, self.answers(sent), its.len)


class LateClock:
    """A clock for a program whose turn comes too late after each sleep."""

    def __init__(self, late):
        self.now, self._late = 0.0, late

    def monotonic(self):
        self.now += 0.000002
        return self.now

    def sleep(self, long):
        self.now += long + self._late


def shone(told):
    """Of (when, on or off): how long it was on each time, and how long off."""
    pulses = [(down[0] - up[0], again[0] - down[0]) for up, down, again in zip(told, told[1:], told[2:]) if up[1] and not down[1] and again[1]]
    return [on for on, _ in pulses], [off for _, off in pulses]


def share_of(on, off):
    return sum(on) / (sum(on) + sum(off))


class LinuxTest(PinsTest):
    def board(self, kernel=None):
        self.kernel = kernel or FakeKernel()
        return linux.Linux(self.kernel)

    def part(self, board, line):
        part = Part(line)
        self.note = board.takes(part)
        return part

    def why(self, fn, *args):
        with self.assertRaises(senses.NotDone) as raised:
            fn(*args)
        return str(raised.exception)

    def test_the_numbers_of_the_headers(self):
        for its_, size in ((ChipInfo, 68), (Attribute, 16), (ConfigAttribute, 24), (Config, 272), (Request, 592), (Values, 16), (Info, 256), (Event, 48), (Transfer, 32)):
            self.assertEqual(ctypes.sizeof(its_), size, its_.__name__)
        self.assertEqual([linux.CHIP_INFO, linux.LINE_INFO, linux.LINE_REQUEST, linux.SET_CONFIG, linux.GET_VALUES, linux.SET_VALUES],
                         [ioc(2, 0xB4, 1, 68), ioc(3, 0xB4, 5, 256), ioc(3, 0xB4, 7, 592), ioc(3, 0xB4, 0x0D, 272), ioc(3, 0xB4, 0x0E, 16), ioc(3, 0xB4, 0x0F, 16)])
        self.assertEqual([linux.SPI_MESSAGE, linux.SPI_MODE, linux.SPI_BITS, linux.SPI_SPEED], [ioc(1, 0x6B, 0, 32), ioc(1, 0x6B, 1, 1), ioc(1, 0x6B, 3, 1), ioc(1, 0x6B, 4, 4)])
        self.assertEqual((linux.I2C_RDWR, linux.EVENT.size), (0x0707, 48))
        self.assertEqual((linux.INPUT, linux.OUTPUT, linux.RISING, linux.FALLING, linux.OPEN_DRAIN, linux.PULL_UP, linux.PULL_DOWN), (IN, OUT, RISING, FALLING, DRAIN, UP, DOWN))
        its_ = Request.from_buffer(linux.line_request([17, 27], linux.line_config(OUT, 0b10, 5000, 2), 16))
        self.assertEqual((list(its_.offsets)[:3], its_.consumer, its_.config.flags, its_.config.num_attrs, its_.num_lines, its_.event_buffer_size, its_.fd), ([17, 27, 0], b"chrysty", OUT, 2, 2, 16, 0))
        values, trembles = its_.config.attrs[0], its_.config.attrs[1]
        self.assertEqual([(one.attr.id, one.attr.value, one.mask) for one in (values, trembles)], [(2, 0b10, 0b11), (3, 5000, 0b11)])

    def test_pins_that_give_and_pins_that_hear(self):
        board = self.board()
        lamp = self.part(board, "can\tlamp\tThe lamp\tswitch\t5\tflip=1")
        self.assertEqual(self.kernel.told, [(5, True)], "it is dark from its first moment on")
        board.out(5, False)
        self.assertIs(self.kernel.lines[5], False)
        self.part(board, "tells\tbell\tSomebody rang\tbutton\t4\t")
        self.part(board, "tells\tdoor\tSomebody came\tbutton\t27\tflip=1")
        how = {line: self.kernel.asked[self.kernel.file_of(line)][2] for line in (4, 27)}
        self.assertEqual(how, {4: [IN | RISING | FALLING | UP, {3: (10_000, 1)}], 27: [IN | RISING | FALLING | DOWN, {3: (10_000, 1)}]})
        self.kernel.edge(27, True, 7.25)
        self.kernel.edge(4, False, 7.0)
        self.kernel.edge(4, True, 7.5)
        self.assertEqual(board.changes(0.1), [(7.0, 4, False), (7.25, 27, True), (7.5, 4, True)])
        board.wake()
        begun = time.monotonic()
        self.assertEqual(board.changes(5), [])
        self.assertLess(time.monotonic() - begun, 1, "woken")
        self.assertEqual(self.why(board.takes, Part("can\tfan\tThe fan\tlevel\t5\t")), "pin 5 is taken already, by lamp. Give one of the two another pin")
        board.free(lamp)
        self.part(board, "can\tfan\tThe fan\tswitch\t5\t")
        self.assertIn("has no pin 40", self.why(board.takes, Part("can\tfar\tFar\tswitch\t40\t")))
        board.close()
        self.assertEqual(self.kernel.files, {}, "everything is given back")

    def test_one_part_under_two_names(self):
        board = self.board()
        self.wired("reads\twarm\tWarm\tdht22\t4\twhich=0", "reads\tdamp\tDamp\tdht22\t4\twhich=1", "reads\tdoor\tThe door is closed\tbutton\t27\t", "tells\tcloses\tThe door closes\tbutton\t27\t",
                   "can\tlamp\tThe lamp\tswitch\t27\t", board=board)
        self.assertEqual([part.why for part in self.pins.parts], ["", "", "", "", "pin 27 is taken already, by door. Give one of the two another pin"])
        with mock.patch.object(board, "dht", return_value=bytes.fromhex("028c015fee")) as asked:
            self.assertEqual((self.reads("warm"), self.reads("damp"), asked.call_count), (35.1, 65.2, 1), "asked once for both")
        self.kernel.edge(27, False)
        with mock.patch.object(self.product, "happened") as told:
            self.pins.turn_once(board.changes(0.1))
        told.assert_called_once_with("closes")
        self.assertIs(self.reads("door"), True)
        self.pins.learn("reads\tdamp\tDamp\tdht22\t4\twhich=1")
        self.assertIn(4, self.kernel.asked[self.kernel.file_of(4)][1])
        with self.assertRaises(StopIteration):
            self.kernel.file_of(27)

    def test_what_stands_in_its_way_is_said_with_what_to_do(self):
        kernel = FakeKernel()
        kernel.taken[8] = "spi0 CS0"
        board = self.board(kernel)
        self.assertEqual(self.why(board.takes, Part("can\tlamp\tThe lamp\tswitch\t8\t")), "pin 8 is in use on this computer already (spi0 CS0). Take another one, or switch that off")
        del kernel.tree["/dev/i2c-1"], kernel.tree["/dev/spidev0.0"]
        self.assertEqual(self.why(board.takes, Part("reads\tair\tWarm\tbme280\t2,3\t")), "I²C is off. Run: sudo raspi-config nonint do_i2c 0. Then start this again")
        self.assertIn("sudo raspi-config nonint do_spi 0", self.why(board.spi, 11, 10, 9, 8, 1_000_000))
        self.assertIn("pin 11", self.why(board.spi, 5, 6, 9, 8, 1_000_000))
        self.assertIn("dtoverlay=w1-gpio,gpiopin=17", self.why(board.takes, Part("reads\twater\tWarm\tds18b20\t17\t")))
        self.assertIn("hang them on pin 10", self.why(board.takes, Part("can\tstrip\tLights\tlights\t18\t")))
        self.assertIn("Put an ADS1115 between", self.why(senses.on_volts, Part("reads\tknob\tA knob\tanalog\t4\t"), board))
        self.assertIn("dtoverlay=googlevoicehat-soundcard", board.sounds(Part("sound\t\t\ti2s\t18,19,20\t")))
        kernel = FakeKernel()
        kernel.refused["/dev/gpiochip0"] = kernel.refused["/dev/gpiochip1"] = PermissionError(errno.EACCES, "Permission denied")
        self.assertIn("sudo usermod -aG gpio $USER", self.why(linux.Linux, kernel))
        self.assertIn("chrysty pins --pretend", self.why(linux.Linux, FakeKernel("Some PC", "intel,pc")))

    def test_each_raspberry_pi_and_each_jetson_has_its_own_lines(self):
        for model, kinds, label in (("Raspberry Pi Zero 2 W Rev 1.0", "raspberrypi,model-zero-2-w\0brcm,bcm2837", "pinctrl-bcm2835"), ("Raspberry Pi 5 Model B Rev 1.0", "raspberrypi,5-model-b\0brcm,bcm2712", "pinctrl-rp1")):
            board = self.board(FakeKernel(model, kinds, label))
            self.part(board, "can\tlamp\tThe lamp\tswitch\t17\t")
            self.assertEqual((board.name, self.kernel.told), (f"a {model.split(' Rev')[0]}", [(17, False)]))
        kernel = FakeKernel("NVIDIA Jetson Orin Nano Developer Kit", "nvidia,p3768-0000+p3767-0005\0nvidia,p3767-0005\0nvidia,tegra234", "tegra234-gpio")
        board = self.board(kernel)
        self.part(board, "can\tlamp\tThe lamp\tswitch\t17\t")
        self.assertEqual(kernel.told, [(112, False)], "pin 11 of its forty is PR.04, line 112")
        self.part(board, "tells\tbell\tSomebody rang\tbutton\t27\t")
        self.assertIn("10 kΩ between this pin and 3.3 volts", self.note)
        self.assertIn("jetson-io.py", self.why(board.two, 2, 3))
        kernel.tree["/dev/i2c-7"] = b""
        board.two(2, 3)
        self.assertEqual([len(table) for _, table, _, _ in linux.JETSONS.values()], [22] * 5, "every pin but the two wires, and the two that a computer talks through (14 and 15)")
        # The second chip of an AGX Orin.
        kernel = FakeKernel("Jetson AGX Orin", "nvidia,p3737-0000+p3701-0000\0nvidia,tegra234", "tegra234-gpio")
        kernel.labels["/dev/gpiochip1"] = "tegra234-gpio-aon"
        board = self.board(kernel)
        self.part(board, "can\tlamp\tThe lamp\tswitch\t5\t")
        self.assertEqual((kernel.told, kernel.asked[kernel.file_of(1)][0]), ([(1, False)], "/dev/gpiochip1"))

    # How bright, how fast.

    def test_a_pulse_of_its_own(self):
        kernel = FakeKernel()
        chip, node = "/sys/class/pwm/pwmchip0", "/sys/bus/gpio/devices/gpiochip0/of_node"
        kernel.tree.update({f"{chip}/device/of_node/compatible": b"brcm,bcm2835-pwm\0", f"{chip}/device/of_node/pinctrl-0": cells(99), f"{chip}/npwm": b"2\n",
                            f"{node}/pwm_pins/phandle": cells(99), f"{node}/pwm_pins/brcm,pins": cells(12, 13), f"{node}/uart_pins/phandle": cells(98), f"{node}/uart_pins/brcm,pins": cells(14, 15)})
        board = self.board(kernel)
        self.part(board, "can\tarm\tThe arm\tservo\t13\t")
        self.assertEqual(self.note, "")
        self.assertEqual(kernel.puts, [(f"{chip}/export", 1), (f"{chip}/pwm1/period", 20_000_000), (f"{chip}/pwm1/duty_cycle", 0), (f"{chip}/pwm1/enable", 1)])
        kernel.puts.clear()
        board.pulse(13, 1472)
        self.assertEqual(kernel.puts, [(f"{chip}/pwm1/duty_cycle", 1_472_000)])
        fan = self.part(board, "can\tfan\tThe fan\tlevel\t12\t")
        kernel.puts.clear()
        board.duty(12, 51)
        self.assertEqual(kernel.puts, [(f"{chip}/pwm0/duty_cycle", 0), (f"{chip}/pwm0/period", 1_000_000), (f"{chip}/pwm0/duty_cycle", 200_000)])
        board.free(fan)
        self.assertEqual([kernel.puts[-1], kernel.tree[f"{chip}/pwm0/duty_cycle"]], [(f"{chip}/unexport", 0), b"0"])
        # The kernel's own timing, on any pin.
        kernel.tree.update({"/sys/class/pwm/pwmchip1/device/of_node/compatible": b"pwm-gpio\0", "/sys/class/pwm/pwmchip1/device/of_node/gpios": cells(7, 24, 0)})
        self.part(board, "can\tlid\tThe lid\tservo\t24\t")
        self.assertEqual((self.note, kernel.puts[-1][0]), ("", "/sys/class/pwm/pwmchip1/pwm0/enable"))

    def test_without_one_a_program_times_it(self):
        kernel = FakeKernel()
        kernel.lg = mock.Mock(**{"gpiochip_open.return_value": 3})
        board = self.board(kernel)
        self.part(board, "can\tarm\tThe arm\tservo\t18\t")
        self.assertIn("dtoverlay=pwm,pin=18,func=2", self.note)
        board.pulse(18, 1500)
        kernel.lg.tx_pwm.assert_called_with(3, 18, 50, 7.5)
        self.part(board, "can\tfan\tThe fan\tlevel\t5\t")
        self.assertEqual(self.note, "", "quick enough for a light")
        kernel = FakeKernel("Raspberry Pi 5 Model B Rev 1.0", "raspberrypi,5-model-b\0brcm,bcm2712", "pinctrl-rp1")
        board = self.board(kernel)
        fan = self.part(board, "can\tfan\tThe fan\tlevel\t5\t")
        self.assertIn("dtoverlay=pwm-pio,gpio=5", self.note)
        board.duty(5, 255)
        self.until(lambda: kernel.lines[5])
        steady = len(kernel.told)
        time.sleep(0.05)
        self.assertEqual(len(kernel.told), steady, "all the way on is no pulse")
        times = []
        kernel.happens.append(lambda line, level: times.append((time.perf_counter(), level)))
        board.duty(5, 102)
        self.until(lambda: len(times) > 60)
        if time.get_clock_info("monotonic").resolution < 0.001:  # Windows counts in steps of 16 ms before Python 3.13. Pins are on Linux
            on, off = (sorted(each) for each in shone(times))  # the middle one: this computer has other work too
            self.assertGreater(on[0], 0.0035, "40 % of a hundredth of a second, never less")
            self.assertAlmostEqual(share_of(on[len(on) // 2:][:1], off[len(off) // 2:][:1]), 0.4, delta=0.1)
        board.free(fan)
        self.assertIs(kernel.lines[5], False)

    def test_a_light_stays_as_bright_on_a_busy_computer(self):
        def lit(share, late):
            """Two seconds of it, when each sleep ends so much too late."""
            clock, told = LateClock(late), []

            def out(on):
                told.append((clock.now, on))
                timed._over = clock.now > 2

            with mock.patch.object(linux, "time", clock):
                timed = linux._Timed(lambda on: None)
                timed._out = out
                timed.gives(1000, share)
                timed._thread.join(10)
                self.assertFalse(timed._thread.is_alive())
            return shone(told)

        for late in (0, 0.001, 0.003, 0.005, 0.008):
            for share in (0.1, 0.4, 0.8):
                on, off = lit(share, late)
                said = f"{share:.0%}, {late} s late: {share_of(on, off):.1%}, lit {min(on)} s at least, dark {max(off)} s at most"
                self.assertGreater(min(on), share / 100 - 0.00001, f"never cut short: {said}")
                self.assertLess(max(off), 0.03, f"it doesn't blink: {said}")
                self.assertAlmostEqual(share_of(on, off), share, delta=0.01, msg=said)

    def test_after_a_hold_up_it_does_not_hurry(self):
        def after(hertz, share, held):
            clock, told = LateClock(0), []

            def out(on):
                told.append((clock.now, on))
                if len(told) == held:
                    clock.now += 0.5  # the computer did something else
                timed._over = len(told) > 100

            with mock.patch.object(linux, "time", clock):
                timed = linux._Timed(lambda on: None)
                timed._out = out
                timed.gives(hertz, share)
                timed._thread.join(10)
            return [one for one in told if one[0] > told[held][0]]

        for held in (40, 41):  # while it is on, and while it is off
            on, off = shone(after(50, 0.075, held))
            self.assertAlmostEqual(max(on), 0.0015, delta=0.00002, msg="the pulse of a servo")
            self.assertGreater(min(off), 0.0099, "two pulses never look like one long one")
            self.assertAlmostEqual(share_of(*shone(after(1000, 0.4, held)[8:])), 0.4, delta=0.01, msg="a light: after four pulses it is as before")

    def until(self, look, seconds=3):
        end = time.monotonic() + seconds
        while not look():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.002)

    # Small lights.

    def test_lights_in_a_row_on_spi(self):
        board = self.board()
        strip = self.part(board, LIGHTS)
        self.assertIn("core_freq_min=500", self.note)
        self.assertEqual(self.kernel.spi["/dev/spidev0.0"], [b"\0", b"\x08", struct.pack("=I", 2_400_000)])
        board.colors(10, bytes([0xE0, 0x20, 0xC0]))
        path, hertz, bits, sent = self.kernel.sent[-1]
        self.assertEqual((path, hertz, bits), ("/dev/spidev0.0", 2_400_000, 8))
        wire = "".join(f"{one:08b}" for one in sent)
        self.assertEqual((wire[:8], set(wire[8 + 72:])), ("0" * 8, {"0"}))
        self.assertGreater((len(wire) - 80) / 2.4e6, 0.0003, "low for 300 millionths of a second: this was all")
        self.assertEqual([wire[8 + i:8 + i + 3] for i in range(0, 72, 3)], ["110" if one == "1" else "100" for one in f"{0xE020C0:024b}"], "green first, and each bit is a long or a short pulse")
        board.free(strip)
        self.assertNotIn("110", "".join(f"{one:08b}" for one in self.kernel.sent[-1][3]), "dark at its end")
        # On a Raspberry Pi 5, the kernel's own way on any pin: red first.
        kernel = FakeKernel("Raspberry Pi 5 Model B Rev 1.0", "raspberrypi,5-model-b\0brcm,bcm2712", "pinctrl-rp1")
        at = "/proc/device-tree/ws2812_pio@12"
        kernel.tree.update({f"{at}/compatible": b"raspberrypi,ws2812-pio-rp1\0", f"{at}/leds-gpios": cells(5, 18, 0), f"{at}/rpi,num-leds": cells(60), "/dev/leds0": b""})
        board = self.board(kernel)
        self.part(board, "can\tstrip\tLights\tlights\t18\t")
        board.colors(18, bytes([0xE0, 0x20, 0xC0]) * 2)
        self.assertEqual(kernel.told, [("/dev/leds0", b"\0"), ("/dev/leds0", bytes([0x20, 0xE0, 0xC0, 0]) * 2)])
        self.assertIn("ws2812-pio,gpio=21", self.why(board.takes, Part("can\tstrip\tLights\tlights\t21\t")))

    # Two wires, and the quick ones.

    def test_two_wires_through_the_kernel(self):
        board = self.board()
        self.kernel.chips[0x77] = bme280()
        with mock.patch.object(linux.Linux, "pause"):
            self.wired("reads\tair\tWarm\tbme280\t2,3\t", board=board)
            self.assertEqual(self.reads("air"), 25.1)
        self.assertIn((b"\xf7", 8), self.kernel.sent, "one message says the register, the other one reads")
        with self.assertRaises(OSError):
            board.two(2, 3).talk(0x10, b"\0", 1)

    def test_two_wires_by_hand_on_any_pins(self):
        kernel = FakeKernel()
        chip = Registers({0x10: 0xA5, 0x11: 0x3C})
        slave = Slave(kernel, 23, 24, 0x36, chip)
        board = self.board(kernel)
        wires = board.two(23, 24)
        self.assertEqual(kernel.asked[kernel.file_of(23)][2][0], OUT | DRAIN | UP)
        self.assertEqual(wires.talk(0x36, b"\x10", 2), b"\xa5\x3c")
        wires.talk(0x36, b"\x20\x99\x01")
        self.assertEqual((chip.memory[0x20], chip.memory[0x21], slave.stops), (0x99, 0x01, 2))
        with self.assertRaises(OSError):
            wires.talk(0x37, b"\x10", 1)
        self.assertEqual((kernel.lines[23], kernel.lines[24]), (True, True), "both are let go at the end")

    def test_spi_with_another_pin_that_chooses(self):
        board = self.board()
        self.kernel.answers = lambda sent: bytes([0, 0xFE, 0x00])
        self.wired("reads\tknob\tThe knob\tanalog\t11,10,9,25\tadc=3008,input=5", "reads\tsoil\tThe earth\tanalog\t11,10,9,25\tadc=3008,input=6", board=board)
        self.assertEqual((self.reads("knob"), self.reads("soil")), (50, 50))
        self.assertEqual(self.kernel.spi["/dev/spidev0.0"][0], b"\x40", "nobody else is chosen meanwhile")
        self.assertEqual(self.kernel.told[-2:], [(25, False), (25, True)])
        self.pins.learn("")
        self.assertNotIn("lines", self.kernel.files.values())

    # Exact times.

    def test_how_long_an_echo_takes(self):
        board, kernel = self.board(), self.kernel
        self.part(board, "reads\tfar\tHow far\tdistance\t23,24\t")
        self.assertIsNone(board.echo(23, 24), "nobody answers")

        def sounds(line, level, last=[None]):
            if line == 23 and last[0] and not level:
                now = time.monotonic()
                kernel.edge(24, True, now + 0.0005)
                kernel.edge(24, False, now + 0.0005 + 0.002436)
            last[0] = level if line == 23 else last[0]

        kernel.happens.append(sounds)
        self.assertAlmostEqual(board.echo(23, 24), 2436, delta=0.1)
        self.assertEqual([one for one in kernel.told if one[0] == 23][-2:], [(23, True), (23, False)])

    def test_a_dht_by_its_edges(self):
        kernel = FakeKernel()
        board = self.board(kernel)
        self.part(board, "reads\tdamp\tHow damp\tdht22\t4\t")

        def answers(line, level):
            if line != 4 or level is not None or not kernel.told:
                return
            at, sent = time.monotonic(), bytes.fromhex("028c015fee")
            steps = [(30e-6, False), (80e-6, True), (80e-6, False)]
            for i in range(40):
                steps += [(50e-6, True), (70e-6 if sent[i // 8] >> 7 - i % 8 & 1 else 27e-6, False)]
            for after, up in steps + [(50e-6, True)]:
                at += after
                kernel.edge(4, up, at)

        kernel.happens.append(answers)
        self.assertEqual(board.dht(4, 0.0011), bytes.fromhex("028c015fee"))
        self.assertEqual(kernel.told, [(4, False)], "asked with its wire held low")

    def test_the_bits_of_a_scale(self):
        kernel = FakeKernel()
        board = self.board(kernel)
        self.part(board, "reads\tweight\tHow heavy\thx711\t5,6\t")
        for value in (-8000, 193_600):
            bits, clocks = [value >> at & 1 for at in range(23, -1, -1)], []

            def shifts(line, level):
                if line == 6 and level:
                    clocks.append(1)
                    kernel.lines[5] = bool(bits[len(clocks) - 1]) if len(clocks) <= 24 else True

            kernel.happens = [shifts]
            with mock.patch.object(linux.time, "perf_counter", return_value=0.0):
                self.assertEqual((board.weighs(5, 6), len(clocks)), (value, 25))
        clocks.clear()
        with mock.patch.object(linux.time, "perf_counter", side_effect=(i * 0.0001 for i in range(100))):
            self.assertIsNone(board.weighs(5, 6), "held high for too long, it fell asleep")

    def test_a_ds18b20_through_the_kernel(self):
        kernel = FakeKernel()
        one = "/sys/bus/w1/devices/w1_bus_master1/28-0316a2794a5f/w1_slave"
        kernel.tree.update({"/proc/device-tree/onewire@11/compatible": b"w1-gpio\0", "/proc/device-tree/onewire@11/gpios": cells(7, 17, 0), one: b""})
        board = self.board(kernel)
        self.part(board, "reads\twater\tWarm\tds18b20\t17\t")
        # 0x0191 is 25.0625 degrees, and 0xFF5E is 10.125 below zero: the examples of its paper.
        for said, degrees in ((b"91 01 4b 46 7f ff 0c 10 25 : crc=25 YES\n91 01 4b 46 7f ff 0c 10 25 t=25062\n", 25.062), (b"5e ff 4b 46 7f ff 02 10 71 : crc=71 YES\n5e ff 4b 46 7f ff 02 10 71 t=-10125\n", -10.125)):
            kernel.tree[one] = said
            for _ in range(2):  # the one that was under way, and the one after it
                got = None
                while got is None:
                    got = board.warm(17)
                    time.sleep(0.005)
            self.assertEqual(got, degrees)
        self.assertIn("gpiopin=18", self.why(board.takes, Part("reads\tair\tWarm\tds18b20\t18\t")))
        kernel.tree.update({"/proc/device-tree/onewire@12/compatible": b"w1-gpio\0", "/proc/device-tree/onewire@12/gpios": cells(7, 18, 0), "/sys/bus/w1/devices/w1_bus_master2/x": b""})
        self.assertIn("which sensor hangs on which", self.why(board.takes, Part("reads\tair\tWarm\tds18b20\t18\t")))

    # What it has.

    def test_its_sound_and_its_camera(self):
        kernel = FakeKernel()
        self.assertEqual(linux.computer_has(kernel), {"microphone": False, "speaker": False, "camera": None})
        kernel.tree.update({"/proc/asound/pcm": b"00-00: bcm2835 Headphones : bcm2835 Headphones : playback 8\n01-00: MAI PCM i2s-hifi-0 : MAI PCM i2s-hifi-0 : playback 1\n02-00: USB Audio : USB Audio : playback 1 : capture 1\n",
                            "/proc/asound/card0/id": b"Headphones\n", "/proc/asound/card1/id": b"vc4hdmi0\n", "/proc/asound/card2/id": b"Device\n", "/sys/class/video4linux/video0/name": b"HD Webcam\n",
                            "/sys/class/video4linux/video0/device/driver@": "/sys/bus/usb/drivers/uvcvideo"})
        self.assertEqual(linux.computer_has(kernel), {"microphone": "plughw:2,0", "speaker": "plughw:2,0", "camera": 0})
        kernel.tree["/etc/asound.conf"] = b"pcm.!default plughw:2\n"
        self.assertIs(linux.computer_has(kernel)["microphone"], True, "whoever set up this computer has chosen")
        kernel = FakeKernel()
        kernel.tree.update({"/proc/asound/pcm": b"00-00: tegra-dlink-0 XBAR-ADMAIF1-0 :  : playback 1 : capture 1\n", "/sys/class/video4linux/v4l-subdev0/name": b"imx708 10-001a\n"})
        self.assertEqual(linux.computer_has(kernel), {"microphone": False, "speaker": False, "camera": "pi"})


class Slave:
    """A chip on two wires that hears each of their levels, as its paper has it: a begin, eight bits and a yes, an end."""

    def __init__(self, kernel, sda, scl, address, chip):
        self.kernel, self.sda, self.scl, self.address, self.chip = kernel, sda, scl, address, chip
        self.lines, self.holds, self.bits, self.stage, self.said, self.gives, self.stops, self.levels = {sda: True, scl: True}, False, [], "", b"", [], 0, (True, True)
        kernel.happens.append(self.hears)

    def hears(self, line, level):
        if line not in self.lines or level is None:
            return
        self.lines[line] = level
        data, clock = self.lines[self.sda] and not self.holds, self.lines[self.scl]
        was, self.levels = self.levels, (data, clock)
        if clock and was[1] and data != was[0]:  # the data moves while the clock is high: a begin, or an end
            if data and self.stage in ("writes", "done"):
                self.stops += 1
            if data and self.stage == "writes" and len(self.said) > 1:
                self.chip.talk(self.said, 0)
            self.bits, self.stage = [], "" if data else "address"
        elif clock and not was[1]:
            self.rises(data)
        elif not clock and was[1]:
            self.falls()
        self.kernel.lines[self.sda] = self.lines[self.sda] and not self.holds

    def rises(self, data):
        if self.stage == "yes?":
            self.stage = "gives" if not data else "done"
        elif self.stage in ("address", "writes"):
            self.bits.append(data)

    def falls(self):
        if self.stage in ("address", "writes"):
            if len(self.bits) == 8:
                byte, self.bits = int("".join("1" if one else "0" for one in self.bits), 2), []
                if self.stage == "address":
                    if byte >> 1 != self.address:
                        self.stage = ""
                        return
                    self.next = "gives" if byte & 1 else "writes"
                    if byte & 1:
                        self.chip.talk(self.said, 0)
                        self.gives = [self.chip.says(self.chip.at + i) >> k & 1 for i in range(4) for k in range(7, -1, -1)]
                    else:
                        self.said = b""
                else:
                    self.said, self.next = self.said + bytes([byte]), "writes"
                self.stage, self.holds = "yes", True
        elif self.stage == "yes":
            self.holds, self.stage, self.count = False, self.next, 0
            if self.stage == "gives":
                self.give()
        elif self.stage == "gives":
            self.give()

    def give(self):
        if self.count and self.count % 8 == 0 and not self.asked:
            self.holds, self.asked, self.stage = False, True, "yes?"
            return
        self.holds, self.asked, self.count = not self.gives[self.count], False, self.count + 1


# ── Its screens ─────────────────────────────────────────────────────────────


class ColorGlass:
    """What a screen with colors makes of what it is sent: a window, and the dots that go into it."""

    def __init__(self, board, dc, wide=240, high=320):
        self.board, self.dc, self.orders, self.dots, self.what = board, dc, [], {}, None

    def __call__(self, sent):
        if self.board.on.get(self.dc, ("out", False))[1]:
            if self.what == 0x2C:
                for i in range(0, len(sent), 2):
                    self.dots[self.x, self.y] = sent[i] << 8 | sent[i + 1]
                    self.x, self.y = (self.x + 1, self.y) if self.x < self.right else (self.left, self.y + 1)
            else:
                self.orders[-1] = (self.what, sent)
            if self.what == 0x2A:
                self.left, self.right = struct.unpack(">HH", sent)
            elif self.what == 0x2B:
                self.top = struct.unpack(">HH", sent)[0]
        else:
            self.what = sent[0]
            self.orders.append((self.what, b""))
            if self.what == 0x2C:
                self.x, self.y = self.left, self.top
        return bytes(len(sent))


class Screens(PinsTest):
    def test_the_first_face_on_a_round_one(self):
        board = Pretend(clock=0.0)
        glass = board.quick[8] = ColorGlass(board, 25)
        with mock.patch.object(screens.Wired, "shows"):
            self.wired("screen\t\t\tgc9a01\t11,10,25,8,27,24\twide=240,high=240", board=board)
        face = self.product.device.face
        self.assertEqual(([one for one in board.told if one[1] == 27], board.on[24]), ([(0.0, 27, "out", False), (0.008, 27, "out", True)], ("out", True)))
        self.assertEqual([one for one in glass.orders if one[0] in (0x21, 0x20, 0x3A, 0x36, 0x29)], [(0x29, b""), (0x21, b""), (0x3A, b"\x55"), (0x36, b"\x08")])
        drawn = screens.faces.Drawn(240, 240, screens.dot_for)
        face.draws(drawn, 0.0)
        # Its left eye, a box of 12 by 20 around 39, 38 of 120 by 90, twice as big and 30 dots lower: mint on nearly black.
        mint, back = 0xA4 >> 3 << 11 | 0xF7 >> 2 << 5 | 0xE6 >> 3, 0x10 >> 3 << 11 | 0x11 >> 2 << 5 | 0x16 >> 3
        self.assertEqual([glass.dots[at] for at in ((78, 106), (162, 106), (120, 106), (0, 0), (239, 239))], [mint, mint, back, back, back])
        self.assertEqual(len(glass.dots), 240 * 240)
        glass.dots.clear()
        drawn.shut = 1.0
        drawn._last = None
        face._glass.put(drawn.picture.raw, *drawn.draw())
        self.assertLess(len(glass.dots), 240 * 160, "only the rows that changed")
        face.close()
        self.assertEqual((glass.orders[-1][0], board.on[24]), (0x28, ("out", False)))

    def test_where_the_picture_lies_in_its_memory(self):
        for kind, more, turned, way, first, size in (("st7789", "wide=240,high=240", 0, 0x08, (0, 0), (240, 240)), ("st7789", "wide=240,high=240", 2, 0xD4 | 8, (0, 80), (240, 240)), ("st7789", "wide=135,high=240,x=52,y=40", 1, 0x6C, (40, 53), (240, 135)),
                                                     ("ili9341", "", 1, 0x6C, (0, 0), (320, 240)), ("st7735", "wide=128,high=128,x=2,y=1", 0, 0x08, (2, 1), (128, 128)), ("gc9a01", "", 3, 0xA8, (0, 0), (240, 240))):
            board = Pretend(clock=0.0)
            glass = board.quick[8] = ColorGlass(board, 25)
            colors = screens._Colors(Part(f"screen\t\t\t{kind}\t11,10,25,8\t{more}{',' if more else ''}turned={turned}"), board)
            colors.begins()
            colors.put(bytes(colors.wide * colors.high * 2), 0, colors.high)
            self.assertEqual(((colors.wide, colors.high), dict(glass.orders)[0x36], min(glass.dots), max(glass.dots)), (size, bytes([way]), first, (first[0] + size[0] - 1, first[1] + size[1] - 1)), (kind, more, turned))

    def test_a_small_one_with_two_colors_beside_a_sensor(self):
        class Small(Registers):
            """An SSD1306: orders, or eight dots at once, one page below the other."""

            pages, orders = None, None

            def talk(self, sent, count):
                self.pages, self.orders = self.pages or [bytearray(128) for _ in range(8)], self.orders or []
                if sent[0] == 0x00:
                    self.orders.append(sent[1:])
                    if sent[1] == 0x21:
                        self.x, self.page = sent[2], sent[5]
                else:
                    self.pages[self.page][self.x:self.x + len(sent) - 1] = sent[1:]
                return b""

        board, small = Pretend(clock=0.0), Small({})
        board.chips[2, 3] = {0x3D: small, 0x77: bme280()}
        with mock.patch.object(screens.Wired, "shows"):
            self.wired("screen\t\t\tssd1306\t2,3\taddress=61", "reads\tair\tWarm\tbme280\t2,3\t", board=board)
        self.assertEqual(self.reads("air"), 25.1)
        face = self.product.device.face
        drawn = screens.faces.Drawn(face.wide, face.high, screens.dot_for)
        face.draws(drawn, 0.0)

        def lit(x, y):  # it stands on its head in its memory: that is how its glass is mounted
            return small.pages[(63 - y) >> 3][127 - x] >> ((63 - y) & 7) & 1

        # 120 by 90 fits as 85 by 64: its left eye is around 49, 27, its right one around 78, 27, and between them it is dark.
        self.assertEqual([lit(*at) for at in ((49, 27), (79, 27), (64, 27), (0, 0), (127, 63))], [1, 1, 0, 0, 0])
        many = len(small.orders)
        face._glass.put(drawn.picture.raw, 0, 64)
        self.assertEqual(len(small.orders), many, "what is the same doesn't go over the two wires again")
        self.assertIn("nothing answers at 0x3C", self.missing_screen())

    def missing_screen(self):
        self.wired("screen\t\t\tssd1306\t2,3\t", board=Pretend(clock=0.0))
        self.assertIsNone(self.product.device.face)
        return self.said[-1]


# ── With a line ─────────────────────────────────────────────────────────────


class OnALine(PinsTest):
    WIRES = "\n".join(("can\tlamp\tThe lamp\tswitch\t5\tstays=1", "can\tfan\tThe fan\tlevel\t13\t", "tells\tbell\tSomebody rang\tbutton\t4\t", "reads\twarm\tHow warm, in °C\tds18b20\t17\t"))

    def setUp(self):
        super().setUp()
        self.line = FakeLine()
        self.addCleanup(self.line.stop)

    def start(self):
        self.board = Pretend()
        self.board.degrees[17] = 21.0
        self.product, self.pins = its.device(self.board, "A lamp", self.said.append)
        self.addCleanup(self.pins.close)
        self.addCleanup(self.product.close)
        self.pins.start()
        self.product.start(wait=False, code="K7Q-29F", line=self.line.url)
        return self.line.next("hello")

    def until(self, look, seconds=4):
        end = time.monotonic() + seconds
        while not look():
            self.assertLess(time.monotonic(), end, self.said)
            time.sleep(0.005)

    def ask(self, name, **args):
        self.line.send({"t": "do", "id": "1", "name": name, "args": args})
        return self.line.next("done")

    def test_from_the_first_start_to_other_wires(self):
        hello = self.start()
        self.assertEqual((hello["lib"], hello["commands"]), (f"ready/2/python/{__version__}", []), "the line gives `wires` to a program that says so")
        self.assertEqual(self.line.paired[0]["lib"], f"ready/2/python/{__version__}")
        begun = time.monotonic()
        self.line.send({"t": "rules", "rules": [{"id": "r", "can": "lamp", "args": {"on": "toggle"}, "tells": "bell", "when": []}], "wires": self.WIRES})
        hello = self.line.next("hello")
        self.assertLess(time.monotonic() - begun, 2)
        self.assertEqual(([one["name"] for one in hello["commands"]], [one["name"] for one in hello["events"]], [one["name"] for one in hello["readings"]]), (["lamp", "fan"], ["bell"], ["warm"]))
        self.assertTrue(self.product.device.connected.wait(3))
        self.assertTrue(self.ask("lamp", on=True)["ok"])
        self.assertEqual(self.board.on[5], ("out", True))
        # Its button, and its own rule: with no line in between.
        self.board.press(4, False)
        self.until(lambda: self.board.on[5] == ("out", False))
        # The same again changes nothing: no new hello. Another pin does.
        self.line.send({"t": "rules", "rules": [], "wires": self.WIRES})
        self.line.send({"t": "rules", "rules": [], "wires": self.WIRES.replace("\t13\t", "\t12\t")})
        self.line.next("hello")
        self.assertTrue(self.product.device.connected.wait(3))
        self.assertTrue(self.ask("fan", percent=100)["ok"])
        self.assertEqual((self.board.on[13], self.board.on[12]), (("duty", 0), ("duty", 254)))
        # What it knows stays beside its key: it works from its first second, before any line.
        self.product.close()
        self.pins.close()
        hello = self.start()
        self.assertEqual([one["name"] for one in hello["commands"]], ["lamp", "fan"])

    def moves(self):
        self.start()
        self.line.send({"t": "rules", "rules": [], "wires": self.WIRES})
        self.line.next("hello")
        self.assertTrue(self.product.device.connected.wait(3))
        self.assertTrue(self.ask("lamp", on=True)["ok"])
        self.assertTrue(self.ask("fan", percent=100)["ok"])
        self.assertEqual(self.board.on[13], ("duty", 254))

    def test_stop(self):
        self.moves()
        self.line.send({"t": "stop"})
        self.until(lambda: self.board.on[13] == ("duty", 0))
        self.assertEqual(self.board.on[5], ("out", True), "a light stays")

    def test_a_line_that_goes_quiet_stops_what_was_told_and_goes_on_moving(self):
        self.moves()
        self.line.silent = True
        quiet = time.monotonic()
        self.until(lambda: self.board.on[13] == ("duty", 0), 5)
        self.assertLess(time.monotonic() - quiet, 2.3, "two seconds")
        self.assertEqual(self.board.on[5], ("out", True), "a light stays")

    def test_a_line_that_drops_stops_it_at_once(self):
        self.moves()
        cut = time.monotonic()
        self.line.cut()
        self.until(lambda: self.board.on[13] == ("duty", 0))
        self.assertLess(time.monotonic() - cut, 2.0)


class Starts(PinsTest):
    def test_the_command(self):
        line = FakeLine()
        self.addCleanup(line.stop)
        line.bad_codes = ["BAD-234"]
        with mock.patch.object(its.signal, "signal"), mock.patch("builtins.print"):
            said = its.main(["--pretend", "--code", "BAD-234", "--line", line.url])
        self.assertTrue(said.startswith("chrysty pins: "), said)
        with mock.patch("chrysty.pins_linux.Linux", side_effect=senses.NotDone("this computer has no pins that it knows")):
            self.assertEqual(its.main([]), "chrysty pins: this computer has no pins that it knows")

    def test_chrysty_start_finds_it_and_the_doctor_says_what_is_off(self):
        at = os.path.join(tempfile.mkdtemp(), "model")
        for model, says in (("Raspberry Pi 4 Model B Rev 1.4\0", "Raspberry Pi"), ("NVIDIA Orin Nano Developer Kit\0", "Jetson"), ("Some PC\0", "")):
            with open(at, "w", encoding="utf-8") as file:
                file.write(model)
            self.assertEqual(start.pins_of(at), says)
        self.assertEqual(start.pins_of(at + "x"), "")
        self.assertTrue(start._key_exists("Anything", "pins"), "it asks for its code by itself")
        kernel = FakeKernel()
        del kernel.tree["/dev/i2c-1"]
        said = linux.looks_at_pins(kernel)
        self.assertEqual([ok for ok, _ in said], [True, False, True])
        self.assertIn("do_i2c 0", said[1][1])
        config = os.path.join(tempfile.mkdtemp(), "chrysty.toml")
        with open(config, "w", encoding="utf-8") as file:
            file.write('name = "Raspberry Pi"\nbridge = "pins"\n')
        out = []
        with mock.patch.object(linux, "Kernel", lambda: kernel), mock.patch.object(doctor, "_reach", return_value=None):
            doctor.run_doctor(argparse.Namespace(config=config, name=None, line="http://127.0.0.1:9", lines=5, timeout=1), out.append)
        self.assertIn("do_i2c 0", "\n".join(out))


if __name__ == "__main__":
    unittest.main()
