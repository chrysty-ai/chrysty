"""The question in a terminal: what is typed there, and when nobody can be asked."""

import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chrysty import terminal  # noqa: E402


class TerminalTest(unittest.TestCase):
    def setUp(self):
        self.shown = []
        for patched in (mock.patch.object(terminal, "_show", self.shown.append), mock.patch.object(terminal, "somebody", lambda: True)):
            patched.start()
            self.addCleanup(patched.stop)

    @staticmethod
    def moments(count):
        left = iter([True] * count)
        return lambda: next(left, False)

    def test_nobody_is_asked_where_nobody_can_answer(self):
        with mock.patch.object(terminal, "somebody", lambda: False):
            self.assertIsNone(terminal.ask("The code:", self.moments(3)))
        self.assertEqual(self.shown, [])

    @unittest.skipUnless(os.name == "nt", "Windows")
    def test_the_keys_of_a_windows_terminal(self):
        keys = list("k7x\bq\xe0H-29f\r" + "later")
        pretend = types.SimpleNamespace(kbhit=lambda: bool(keys), getwch=lambda: keys.pop(0))
        with mock.patch.dict(sys.modules, {"msvcrt": pretend}):
            self.assertEqual(terminal.ask("The code:", self.moments(3)), "k7q-29f")
        self.assertEqual("".join(self.shown), "The code: k7x\b \bq-29f\n")
        self.assertEqual("".join(keys), "later", "what is typed after it belongs to the program")

    @unittest.skipIf(os.name == "nt", "Linux and macOS")
    def test_a_line_of_a_terminal(self):
        import pty

        ours, theirs = pty.openpty()
        kept = os.dup(0)
        os.dup2(theirs, 0)
        try:
            self.assertIsNone(terminal.ask("The code:", self.moments(2)), "nothing typed, and the program closes")
            os.write(ours, b"k7x\x7fq-29f\n")
            self.assertEqual(terminal.ask("The code:", self.moments(200)), "k7q-29f")
            os.write(ours, b"\x04")
            self.assertIsNone(terminal.ask("The code:", self.moments(200)))
        finally:
            os.dup2(kept, 0)
            for one in (kept, ours, theirs):
                os.close(one)


if __name__ == "__main__":
    unittest.main()
