"""Its face on a screen: one that a function of yours fills, the one of a small board, a picture file in its place.

    cd python && py -3 -m unittest tests.test_face -v

No window is ever opened here."""
import os
import struct
import sys
import tempfile
import time
import unittest
import zlib
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chrysty import face  # noqa: E402
from tests import test_product  # noqa: E402

# A blue box in the middle, on white; and a red spot when it is happy.
DESIGNED = {"inks": ["ffffff", "0000ff", "ff0000"], "feels": {"neutral": [[1, 0, 1, 60, 45, 40, 40, 0, 0]], "happy": [[0, 3, 2, 20, 20, 20, 20, 0, 0]]}}
WHITE, BLUE, RED = (255, 255, 255), (0, 0, 255), (255, 0, 0)
FIRST_BACK, FIRST_EYES = (0x10, 0x11, 0x16), (0xA4, 0xF7, 0xE6)


def dot(picture, x, y, wide=120):
    return tuple(picture[(y * wide + x) * 3:(y * wide + x) * 3 + 3])


def opened(path):
    """The dots of a PNG that the kit wrote: how wide, how high, and three bytes each."""
    for once_more in range(50):
        try:
            with open(path, "rb") as file:
                every = file.read()
            break
        except PermissionError:  # Windows, in the moment when a new one takes its place
            time.sleep(0.02)
    parts, at = {}, 8
    while at < len(every):
        size, name = struct.unpack(">I4s", every[at:at + 8])
        parts[name] = every[at + 8:at + 8 + size]
        assert struct.unpack(">I", every[at + 8 + size:at + 12 + size])[0] == zlib.crc32(every[at + 4:at + 8 + size]), name
        at += 12 + size
    wide, high = struct.unpack(">II", parts[b"IHDR"][:8])
    rows = zlib.decompress(parts[b"IDAT"])
    return wide, high, b"".join(rows[y * (wide * 3 + 1) + 1:(y + 1) * (wide * 3 + 1)] for y in range(high))


