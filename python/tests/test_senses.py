"""What a product notices by itself, with pretend eyes, ears and voice: no camera, no microphone, no package.

    cd python && py -3 -m unittest tests.test_senses -v

A squat is counted when it is over, half of one isn't, and after a rest the next one is number 1. Only the senses that a
notice needs work. What is noticed is a reading and something it tells, so rules use it too, with no line at all.
"""

import json
import os
import sys
import time
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from chrysty.models import models, plain  # noqa: E402
from chrysty.notices import notices_from  # noqa: E402
from chrysty.senses import Senses, signals  # noqa: E402
from tests import test_product  # noqa: E402

SQUATS = {"id": "squats", "count": {"from": [{"reading": "body.knee", "is": "below", "value": 105}], "to": [{"reading": "body.knee", "is": "above", "value": 145}]}, "again": 30, "says": "{n}", "lang": "en"}
ASLEEP = {"id": "asleep", "when": [{"reading": "face.eyes_closed", "is": "above", "value": 0.5}], "for": 3}
PLANK = {"id": "plank", "lasts": [{"reading": "body.back", "is": "above", "value": 60}]}
GLASS = {"id": "glass", "when": [{"reading": "sound.Glass", "is": "above", "value": 0.4}, {"reading": "sound.Shatter", "is": "above", "value": 0.4}], "any": True}


def played(given, *steps):
    """(second, {signal: value})… → what happened, as (second, value)."""
    [notice] = notices_from({"notices": [given]})
    out = []
    for at, values in steps:
        value, happened = notice.look(values.get, at)
        if happened:
            out.append((at, notice.n if notice.n is not None else value, notice.said()))
    return out


def knee(*angles, start=0.0, step=0.5):
    return [(start + i * step, {"body.knee": angle}) for i, angle in enumerate(angles)]


class NoticeTest(unittest.TestCase):
    def test_a_squat_counts_once_it_is_over(self):
        self.assertEqual(played(SQUATS, *knee(170, 120, 90, 88, 130, 160, 170, 100, 95, 150)), [(2.5, 1, "1"), (4.5, 2, "2")])

    def test_half_of_one_does_not_nor_a_knee_nobody_sees(self):
        self.assertEqual(played(SQUATS, *knee(170, 120, 118, 160, 170, None, None, 165)), [])
        # Hidden for a moment, on the way up: it still counts.
        self.assertEqual(played(SQUATS, *knee(170, 95, None, None, 165)), [(2.0, 1, "1")])

    def test_after_a_rest_the_next_is_number_one(self):
        steps = knee(170, 90, 160, 90, 160) + knee(170, 90, 160, start=40)
        self.assertEqual([n for _, n, _ in played(SQUATS, *steps)], [1, 2, 1])

    def test_a_trembling_camera_counts_nothing(self):
        self.assertEqual([n for _, n, _ in played(SQUATS, *knee(100, 150, 100, 150, 100, 150, step=0.1))], [1, 2], "two in half a second, never three")

    def test_asleep_only_after_a_while_and_a_blink_of_the_camera_changes_nothing(self):
        closed = lambda *values, start=0.0: [(start + i * 0.5, {"face.eyes_closed": value}) for i, value in enumerate(values)]
        self.assertEqual(played(ASLEEP, *closed(0.9, 0.9, 0.9, 0.1, 0.1, 0.1, 0.9, 0.9)), [])
        self.assertEqual(played(ASLEEP, *closed(0.9, 0.9, 0.9, None, 0.9, 0.9, 0.9, 0.9, 0.9)), [(3.0, True, "")])
        # It happens once, and again only after it was over.
        steps = closed(*[0.9] * 20, *[0.1] * 4, *[0.9] * 10)
        self.assertEqual([at for at, *_ in played(ASLEEP, *steps)], [3.0, 15.0])

    def test_how_long_it_was_is_told_when_it_is_over(self):
        back = lambda *values: [(i * 1.0, {"body.back": value}) for i, value in enumerate(values)]
        spoken = {**PLANK, "says": "{n} seconds", "lang": "en"}
        self.assertEqual(played(spoken, *back(10, *[80] * 13, 10, 10, 10, 10)), [(15.0, 12, "12 seconds")])
        self.assertEqual(played(spoken, *back(10, 80, 80, 10, 10, 10)), [], "a second isn't one")

    def test_one_of_several_names_is_enough(self):
        self.assertEqual(played(GLASS, (0, {"sound.Glass": 0.1, "sound.Shatter": 0.7})), [(0, True, "")])
        self.assertEqual(played({**GLASS, "any": False}, (0, {"sound.Glass": 0.1, "sound.Shatter": 0.7})), [])

    def test_the_same_one_goes_on_where_it_was_and_what_it_cant_read_is_left(self):
        [before] = notices_from({"notices": [SQUATS]})
        for at, values in knee(170, 90, 160):
            before.look(values.get, at)
        first, *others = notices_from({"notices": [SQUATS, {"id": "x"}, {"when": []}, 3, {"id": "y", "count": {"from": SQUATS["count"]["from"]}}]}, [before])
        self.assertIs(first, before)
        self.assertEqual((first.value, others), (1, []))
        [changed] = notices_from({"notices": [{**SQUATS, "again": 60}]}, [before])
        self.assertEqual(changed.value, 0)
        self.assertEqual([notices_from(one) for one in (None, {}, {"notices": "no"}, [])], [[], [], [], []])


