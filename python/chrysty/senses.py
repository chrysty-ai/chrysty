"""The senses of your product: what its camera shows and its microphone hears, measured on the product itself.

    robot = Product("A gym robot that stands in front of you")
    robot.senses(camera=0, microphone=True, speaker=True)
    robot.start()

Then ask in the Studio's chat: "Count my squats out loud", "When someone falls asleep, turn the light off", "Listen for the
baby". An AI writes once what to look for (notices.py), and from then on it works with no internet. No picture and no sound
leaves the product for it: only what was noticed does ("squats: 8").

    pip install "chrysty[senses]>=1"
    chrysty senses                  # on the board: gets the models, tries each way it has, and keeps the quickest
"""

import argparse
import collections
import ctypes
import json
import os
import platform
import subprocess
import sys
import threading
import time
import types

from .device import home
from .models import model, models, plain, size, there
from .notices import notices_from
from .own import COMMAND

HEY = "Hey Chrysty"     # what it answers to while it has no name; and how the listener for words reads that
AS_HEARD = ("Hey Christy", "Hey Kristy")
SHOWN = 0.5             # seconds between two values of what it only shows
RECENT = 60             # seconds it remembers what each signal was, to help set a notice right
STALE = 3.0             # seconds after which a look that didn't come again says nothing any more
NEXT = 3                # numbers it has ready to say, ahead of the count
KINDS = ("body", "hand", "face", "thing", "sound", "word", "speaking")

_signals = None


def signals():
    """Everything a product can measure (signals.json)."""
    global _signals
    if _signals is None:
        with open(os.path.join(os.path.dirname(__file__), "signals.json"), encoding="utf-8") as file:
            _signals = json.load(file)
    return _signals