class FaceTest(test_product.ProductTest):
    def test_a_screen_of_yours_shows_the_face_that_was_designed(self):
        shown = []

        @self.robot.face(120, 90)
        def show(picture):
            shown.append(picture)

        hello = self.start()
        self.assertEqual([one["about"] for one in hello["commands"]], ["face"])
        self.until("the first face", lambda: shown)
        self.assertEqual((len(shown[0]), dot(shown[0], 0, 0), dot(shown[0], 39, 38)), (120 * 90 * 3, FIRST_BACK, FIRST_EYES))
        # Its maker designs another one in the Studio: the line sends it with the rules.
        self.line.send({"t": "rules", "rules": [], "look": DESIGNED})
        self.until("the new face", lambda: (dot(shown[-1], 0, 0), dot(shown[-1], 60, 45)) == (WHITE, BLUE))
        self.assertTrue(self.ask("senses", feels="happy")["ok"])
        self.until("it is happy", lambda: (dot(shown[-1], 20, 20), dot(shown[-1], 60, 45)) == (RED, WHITE))

    def test_the_face_it_had_is_there_before_the_line_is(self):
        self.robot.face(120, 90)(lambda picture: None)
        self.start()
        self.line.send({"t": "rules", "rules": [], "look": DESIGNED})
        self.until("it is kept", lambda: b"0000ff" in b"".join(open(os.path.join(at, name), "rb").read() for at, _, names in os.walk(self.folder) for name in names if name.endswith(".json")))
        self.robot.close()
        again, shown = self.product(), []
        self.addCleanup(again.close)
        again.face(120, 90)(shown.append)
        self.line.stop()
        again.start(wait=False, studio=self.studio.url)
        self.until("the designed one, with no line", lambda: shown and dot(shown[-1], 60, 45) == BLUE)

    def test_a_function_that_fails_is_said_once_and_a_size_is_two_numbers(self):
        self.robot.face(12, 9)(lambda picture: 1 / 0)
        self.start()
        self.until("it says so", lambda: "face: ZeroDivisionError: division by zero" in self.said)
        self.line.send({"t": "rules", "rules": [], "look": DESIGNED})
        self.assertTrue(self.ask("senses", feels="happy")["ok"])
        self.assertEqual(sum("ZeroDivisionError" in one for one in self.said), 1)
        for size in ((240,), (0, 240), ("240", 240)):
            with self.assertRaisesRegex(ValueError, "how many dots"):
                self.robot.face(*size)(print)

    def test_its_mouth_opens_with_its_voice_and_its_eyes_blink(self):
        drawn, open_, shut = face.Drawn(120, 90), 0, False
        mouth = lambda: sum(dot(drawn.picture.dots, x, y) != FIRST_BACK for y in range(52, 90) for x in range(40, 80))  # noqa: E731
        drawn.draw()
        closed = mouth()
        self.assertIsNone(drawn.draw(), "nothing moved: its screen keeps what it shows")
        for _ in range(150):  # six seconds: it blinks in each of them at least once
            drawn.live(0.04, "speaking", "neutral", 0.1)
            drawn.draw()
            open_, shut = max(open_, mouth()), shut or drawn.shut > 0.5
        self.assertGreater(open_, closed * 3)
        self.assertTrue(shut)
        for _ in range(20):
            drawn.live(0.04, "idle", "neutral", 0)
        drawn.draw()
        self.assertEqual(mouth(), closed)

    def test_what_comes_is_checked_before_it_is_drawn(self):
        for wrong in (None, [], {}, {"inks": [], "feels": {}}, {**DESIGNED, "inks": ["zz", "0000ff"]}, {**DESIGNED, "feels": {"neutral": []}}, {"inks": DESIGNED["inks"], "feels": {"happy": []}}):
            drawn = face.Drawn(120, 90)
            drawn.look(wrong)
            drawn.draw()
            self.assertEqual(dot(drawn.picture.dots, 0, 0), FIRST_BACK, wrong)
        drawn.look({**DESIGNED, "feels": {"neutral": [["a"], [9, 0, 1, 1, 1, 1, 1, 1, 1], [1, 0, 1, None, 1, 1, 1, 1, 1], *DESIGNED["feels"]["neutral"]]}})
        drawn.draw()
        self.assertEqual(dot(drawn.picture.dots, 60, 45), BLUE, "what can be drawn is")

    def test_the_screens_of_a_small_board(self):
        folder, devices = tempfile.mkdtemp(), tempfile.mkdtemp()
        for name, size, bits, stride in (("fb0", "1920,1080", 32, 7680), ("fb1", "240,180", 16, 512), ("fb2", "240,180", 8, 240), ("fbcon", "1,1", 16, 2)):
            os.mkdir(os.path.join(folder, name))
            for what, said in (("virtual_size", size), ("bits_per_pixel", bits), ("stride", stride)):
                with open(os.path.join(folder, name, what), "w", encoding="ascii") as file:
                    file.write(f"{said}\n")
        found = face._bare_screens(folder, devices)
        self.assertEqual([(os.path.basename(one[0]), *one[1:]) for one in found], [("fb1", 240, 180, 16, 512), ("fb0", 1920, 1080, 32, 7680)], "the small one, that was added to it, is first")
        for path, wide, high, bits, stride in found:
            with open(path, "wb") as file:
                file.write(b"\0" * stride * high)
            screen = face._Bare(path, wide, high, bits, stride)
            drawn = face.Drawn(screen.wide, screen.high, screen.pack)
            drawn.look(DESIGNED)
            screen.show(drawn.picture, drawn._back, drawn.draw())
            screen._file.close()
            with open(path, "rb") as file:
                every = file.read()
            at = lambda x, y: every[y * stride + x * bits // 8:][:bits // 8]  # noqa: B023, E731
            white, blue = (b"\xff\xff", b"\x1f\x00") if bits == 16 else (b"\xff\xff\xff\xff", b"\xff\x00\x00\xff")
            self.assertEqual((len(every), at(1, 1), at(wide // 2, high // 2), at(wide - 2, high - 2)), (stride * high, white, blue, white), path)

    def test_a_picture_file_in_its_place(self):
        path = os.path.join(self.folder, "face.png")
        with mock.patch.dict(os.environ, {"CHRYSTY_SCREEN": path}):
            self.robot.face()
            self.start()
            self.until("its first face", lambda: os.path.exists(path), 8)
            wide, high, dots = opened(path)
            self.assertEqual((wide, high, dot(dots, 1, 1, 320)), (320, 240, FIRST_BACK))
            self.line.send({"t": "rules", "rules": [], "look": DESIGNED})
            self.until("the designed one", lambda: dot(opened(path)[2], 160, 120, 320) == BLUE, 5)

    def test_off_and_a_screen_that_is_not_there(self):
        with mock.patch.dict(os.environ, {"CHRYSTY_SCREEN": "off"}):
            self.robot.face()
            self.assertEqual(self.start()["commands"], [])
        with mock.patch.dict(os.environ, {"CHRYSTY_SCREEN": "/dev/fb7"}), self.assertRaisesRegex(SystemExit, "there is no screen /dev/fb7. Or give face"):
            face._screen("A toy")


def load_tests(loader, tests, pattern):
    """The product's own tests ran in their file: here only these."""
    return unittest.TestSuite(FaceTest(name) for name in loader.getTestCaseNames(FaceTest) if name in vars(FaceTest))


if __name__ == "__main__":
    unittest.main()
