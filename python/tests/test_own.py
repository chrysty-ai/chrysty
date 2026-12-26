"""A talk by the product's own microphone and loudspeaker, its face and its camera, with nothing but Python.

    cd python && py -3 -m unittest tests.test_own -v

Everything here is a function or a file: no real microphone, loudspeaker or camera is ever opened."""
import array
import contextlib
import importlib.util
import itertools
import os
import struct
import subprocess
import sys
import time
import types
import unittest
import wave
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chrysty import own, terminal  # noqa: E402
from tests import test_product  # noqa: E402

LOUD = struct.pack("<h", 5000)


def loud(count):
    """Somebody speaks all the time."""
    time.sleep(count / 16000)
    return LOUD * count


def quiet(piece):
    return not any(piece)


# A pretend SoX or aplay: like them, it plays whole blocks only, into a file. And a pretend arecord: somebody hums.
PLAYS = "import sys\nwhile True:\n    block = sys.stdin.buffer.read(4096)\n    if len(block) < 4096: break\n    open(sys.argv[1], 'ab').write(block)"
RECORDS = "import sys, time\nwhile True:\n    sys.stdout.buffer.write(b'\\x10\\x27' * 320)\n    sys.stdout.buffer.flush()\n    time.sleep(0.02)"


def programs(played, asked):
    def started(which, *_, stdin, stdout, **more):
        asked.append(which[0])
        return subprocess.Popen([sys.executable, "-c", *([PLAYS, played] if stdin == subprocess.PIPE else [RECORDS])], stdin=stdin, stdout=stdout)

    return started


def runs(file):
    """How long each sound in it is, in samples: silence is between two."""
    with open(file, "rb") as sound:
        every = array.array("h", sound.read())
    return [len(list(some)) for loud, some in itertools.groupby(every, lambda one: abs(one) > 1000) if loud]


