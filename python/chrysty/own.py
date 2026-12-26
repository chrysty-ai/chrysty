"""Its own microphone, loudspeaker, camera and face, as the code of your product gives them.

    robot.hears()                      # what its computer has
    robot.speaks()
    robot.sees()

    @robot.hears                       # or your own functions, for any hardware
    def listen(count):
        return microphone.read(count)  # so many samples: 16 bits, 16,000 a second, one channel

With chrysty[senses] it answers to its name, hears people while it speaks, and notices things by itself (senses.py). This
file needs nothing but Python: a button begins a talk (robot.talk()), and the computer's own parts are reached through a
program that is there already: arecord and aplay on Linux, sox, rpicam-jpeg, ffmpeg.

Nothing here takes its own voice out of what it hears. So it doesn't listen while it speaks, unless `interrupt` says that
its microphone does that itself: a speakerphone, a headset, a board made for it."""

import array
import collections
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import threading
import time
import uuid
import wave
from urllib.parse import urlsplit

from .face import Shown
from .ws import OP_BINARY, Closed, HandshakeError, WebSocket

COMMAND = "senses"  # what the Studio asks to know what it has, to show a feeling, to begin a talk
RATE = 16000     # samples a second, both ways
PIECE = 640      # samples in one message: 40 thousandths of a second
AHEAD = 2        # seconds of its voice that are kept here before they are heard
LEAD = 0.25      # seconds of it that its loudspeaker has already: so a stop is quick
TAIL = 2048      # samples of silence after what it said: a program that plays keeps the last ones until it has so many
ROOM = 0.4       # seconds a voice goes on in a room
THINKS = 20.0    # seconds it may look as if it thinks, with no answer
ANSWER = 12.0    # seconds the line has to say where the talk is
AGAIN = 1.2      # seconds until it asks again, when the last talk has just ended

WHY = {
    "consent": "children use it, and their grown-up hasn't agreed yet, in its maker's app", "no_voice": "no voice is ready right now",
    "month_limit": "the most for this month is reached", "day_limit": "the most for today is reached",
    "maker_limit": "its maker's AI money is used up: they add some in the Studio, under Account",
    "busy": "too many talks at once: try again in a moment", "too_soon": "one moment: the last one has just ended", "no_live": "the line is an older one", "try_later": "the Studio doesn't answer",
}


def chosen(part, given):
    """What its code says (None: nothing); or, before that, CHRYSTY_MICROPHONE, CHRYSTY_SPEAKER, CHRYSTY_CAMERA and CHRYSTY_SCREEN:
    "off", the name or the number of another one, or a file in its place."""
    said = os.environ.get(f"CHRYSTY_{part}", "").strip()
    if not said or given is None or given is False:
        return None if given is False else given
    return None if said.lower() == "off" else int(said) if said.isdigit() else said


def reached(address, line, studio):
    """Where its sound goes. The Studio on "this computer" is another one for a robot: then the sound goes where its line
    goes; and on the Studio's own computer, or at the end of a tunnel, where its program finds the Studio."""
    at, its = urlsplit(address), urlsplit(line)
    here = ("127.0.0.1", "localhost")
    if at.hostname not in here:
        return address
    way = its if its.hostname not in here else urlsplit(studio)
    return f"{'wss' if way.scheme in ('https', 'wss') else 'ws'}://{way.netloc}{at.path}"


# ── Its face ────────────────────────────────────────────────────────────


