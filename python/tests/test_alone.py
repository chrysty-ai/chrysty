"""Talking with no internet: a pretend small AI (what it answers is written here), pretend ears and a pretend voice.

    cd python && py -3 -m unittest tests.test_alone -v

It does what it was asked as soon as the small AI has chosen it, and only what can't go wrong with nobody at the Stop
button: what moves, what needs a yes, and what the Studio didn't find safe are never done, whatever the small AI says.
"""

import importlib
import json
import os
import sys
import threading
import time
import types
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from chrysty import alone  # noqa: E402
from tests import test_product  # noqa: E402

AI = alone.AI
QUIET = bytes(1024)


class SmallAi:
    """Ollama, as far as the kit uses it. `next`: what it answers, one after the other; `asked`: what it was asked."""

    def __init__(self, *models):
        self.next, self.asked = [], []
        ai = self

        class Door(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def give(self, *lines):
                self.send_response(200)
                self.end_headers()
                try:
                    for line in lines:
                        self.wfile.write(json.dumps(line).encode() + b"\n")
                except OSError:
                    pass  # it has heard enough

            def do_GET(self):
                self.give({"models": [{"name": name} for name in models]})

            def do_POST(self):
                ai.asked.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                text = json.dumps(ai.next.pop(0) if ai.next else {"do": "talk", "say": "Hello."}, ensure_ascii=False)
                self.give(*({"message": {"content": text[at:at + 3]}} for at in range(0, len(text), 3)), {"done": True})

        self.door = ThreadingHTTPServer(("127.0.0.1", 0), Door)
        self.at = f"127.0.0.1:{self.door.server_address[1]}"
        threading.Thread(target=self.door.serve_forever, daemon=True).start()

    def said_to_it(self):
        return [one["messages"][-1]["content"] for one in self.asked]

    def stop(self):
        self.door.shutdown()
        self.door.server_close()


class PretendEars:
    def __init__(self, source, heard, log):
        self.heard, self.words, self.talks = heard, None, None
        PretendEars.last = self

    def want(self, kinds, words, ready=None):
        self.words = words

    def talk(self, hears):
        self.talks = hears

    def just_heard(self, seconds):
        return [QUIET]

    def hush(self, seconds):
        pass

    def close(self):
        pass


class PretendSpeech:
    next = []

    def __init__(self, silence):
        pass

    def hear(self, piece):
        return False

    def said(self):
        return self.next.pop(0) if self.next else None


class PretendSpeaker:
    busy, told, played = False, None, None

    def __init__(self, sink, log):
        self.said = []
        PretendSpeaker.last = self

    def say(self, sound):
        self.said.append(sound)
        return 0.1

    def add(self, name, sound):
        self.said.append(sound)

    def nothing(self, *args):
        return True

    end = hold = cut = wait = close = nothing


class PretendVoice:
    def __init__(self, voice=0):
        pass

    def sound(self, text, language="en"):
        return f"{language}: {text}"


class AloneTest(test_product.ProductTest):
    def setUp(self):
        super().setUp()
        PretendSpeech.next = []
        same = lambda sound, *rates: sound  # noqa: E731
        patched = mock.patch.dict(sys.modules, {
            "chrysty.ears": types.SimpleNamespace(Ears=PretendEars, Speech=PretendSpeech, RATE=16000, samples=same, numbers=same, at_rate=same),
            "chrysty.voice": types.SimpleNamespace(Loudspeaker=PretendSpeaker, OwnVoice=PretendVoice, RATE=24000, chime=lambda up=True: "listens" if up else "is over"),
        })
        patched.start()
        self.addCleanup(patched.stop)
        sys.modules.pop("chrysty.talk", None)
        self.ai = SmallAi(AI)
        self.addCleanup(self.ai.stop)
        for one in (mock.patch.dict(os.environ, {"OLLAMA_HOST": self.ai.at}), mock.patch("chrysty.senses.model", lambda name: name),
                    mock.patch.object(alone.Alone, "_listener", lambda self: None), mock.patch.object(alone.Alone, "hears", lambda self, sound: sound)):
            one.start()
            self.addCleanup(one.stop)
        self.did = []

    def jarvis(self, **itself):
        """A robot whose Studio found its light, its joke and its scale safe."""
        self.robot.close()
        robot = self.robot = self.product()
        robot.can("Shines its light", moves=False)(self.does("light", "colour"))
        robot.can("Knows a joke", moves=False)(self.does("joke", gives="Two robots walk into a bar"))
        robot.can("Weighs something", moves=False)(self.does("scale", fails="nothing is on it"))
        robot.can("Drives to a room")(self.does("go", "room"))
        robot.can("Opens the door", moves=False, risky=True)(self.does("open_door"))
        robot.can("Rings the neighbours", moves=False)(self.does("ring"))
        robot.reads("Battery", name="battery", unit="%")(lambda: 71)
        self.senses = robot.senses(microphone=True, speaker=True, offline=True)
        hello = self.start(robot)
        self.assertEqual([one["about"] for one in hello["commands"] if one["name"] == "senses"], ["ears, voice, alone"], "the chat knows that it talks with no internet too")
        self.line.send({"t": "rules", "rules": [], "notices": [], "self": {"name": "Jarvis", "job": "The butler", "manner": "politely", "language": "", "can": ["light", "joke", "scale", "go", "open_door"], **itself}})
        self.until("its name", lambda: PretendEars.last.words == {"Jarvis"})
        return robot

    def does(self, name, *args, gives=None, fails=None):
        def run(**given):
            self.did.append((name, given))
            if fails:
                raise ValueError(fails)
            return gives
        scope = {}
        exec(f"def {name}({', '.join(f'{one}: str' for one in args)}):\n    return run({', '.join(f'{one}={one}' for one in args)})", {"run": run}, scope)
        return scope[name]

    def says(self, words, *answers, stopped=lambda: False):
        self.ai.next, self.ai.asked = list(answers), []
        return list(self.senses.alone.answer(words, stopped))

    def test_it_does_it_at_once_and_says_it_sentence_by_sentence(self):
        self.jarvis()
        said = self.senses.alone.answer("Your light, blue")
        self.ai.next = [{"do": "light", "with": {"colour": "blue"}, "say": "It is \"blue\" now, 21.5 °C. Do you like it?"}]
        self.assertEqual(next(said), 'It is "blue" now, 21.5 °C.')
        self.until("the light", lambda: self.did == [("light", {"colour": "blue"})])
        self.assertEqual(list(said), ["Do you like it?"])
        self.assertEqual(len(self.ai.asked), 1)
        brief = self.ai.asked[0]["messages"][0]["content"]
        for words in ("You are Jarvis: A home robot with wheels. The butler", "politely", "Battery: 71%", "- light(colour): Shines its light"):
            self.assertIn(words, brief)

    def test_what_moves_or_needs_a_yes_or_nobody_found_safe_is_never_done(self):
        self.jarvis()
        for name, given in (("go", {"room": "kitchen"}), ("open_door", None), ("ring", None)):
            wish = {"do": name, **({"with": given} if given else {}), "say": "I do it. It is done."}
            self.assertEqual(self.says("Please do it", wish, {"say": "I can't do that now."}), ["I can't do that now."])
            self.assertIn("NOT done", self.ai.said_to_it()[1])
        self.assertEqual(self.did, [])

    def test_what_came_of_it_is_told(self):
        self.jarvis()
        self.assertEqual(self.says("A joke?", {"do": "joke", "say": "Here is one."}, {"say": "Two robots walk into a bar."}), ["Here is one.", "Two robots walk into a bar."])
        self.assertIn("it gave: Two robots walk into a bar", self.ai.said_to_it()[1])
        self.says("How heavy is it?", {"do": "scale", "say": "I look."}, {"say": "Nothing is on it."})
        self.assertRegex(self.ai.said_to_it()[1], "it didn't work: .*nothing is on it")

    def test_who_speaks_over_it_stops_it(self):
        self.jarvis()
        heard = []
        for sentence in self.senses.alone.answer("A story", lambda: len(heard) == 1):
            heard.append(sentence)
        self.assertEqual(heard, ["Hello."])
        self.assertEqual(self.says("A story", {"do": "talk", "say": "Once. Upon. A time."}, stopped=lambda: True), [])

    def test_it_says_what_is_missing(self):
        senses = types.SimpleNamespace(_body=None)
        self.assertEqual(alone.Alone(senses).ready(), "")
        self.assertIn("ollama pull tiny", alone.Alone(senses, "tiny").ready())
        self.ai.stop()
        self.assertIn("Ollama isn't running on this board", alone.Alone(senses).ready())

    def test_the_line_is_gone_and_its_name_is_said_then_it_talks_by_itself(self):
        self.jarvis()
        self.until("ready", lambda: not any("can't talk" in line for line in self.said))
        self.line.stop()
        self.until("it is alone", lambda: any(f"it talks by itself, with {AI}" in line for line in self.said), 12)
        self.ai.asked = []
        with mock.patch.object(importlib.import_module("chrysty.talk"), "QUIET", 1.0):
            PretendEars.last.heard("word", {"Jarvis": True}, time.monotonic())
            self.until("it listens", lambda: PretendEars.last.talks is not None)
            hears = PretendEars.last.talks

            def says(words):
                PretendSpeech.next.append(words)
                while PretendSpeech.next:
                    hears(QUIET)
                    time.sleep(0.01)

            says("Jarvis?")
            self.ai.next = [{"do": "light", "with": {"colour": "blue"}, "say": "It is blue."}]
            says("Turn your light blue")
            self.until("the light", lambda: self.did == [("light", {"colour": "blue"})])
            self.until("its words", lambda: "en: It is blue." in PretendSpeaker.last.said)
            self.assertEqual(self.ai.said_to_it(), ["Turn your light blue"], "its bare name gets no answer: it listens")
            self.until("nobody speaks any more", lambda: PretendSpeaker.last.said[-1] == "is over", 6)
        self.assertEqual(PretendSpeaker.last.said, ["listens", "en: It is blue.", "is over"])
        self.until("the microphone is its own again", lambda: PretendEars.last.talks is None and self.robot.device._live_talk is None)

    def test_its_button_stops_it_and_what_was_still_on_its_way_is_not_heard(self):
        robot, ended = self.jarvis(), []
        self.line.live, self.line.no_talk, robot.device.studio = {"maxSeconds": 600}, [], self.line.url
        robot.talk()
        self.until("its sound is here", lambda: self.line.sound)
        speaker = PretendSpeaker.last
        speaker.end = ended.append
        self.line.tell({"t": "ready"})
        self.line.tell({"t": "words", "id": 1, "text": "Once upon a time"})
        self.line.speak(1, 1, level=1)
        self.until("it speaks", lambda: speaker.said[1:] == [b"\1\0" * 16])
        speaker.told(1, 0.1, None)
        robot.talk()
        self.until("it is told", lambda: {"t": "cut"} in self.line.told)
        self.line.speak(1, 1, level=2)
        self.line.tell({"t": "end", "id": 1})
        self.line.speak(2, 1, level=3)
        self.line.tell({"t": "end", "id": 2})
        self.until("the next sentence", lambda: ended == [2])
        self.assertEqual(speaker.said[1:], [b"\1\0" * 16, b"\3\0" * 16])
        robot.talk()
        self.until("it hangs up", lambda: {"t": "bye"} in self.line.told)

    def test_with_children_it_never_talks_by_itself(self):
        self.jarvis(children=True)
        self.until("ready", lambda: self.robot.connected)
        self.ai.asked = []
        called = lambda: PretendEars.last.heard("word", {"Jarvis": True}, time.monotonic())  # noqa: E731

        # Their grown-up hasn't agreed yet: the Studio says no, and the small AI doesn't jump in.
        called()
        self.line.send({"t": "live", "id": self.line.next("live?")["id"], "state": "no", "why": "consent"})
        self.until("it says why", lambda: any("their grown-up hasn't agreed yet" in line for line in self.said))
        self.until("it is over", lambda: PretendSpeaker.last.said == ["listens", "is over"])
        self.until("the microphone is its own again", lambda: self.robot.device._live_talk is None)

        self.line.stop()
        self.until("no internet", lambda: any("children use it, so it doesn't talk until the internet is back" in line for line in self.said), 12)
        called()
        self.until("it is over at once", lambda: PretendSpeaker.last.said == ["listens", "is over"] * 2)
        self.assertEqual(self.ai.asked, [], "no word of a child went to it")

    def test_started_with_no_line_at_all_it_knows_how_full_its_battery_is(self):
        self.jarvis()
        self.line.stop()
        self.robot.close()
        robot = self.robot = self.product()
        robot.reads("Battery", name="battery", unit="%")(lambda: 64)
        with mock.patch("chrysty.senses.Senses._get_ready", lambda self: None):
            senses = robot.senses(microphone=True, speaker=True, offline=True)
            robot.start(wait=False)
        self.until("its battery", lambda: senses.alone._reads() == {"Battery": "64%"})
        self.assertFalse(robot.connected)
        self.assertIn("Battery: 64%", senses.alone._brief({}))


# The product's own tests ran in their file: here only these.
for name in [name for name in dir(test_product.ProductTest) if name.startswith("test_")]:
    if name not in AloneTest.__dict__:
        setattr(AloneTest, name, None)


if __name__ == "__main__":
    unittest.main()
