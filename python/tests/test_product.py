"""Product, against a pretend Studio and a pretend line on this computer:

    cd python && py -3 -m unittest tests.test_product -v

Started for the first time it asks the Studio, keeps its key, and never asks again; `can` runs your function with what
it was given; `reads` is sent when it changes; Stop reaches your on_stop; a key that opens nothing any more is replaced
by itself; a wrong code says so.
"""

import asyncio
import http.server
import contextlib
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from typing import Literal, Optional
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from chrysty import LineRefused, PairError, Product  # noqa: E402
from chrysty.product import _plain, _program, _value, key_file, rules_file  # noqa: E402
from chrysty.protocol import CLOSE_CLAIMED, read_frame  # noqa: E402
from tests.test_device import KEY, FakeLine  # noqa: E402


class FakeStudio:
    """POST /api/connect, as the Studio on this computer answers it; and /v1/pair, for the codes that don't work."""

    def __init__(self, line, port=0):
        self.asked, self.pair_answer = [], (403, {"ok": False, "error": "bad_code"})
        studio = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/api/connect":
                    studio.asked.append(body)
                    status, answer = 200, {"ok": True, "name": "Nora", "line": line, "code": "K7Q-29F"}
                else:
                    status, answer = studio.pair_answer
                data = json.dumps(answer).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


class ProductTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        env = {"CHRYSTY_HOME": self.folder, "CHRYSTY_CODE": "", "CHRYSTY_LINE": "", "CHRYSTY_STUDIO": "http://127.0.0.1:9"}
        patched = mock.patch.dict(os.environ, env)
        patched.start()
        self.addCleanup(patched.stop)
        self.line = FakeLine()
        self.addCleanup(self.line.stop)
        self.studio = FakeStudio(self.line.url)
        self.addCleanup(self.studio.stop)
        self.said = []
        self.robot = self.product()

    def product(self):
        robot = Product("A home robot with wheels", log=self.said.append)
        self.addCleanup(robot.close)
        return robot

    def start(self, robot=None, **how):
        robot = robot or self.robot
        robot.start(wait=False, **{"studio": self.studio.url, **how})
        hello = self.line.next("hello")
        self.assertTrue(robot.device.connected.wait(3), "connected")
        return hello

    def ask(self, name, **args):
        self.line.send({"t": "do", "id": "1", "name": name, "args": args})
        return self.line.next("done")

    def snap(self):
        """Asks it for a photo: its answer, and the photo."""
        self.line.send({"t": "do", "id": "1", "name": "snap", "args": {}})
        done, photo = self.line.each("done", "photo")
        return done, read_frame(photo[1])

    def until(self, what, look, seconds=3):
        end = time.monotonic() + seconds
        while not look():
            self.assertLess(time.monotonic(), end, f"waited {seconds} s for: {what}")
            time.sleep(0.01)

    # ── Connecting ──

    def test_the_first_time_the_studio_gives_its_key_then_it_is_kept(self):
        self.start()
        self.assertEqual(len(self.studio.asked), 1)
        self.assertEqual(self.studio.asked[0]["about"], "A home robot with wheels")
        with open(key_file(_program(None)), encoding="utf-8") as handle:
            self.assertEqual(json.load(handle), {"line": self.line.url, "key": KEY})
        self.robot.close()
        self.start(self.product())
        self.assertEqual((len(self.studio.asked), len(self.line.paired)), (1, 1), "the same program is the same product")
        self.assertNotEqual(key_file(_program(None)), key_file(_program("the arm")))

    def test_its_name_comes_from_the_studio(self):
        self.start()
        self.line.send({"t": "name", "name": "Nora"})
        self.until("its name", lambda: self.robot.name == "Nora")

    def test_a_code_from_another_computer(self):
        self.start(code="ABC-234", line=self.line.url)
        self.assertEqual(self.studio.asked, [])
        self.assertEqual(self.line.paired[0]["code"], "ABC-234")

    def test_its_code_is_used_once_and_another_one_connects_it_anew(self):
        self.start(code="ABC-234", line=self.line.url)
        self.robot.close()
        self.start(self.product(), code="abc 234", line=self.line.url)
        self.assertEqual(len(self.line.paired), 1, "its key is kept: the code has done its work")
        self.robot.close()
        self.start(self.product(), code="XYZ-789", line=self.line.url)
        self.assertEqual([one["code"] for one in self.line.paired], ["ABC-234", "XYZ-789"])

    def test_in_a_terminal_it_asks_for_the_code_and_again_when_it_was_mistyped(self):
        questions, printed = [], []
        typed = iter(["", "ABC-243", "ABC-234"])

        def ask(question, still):
            self.assertTrue(still())
            questions.append(question)
            return next(typed)

        self.line.bad_codes.append("ABC-243")
        with mock.patch("chrysty.terminal.ask", ask), mock.patch("chrysty.product._print", printed.append):
            robot = Product("A home robot with wheels")
            self.addCleanup(robot.close)
            robot.start(wait=False, studio="http://127.0.0.1:9", line=self.line.url)
            self.assertTrue(robot.device.connected.wait(15), printed)
        self.assertEqual(len(questions), 3)
        self.assertRegex(questions[0], "^chrysty: Type the code from the Studio .+: Connect a device.:$")
        self.assertEqual([one["code"] for one in self.line.paired][-1], "ABC-234")
        self.assertIn("the code didn't work", printed[0])

    def test_with_nobody_at_a_terminal_it_says_what_it_needs(self):
        printed = []
        with mock.patch("chrysty.terminal.somebody", lambda: False), mock.patch("chrysty.product._print", printed.append):
            robot = Product("A home robot with wheels")
            self.addCleanup(robot.close)
            robot.start(wait=False, studio="http://127.0.0.1:9")
            self.until("what it needs", lambda: printed, 8)
        self.assertRegex(printed[0], "^chrysty: It needs the code from the Studio .+ Trying again")

    def test_too_many_at_once_or_not_our_day(self):
        for status, says in ((429, "Many products connect from here right now. Trying again…"), (503, "the line answered 503 slow_down. Trying again…")):
            class Busy(http.server.BaseHTTPRequestHandler):
                def do_POST(self):
                    self.rfile.read(int(self.headers["Content-Length"]))  # its answer may be lost otherwise
                    self.send_response(status)
                    self.end_headers()
                    self.wfile.write(b'{"ok": false, "error": "slow_down"}')

                def log_message(self, *_):
                    pass

            line = http.server.HTTPServer(("127.0.0.1", 0), Busy)
            threading.Thread(target=line.serve_forever, daemon=True).start()
            said = []
            robot = Product("A lamp", program=f"says {status}", log=said.append)
            self.addCleanup(robot.close)
            robot.start(wait=False, code="ABC-234", line=f"http://127.0.0.1:{line.server_port}")
            self.until("what it says", lambda: said, 8)
            robot.close()
            line.shutdown()
            line.server_close()
            self.assertEqual(said[0], says)

    def test_a_wrong_code_says_so_and_stops(self):
        with self.assertRaisesRegex(PairError, "Get a new one in the Studio"):
            self.robot.start(code="ABC-234", line=self.studio.url)
        with self.assertRaisesRegex(PairError, "the device key didn't work: make a new one in the Studio"):
            self.product().start(code="DNQBL-4SP5T-X7K2M-9PQRS", line=self.studio.url)
        self.studio.pair_answer = (403, {"ok": False, "error": "full"})
        with self.assertRaisesRegex(PairError, "as many devices as it may have"):
            self.product().start(code="ABC-234", line=self.studio.url)

    def test_one_that_people_buy_shows_its_code_until_somebody_has_it(self):
        self.line.claim, self.line.unclaimed, shown = "K7Q2-9FM4-X8PD", True, []
        self.robot.on_unclaimed(shown.append)
        self.robot.start(wait=False, code="DNQBL-4SP5T-X7K2M-9PQRS", line=self.line.url)
        self.line.next("hello")
        self.until("its code", lambda: shown == ["K7Q2-9FM4-X8PD"])
        self.line.unclaimed = False
        self.line.send({"t": "bye", "why": "claimed"})
        self.line.close(self.line.conn, CLOSE_CLAIMED)
        self.assertTrue(self.robot.device.connected.wait(3), "somebody added it")
        self.assertEqual(shown, ["K7Q2-9FM4-X8PD", None], "once: its screen shows the code no more")
        # Its connection comes back: nothing new for its screen.
        self.robot.device.connected.clear()
        self.line.next("hello")
        self.line.close(self.line.conn, 1012)
        self.assertTrue(self.robot.device.connected.wait(8), "back")
        self.assertEqual(shown, ["K7Q2-9FM4-X8PD", None])

    def test_it_waits_for_a_studio_that_opens_later_and_says_it_once(self):
        port = int(self.studio.url.rsplit(":", 1)[1])
        self.studio.stop()
        self.robot.start(wait=False, studio=f"http://127.0.0.1:{port}")
        self.until("two tries", lambda: self.said, 8)
        time.sleep(0.8)
        self.assertEqual(len(self.said), 1, self.said)
        self.assertIn("It needs the code from the Studio (https://intelligence.chrysty.dev/studio: Connect a device): give it once, CHRYSTY_CODE=", self.said[0])
        later = FakeStudio(self.line.url, port)
        self.addCleanup(later.stop)
        self.line.next("hello", 8)
        self.assertTrue(self.robot.device.connected.wait(3))

    def test_a_key_that_opens_nothing_any_more_is_replaced(self):
        old = "cdk1." + "cd" * 16 + "." + "O" * 43
        self.line.bad_keys.append(old)
        path = key_file(_program(None))
        os.makedirs(os.path.dirname(path))
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"line": self.line.url, "key": old}, handle)
        self.robot.start(wait=False, studio=self.studio.url)
        self.assertTrue(self.robot.device.connected.wait(5), self.said)
        self.assertEqual(len(self.studio.asked), 1)
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle)["key"], KEY)

    def test_deleted_in_the_studio_it_stops_and_forgets_its_key(self):
        self.line.refuse = 4004
        with self.assertRaisesRegex(LineRefused, "removed in the Studio: connect it again with a new code"):
            self.robot.start(studio=self.studio.url)
        self.assertFalse(os.path.exists(key_file(_program(None))))

    # ── What it can do ──

    def test_can_runs_your_function(self):
        robot, ran = self.robot, []

        @robot.can("Drive to a room: kitchen, living room or bedroom")
        def drive(room: str, slowly: bool = False, speed=0.5):
            ran.append((room, slowly, speed))
            return "arrived"

        @robot.can("Open the front door", risky=True, moves=False, limit=5)
        def openDoor(which_one: Literal["front", "back"], times: Optional[int] = None):
            raise RuntimeError("the lock is stuck")

        @robot.can
        def wave():
            """Wave
            hello."""

        hello = self.start()
        self.assertEqual(hello["commands"], [
            {"name": "drive", "about": "Drive to a room: kitchen, living room or bedroom", "args": ["room", "slowly", "speed"],
             "kinds": ["text", "bool?", "number?"], "risky": None, "moves": True, "limit": 30},
            {"name": "open_door", "about": "Open the front door", "args": ["which_one", "times"],
             "kinds": ["text", "number?"], "values": {"which_one": ["front", "back"]}, "risky": True, "moves": False, "limit": 5},
            {"name": "wave", "about": "Wave hello.", "args": [], "risky": None, "moves": True, "limit": 30}])
        self.assertEqual(self.ask("drive", room="kitchen", slowly=True), {"t": "done", "id": "1", "ok": True, "v": "arrived"})
        self.assertEqual(ran, [("kitchen", True, 0.5)])
        self.assertEqual(self.ask("open_door", which_one="front")["err"], "RuntimeError: the lock is stuck")
        self.assertTrue(self.ask("wave")["ok"])
        self.assertEqual(drive("bedroom"), "arrived")  # still your own function

    def test_too_many_values(self):
        for some in ((), ("",), ("x" * 61,), tuple(range(101))):
            with self.assertRaisesRegex(ValueError, "at most 100 values, each 1 to 60 characters") if some else contextlib.nullcontext():
                def turn(side):
                    pass

                turn.__annotations__["side"] = Literal[some] if some else str
                self.robot.can("Turn your head", name="turn")(turn)

    def test_one_of_a_few_values(self):
        drinks = []

        @self.robot.can("Make a drink: espresso, latte or hot water")
        def make(drink: Literal["espresso", "latte", "hot_water"], cups: Optional[Literal[1, 2]] = None):
            drinks.append((drink, cups))

        @self.robot.can("Tilt by 30 or 60 degrees")
        def tilt(degrees: Literal["30", "60"]):
            pass

        made = self.start()["commands"][0]
        self.assertEqual((made["about"], made["kinds"], made["values"]),
                         ("Make a drink: espresso, latte or hot water", ["text", "number?"],
                          {"drink": ["espresso", "latte", "hot_water"], "cups": [1, 2]}))
        self.assertTrue(self.ask("make", drink="hot_water", cups=2)["ok"])
        self.assertTrue(self.ask("make", drink="Hot water", cups=None)["ok"])
        self.assertEqual(self.ask("make", drink="tea")["err"], "ValueError: drink: one of espresso, latte, hot_water")
        self.assertEqual(self.ask("make", drink="latte", cups=-1)["err"], "ValueError: cups: one of 1, 2")
        self.assertEqual(drinks, [("hot_water", 2), ("hot_water", None)])
        self.assertTrue(self.ask("tilt", degrees=30)["ok"])
        for degrees in (-30, "-30", 3):
            self.assertEqual(self.ask("tilt", degrees=degrees)["err"], "ValueError: degrees: one of 30, 60")

    def test_names_as_people_write_them(self):
        self.assertEqual([_plain(name, "can") for name in ("goToRoom", "go_to", "_drive", "Drive2")],
                         ["go_to_room", "go_to", "drive", "drive2"])
        with self.assertRaisesRegex(ValueError, "name="):
            self.robot.can("Fly")(lambda: None)

        class Wheels:
            def go(self, whereTo):
                return whereTo

        self.robot.can("Go somewhere")(Wheels().go)
        self.start()
        self.assertEqual(self.ask("go", where_to="kitchen")["v"], "kitchen")

    def test_an_async_function_in_a_plain_program(self):
        loops = []

        async def step():
            await asyncio.sleep(0.01)
            loops.append(asyncio.get_running_loop())
            return "done"

        self.robot.can("Take a step")(step)
        self.start()
        self.assertEqual((self.ask("step")["v"], self.ask("step")["v"]), ("done", "done"))
        self.assertIs(loops[0], loops[1], "one loop for all of them")

    def test_in_an_async_program_they_run_in_its_own_loop(self):
        seen = []

        async def program():
            async def step():
                seen.append(asyncio.get_running_loop())

            self.robot.can("Take a step")(step)
            with self.assertRaisesRegex(RuntimeError, "wait=False"):
                self.robot.start(studio=self.studio.url)
            self.robot.start(wait=False, studio=self.studio.url)
            answer = await asyncio.get_running_loop().run_in_executor(None, lambda: (self.line.next("hello"), self.robot.device.connected.wait(3), self.ask("step"))[-1])
            self.assertTrue(answer["ok"], answer)
            self.assertIs(seen[0], asyncio.get_running_loop())

        asyncio.run(program())

    # ── What it reads ──

    def test_reads_is_sent_when_it_changes(self):
        robot, level = self.robot, [82]

        @robot.reads("Battery left, in %", unit="%", every=0.2)
        def battery():
            return level[0]

        @robot.reads(every=0.2)
        def noisy():
            """Its sensor."""
            raise OSError("not plugged in")

        robot.reads("What it does now", name="doing")
        hello = self.start()
        self.assertEqual([(r["name"], r["about"], r["unit"]) for r in hello["readings"]],
                         [("battery", "Battery left, in %", "%"), ("noisy", "Its sensor.", ""), ("doing", "What it does now", "")])
        self.assertEqual(self.line.next("r")["r"], {"battery": 82})
        time.sleep(0.5)
        level[0] = 81
        self.assertEqual(self.line.next("r")["r"], {"battery": 81}, "nothing between: it hadn't changed")
        robot.now("doing", "resting")
        self.assertEqual(self.line.next("r")["r"], {"doing": "resting"})
        self.assertEqual([line for line in self.said if "noisy" in line], ['reads "noisy": OSError: not plugged in'], "said once")

    def test_values(self):
        class Numpy:
            ndim = 0

            def item(self):
                return 1.5

        self.assertEqual([_value(value) for value in (1, 2.5, True, None, float("nan"), "warm", ["a"], Numpy(), "x" * 200)],
                         [1, 2.5, True, None, None, "warm", "['a']", 1.5, "x" * 120])

    def test_sees_gives_one_photo_when_it_is_asked_for_one(self):
        jpeg, stopped = b"\xff\xd8\xff\xd9 a photo", threading.Event()
        shown = [jpeg]

        @self.robot.sees
        def look():
            return shown[0]

        @self.robot.can("Drive around")
        def drive():
            stopped.wait(5)

        hello = self.start()
        self.assertEqual([(command["name"], command["risky"], command["moves"]) for command in hello["commands"]],
                         [("snap", False, False), ("drive", None, True)])
        time.sleep(0.1)
        self.assertFalse([one for one in list(self.line.received.queue) if isinstance(one, tuple)], "nobody asked: no photo leaves")
        done, (header, data) = self.snap()
        self.assertTrue(done["ok"])
        self.assertEqual((header["type"], bytes(data)), ("image/jpeg", look()))  # still your own function
        # Asked while it drives: the photo doesn't wait for the end of the way.
        self.line.send({"t": "do", "id": "2", "name": "drive", "args": {}})
        self.until("it drives", lambda: self.robot.device._armed())
        self.assertEqual(self.snap()[0], {"t": "done", "id": "1", "ok": True, "v": "sent"})
        stopped.set()
        self.assertEqual(self.line.next("done")["id"], "2")
        for wrong, why in ((None, "its camera gave no photo"), (b"hello, no photo", "can't be sent: a JPEG, a PNG or a WebP")):
            shown[0] = wrong
            done = self.ask("snap")
            self.assertFalse(done["ok"])
            self.assertIn(why, done["err"])

    def test_happened(self):
        self.robot.tells("stuck", "It can't move any more")
        hello = self.start()
        self.assertEqual(hello["events"], [{"name": "stuck", "about": "It can't move any more"}])
        self.robot.happened("stuck", where="hallway")
        self.assertEqual(self.line.next("e"), {"t": "e", "n": "stuck", "d": {"where": "hallway"}})

    # ── Stopping ──

    def test_stop(self):
        robot, stops = self.robot, []
        robot.on_stop(lambda: stops.append("stopped"))
        robot.on_stop(lambda why: stops.append(why))

        @robot.can("Drive around")
        def drive():
            robot.stopping.wait(5)
            return "arrived"

        self.start()
        self.line.send({"t": "do", "id": "1", "name": "drive", "args": {}})
        self.line.next("ack")
        self.until("it moves", lambda: robot.device._armed())
        self.line.send({"t": "stop"})
        self.assertEqual(self.line.next("done"), {"t": "done", "id": "1", "ok": False, "err": "stopped"})
        self.assertEqual(stops, ["stopped", "stop"])

    def test_closing_while_it_moves_stops_it(self):
        robot, stops = self.robot, []

        @robot.on_stop
        def halt(why):
            stops.append(why)

        @robot.can("Drive around")
        def drive():
            robot.stopping.wait(5)

        self.start()
        self.line.send({"t": "do", "id": "1", "name": "drive", "args": {}})
        self.until("it moves", lambda: robot.device._armed())
        robot.close()
        self.assertEqual(stops, ["stop"])

    def test_too_long_says_how_to_give_it_more_time(self):
        @self.robot.can("Drive around", limit=1)
        def drive():
            self.robot.stopping.wait(5)

        self.start()
        self.assertEqual(self.ask("drive")["err"], "timeout")
        self.until("the advice", lambda: any("limit=4" in line for line in self.said))

    # ── What it does by itself ──

    COLD = {"id": "heating", "tells": "", "when": [{"reading": "temperature", "is": "below", "value": 18}], "can": "heating", "args": {"degrees": 20}}

    def thermostat(self, robot, now, ran):
        """A thermostat on wheels: what it reads is what `now` says."""
        robot.can("Set the heating, in degrees", name="heating", moves=False, risky=False)(lambda degrees: ran.append(degrees))
        robot.can("Drive to a room", name="drive", risky=False)(lambda room: ran.append(room))
        robot.can("Open the front door", name="open_door", moves=False, risky=True)(lambda: ran.append("open"))
        robot.reads("The temperature, in degrees", name="temperature", every=0.2)(lambda: now["temperature"])
        robot.reads("The door", name="door", every=0.2)(lambda: now.get("door", "closed"))
        robot.tells("bell", "Someone rang")
        return robot

    def rules(self, *rules):
        self.line.send({"t": "rules", "rules": list(rules)})

    def test_a_rule_runs_when_it_turns_true_once_and_is_told(self):
        now, ran = {"temperature": 19}, []
        self.start(self.thermostat(self.robot, now, ran))
        self.rules(self.COLD)
        time.sleep(0.5)
        self.assertEqual(ran, [])
        now["temperature"] = 17.5
        self.assertEqual(self.line.next("ruled"), {"t": "ruled", "id": "heating", "ok": True})
        now["temperature"] = 17
        time.sleep(0.5)
        self.assertEqual(ran, [20], "once, while it stays cold")
        # The line comes back and gives the same rules: nothing starts again. One that changed does.
        self.rules(self.COLD)
        time.sleep(0.4)
        self.assertEqual(ran, [20])
        self.rules({**self.COLD, "args": {"degrees": 21}})
        self.until("the changed rule", lambda: ran == [20, 21])
        self.rules()
        time.sleep(0.1)
        now["temperature"] = 19
        time.sleep(0.4)
        now["temperature"] = 16
        time.sleep(0.5)
        self.assertEqual(ran, [20, 21], "taken away in the chat: no more")

    def test_with_no_line_it_still_follows_them_also_when_it_was_started_like_that(self):
        now, ran = {"temperature": 19}, []
        self.start(self.thermostat(self.robot, now, ran))
        self.rules(self.COLD, {**self.COLD, "id": "drive", "can": "drive", "args": {"room": "kitchen"}})
        self.until("its rules, kept", lambda: os.path.exists(rules_file(key_file(_program(None)))))
        self.line.stop()
        self.until("it knows that its line is gone", lambda: not self.robot.connected)
        now["temperature"] = 17
        self.until("the heating", lambda: ran)
        time.sleep(0.5)
        self.assertEqual(ran, [20], "the heating, and never what moves: nobody could stop it")
        # Its computer starts again, still with no line.
        self.robot.close()
        again = self.thermostat(self.product(), now, ran)
        again.start(wait=False, studio=self.studio.url)
        self.until("the heating again", lambda: ran == [20, 20])
        # The line is back: it tells what it did, and what waited for the line runs.
        self.line = FakeLine(int(self.line.url.rsplit(":", 1)[1]))
        self.addCleanup(self.line.stop)
        self.assertEqual(self.line.next("ruled", 8), {"t": "ruled", "id": "heating", "ok": True})
        self.assertEqual(self.line.next("ruled"), {"t": "ruled", "id": "drive", "ok": True})
        self.assertEqual(ran, [20, 20, "kitchen"])

    def test_at_something_it_tells_while_the_conditions_hold(self):
        now, ran = {"temperature": 19, "door": "open"}, []
        self.start(self.thermostat(self.robot, now, ran))
        self.rules({"id": "bell", "tells": "bell", "when": [{"reading": "door", "is": "equal", "value": "closed"}], "can": "heating", "args": {"degrees": 22}})
        time.sleep(0.4)
        self.robot.happened("bell")
        time.sleep(0.3)
        self.assertEqual(ran, [])
        now["door"] = "closed"
        time.sleep(0.4)
        self.assertEqual(ran, [], "the door closing is not what it waits for")
        self.robot.happened("bell")
        self.until("the bell", lambda: ran == [22])
        # Each press counts, soon after the last one too; what bounces doesn't.
        self.robot.happened("bell")
        time.sleep(0.35)
        self.assertEqual(ran, [22])
        self.robot.happened("bell")
        self.until("the bell again", lambda: ran == [22, 22])

    def test_what_a_button_starts_doesnt_start_again_while_it_goes_on(self):
        robot, ran = self.robot, []
        robot.can("Wave", name="wave", moves=False)(lambda: (ran.append(1), time.sleep(0.8)) and None)
        robot.tells("bell", "Someone rang")
        self.start()
        self.rules({"id": "bell", "tells": "bell", "when": [], "can": "wave", "args": {}})
        self.until("its rules, kept", lambda: os.path.exists(rules_file(key_file(_program(None)))))
        robot.happened("bell")
        self.until("it waves", lambda: ran)
        time.sleep(0.4)
        robot.happened("bell")
        self.assertEqual(self.line.next("ruled"), {"t": "ruled", "id": "bell", "ok": True})
        time.sleep(0.2)
        self.assertEqual(ran, [1], "a child that presses ten times doesn't let it wave for a minute")
        robot.happened("bell")
        self.until("it waves again", lambda: ran == [1, 1])

    def test_never_what_a_person_must_say_yes_to_nor_what_it_cant_read(self):
        now, ran = {"temperature": None}, []
        self.start(self.thermostat(self.robot, now, ran))
        closed = [{"reading": "door", "is": "equal", "value": "closed"}]
        self.rules({**self.COLD, "can": "open_door", "when": closed}, self.COLD, {**self.COLD, "id": "x", "can": "fly", "when": closed}, {"id": "y"}, "nonsense", None)
        time.sleep(0.6)
        self.assertEqual(ran, [])

    def test_a_rule_that_fails_says_why_and_stop_stops_it(self):
        robot = self.robot
        robot.can("Blow", name="blow", moves=False)(lambda: 1 / 0)
        robot.can("Turn", name="turn")(lambda: robot.stopping.wait(2) and None)
        robot.reads("Is it hot?", name="hot")(lambda: True)
        self.start()
        hot = [{"reading": "hot", "is": "equal", "value": True}]
        self.rules({"id": "blow", "when": hot, "can": "blow"}, {"id": "turn", "when": hot, "can": "turn", "args": {}})
        self.assertEqual(self.line.next("ruled"), {"t": "ruled", "id": "blow", "ok": False, "err": "ZeroDivisionError: division by zero"})
        self.until("it turns", lambda: robot.device._armed())
        self.line.send({"t": "stop"})
        self.assertEqual(self.line.next("ruled"), {"t": "ruled", "id": "turn", "ok": False, "err": "stopped"})

    def test_deleted_it_forgets_its_rules_too(self):
        self.start(self.thermostat(self.robot, {"temperature": 19}, []))
        self.rules(self.COLD)
        path = rules_file(key_file(_program(None)))
        self.until("its rules, kept", lambda: os.path.exists(path))
        self.line.refuse = 4004
        self.line.conn.close()
        self.until("it stops for good", lambda: self.robot.device.failure, 8)
        self.assertFalse(os.path.exists(path))


if __name__ == "__main__":
    unittest.main()