class Senses:
    """`robot.senses(…)` makes it."""

    def __init__(self, product, camera, microphone, speaker, voice=0, called=True, offline=False, interrupt=False):
        self._product, self._body = product, product.device
        self._seen, self._when = {}, {}
        self._recent = {}
        self._one = threading.RLock()
        self.notices = []
        self.language, self.itself = "", {}  # from the Studio: the language of whoever has it, its name, job and manner
        self.eyes = self.ears = self.speaker = None
        self._voice, self._voice_kind, self._words = None, voice, collections.deque()
        self._new_words, self._making = threading.Condition(), threading.Lock()
        log = self._body._log
        if camera is not None and camera is not False:
            from .eyes import Eyes

            self.eyes = Eyes(0 if camera is True else camera, kept_ways(), self._saw, log)
            if "snap" not in self._body._commands:
                product.sees(self.eyes.photo)
        if microphone is not None and microphone is not False:
            from .ears import Ears

            self.ears = Ears(microphone, self._heard, log)
        if speaker is not None and speaker is not False:
            from .voice import Loudspeaker

            self.speaker = Loudspeaker(speaker, log)
            self.speaker.loud = self._loud
        self.named, self.interrupt, self.talks = called, interrupt, bool(self.ears and self.speaker)
        self.alone, self._says_so = None, ()
        if self.talks:
            self._body._live_wanted = True
            if offline:
                from .alone import Alone

                self.alone = Alone(self, offline)
            threading.Thread(target=self._get_ready, name="chrysty-talk-ready", daemon=True).start()
        elif offline:
            raise ValueError("offline: it needs senses(microphone=True, speaker=True) to talk")
        self.offer()

    def offer(self):
        """What the line hears of them."""
        has = [name for name, one in (("eyes", self.eyes), ("ears", self.ears), ("voice", self.speaker), ("alone", self.alone), ("face", self._body.face)) if one]
        self._body.command(COMMAND, about=", ".join(has), risky=False, moves=False, beside=True, limit=20,
                           args=("at", "says", "language", "feels"), kinds=("text?",) * 4)(self._asked)

    # ── What your own code can use ───────────────────────────────────────────────────────────────────────────────

    def _loud(self, level):
        if self._body.face:
            self._body.face.loud(level)

    def value(self, name):
        """What a signal is now: value("body.knee"), value("thing.cup"), value("face.smile"). None when nobody knows. It
        measures only what a notice needs, or what you asked for with want()."""
        kind, _, rest = name.partition(".")
        if kind not in ("body", "hand", "face", "thing", "sound", "word"):
            for one in self.notices:
                if one.id == name:
                    return one.value
            return self._body._readings.get(name)
        with self._one:
            seen = self._seen.get("speaking" if name == "word.speaking" else kind)
            if seen is None or time.monotonic() - self._when.get(kind, 0) > STALE + (2 if kind == "word" else 0):
                return False if kind == "word" else None
            if rest in seen:
                return seen[rest]
        if kind == "word":
            return False
        return 0 if kind == "sound" or (kind == "thing" and rest.rpartition(".")[2] not in ("x", "y", "size")) else None

    def want(self, *names):
        """Your own code needs these too: want("body", "thing", "word.lights off")."""
        self._own = names
        self.follow(self.notices)

    def say(self, words, language=None):
        """Says it with its own voice, with no internet."""
        if self.speaker is None:
            raise ValueError("it has no loudspeaker: senses(speaker=True)")
        with self._new_words:
            self._words.append((words, language or self.language or "en", True))
            self._begin_voice()

    def talk(self, address="", before=()):
        """Somebody talks with it now, through its microphone and its loudspeaker: for a button of your own. It begins by
        itself when its name is said. What comes back has end() and wait()."""
        if not self.talks:
            raise ValueError("it needs both: senses(microphone=True, speaker=True)")
        from .talk import Talk

        with self._body._wake:
            if self._body._live_talk is not None:
                return self._body._live_talk
            talk = self._body._live_talk = Talk(self, before, address)
        talk.begin()
        return talk

    def _asked(self, at="", says="", language="", feels=""):
        """The Studio: what its senses measure now; or it has something to say, a talk to join, or a feeling for its face."""
        if says:
            self.say(says, language or None)
        elif at:
            self.talk(at)
        elif feels:
            if self._body.face:
                self._body.face.shows(feels=feels)
        else:
            return self.now()

    # ── What it notices ──────────────────────────────────────────────────────────────────────────────────────────

    _own = ()

    def heard_from_line(self, message):
        """What its builder wants noticed: from the line, or as it was kept."""
        self.language = str(message.get("language") or "")[:2].lower()
        about = message.get("self")
        self.itself = about if isinstance(about, dict) else {}
        self.follow(notices_from(message, self.notices))

    def follow(self, notices):
        """Only the senses that are needed work: the rest is off, the camera and the microphone too."""
        self.notices = notices
        names = [name for one in notices for name in one.reads()] + list(self._own)
        kinds = {name.partition(".")[0] for name in names}
        called = self._called()
        words = {name[len("word."):] for name in names if name.startswith("word.") and name != "word.speaking"} | set(called)
        if self.eyes:
            self.eyes.want(kinds & {"body", "hand", "face", "thing"})
        if self.ears:
            invites = None
            if called and called != self._says_so:
                self._says_so, words_to_say = called, HEY if called == AS_HEARD else called[0]
                invites = lambda: self._body._log(f'say "{words_to_say}", and talk with it')
            self.ears.want(kinds & {"sound"} | ({"word"} if words else set()) | ({"speaking"} if "word.speaking" in names else set()), words, invites)
        blind = [one.id for one in notices if any(self._missing(name) for name in one.reads())]
        if blind:
            self._body._log(f"it can't notice {', '.join(blind)}: give it sees() and hears() in its code")
        for one in notices:
            for ahead in range(1, 1 + (0 if one.lasts else 12 if one.first and "{n}" in one.says else 1)):
                self._ready(one, ahead)

    def _called(self):
        """The names it answers to: its name in the Studio, or "Hey Chrysty" while it has none; or those its code gives it."""
        if not (self.talks and self.named):
            return ()
        if self.named is True:
            name = str(self.itself.get("name") or "").strip()
            return (name,) if name else AS_HEARD
        return tuple(one for one in ([self.named] if isinstance(self.named, str) else self.named) if one)

    def _missing(self, name):
        kind = name.partition(".")[0]
        return (kind in ("body", "hand", "face", "thing") and not self.eyes) or (kind in ("sound", "word") and not self.ears)

    def _saw(self, kind, values, at):
        with self._one:
            self._seen[kind], self._when[kind] = values, time.monotonic()
            self._look(at)

    def _heard(self, kind, values, at):
        with self._one:
            self._seen[kind] = {**self._seen.get(kind, {}), **values} if kind == "word" else values
            self._when["word" if kind == "speaking" else kind] = time.monotonic()
            if kind == "word":
                for word, said in values.items():
                    if said:
                        self._was_said(word)
            self._look(at)

    def _was_said(self, word):
        if word in self._called() and self._body._live_talk is None and not self._body.unclaimed:
            self.talk(before=self.ears.just_heard(1.2))

    def _look(self, at):
        now = time.monotonic()
        for one in self.notices:
            before = one.value
            value, happened = one.look(self.value, at)
            for name in one.reads():
                self._remember(name, now)
            if value != before and (not one.shows or now - (one._last or 0) >= SHOWN):
                one._last = now if one.shows else one._last
                self._product.now(one.id, value)
            elif one.shows:
                one.value = before  # told at the next look
            if happened:
                self._product.happened(one.id, **({} if one.n is None else {"n": one.n}))
                if one.says and self.speaker:
                    self.say(one.said(), self._language_of(one))
                    if one.first and "{n}" in one.says:
                        for ahead in range(1, NEXT + 1):
                            self._ready(one, one.n + ahead)

    def _remember(self, name, now):
        value = self.value(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return
        past = self._recent.setdefault(name, collections.deque(maxlen=RECENT * 2))
        if past and now - past[-1][0] < 0.5:
            when, low, high = past[-1]
            past[-1] = (when, min(low, value), max(high, value))
        else:
            past.append((now, value, value))

    def now(self):
        """What its senses measure: now, and the least and the most in the last minute. The Studio asks for it, to set a
        notice right: "it doesn't count when I only go half way down"."""
        out, now = {}, time.monotonic()
        with self._one:
            for one in self.notices:
                for name in one.reads():
                    past = [(low, high) for when, low, high in self._recent.get(name, ()) if now - when <= RECENT]
                    value = self.value(name)
                    out[name] = [_short(value), *([_short(min(low for low, _ in past)), _short(max(high for _, high in past))] if past else [])]
        return json.dumps(out)[:1500]

    # ── Its own voice ────────────────────────────────────────────────────────────────────────────────────────────

    def _ready(self, one, n):
        if one.says and self.speaker:
            with self._new_words:
                self._words.append((one.says.replace("{n}", str(n)), self._language_of(one), False))
                self._begin_voice()

    def _language_of(self, one):
        """A number alone is said in the language of whoever has it; words, in their own."""
        return one.lang if one.lang and (one.says.replace("{n}", "").strip() or not self.language) else self.language or "en"

    _voice_thread = None

    def _begin_voice(self):
        self._new_words.notify_all()
        if self._voice_thread is None:
            self._voice_thread = threading.Thread(target=self._speak, name="chrysty-voice", daemon=True)
            self._voice_thread.start()

    def _speak(self):
        """What must be said now comes before what is only made ready."""
        while not self._body.over.is_set():
            with self._new_words:
                if not self._new_words.wait_for(lambda: self._words, 1):
                    continue
                found = next((one for one in self._words if one[2]), self._words[0])
                self._words.remove(found)
            words, language, aloud = found
            try:
                sound = self._own_voice().sound(words, language)
                if aloud:
                    seconds = self.speaker.say(sound)
                    if self.ears:
                        self.ears.hush(seconds + 0.3)
            except Exception as error:
                self._body._log(f"its voice: {plain(error)}")
                time.sleep(3)

    def _own_voice(self):
        with self._making:
            if self._voice is None:
                from .voice import OwnVoice

                self._voice = OwnVoice(self._voice_kind)
            return self._voice

    @property
    def talks_alone(self):
        """Without the Studio. Never when children use it: a small AI on the board promises nothing for them, and only the
        Studio knows whether their grown-up has agreed."""
        return self.alone is not None and not self.itself.get("children")

    def _get_ready(self):
        """What a talk needs is loaded before the first one; what an offline one needs, once the internet is gone."""
        try:
            from livekit import rtc  # noqa: F401
        except ImportError:
            pass
        if not self.alone:
            return
        log, ready = self._body._log, False
        try:
            for name in ("speech", self.alone.hears_with, "speaks"):
                if not self._body.over.is_set():
                    model(name)  # downloaded while there is internet
        except (ConnectionError, ValueError) as error:
            log(f"without internet it can't talk yet: {error}")
        why = self.alone.ready()
        if why:
            log(f"without internet it can't talk yet: {why}")
        while not self._body.over.wait(3):
            if self._body.connected.is_set():
                ready = False
            elif not ready:
                ready = True
                if not self.talks_alone:
                    log("no internet: children use it, so it doesn't talk until the internet is back")
                    continue
                try:
                    why = self.alone.warm()
                    log(f"no internet: it talks by itself, with {self.alone.ai}" if not why else f"no internet, and it can't talk: {why}")
                except Exception as error:
                    log(f"no internet, and it can't talk: {plain(error)}")

    def close(self):
        for one in (self.eyes, self.ears, self.speaker):
            if one:
                one.close()


def _short(value):
    return round(value, 2) if isinstance(value, float) else value


# ── The board ────────────────────────────────────────────────────────────────────────────────────────────────────


def board():
    """What it runs on: "Raspberry Pi 5 Model B Rev 1.0", "NVIDIA Jetson Orin Nano Developer Kit"…"""
    try:
        with open("/proc/device-tree/model", encoding="utf-8") as file:
            return file.read().strip("\0\n ")
    except OSError:
        return f"{platform.system()} {platform.machine()}, {os.cpu_count()} cores"


def _board_file():
    return os.path.join(home(), "board.json")


def kept_ways():
    """The quickest way for each sense here, as `chrysty senses` found them; without it, the processor does everything."""
    try:
        with open(_board_file(), encoding="utf-8") as file:
            kept = json.load(file)
        return kept["ways"] if kept.get("board") == board() else {}
    except (OSError, ValueError, KeyError):
        return {}


def _time(kind, way, size):
    """Milliseconds for one look (or for a second of sound), once it is warm. In a program of its own: a way that crashes
    takes nothing with it."""
    asked = [sys.executable, "-m", "chrysty", "senses", "--time", kind, "--way", way, "--size", size]
    try:
        done = subprocess.run(asked, capture_output=True, text=True, timeout=240)
        said = [line for line in done.stdout.splitlines() if line.startswith("{")]
        return json.loads(said[-1]) if said else {"error": (done.stderr.strip().splitlines() or ["it stopped"])[-1][:160]}
    except subprocess.TimeoutExpired:
        return {"error": "too slow"}


def _timed(kind, way, size):
    """What that program does."""
    here = os.path.dirname(__file__)
    if kind in ("body", "hand", "face", "thing"):
        import cv2

        from .eyes import _small, looker

        large = cv2.imread(os.path.join(here, "sample.jpg"))
        picture = _small(large)
        one = looker(kind, way, size)
        spent = []
        for i in range(24):
            began = time.perf_counter()
            seen = one.look(picture, i / 15, *([large] if kind in ("hand", "face") else []))
            spent.append((time.perf_counter() - began) * 1000)
        one.close()
        return {"ms": round(sorted(spent[6:])[9], 1), "found": bool(seen.get("size") or seen.get("faces") or seen.get("hands") or seen.get("person"))}
    if kind == "alone":
        from .alone import Alone

        one = Alone(types.SimpleNamespace(_body=types.SimpleNamespace(about="A robot", _commands={}, _readings={}, _declared_readings={}, _log=print), language="", itself={}))
        for _ in one.answer("Hello"):
            pass
        spent = []
        for words in ("What is the capital of France?", "What is seven times eight?", "Tell me a joke."):
            began = time.perf_counter()
            next(one.answer(words), None)
            spent.append((time.perf_counter() - began) * 1000)
        return {"ms": round(sorted(spent)[1], 1)}
    import numpy

    from . import ears

    noise = numpy.random.default_rng(1).normal(0, 0.05, ears.RATE).astype(numpy.float32)
    if kind == "voice":
        from .voice import RATE, OwnVoice

        voice = OwnVoice()
        voice.sound("Ready.")
        began = time.perf_counter()
        sound = voice.sound("Eight. Nine. Ten! Well done, take a short break.")
        return {"ms": round((time.perf_counter() - began) * 1000 / (len(sound) / RATE), 1)}
    listener = {"sound": ears.Sounds, "speaking": ears.Speech, "word": lambda: ears.Words(["hey robot"])}[kind]()
    pieces = [noise[i:i + ears.PIECE] for i in range(0, len(noise), ears.PIECE)]
    spent = []
    for _ in range(12):
        began = time.perf_counter()
        for piece in [noise] * 2 if kind == "sound" else pieces:  # sounds: looked at twice a second
            listener.hear(piece)
        spent.append((time.perf_counter() - began) * 1000)
    return {"ms": round(sorted(spent[2:])[5], 1)}


CHIP_QUICK = 120  # milliseconds: things are looked at four times a second

SAYS = {"body": "A body", "hand": "Hands", "face": "A face", "thing": "Things", "sound": "Sounds", "word": "Its name, any word", "speaking": "When someone speaks", "voice": "Its own voice", "alone": "Talking, no internet"}
WAYS = {"processor": "the processor", "graphics": "the graphics chip", "CUDA": "NVIDIA (CUDA)", "Tensorrt": "NVIDIA (TensorRT)", "CoreML": "Apple's chip", "Dml": "the graphics chip (DirectML)",
        "OpenVINO": "Intel's chip", "QNN": "Qualcomm's chip", "MIGraphX": "AMD's chip"}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="chrysty senses", description="Makes this board's senses ready: gets the models once, tries each way the board has, and keeps the quickest.")
    parser.add_argument("--only", help="a few of them: " + ", ".join(SAYS))
    parser.add_argument("--licences", action="store_true", help="who made each model, and its licence")
    parser.add_argument("--time", choices=list(SAYS), help=argparse.SUPPRESS)
    parser.add_argument("--way", default="processor", help=argparse.SUPPRESS)
    parser.add_argument("--size", default="full", help=argparse.SUPPRESS)
    given = parser.parse_args(argv)
    if given.licences:
        print(notes())
        return 0
    if given.time:
        try:
            print(json.dumps(_timed(given.time, given.way, given.size)))
        except Exception as error:
            print(json.dumps({"error": plain(error)}))
        return 0
    wanted = [kind.strip() for kind in given.only.split(",")] if given.only else list(SAYS)
    unknown = [kind for kind in wanted if kind not in SAYS]
    if unknown:
        print(f"There is no {', '.join(unknown)}. There are: {', '.join(SAYS)}")
        return 2
    try:
        from .eyes import QUICK, chips

        if {"body", "hand", "face"} & set(wanted):
            import mediapipe  # noqa: F401
            if sys.platform == "linux":  # it takes these two at its first look: better known before the models come
                ctypes.CDLL("libEGL.so.1")
                ctypes.CDLL("libGLESv2.so.2")
        if {"sound", "word", "speaking", "voice"} & set(wanted):
            import sherpa_onnx  # noqa: F401
        if "thing" in wanted:
            import onnxruntime  # noqa: F401
    except (ImportError, OSError) as error:
        print(plain(error))
        return 1
    needs = {"body": ("body", "body-lite"), "hand": ("hand", "body-lite"), "face": ("face", "body-lite"), "thing": ("thing", *(("thing-fast",) if chips() else ())), "voice": ("speaks",), "speaking": ("speech",), "alone": ()}
    files = [name for kind in wanted for name in needs.get(kind, (kind,))]
    missing = sum(size(name) for name in files if not there(name))
    print(f"This board: {board()}")
    if missing:
        print(f"Models to download, once: {missing:.0f} MB")
    try:
        for name in files:
            model(name)
    except (ConnectionError, ValueError) as error:
        print(error)
        return 1
    ways, unused = {**kept_ways()}, []
    print("Trying each way it has...\n")
    for kind in wanted:
        if kind in ("body", "hand", "face", "thing"):
            tries = [("processor", "full"), ("graphics", "full")] + ([(chip, "full") for chip in chips()] if kind == "thing" else [])
            results = [(way, how, _time(kind, way, how)) for way, how in tries]
            if kind == "body" and min((one.get("ms", 1e9) for *_, one in results), default=1e9) > QUICK:
                results += [(way, "lite", _time(kind, way, "lite")) for way in ("processor", "graphics")]
            good = [one for one in results if "ms" in one[2] and one[2].get("found")]
            if not good:
                print(f"  {SAYS[kind]:<22} not on this board: {results[0][2].get('error', 'it found nothing')}")
                continue
            # A chip that is quick enough: it has the larger model, and leaves the processor to the others.
            way, how, best = min([one for one in good if one[0] in chips() and one[2]["ms"] <= CHIP_QUICK] or good, key=lambda one: one[2]["ms"])
            ways[kind] = {"way": way, "size": how, "ms": best["ms"]}
            others = ", ".join(f"{WAYS.get(other, other)} {result['ms']:.0f} ms" for other, _, result in good if (other, _) != (way, how))
            print(f"  {SAYS[kind]:<22} {1000 / best['ms']:>4.0f} looks a second, by {WAYS.get(way, way)}" + (f"  ({others})" if others else ""))
            if kind == "thing" and way not in chips():
                unused = [(other, result["error"]) for other, _, result in results if other in chips() and "error" in result]
        elif kind == "alone":
            from .alone import Alone

            small = Alone(types.SimpleNamespace(_body=None))
            why = small.ready()
            result = {} if why else _time(kind, "processor", "full")
            print(f"  {SAYS[kind]:<22} " + (f"answers after {result['ms'] / 1000:.1f} s, with {small.ai}" if "ms" in result else f"not yet: {why or result.get('error')}"))
        else:
            result = _time(kind, "processor", "full")
            if "ms" not in result:
                print(f"  {SAYS[kind]:<22} not on this board: {result.get('error')}")
                continue
            ways[kind] = {"way": "processor", "ms": result["ms"]}
            print(f"  {SAYS[kind]:<22} " + (f"a second of voice in {result['ms'] / 1000:.2f} s" if kind == "voice" else f"{result['ms'] / 10:.1f}% of one processor core"))
    os.makedirs(home(), exist_ok=True)
    with open(_board_file(), "w", encoding="utf-8") as file:
        json.dump({"board": board(), "ways": ways}, file, indent=1)
    for way, why in unused:
        if way != "Tensorrt" or "CUDA" not in dict(unused):  # it needs CUDA itself
            print(f"\n  {WAYS.get(way, way)} isn't used: {why}")
    print("\nKept. Your product uses the quickest ones from its next start.")
    return 0


def notes():
    """Who made each model, and its licence."""
    return "\n".join(f"- {one['about']}: {one['by']}, {one['licence']}" for one in models().values())