def loudness(sound):
    """How loud a piece of sound is, from 0 to 1: a few of its samples say it."""
    some = array.array("h", bytes(sound[:len(sound) // 2 * 2]))[::8]
    return sum(map(abs, some)) / len(some) / 32768 if some else 0.0


class Face(Shown):
    """Your function that shows what it does (idle, listening, thinking, speaking) and how it feels (happy, sad…): called
    when it starts, and each time one of the two changes, in a thread of its own. One that is slow misses nothing but what
    has passed."""

    def __init__(self, show, log):
        super().__init__()
        self._show, self._log = show, log
        self._shown, self._change, self._thread = None, threading.Condition(), None

    def shows(self, does=None, feels=None):
        with self._change:
            self.does, self.feels = does or self.does, feels or ("neutral" if does == "idle" else self.feels)
            if self._thread is None and self._shown != (self.does, self.feels):
                self._thread = threading.Thread(target=self._run, name="chrysty-face", daemon=True)
                self._thread.start()
            self._change.notify_all()

    def _run(self):
        while True:
            with self._change:
                self._change.wait_for(lambda: self._shown != (self.does, self.feels))
                self._shown = (self.does, self.feels)
            try:
                self._show(*self._shown)
            except Exception as error:  # the maker's own code
                self._log(f"face: {type(error).__name__}: {error}")


# ── What its computer has, with nothing but Python ─────────────────────────────────


def _raw(rate):
    return ["-t", "raw", "-r", str(rate), "-e", "signed", "-b", "16", "-c", "1"]


def _alsa(name, rate, *how):
    return ["-q", "-t", "raw", "-f", "S16_LE", "-r", str(rate), "-c", "1", "-F", "20000", *how, *(["-D", name] if name else [])]


def _system(on):
    return on if on in ("darwin", "win32") else "linux"


def _driver(on):
    return {"linux": "alsa", "darwin": "coreaudio", "win32": "waveaudio"}[on]


def recorders(name="", on=sys.platform):
    """What records, the first of them that is there. `name`: of one of several microphones."""
    on = _system(on)
    return ([["arecord", *_alsa(name, RATE)]] if on == "linux" else []) + [["sox", "-q", "--buffer", "4096", "-t", _driver(on), name or "default", *_raw(RATE), "-"]]


def players(name="", on=sys.platform, rate=RATE):
    """What plays. As they are, both wait for half a second of sound before they begin: not these."""
    on = _system(on)
    return ([["aplay", *_alsa(name, rate, "-R", "1")]] if on == "linux" else []) + [["sox", "-q", "--buffer", str(TAIL), *_raw(rate), "-", "-t", _driver(on), name or "default"]]


def photographers(name="", on=sys.platform):
    on = _system(on)
    seen = {"linux": ["-f", "v4l2", "-i", f"/dev/video{name or 0}" if not name or name.isdigit() else name], "darwin": ["-f", "avfoundation", "-framerate", "30", "-i", name or "0"],
            "win32": ["-f", "dshow", "-i", f"video={name}"]}[on]
    return ([["rpicam-jpeg", "-n", "-t", "500", "--width", "1024", "--height", "768", "-o", "-"]] if on == "linux" and name in ("", "pi") else []) + [
        ["ffmpeg", "-hide_banner", "-loglevel", "error", *seen, "-ss", "0.5", "-frames:v", "1", "-vf", "scale=1024:-2", "-f", "image2pipe", "-c:v", "mjpeg", "-"]]


def sound_card():
    """The package that reaches the sound card, or None: on Linux it needs a library of the system. Without that library
    the two programs above do the same."""
    try:
        import sounddevice
    except OSError:
        return None
    return sounddevice


def sound_device(sounddevice, named, way):
    """Which of its sound cards: None is the usual one. A part of the name is enough, and the first that has it will do:
    Windows has each of them several times. `way`: "input" or "output"."""
    if named is True or isinstance(named, int):
        return None if named is True else named
    there = [(number, one["name"]) for number, one in enumerate(sounddevice.query_devices()) if one[f"max_{way}_channels"]]
    for number, name in there:
        if str(named).lower() in name.lower():
            return number
    raise ValueError(f"none of them is called {named!r}. There is: {', '.join(dict.fromkeys(name for _, name in there)) or 'none'}")


def _started(which, help='for the one of this computer: pip install "chrysty[senses]>=1". Or give your own function', **more):
    """The first of these programs that is on this computer."""
    for command in which:
        if shutil.which(command[0]):
            hidden = {"creationflags": 0x08000000} if os.name == "nt" else {}
            return subprocess.Popen(command, stderr=subprocess.DEVNULL, **hidden, **more)
    raise ValueError(help)


# For a computer that has the package, and neither its library nor a program: some small Linux.
NEEDS = "this computer needs one thing more, once: sudo apt install libportaudio2"


class Microphone:
    """So many samples when they are asked for. `source`: True for the computer's own, a name or a number of another one, a
    WAV file (once, at the pace it was spoken, then silence), or your own function."""

    def __init__(self, source):
        self._source, self._program, self._sound, self._from = source, None, None, 0.0

    def open(self, **help):
        source = self._source
        if callable(source):
            return
        if str(source).lower().endswith(".wav"):
            with wave.open(os.fspath(source)) as file:
                if (file.getframerate(), file.getnchannels(), file.getsampwidth()) != (RATE, 1, 2):
                    raise ValueError(f"{source}: a WAV with {RATE} samples a second, 16 bits, one channel")
                self._sound, self._from = file.readframes(file.getnframes()), time.monotonic()
                self._at = 0
            return
        self._program = _started(recorders("" if source is True else str(source)), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, **help)

    def read(self, count):
        """Bytes, or nothing when there is no more."""
        if callable(self._source):
            return self._source(count)
        if self._sound is not None:
            piece = self._sound[self._at:self._at + 2 * count]
            self._at += 2 * count
            time.sleep(max(0.0, self._from + self._at / 2 / RATE - time.monotonic()))
            return piece + bytes(2 * count - len(piece))
        return self._program.stdout.read(2 * count)

    def close(self):
        if self._program:
            self._program.kill()
            self._program.stdout.close()
            self._program = None


class Loudspeaker:
    """Plays sound, piece by piece. `sink`: True for the computer's own, a name of another one, a WAV file that keeps what
    was said, or your own function."""

    def __init__(self, sink):
        self._sink, self._program, self._file = sink, None, None

    def play(self, sound):
        if callable(self._sink):
            return self._sink(sound)
        if str(self._sink).lower().endswith(".wav"):
            if self._file is None:
                self._file = wave.open(os.fspath(self._sink), "wb")
                self._file.setnchannels(1)
                self._file.setsampwidth(2)
                self._file.setframerate(RATE)
            return self._file.writeframes(sound)
        if self._program is None or self._program.poll() is not None:  # its loudspeaker was taken away: opened again
            self._program = _started(players("" if self._sink is True else str(self._sink)), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
        try:
            self._program.stdin.write(sound)
            self._program.stdin.flush()
        except OSError:
            self._program = None

    def rest(self):
        """That was all for now: what a program still keeps is heard too."""
        if self._program and self._program.poll() is None:
            self.play(bytes(2 * TAIL))

    def close(self):
        if self._file:
            self._file.close()
        if self._program:
            self._program.kill()
        self._file = self._program = None


def camera(source):
    """A function that takes one photo with the camera of its computer; or gives a picture that is in a file."""
    name = "" if source is True or source is None else str(source)
    if name.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        def read():
            with open(name, "rb") as file:
                return file.read()

        return read

    def look():
        taken = _started(photographers(name), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
        try:
            photo, _ = taken.communicate(timeout=8)
        except subprocess.TimeoutExpired:
            taken.kill()
            photo = b""
        if not photo:
            raise ValueError("its camera gave no photo: is it plugged in, and used by nothing else?")
        return photo

    return look


# ── What every talk does ─────────────────────────────────────────────────�


class Asks:
    """A talk's way to its Studio, and what its face shows meanwhile."""

    _newest = _stopped = 0  # sentences, by their number: the newest one that came, and the last one its button stopped

    def _goes_on(self, sentence):
        """False for what was still on its way when its button stopped it."""
        self._newest = max(self._newest, sentence)
        return sentence > self._stopped

    def _begins(self, body, address):
        self._body, self.why, self._address = body, "", address
        self._id, self._said, self._answered = str(uuid.uuid4()), {}, threading.Event()
        self._over, self._gone, self._socket = threading.Event(), threading.Event(), None
        self._does, self._since = "idle", 0.0

    def wait(self, timeout=None):
        """Until it is over."""
        return self._gone.wait(timeout)

    def _where(self):
        """The line knows whose product it is, and asks its Studio."""
        for again in (True, True, False):
            self._answered.clear()
            self._said = {}
            self._body._live_send({"t": "live?", "id": self._id})
            self._answered.wait(ANSWER)
            if self._over.is_set():
                return ""
            if self._said.get("state") == "ready":
                return str(self._said.get("url") or "")
            self.why = str(self._said.get("why") or "try_later")
            if self.why != "too_soon" or not again or self._over.wait(AGAIN):  # called again at once: a moment later, it may
                break
            self.why, self._id = "", str(uuid.uuid4())
        if not self._over.is_set():
            self._body._log(f"no talk: {WHY.get(self.why, self.why)}")
        return ""

    def _from_line(self, kind, message):
        if kind == "live" and message.get("id") == self._id:
            self._said = message
            self._answered.set()

    def _reached(self, address):
        return reached(address, self._body.line, self._body.studio)

    def _send(self, message):
        socket = self._socket
        if socket:
            try:
                socket.send_text(json.dumps(message))
            except (OSError, Closed):
                pass

    def _shows(self, does):
        if does == self._does or (self._over.is_set() and does != "idle"):
            return
        self._does, self._since = does, time.monotonic()
        if self._body.face:
            self._body.face.shows(does)

    def _calm(self, loud):
        """It has said its words; or no answer came."""
        if (self._does == "speaking" and not loud) or (self._does == "thinking" and time.monotonic() - self._since > THINKS):
            self._shows("listening")


# ── A talk with nothing but Python ─────────────────────────────────────────────────�


class Own:
    """Its microphone and its loudspeaker, in the place of the senses (senses.py): people talk with it when its button is
    pressed. It notices nothing by itself."""

    alone, talks_alone = None, False

    def __init__(self, product, microphone, speaker, interrupt=False):
        self._product, self._body = product, product.device
        self.microphone, self.speaker, self.interrupt = microphone, Loudspeaker(speaker) if speaker is not None else None, interrupt
        self.talks = microphone is not None and speaker is not None
        self.itself, self._blind = {}, False
        if self.talks:
            self._body._live_wanted = True
        self.offer()

    def offer(self):
        """What the line hears of it: that people can talk with it, and that it can show how it feels."""
        has = [name for name, one in (("talks", self.talks), ("face", self._body.face)) if one]
        if has:
            self._body.command(COMMAND, about=", ".join(has), risky=False, moves=False, beside=True, limit=20,
                               args=("at", "feels"), kinds=("text?", "text?"))(self._asked)

    def _asked(self, at="", feels=""):
        """The Studio: a feeling comes with its words, or there is a talk to join."""
        if feels and self._body.face:
            self._body.face.shows(feels=feels)
        if at:
            self.talk(at)

    def heard_from_line(self, message):
        """What its builder wants noticed: for that, it needs its senses."""
        if message.get("notices") and not self._blind:
            self._blind = True
            self._body._log('it can\'t notice things by itself yet: pip install "chrysty[senses]>=1"')

    def talk(self, address="", before=()):
        with self._body._wake:
            if not self.talks or self._body._live_talk is not None:
                raise ValueError("nobody can talk with it now")
            talk = self._body._live_talk = Talk(self, address)
        talk.begin()
        return talk

    def close(self):
        talk = self._body._live_talk
        if talk:
            talk.end(now=True)
            talk.wait(1)
        if self.speaker:
            self.speaker.close()


def chime(up):
    """Two soft notes: rising, it listens; falling, it no longer does."""
    length = round(RATE * 0.11)
    out = array.array("h")
    for tone in (660, 880) if up else (880, 587):
        out.extend(round(7000 * math.sin(2 * math.pi * tone * i / RATE) * min(1, i / RATE / 0.01) * math.exp(-22 * i / RATE)) for i in range(length))
    if sys.byteorder == "big":
        out.byteswap()
    return out.tobytes()


class Talk(Asks):
    """One talk. It hears from the moment that the other side is there, and goes on until somebody ends it."""

    def __init__(self, own, address=""):
        self._begins(own._body, address)
        self._own, self._news = own, threading.Condition()
        self._queue = collections.deque()  # (sound, whether it is its two notes)
        self._ready = self._held = False
        self._until = self._voice = 0.0  # its loudspeaker has sound until then; its voice is heard until then

    def begin(self):
        for run in (self._run, self._hears, self._plays):
            threading.Thread(target=run, name=f"chrysty-talk{run.__name__}", daemon=True).start()

    def press(self):
        """Its button: it stops speaking, and listens. While it listens: the talk is over."""
        with self._news:
            loud = self._ready and self._loud()
            if loud:
                self._stopped = self._newest
        if not loud:
            return self.end()
        self._cut()
        self._send({"t": "cut"})

    def end(self, now=False):
        """`now`: not another sound, its program is closing."""
        if not self._over.is_set():
            self._send({"t": "bye"})  # before the thread that reads sees that it is over, and closes
        with self._news:
            if now:
                self._queue.clear()
            if self._over.is_set():
                return
            self._over.set()
            self._held = False
            # Its last words are heard to their end; then the two notes that say it no longer listens.
            if self._ready and not now:
                self._queue.append((chime(up=False), True))
            self._news.notify_all()
        self.why = self.why or "hangup"
        self._answered.set()
        self._shows("idle")

    # ── Its life ──

    def _run(self):
        try:
            address = self._address or self._where()
            if not address or self._over.is_set():
                return
            socket = WebSocket(f"{self._reached(address)}?rate={RATE}&ahead={AHEAD}", timeout=10)
            self._socket = socket
            while not self._over.is_set():
                got = socket.recv(0.05)
                with self._news:
                    loud = self._loud()
                self._calm(loud)
                if not got:
                    continue
                opcode, data = got
                if opcode == OP_BINARY:
                    with self._news:
                        if self._goes_on(int.from_bytes(data[:4], "little")):
                            self._queue.append((bytes(data[8:]), False))
                            self._news.notify_all()
                else:
                    self._hear_news(json.loads(data))
        except (OSError, Closed, HandshakeError, ValueError) as error:
            if not self._over.is_set():
                self.why = "lost"
                self._body._log(f"the talk was cut: {error}")
        finally:
            self.end()
            if self._socket:
                self._socket.close()
            self._body._live_done(self)
            self._gone.set()

    def _refused(self, why):
        self.why = why
        self.end(now=True)

    def _hear_news(self, news):
        kind = news.get("t")
        if kind == "ready":
            with self._news:
                self._ready = True
                self._queue.append((chime(up=True), True))
                self._news.notify_all()
            self._shows("listening")
        elif kind == "you":
            self._shows("thinking")
        elif kind == "hold":
            self._held = True
            self._shows("listening")
        elif kind == "on":
            with self._news:
                self._held = False
                self._news.notify_all()
        elif kind == "cut":
            self._cut()
        elif kind == "over":
            self.why = self.why or str(news.get("why") or "over")
            if self.why in WHY:
                self._body._log(f"the talk is over: {WHY[self.why]}")
            self.end()

    # ── What it hears, and what it says ──

    def _hears(self):
        microphone = Microphone(self._own.microphone)
        try:
            microphone.open()
            while not self._over.is_set():
                sound = microphone.read(PIECE)
                if not sound:
                    raise ValueError("its microphone gives no sound")
                if self._ready and self._socket:
                    with self._news:
                        loud = self._loud()
                    data = bytes(sound)
                    self._socket.send_binary(data if self._own.interrupt or not loud else bytes(len(data)))
        except (Closed, OSError) as error:
            if self._socket is None and not self._over.is_set():
                self._body._log(f"it can't hear: {error}")
                self.end()
        except Exception as error:  # the maker's own code, or no program that records
            if not self._over.is_set():
                self._body._log(f"it can't hear: {error}")
                self.end()
        finally:
            microphone.close()

    def _plays(self):
        given = None  # when it last played something, until that has its silence after it
        while True:
            with self._news:
                now, sound = time.monotonic(), None
                if not self._queue or self._held:
                    if given is None and self._over.is_set() and not self._held:
                        return
                    rests = 0.25 if given is None else max(given + 0.06, self._until - 0.15) - now
                    if rests > 0:
                        self._news.wait(rests)
                    if rests > 0 or given is None:
                        continue
                elif self._until - now > LEAD:
                    self._news.wait(self._until - now - LEAD)
                    continue
                else:
                    sound, note = self._queue.popleft()
                    self._until = max(self._until, now) + len(sound) / 2 / RATE
                    if not note:
                        self._voice = self._until
            if sound is None:
                given = self._own.speaker.rest()
                continue
            if not note and not self._over.is_set():
                self._shows("speaking")
                if self._body.face:
                    self._body.face.loud(loudness(sound))
            given = now
            try:
                self._own.speaker.play(sound)
            except Exception as error:  # the maker's own code, or no program that plays
                self._body._log(f"it can't speak: {error}")
                with self._news:
                    self._queue.clear()

    def _loud(self):
        return any(not note for _, note in self._queue) or time.monotonic() < self._voice + ROOM

    def _cut(self):
        with self._news:
            self._queue.clear()
            self._held = False
            self._voice = min(self._voice, time.monotonic() + LEAD)
            self._news.notify_all()
        self._shows("listening")