class PretendEyes:
    def __init__(self, source, ways, saw, log):
        self.source, self.saw, self.wanted, self.closed = source, saw, None, False
        PretendEyes.last = self

    def want(self, kinds):
        self.wanted = kinds

    def photo(self):
        return b"\xff\xd8photo"

    def close(self):
        self.closed = True


class PretendEars:
    def __init__(self, source, heard, log):
        self.source, self.heard, self.wanted, self.words, self.quiet = source, heard, None, None, []
        PretendEars.last = self

    def want(self, kinds, words, ready=None):
        self.wanted, self.words = kinds, words
        if ready:
            ready()

    def hush(self, seconds):
        self.quiet.append(seconds)

    def close(self):
        pass


class PretendSpeaker:
    def __init__(self, sink, log):
        self.said = []
        PretendSpeaker.last = self

    def say(self, sound):
        self.said.append(sound)
        return 0.1

    def close(self):
        pass


class PretendVoice:
    made = []

    def __init__(self, voice=0):
        pass

    def sound(self, text, language="en"):
        PretendVoice.made.append(text)
        return f"{language}: {text}"


class SensesTest(test_product.ProductTest):
    """A product with pretend senses, on the pretend line."""

    def setUp(self):
        super().setUp()
        PretendVoice.made = []
        patched = mock.patch.dict(sys.modules, {
            "chrysty.eyes": types.SimpleNamespace(Eyes=PretendEyes), "chrysty.ears": types.SimpleNamespace(Ears=PretendEars),
            "chrysty.voice": types.SimpleNamespace(Loudspeaker=PretendSpeaker, OwnVoice=PretendVoice),
        })
        patched.start()
        self.addCleanup(patched.stop)

    def notices(self, *notices, **more):
        self.line.send({"t": "rules", "rules": more.pop("rules", []), "notices": list(notices), **more})

    def see(self, kind="body", **values):
        PretendEyes.last.saw(kind, values, time.monotonic())

    def test_only_what_is_needed_looks_and_listens(self):
        self.robot.senses(camera=0, microphone=True, speaker=True)
        hello = self.start()
        [does] = [one for one in hello["commands"] if one["name"] == "senses"]
        self.assertEqual((does["about"], does.get("risky"), does.get("moves")), ("eyes, ears, voice", False, False))
        self.assertIn("snap", [one["name"] for one in hello["commands"]], "the same camera gives its photo")
        eyes, ears = PretendEyes.last, PretendEars.last
        self.assertFalse(eyes.wanted, "the camera is off until there is something to notice")
        self.assertFalse(ears.wanted)
        self.notices()
        self.until("its first name", lambda: ears.words == {"Hey Christy", "Hey Kristy"})
        self.assertIn('say "Hey Chrysty", and talk with it', self.said)
        self.line.send({"t": "rules", "rules": [], "notices": [], "self": {"name": "Nora"}})
        self.until("its name", lambda: ears.words == {"Nora"})
        self.assertIn('say "Nora", and talk with it', self.said)
        self.robot.device.senses.named = False  # called=False: only its button
        self.notices(SQUATS, {"id": "lights", "when": [{"reading": "word.lights off", "is": "equal", "value": True}]})
        self.until("the eyes", lambda: eyes.wanted == {"body"})
        self.assertEqual((ears.wanted, ears.words), ({"word"}, {"lights off"}))
        self.notices()
        self.until("nothing any more", lambda: not eyes.wanted and not ears.wanted)

    def test_squats_are_told_shown_and_said(self):
        self.robot.senses(camera=0, speaker=True)
        self.start()
        self.notices(SQUATS, language="es")
        self.until("it follows them", lambda: PretendEyes.last.wanted == {"body"})
        for angle in (170, 90, 160):
            self.see(knee=angle)
            time.sleep(0.02)
        self.assertEqual(self.line.next("e"), {"t": "e", "n": "squats", "d": {"n": 1}})
        self.until("the number, in the language of whoever has it", lambda: PretendSpeaker.last.said == ["es: 1"])
        self.assertEqual(self.robot.device.senses.value("squats"), 1)
        for angle in (90, 160):
            time.sleep(0.35)
            self.see(knee=angle)
        self.until("the second", lambda: PretendSpeaker.last.said == ["es: 1", "es: 2"])
        self.until("the numbers ahead, ready before they are needed", lambda: {str(n) for n in range(1, 13)} <= set(PretendVoice.made))
        done = self.ask("senses")
        self.assertTrue(done["ok"])
        self.assertEqual(json.loads(done["v"]), {"body.knee": [160, 90, 170]})

    def test_a_rule_waits_for_it_with_no_line_also_after_a_new_start(self):
        ran = []
        rule = {"id": "dark", "when": [{"reading": "asleep", "is": "equal", "value": True}], "can": "lights", "args": {}}
        asleep = {**ASLEEP, "for": 0.2}

        def robot():
            one = self.product()
            one.can("Turn the lights off", name="lights", moves=False, risky=False)(lambda: ran.append("off"))
            one.senses(camera=0)
            return one

        self.robot.close()
        first = robot()
        self.start(first)
        self.notices(asleep, rules=[rule])
        self.until("the eyes", lambda: PretendEyes.last.wanted == {"face"})
        self.line.stop()  # the Wi-Fi is off
        for _ in range(8):
            self.see("face", eyes_closed=0.9)
            time.sleep(0.05)
        self.until("the lights", lambda: ran == ["off"])
        first.close()
        self.assertTrue(PretendEyes.last.closed)
        again = robot()
        again.start(wait=False, studio=self.studio.url)
        self.until("what it notices, kept", lambda: PretendEyes.last.wanted == {"face"})
        for _ in range(8):
            self.see("face", eyes_closed=0.9)
            time.sleep(0.05)
        self.until("the lights again", lambda: ran == ["off", "off"])

    def test_what_it_shows_all_the_time_is_told_twice_a_second_at_most(self):
        self.robot.senses(camera=0)
        self.start()
        self.notices({"id": "people", "shows": "thing.person"})
        self.until("the eyes", lambda: PretendEyes.last.wanted == {"thing"})
        for i in range(30):
            self.see("thing", person=i % 3)
            time.sleep(0.01)
        self.assertLess(len([one for one in self.line.received.queue if isinstance(one, dict) and one.get("t") in ("reading", "readings")]), 4)

    def test_what_nobody_knows_and_what_isnt_there(self):
        senses = self.robot.senses(camera=0, microphone=True)
        self.start()
        self.assertEqual([senses.value(name) for name in ("body.knee", "thing.cup", "sound.Bark", "word.help")], [None, None, None, False])
        self.see("thing", cup=2, **{"cup.x": 0.4})
        self.assertEqual([senses.value(name) for name in ("thing.cup", "thing.cup.x", "thing.dog", "thing.dog.x")], [2, 0.4, 0, None])
        PretendEars.last.heard("word", {"help": True}, time.monotonic())
        PretendEars.last.heard("sound", {"Bark": 0.7}, time.monotonic())
        self.assertEqual([senses.value(name) for name in ("word.help", "word.stop", "sound.Bark", "sound.Meow")], [True, False, 0.7, 0])

    def test_it_says_what_it_would_need(self):
        self.robot.senses(microphone=True)
        self.start()
        self.notices(SQUATS)
        self.until("what is missing", lambda: any("can't notice squats" in line and "sees() and hears()" in line for line in self.said))
        with self.assertRaisesRegex(ValueError, "camera=0"):
            self.product().senses()
        with self.assertRaisesRegex(ValueError, "once"):
            self.robot.senses(camera=0)
        with self.assertRaisesRegex(ValueError, "loudspeaker"):
            self.robot.device.senses.say("Hello")


