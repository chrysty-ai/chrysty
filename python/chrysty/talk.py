"""A talk with your product by its own microphone and loudspeaker: somebody says its name, and goes on talking.

    robot.senses(microphone=True, speaker=True)     # "Jarvis, what's the weather tomorrow?"

What it knows, its voice and its abilities are the ones of the Studio, over the internet. No sound leaves the product before
its name was said, nor after the talk: two rising notes tell that it listens, two falling ones that it no longer does. With
no internet it talks alone (alone.py), unless children use it.
"""

import collections
import json
import struct
import threading
import time

from .ears import RATE, at_rate, numbers, samples
from .own import Asks
from .voice import RATE as VOICE_RATE
from .voice import chime
from .ws import OP_BINARY, Closed, HandshakeError, WebSocket

QUIET = 15.0       # without internet: seconds with nobody speaking, and the talk is over
KEPT = 12.0        # seconds of what is said that wait for the talk to open
PIECE = 1024       # bytes: 32 milliseconds of sound
LETTERS = 15       # a second: how far a sentence is, while its end isn't here yet
ECHO = 0.4         # seconds its own voice goes on in the room


class Talk(Asks):
    """Goes on in threads of its own until somebody ends it. `before`: what was heard just before it began, so that nothing
    said together with its name is lost. `address`: where it is, when the Studio asked for it."""

    def __init__(self, senses, before=(), address=""):
        self._begins(senses._body, address)
        self._senses, self._ears, self._speaker = senses, senses.ears, senses.speaker
        self._ready, self._rest, self._lock = False, b"", threading.Lock()
        self._waiting = collections.deque((samples(piece) for piece in before), maxlen=int(KEPT * 10))
        self._words, self._loud = {}, 0.0
        self._echo = None

    def begin(self):
        self._ears.talk(self._hear)  # at once: they go on speaking
        threading.Thread(target=self._run, name="chrysty-talk", daemon=True).start()

    def press(self):
        """Its button: it stops speaking, and listens. While it listens: the talk is over."""
        if time.monotonic() - self._loud > ECHO:
            return self.end()
        self._stopped = self._newest
        self._speaker.cut()
        self._loud = 0.0
        self._send({"t": "cut"})
        self._shows("listening")

    def end(self):
        """Hangs up."""
        self.why = self.why or "hangup"
        self._send({"t": "bye"})
        self._over.set()
        self._answered.set()

    # ── Its life ─────────────────────────────────────────────────────────────────────────────────────────────────

    def _run(self):
        speaker, log = self._speaker, self._body._log
        try:
            self._echo = None if self._senses.interrupt else _canceller(log)
            speaker.told, speaker.played = self._told, self._echo.played if self._echo else None
            speaker.say(chime(up=True))
            address = self._address or self._where()
            if self._over.is_set():
                return
            if not address:
                return self._alone() if self._senses.talks_alone else None
            socket = WebSocket(self._reached(address), timeout=10)
            with self._lock:
                self._socket = socket
            while not self._over.is_set():
                got = socket.recv(0.2)
                self._calm(time.monotonic() - self._loud < ECHO)
                if not got:
                    continue
                opcode, data = got
                if opcode == OP_BINARY:
                    self._voice(data)
                else:
                    self._news(json.loads(data))
        except (OSError, Closed, HandshakeError, ValueError) as error:
            if not self._over.is_set():
                self.why = "lost"
                log(f"the talk was cut: {error}")
        finally:
            self._ears.talk(None)
            if self.why in ("hangup", "lost"):
                speaker.cut()
            speaker.hold(False)
            speaker.wait(8)
            if self._socket:
                self._socket.close()
            if not self._body.over.is_set():
                speaker.say(chime(up=False))
                speaker.wait(2)
            speaker.told = speaker.played = None
            self._over.set()
            self._shows("idle")
            self._body._live_done(self)
            self._gone.set()

    def _where(self):
        """The line knows whose product it is, and asks its Studio."""
        if not self._body.connected.is_set():
            self.why = "offline"
            return ""
        return super()._where()

    def _refused(self, why):
        self.why = why
        self._over.set()
        self._answered.set()

    # ── With no internet ─────────────────────────────────────────────────────────────────────────────────────────

    def _alone(self):
        """The board itself hears, thinks and speaks (alone.py)."""
        from .ears import Speech

        alone, speech, since, over_it = self._senses.alone, Speech(0.6), time.monotonic(), 0
        self.why, alone.said = "", []
        answer = None
        with self._lock:
            self._ready = False
        self._shows("listening")
        while not self._over.is_set() and time.monotonic() - since < QUIET:
            with self._lock:
                piece = self._waiting.popleft() if self._waiting else None
            if piece is None:
                time.sleep(0.02)
                continue
            self._calm(time.monotonic() - self._loud < ECHO)
            speaking = speech.hear(numbers(piece))
            answering = answer is not None and answer.is_alive()
            if speaking or answering or self._speaker.busy:
                since = time.monotonic()
            over_it = over_it + 1 if speaking and self._speaker.busy else 0
            if over_it == 4:  # they speak over it: it stops
                self._turn += 1
                self._speaker.cut()
            said = speech.said()
            if said is not None:
                self._turn += 1
                self._speaker.cut()
                self._shows("thinking")
                answer = threading.Thread(target=self._answer, args=(alone, said, self._turn), name="chrysty-alone", daemon=True)
                answer.start()
        self.why = self.why or "quiet"

    _turn = 0

    def _answer(self, alone, sound, turn):
        """One thing they said, and what it answers: spoken sentence after sentence."""
        gone, name = (lambda: self._turn != turn or self._over.is_set()), f"alone-{turn}"
        try:
            words = alone.hears(sound)
            if not words or gone() or _letters(words) in map(_letters, self._senses._called()):
                return  # its name alone: its notes have said that it listens
            self._body._log(f"without internet, they say: {words}")
            for sentence in alone.answer(words, gone):
                voice = self._senses._own_voice().sound(sentence, alone.language)
                if gone():
                    return
                self._speaker.add(name, voice)
            self._speaker.end(name)
        except Exception as error:
            self._body._log(f"without internet: {error}")
            self._speaker.end(name)

    # ── What it says ─────────────────────────────────────────────────────────────────────────────────────────────

    def _news(self, news):
        kind, name, speaker = news.get("t"), news.get("id"), self._speaker
        if kind in ("words", "end", "soon") and not self._goes_on(name):
            return
        if kind == "ready":
            with self._lock:
                self._ready = True
                for piece in self._waiting:
                    self._sound(piece)
                self._waiting.clear()
            self._shows("listening")
        elif kind == "you":
            self._shows("thinking")
        elif kind == "words":
            self._words[name] = str(news.get("text") or "")
        elif kind == "end":
            speaker.end(name)
        elif kind == "soon":
            speaker.soon(name)
        elif kind in ("hold", "on"):
            speaker.hold(kind == "hold")
            if kind == "hold":
                self._shows("listening")
        elif kind == "cut":
            speaker.cut()
            self._loud = 0.0
        elif kind == "over":
            self.why = self.why or str(news.get("why") or "over")
            self._over.set()

    def _voice(self, data):
        name, rate = struct.unpack("<II", data[:8])
        sound = at_rate(numbers(data[8:]), rate, VOICE_RATE)
        if self._goes_on(name):
            self._speaker.add(name, sound)

    def _told(self, name, seconds, part):
        """How far its loudspeaker is: what was cut there, nobody heard."""
        if not str(name).startswith("own-"):
            self._loud = time.monotonic()
            self._shows("speaking")
        if isinstance(name, int):
            self._send({"t": "at", "id": name, "part": min(0.95, seconds / max(1.0, len(self._words.get(name, "")) / LETTERS)) if part is None else part})

    # ── What it hears ────────────────────────────────────────────────────────────────────────────────────────────

    def _hear(self, piece):
        """Every piece of its microphone, while it talks."""
        data = samples(piece)
        if self._echo:
            data = self._echo.clean(data)
        elif not self._senses.interrupt and time.monotonic() - self._loud < ECHO:
            data = bytes(len(data))  # nothing here takes its own voice out: it doesn't listen while it speaks
        with self._lock:
            if self._ready:
                self._sound(data)
            else:
                self._waiting.append(data)

    def _sound(self, data):
        self._rest += data
        while len(self._rest) >= PIECE:
            piece, self._rest = self._rest[:PIECE], self._rest[PIECE:]
            try:
                self._socket.send_binary(piece)
            except (OSError, Closed):
                return  # the loop that reads sees it too, and ends the talk


def _canceller(log):
    """What takes its own voice out of what it hears, so that people can speak over it."""
    try:
        from livekit import rtc

        from .echo import Echo

        return Echo(rtc, RATE, VOICE_RATE)
    except (ImportError, OSError, ValueError):
        log('it doesn\'t listen while it speaks. For that: pip install "chrysty[senses]>=1"')
        return None


def _letters(words):
    return "".join(letter for letter in words.lower() if letter.isalnum())