class OwnTest(test_product.ProductTest):
    def setUp(self):
        super().setUp()
        for part in ("MICROPHONE", "SPEAKER", "CAMERA"):  # yours, never this computer's
            os.environ.pop(f"CHRYSTY_{part}", None)
        for patched in (mock.patch("chrysty.product._has_senses", lambda: False), mock.patch("chrysty.own._started", self.no_program)):
            patched.start()
            self.addCleanup(patched.stop)
        self.line.live = {"maxSeconds": 600}
        self.line.no_talk = []

    def no_program(self, which, **more):
        raise ValueError('for the one of this computer: pip install "chrysty[senses]>=1". Or give your own function')

    def start(self, robot=None, **how):
        hello = super().start(robot, **how)
        (robot or self.robot).device.studio = self.line.url  # this pretend line has the sound of its talks, too
        return hello

    def talks(self):
        self.robot.talk()
        self.until("its sound is here", lambda: self.line.sound)
        self.line.tell({"t": "ready"})

    def test_it_hears_speaks_and_shows_how_it_feels(self):
        played, faces = bytearray(), []
        self.robot.hears(loud)

        @self.robot.speaks
        def play(sound):
            played.extend(sound)

        @self.robot.face
        def show(does, feels):
            faces.append((does, feels))

        hello = self.start()
        self.assertIs(hello["live"], True)
        [does] = [one for one in hello["commands"] if one["name"] == "senses"]
        self.assertEqual((does["about"], does["args"]), ("talks, face", ["at", "feels"]))
        self.robot.talk()
        self.until("its sound is here", lambda: self.line.sound)
        self.assertEqual(self.line.sound_at, "/v1/talks/5a90/sound?rate=16000&ahead=2")
        time.sleep(0.15)
        self.assertEqual(self.line.sounds, [], "nothing is sent before the other side is ready")
        self.line.tell({"t": "ready"})
        self.until("it is heard", lambda: len(self.line.sounds) > 3)
        self.assertEqual(len(self.line.sounds[0]), 1280)
        self.assertFalse(quiet(self.line.sounds[1]), "they are heard from the first moment, while its two notes are played")
        self.until("two notes say that it listens", lambda: len(played) > 6000)
        self.assertEqual(faces, [("idle", "neutral"), ("listening", "neutral")])

        self.line.tell({"t": "you", "text": "Hello"})
        self.until("it thinks", lambda: faces[-1] == ("thinking", "neutral"))
        self.assertTrue(self.ask("senses", feels="happy")["ok"])
        self.line.speak(1, 600)
        self.until("it speaks", lambda: faces[-1] == ("speaking", "happy"))
        self.until("it is silent", lambda: quiet(self.line.sounds[-1]))
        self.line.sounds.clear()
        self.until("what it hears meanwhile", lambda: len(self.line.sounds) > 2)
        self.assertEqual([quiet(one) for one in self.line.sounds[:3]], [True] * 3, "it doesn't hear itself")
        self.until("it listens again", lambda: faces[-1] == ("listening", "happy"))
        self.line.sounds.clear()
        self.until("they are heard again", lambda: len(self.line.sounds) > 1 and not quiet(self.line.sounds[-1]))

        # Its button: while it speaks, it stops. While it listens, the talk is over.
        self.line.speak(2, 1500)
        self.until("it speaks", lambda: faces[-1] == ("speaking", "happy"))
        self.robot.talk()
        self.until("it is told", lambda: {"t": "cut"} in self.line.told)
        self.until("it listens", lambda: faces[-1] == ("listening", "happy"))
        shown = len(faces)
        self.line.speak(2, 300)  # it was on its way when they pressed
        time.sleep(0.8)
        self.assertEqual(faces[shown:], [], "nothing more of that sentence is heard")
        self.line.speak(3, 100)
        self.until("the next one is", lambda: faces[shown:] == [("speaking", "happy"), ("listening", "happy")])
        self.robot.talk()
        self.until("it hangs up", lambda: {"t": "bye"} in self.line.told)
        self.until("its face rests", lambda: faces[-1] == ("idle", "neutral"))
        self.until("and it is over", lambda: self.robot.device._live_talk is None)
        self.assertEqual([one for one in self.said if "can't" in one or "no talk" in one], [])

    def test_its_voice_is_given_little_by_little_and_what_is_cut_is_never_heard(self):
        given = []
        self.robot.hears(loud)
        self.robot.speaks(lambda sound: given.append(len(sound) / 32))
        self.start()
        self.talks()
        time.sleep(0.3)
        given.clear()
        began = time.monotonic()
        for _ in range(60):
            self.line.speak(1, 50)
        time.sleep(0.5)
        ms, passed = sum(given), (time.monotonic() - began) * 1000
        self.assertTrue(450 < ms < passed + 450, f"{ms:.0f} ms of 3,000 after {passed:.0f}")
        self.line.tell({"t": "hold"})
        time.sleep(0.1)
        held = sum(given)
        time.sleep(0.3)
        self.assertEqual(sum(given), held)
        self.line.tell({"t": "on"})
        self.until("it goes on", lambda: sum(given) > held)
        self.line.tell({"t": "cut"})
        time.sleep(0.1)
        cut = sum(given)
        time.sleep(0.4)
        self.assertEqual(sum(given), cut)

    def test_with_interrupt_people_are_heard_while_it_speaks(self):
        self.robot.hears(loud, interrupt=True)
        self.robot.speaks(lambda sound: None)
        self.start()
        self.talks()
        self.line.speak(1, 1000)
        time.sleep(0.3)
        self.line.sounds.clear()
        self.until("they are heard", lambda: len(self.line.sounds) > 2)
        self.assertEqual([quiet(one) for one in self.line.sounds[:3]], [False] * 3)

    def test_no_talk_says_why_in_plain_words(self):
        self.robot.talk()
        self.assertIn("give it hears() and speaks()", self.said[-1])
        self.robot.hears(loud)
        self.robot.speaks(lambda sound: None)
        self.robot.talk()
        self.assertIn("isn't connected yet", self.said[-1])
        self.start()
        self.line.no_talk = ["maker_limit"]
        self.robot.talk()
        self.until("why", lambda: any("AI money is used up" in one for one in self.said))
        self.until("it is over", lambda: self.robot.device._live_talk is None)
        self.line.no_talk = ["too_soon"]
        with mock.patch("chrysty.own.AGAIN", 0.05):
            self.robot.talk()
            self.until("pressed again at once: a moment later, it may", lambda: self.line.sound)

    def test_the_studio_begins_one_and_it_ends_there(self):
        faces = []
        self.robot.hears(loud)
        self.robot.speaks(lambda sound: None)
        self.robot.face(lambda does, feels: faces.append(does))
        self.start()
        self.assertTrue(self.ask("senses", at=f"ws{self.line.url[4:]}/v1/talks/77/sound")["ok"])
        self.until("its sound is here", lambda: self.line.sound)
        self.assertTrue(self.line.sound_at.startswith("/v1/talks/77/sound"))
        self.line.tell({"t": "ready"})
        self.until("it listens", lambda: faces == ["idle", "listening"])
        self.assertIn("nobody can talk with it now", self.ask("senses", at="ws://127.0.0.1:1/v1/talks/78/sound")["err"])
        self.line.tell({"t": "over", "why": "quiet"})
        self.until("it is over", lambda: faces[-1] == "idle" and self.robot.device._live_talk is None)

    def test_a_microphone_that_isnt_there_ends_the_talk_and_says_what_to_do(self):
        self.robot.hears().speaks(lambda sound: None)
        self.start()
        self.assertTrue(any("By its name, too: pip install" in one for one in self.said))
        self.robot.talk()
        self.until("what to do", lambda: any("it can't hear" in one and 'pip install "chrysty[senses]>=1"' in one for one in self.said))
        self.until("it is over", lambda: self.robot.device._live_talk is None)

    def test_files_in_the_place_of_its_parts(self):
        heard, kept, photo = (os.path.join(self.folder, name) for name in ("heard.wav", "kept.wav", "photo.jpg"))
        with contextlib.closing(wave.open(heard, "wb")) as file:
            file.setparams((1, 2, 16000, 0, "NONE", ""))
            file.writeframes(LOUD * 1600)
        with open(photo, "wb") as file:
            file.write(b"\xff\xd8\xff\xe0 a photo \xff\xd9")
        with mock.patch.dict(os.environ, {"CHRYSTY_MICROPHONE": heard, "CHRYSTY_SPEAKER": kept, "CHRYSTY_CAMERA": photo}):
            self.robot.sees().hears().speaks()
            self.start()
        done, (_, picture) = self.snap()
        self.assertEqual(done["v"], "sent")
        self.assertIn(b" a photo ", bytes(picture))
        self.talks()
        self.until("it is heard", lambda: self.line.sounds and not quiet(self.line.sounds[0]))
        self.line.speak(1, 200)
        time.sleep(0.6)
        self.robot.close()
        with contextlib.closing(wave.open(kept)) as file:
            self.assertGreater(file.getnframes(), 16000 * 0.4)

    def test_a_program_that_plays_keeps_no_word_for_itself(self):
        """A short "Yes." is heard to its end, with no other word after it. And a silence only comes when its loudspeaker is
        about to run dry, never while it has sound: that holds however late this computer is."""
        played, asked, left, rest = os.path.join(self.folder, "played"), [], [], own.Loudspeaker.rest
        heard = lambda: os.path.getsize(played) if os.path.exists(played) else 0

        def rests(speaker):
            left.append(self.robot.device._live_talk._until - time.monotonic())
            return rest(speaker)

        with mock.patch("chrysty.own._started", programs(played, asked)), mock.patch("chrysty.own.Loudspeaker.rest", rests):
            self.robot.hears().speaks()
            self.start()
            self.talks()
            self.until("its two notes", lambda: heard() >= 2 * 3520)
            time.sleep(0.4)
            self.line.speak(1, 100)
            self.until("all of a short word", lambda: 1600 in runs(played))
            time.sleep(0.4)
            before = sum(runs(played))
            self.line.speak(2, 600, most=600)  # as it comes: a good part of it at once, a moment of nothing, the rest bit by bit
            time.sleep(0.15)
            for _ in range(8):
                self.line.speak(2, 50)
                time.sleep(0.02)
            self.until("all of a sentence", lambda: sum(runs(played)) == before + 16000, 8)
            self.assertLessEqual(max(left), 0.15, "a silence, and its loudspeaker still had sound")
            self.robot.close()
        self.assertEqual(len(asked), 2, "one that records, one that plays, and none of them twice")

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "it needs numpy")
    def test_its_senses_work_where_the_sound_library_is_missing(self):
        """A Raspberry Pi has arecord and aplay, and not always PortAudio."""
        from chrysty import ears, voice
        import numpy

        played, asked = os.path.join(self.folder, "played"), []
        with mock.patch("chrysty.own._started", programs(played, asked)), mock.patch("chrysty.own.sound_card", lambda: None):
            microphone = ears.Microphone(True).open()
            _, piece = microphone.read()
            microphone.close()
            self.assertEqual((len(piece), round(float(piece[0]), 2)), (ears.PIECE, 0.31))
            speaker, told = voice.Loudspeaker(True, self.said.append), []
            speaker.told = lambda name, seconds, part: told.append(part)
            began = time.monotonic()
            speaker.add("one", numpy.full(voice.RATE // 2, 0.5, numpy.float32))
            speaker.end("one")
            self.until("it has told that it is over", lambda: told and told[-1] == 1.0)
            self.assertGreater(time.monotonic() - began, 0.38, "at the pace it is heard")
            self.until("all of it", lambda: sum(runs(played)) > voice.RATE // 2 - 2048)
            speaker.close()
        self.assertEqual(asked[1][asked[1].index("-r") + 1], str(voice.RATE))

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "it needs numpy")
    def test_a_sound_card_that_takes_only_its_own_rate(self):
        """Many on a USB plug take 48,000 samples a second, and nothing else."""
        from chrysty import ears, voice
        import numpy

        played, asked = [], []

        def takes(device, channels, samplerate, dtype):
            asked.append(device)
            if samplerate != 48000:
                raise ValueError("Invalid sample rate")

        class Stream:  # it has no stop(): that one waits for ever for a microphone that gives nothing
            def __init__(self, device, samplerate, channels, dtype, blocksize, callback=None, latency=None):
                takes(device, channels, samplerate, dtype)
                self.block, self.hears = blocksize, callback

            def start(self):
                if self.hears:
                    self.hears(LOUD * self.block, self.block, None, None)

            def write(self, sound):
                played.append(sound)

            def close(self):
                pass

        def query_devices(device=None, kind=None):
            if kind:
                return {"default_samplerate": 48000.0}
            return [{"name": name, "max_input_channels": ways, "max_output_channels": ways} for name, ways in (("Headphones", 2), ("USB Hub", 0), ("My USB Audio, MME", 1), ("My USB Audio, WASAPI", 2))]

        card = types.SimpleNamespace(check_input_settings=takes, check_output_settings=takes, RawInputStream=Stream, RawOutputStream=Stream, query_devices=query_devices)
        with mock.patch("chrysty.own.sound_card", lambda: card):
            microphone = ears.Microphone("USB").open()
            _, piece = microphone.read()
            microphone.close()
            self.assertEqual((len(piece), round(float(piece[0]), 3)), (ears.PIECE, 0.153))
            speaker = voice.Loudspeaker("USB", self.said.append)
            speaker.say((numpy.sin(numpy.arange(voice.RATE) * 2 * numpy.pi * 440 / voice.RATE) * 0.5).astype(numpy.float32))
            self.assertTrue(speaker.wait(5))
            speaker.close()
            with self.assertRaisesRegex(ValueError, "none of them is called 'Kitchen'. There is: Headphones, My USB Audio, MME, My USB Audio, WASAPI"):
                ears.Microphone("Kitchen").open()
        sound = ears.numbers(b"".join(played))
        self.assertAlmostEqual(len(sound) / 48000, 1, delta=0.05)
        notes = numpy.abs(numpy.fft.rfft(sound))
        self.assertAlmostEqual(float(numpy.argmax(notes)) * 48000 / len(sound), 440, delta=2, msg="the same tone")
        self.assertLess(float(notes[len(sound) * 1000 // 48000:].max()), float(notes.max()) / 200, "and no other")
        self.assertEqual(set(asked), {2}, "a part of the name is enough: the first that has it, and that hears or speaks")

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "it needs numpy")
    def test_on_linux_its_sound_card_keeps_enough_for_a_busy_board(self):
        from chrysty import ears, voice
        kept = []

        class Stream:
            def __init__(self, latency=None, **more):
                kept.append(latency)

            def start(self):
                pass

            def close(self):
                pass

        takes = lambda **asked: None
        card = types.SimpleNamespace(check_input_settings=takes, check_output_settings=takes, RawInputStream=Stream, RawOutputStream=Stream)
        for system in ("linux", "win32", "darwin"):
            on = types.SimpleNamespace(platform=system)
            with mock.patch("chrysty.own.sound_card", lambda: card), mock.patch("chrysty.ears.sys", on), mock.patch("chrysty.voice.sys", on):
                ears.Microphone(True).open().close()
                voice.Loudspeaker(True)._open().close()
        self.assertEqual(kept, [0.3, 0.1, None, "low", None, "low"], "elsewhere what the card says itself is enough")

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "it needs numpy")
    def test_with_no_loudspeaker_it_says_so_once_and_goes_on(self):
        from chrysty import voice
        import numpy

        def query_devices(device=None, kind=None):
            raise ValueError("Error querying device -1")

        with mock.patch("chrysty.own.sound_card", lambda: types.SimpleNamespace(query_devices=query_devices, check_output_settings=query_devices)):
            speaker, began = voice.Loudspeaker(True, self.said.append), time.monotonic()
            speaker.say(numpy.zeros(voice.RATE * 5 // 2, numpy.float32))
            self.assertTrue(speaker.wait(8))
            self.assertAlmostEqual(time.monotonic() - began, 2.5, delta=0.6, msg="as long as it would be heard")
            speaker.close()
        self.assertEqual([one for one in self.said if "loudspeaker" in one], ["its loudspeaker: Error querying device -1"])

    def test_what_is_missing_is_said(self):
        with mock.patch.dict(sys.modules, {"sounddevice": None}), self.assertRaises(ImportError):
            own.sound_card()

        class Finder:  # the package is there, its library isn't
            @staticmethod
            def find_spec(name, path=None, target=None):
                if name == "sounddevice":
                    raise OSError("PortAudio library not found")

        sys.modules.pop("sounddevice", None)
        with mock.patch.object(sys, "meta_path", [Finder, *sys.meta_path]):
            self.assertIsNone(own.sound_card())

    def test_off_is_nothing_at_all(self):
        with mock.patch.dict(os.environ, {"CHRYSTY_MICROPHONE": "off", "CHRYSTY_SPEAKER": "off", "CHRYSTY_CAMERA": "off"}):
            self.robot.sees().hears().speaks()
            hello = self.start()
        self.assertEqual((hello["commands"], hello.get("live")), ([], None))

    def test_a_face_alone_shows_how_it_feels(self):
        faces = []
        self.robot.face(lambda does, feels: faces.append((does, feels)))
        hello = self.start()
        self.assertEqual([one["about"] for one in hello["commands"]], ["face"])
        self.assertIsNone(hello.get("live"))
        self.assertTrue(self.ask("senses", feels="surprised")["ok"])
        self.until("it shows it", lambda: faces == [("idle", "neutral"), ("idle", "surprised")])

    def test_where_its_sound_goes(self):
        at = "ws://127.0.0.1:4747/v1/talks/1/sound"
        for line, studio, there in (
            ("http://127.0.0.1:4748", "http://127.0.0.1:4747", at),
            ("http://127.0.0.1:4748", "http://127.0.0.1:9000", "ws://127.0.0.1:9000/v1/talks/1/sound"),  # a tunnel
            ("http://192.168.1.20:4749", "http://127.0.0.1:4747", "ws://192.168.1.20:4749/v1/talks/1/sound"),  # over the Wi-Fi
            ("https://line.example", "http://127.0.0.1:4747", "wss://line.example/v1/talks/1/sound"),
        ):
            self.assertEqual(own.reached(at, line, studio), there)
        self.assertEqual(own.reached("wss://studio.example/v1/talks/1/sound", "https://line.example", "http://127.0.0.1:4747"), "wss://studio.example/v1/talks/1/sound")

    def test_the_programs_of_each_system(self):
        self.assertEqual([one[0] for one in own.recorders("", "linux")], ["arecord", "sox"])
        self.assertEqual([one[0] for one in own.recorders("", "darwin") + own.players("", "win32")], ["sox", "sox"])
        self.assertIn("plughw:1,0", own.recorders("plughw:1,0", "linux")[0])
        self.assertEqual(own.players("", "linux", 24000)[0], "aplay -q -t raw -f S16_LE -r 24000 -c 1 -F 20000 -R 1".split(), "it begins at once")
        self.assertEqual([one[0] for one in own.photographers("", "linux")], ["rpicam-jpeg", "ffmpeg"])
        self.assertIn("/dev/video2", own.photographers("2", "linux")[0])

    def test_enter_is_its_button(self):
        pressed = []
        with mock.patch.object(terminal, "somebody", lambda: True):
            if os.name == "nt":
                keys = iter("a\rb\r")
                left = [4]

                def there():
                    left[0] -= 1
                    return left[0] >= 0

                with mock.patch("msvcrt.kbhit", there), mock.patch("msvcrt.getwch", lambda: next(keys)):
                    self.assertTrue(terminal.presses(lambda: pressed.append(1), iter([True, False]).__next__))
            else:
                read, write = os.pipe()
                self.addCleanup(os.close, read)
                os.write(write, b"\n")
                os.close(write)
                with mock.patch("os.read", lambda _, count, real=os.read: real(read, count)), mock.patch("select.select", lambda *_: ([0], [], [])):
                    self.assertTrue(terminal.presses(lambda: pressed.append(1), iter([True, False]).__next__))
        self.assertTrue(pressed)
        with mock.patch.object(terminal, "somebody", lambda: False):
            self.assertFalse(terminal.presses(self.fail, lambda: True))


def load_tests(loader, tests, pattern):
    """The product's own tests ran in their file: here only these."""
    return unittest.TestSuite(OwnTest(name) for name in loader.getTestCaseNames(OwnTest) if name in vars(OwnTest))


if __name__ == "__main__":
    unittest.main()