class SignalsTest(unittest.TestCase):
    def test_every_signal_has_its_words(self):
        about = signals()
        self.assertEqual(len(about["voice"]["languages"]), 31)
        for kind in ("body", "hand", "face"):
            for name, words in about["eyes"][kind]["signals"].items():
                self.assertTrue(words and name == name.lower(), f"{kind}.{name}")
        self.assertEqual(len(about["eyes"]["thing"]["names"]), 80)
        self.assertEqual(len(about["ears"]["sound"]["names"]), 527)

    def test_a_linux_without_a_desktop_is_told_what_to_install(self):
        for error in (OSError("libEGL.so.1: cannot open shared object file: No such file or directory"), ImportError("libGL.so.1: cannot open shared object file: No such file or directory")):
            self.assertIn("once: sudo apt install libportaudio2 libegl1 libgles2 libgl1 libglib2.0-0 (it has no libE" if "EGL" in str(error) else "(it has no libGL.so.1)", plain(error))
        self.assertEqual(plain(ImportError("No module named 'mediapipe'", name="mediapipe")), 'mediapipe isn\'t installed: pip install "chrysty[senses]>=1"')

    def test_who_made_each_model_is_said(self):
        page = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "licences.md")
        with open(page, encoding="utf-8") as file:
            said = file.read()
        for one in models().values():
            self.assertIn(f"| {one['about']} | {one['by']} | {one['licence']} |", said)


# The product's own tests ran in their file: here only the senses' ones.
for name in [name for name in dir(test_product.ProductTest) if name.startswith("test_")]:
    if name not in SensesTest.__dict__:
        setattr(SensesTest, name, None)


if __name__ == "__main__":
    unittest.main()
