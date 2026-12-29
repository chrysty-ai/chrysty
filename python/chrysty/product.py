"""Your product, connected to Chrysty: say what it can do and what it reads, and start it.

    from chrysty import Product

    robot = Product("A home robot with wheels and a camera")

    @robot.can("Drive to a room: kitchen, living room or bedroom")
    def drive(room):
        wheels.go_to(room)          # your own code

    @robot.reads("Battery left, in %")
    def battery():
        return power.level()        # your own code

    robot.sees()                    # its camera, its microphone, its loudspeaker: people talk with it
    robot.hears()
    robot.speaks()

    @robot.on_stop
    def halt():                     # someone pressed Stop, or the connection was lost
        wheels.stop()

    robot.start()

Another camera, microphone or loudspeaker, on any hardware: write sees, hears or speaks above your own function.

Chrysty is never the part that keeps a product safe: while something that moves runs, it is stopped after two seconds
without news from the line, and every on_stop function is called.
"""

import functools
import hashlib
import importlib.util
import inspect
import json
import math
import os
import random
import re
import sys
import threading
import time
import typing
import urllib.error
import urllib.request

from . import face as faces
from . import own, terminal
from . import protocol as p
from .device import LIB, MANY, Device, LineRefused, PairError, _keep, _print, _read_text, _reset_with, ask_key, hints_of, home, kinds_of, open_url
from .rules import REST, REST_TOLD, rules_from

ONLINE = "https://intelligence.chrysty.dev"
STUDIO = "http://127.0.0.1:4747"  # one on this computer
ITS_CODE = f"the code from the Studio ({ONLINE}/studio: Connect a device)"
SECONDS = 30  # what something it can do may take, unless `limit` says more
VALUES, VALUE_TEXT = 100, 60  # one of a few: how many, and how long each may be

_OVER = {
    "removed": "this device was removed in the Studio: connect it again with a new code",
    "replaced": "this product was started a second time: this copy stops",
    "bad_key": "the line doesn't know this key: connect it again with a new code",
}


class Product:
    """A robot or a device, in the Studio. `about`: what it is, in a sentence. `log`: a function that hears what the kit
    says about the connection (printed when there is none, `False` for silence). `program`: for a second product started
    by the same file, a name of its own."""

    def __init__(self, about: str = "", log=None, program: typing.Optional[str] = None):
        say = (lambda text: None) if log is False else (log or (lambda text: _print(f"chrysty: {text}")))
        #: The device underneath (photos, push to talk, live talk…): chrysty/device.py.
        self.device = _Body(about, say, program)
        self.device.asks = log is None  # it speaks in the terminal itself, so it may ask there too
        self._looks = {}
        self._parts, self._interrupt = {}, False  # its camera, its microphone, its loudspeaker, as its code gives them
        self._eyes = threading.Lock()
        self._loop = None
        self._loop_lock = threading.Lock()

    # ── What you write ───────────────────────────────────────────────────────────────────────────────────────────

    def can(self, about="", name: typing.Optional[str] = None, risky: typing.Optional[bool] = None, moves: bool = True,
            limit: typing.Optional[int] = None):
        """Something your product can do: write it above your own function.

        `about`: what it does, in a sentence. Chrysty reads it to choose. The function's parameters are what Chrysty
        gives it. One of a few values: `room: Literal["kitchen", "living_room"]`, and it never gets another one. What it
        returns is told to the person ("arrived"); an error says that it didn't work.

        `risky`: True, it is always asked first. False, never. Not said: Chrysty reads your sentence and decides.
        `moves`: False for what may go on when the connection is lost: a light, a song, a lock. The rest is stopped then.
        `limit`: the seconds it may take (30, at most 600)."""
        if callable(about):  # @robot.can, with nothing in between: the function's own words
            return self.can()(about)

        def add(fn):
            called = name or _plain(getattr(fn, "__name__", ""), "can")
            real = {_plain(param.name, "can"): param.name for param in inspect.signature(fn).parameters.values()
                    if param.kind in (param.POSITIONAL_OR_KEYWORD, param.KEYWORD_ONLY)}
            words, hints = about or _words(fn, called), hints_of(fn)
            options = {arg: _options(hints.get(own)) for arg, own in real.items()}
            for arg, some in options.items():
                if len(some) > VALUES or any(not str(one).strip() or len(str(one)) > VALUE_TEXT for one in some):
                    raise ValueError(f'can "{called}", {arg}: at most {VALUES} values, each 1 to {VALUE_TEXT} characters')

            def run(**given):
                return self._call(fn, named={real[arg]: _option(arg, options[arg], value) if options[arg] else value
                                             for arg, value in given.items() if value is not None})

            self.device.command(called, about=words, risky=risky, moves=moves, limit=limit or SECONDS, args=list(real),
                                kinds=kinds_of(fn, list(real.values())),
                                values={arg: some for arg, some in options.items()
                                        if some and all(isinstance(one, (str, int, float)) and not isinstance(one, bool) for one in some)})(run)
            return fn

        return add

    def reads(self, about="", name: typing.Optional[str] = None, unit: str = "", every: float = 2.0, health: bool = False):
        """Something your product knows: write it above your own function. It is asked every two seconds (`every`), and
        what it returns is sent when it changes: a number, True or False, or a short text.

        `unit`: "%", "°C"… `health`: True for something about a person's health (a weight, a heart rate): it is kept
        only once its owner says yes. With a `name` and no function, send its values yourself with now()."""
        if callable(about):
            return self.reads()(about)
        if name:
            self.device.declare_reading(name, unit=unit, about=about, health=health)

        def add(fn):
            called = name or _plain(getattr(fn, "__name__", ""), "reads")
            self.device.declare_reading(called, unit=unit, about=about or _words(fn, called), health=health)
            self._looks[called] = _Look(called, fn, max(0.2, float(every)))
            return fn

        return add

    def sees(self, camera=True):
        """What its camera sees. robot.sees(): the camera of its computer; a name or a number: another one. For any other,
        write it above your own function that returns a photo, the bytes of a JPEG, a PNG or a WebP (or a picture made with
        Pillow). It is asked for one only when an answer needs it ("what is this?"), also while something else runs, and
        only that photo leaves your product."""
        self._parts["CAMERA"] = camera
        if not callable(camera):
            return self
        if own.chosen("CAMERA", camera) is camera:
            self._snaps(camera)
        return camera

    def hears(self, microphone=True, interrupt: bool = False):
        """Its microphone. With speaks() too, people talk with it: they say its name, or press its button (talk()).

        robot.hears(): the microphone of its computer; a name or a number: another one; a WAV file. For any other, write it
        above your own function: it gets a number, and returns that many samples: 16 bits, 16,000 a second, one channel.

        `interrupt`: True for a microphone that takes its own voice out of what it hears (a speakerphone, a headset):
        people can then speak over it."""
        self._parts["MICROPHONE"], self._interrupt = microphone, bool(interrupt)
        return microphone if callable(microphone) else self

    def speaks(self, speaker=True):
        """Its loudspeaker. robot.speaks(): the one of its computer; a name or a number: another one; a WAV file that keeps
        what it said. For any other, write it above your own function: it gets a piece of sound to play: bytes, 16 bits,
        16,000 samples a second, one channel."""
        self._parts["SPEAKER"] = speaker
        return speaker if callable(speaker) else self

    def face(self, show=None, high=None):
        """Its face, the one you design in the Studio: it blinks, and moves its mouth while it speaks.

        robot.face(): on the screen of its computer. robot.face(240, 240), above your own function: on any other screen,
        so many dots across and down. Your function gets the whole picture each time it changes: three bytes a dot.

        For another face, or a light, write robot.face above a function with two parameters. It is called when it starts,
        and each time one of them changes: `does`, what it does now (idle, listening, thinking, speaking), and `feels`,
        how it feels while it speaks (neutral, happy, laughing, loving, sad, angry, surprised, confused, sleepy, winking)."""
        body = self.device
        if show is None:
            body.face = None if own.chosen("SCREEN", "") is None else faces.Window(body.about, body._log)
            return self
        if callable(show):
            body.face = own.Face(functools.partial(self._given, show), body._log)
            return show

        def screen(function):
            body.face = faces.Drawing(show, high, functools.partial(self._given, function), body._log)
            return function

        return screen

    def talk(self) -> None:
        """Its button. It listens, and they talk with it. Pressed while it speaks: it stops, and listens. Pressed while it
        listens: the talk is over."""
        body = self.device
        if body.started and not (body.senses and body.senses.talks) or not (body.started or {"MICROPHONE", "SPEAKER"} <= {*self._parts} or body.senses):
            return body._log("nobody can talk with it yet: give it hears() and speaks()")
        now = body._live_talk
        if now:
            return now.press()
        if not (body.connected.is_set() or (body.senses and body.senses.talks_alone)):
            return body._log("it isn't connected yet: nobody can talk with it now")
        body.senses.talk()

    def tells(self, name: str, about: str):
        """Something it may tell by itself ("stuck", "door_open"), and what it means. Send one with happened(): it says
        it out loud to whoever is talking with it."""
        self.device.declare_event(name, about=about)
        return self

    def senses(self, camera=None, microphone=None, speaker=None, voice: int = 0, called=True, offline=False):
        """What it notices by itself, with no internet: a body, hands, a face, things, sounds, any word you say. Then ask in
        the Studio's chat: "Count my squats out loud", "When someone falls asleep, turn the light off". Python 3.9 or newer,
        with: pip install "chrysty[senses]>=1". On the board itself, once: chrysty senses.

        `camera`: its number (0), "pi", an address, a film, or your function that returns the newest picture: the bytes of
        a JPEG or a PNG, or as OpenCV has it.
        `microphone`: True for the computer's own, a name or a number of another one, or your function: fn(samples).
        `speaker`: the same, a WAV file, or your function: play(samples, rate). `voice`: one of ten, 0 to 9.
        `called`: with a microphone and a loudspeaker, people say its name and talk with it: True for its name in the
        Studio, your own words ("hey jarvis", or a list), or False: then only your code begins a talk, with talk().
        `offline`: True, and it goes on talking when the internet is gone, with a small AI on a strong board (Ollama).

        What comes back has value("body.knee"), want("body") and say("Hello") for your own code (chrysty/senses.py)."""
        from .senses import Senses

        if self.device.senses or {"MICROPHONE", "SPEAKER"} & {*self._parts}:
            raise ValueError("senses(…): once, before start(), and in the place of hears() and speaks()")
        if all(one is None or one is False for one in (camera, microphone, speaker)):
            raise ValueError("senses: say which ones it has: senses(camera=0, microphone=True, speaker=True)")
        camera, microphone, speaker = own.chosen("CAMERA", camera), own.chosen("MICROPHONE", microphone), own.chosen("SPEAKER", speaker)
        self.device.senses = Senses(self, camera, microphone, speaker, voice, called, offline)
        return self.device.senses

    def on_stop(self, fn):
        """Your function that stops it now: someone pressed Stop, the connection was lost, or something took too long.
        It may take one parameter, the reason: "stop", "line_lost" or "limit"."""
        takes = [param for param in inspect.signature(fn).parameters.values()
                 if param.kind in (param.POSITIONAL_ONLY, param.POSITIONAL_OR_KEYWORD, param.VAR_POSITIONAL)]
        self.device.on_stop(lambda why: self._call(fn, [why] if takes else [], wait=False))
        return fn

    # ── While it runs ────────────────────────────────────────────────────────────────────────────────────────────

    @property
    def stopping(self) -> threading.Event:
        """Set when what runs now must stop: `while not robot.stopping.is_set(): …`, or `robot.stopping.wait(0.1)`."""
        return self.device.stopping

    @property
    def connected(self) -> bool:
        return self.device.connected.is_set()

    @property
    def name(self) -> str:
        """Its name in the Studio, once connected."""
        return self.device.name if self.device.named else ""

    def now(self, name: str, value) -> None:
        """A new value, right now, without waiting for the next look."""
        self.device.reading(name, _value(value))

    def happened(self, name: str, **details) -> None:
        """Something happened: robot.happened("stuck", where="hallway")."""
        self.device.event(name, **details)
        self.device.follow(told=name)

    def moving(self, on: bool = True) -> None:
        """It moves by itself, outside of what it was asked: it then stops when the connection is lost."""
        self.device.moving(on)

    def on_unclaimed(self, fn):
        """For the ones people buy (started with your device key): nobody has it yet. Your function gets its code:
        show it on its screen, or let it say it. Whoever adds it in your app with that code owns it. It is called again
        with None once somebody does."""
        self.device.on_unclaimed(fn)
        return fn

    def reset(self) -> bool:
        """Its reset button: it is nobody's any more, and waits for its next owner with the same code. Whether someone
        had it."""
        return self.device.reset()

    def start(self, wait: bool = True, code: typing.Optional[str] = None, line: typing.Optional[str] = None,
              studio: typing.Optional[str] = None):
        """Connects, and stays connected until close() or Ctrl+C. When your program has a loop of its own (or is async),
        start(wait=False) comes back at once.

        The first time, it needs a code from the Studio: it asks for it in the terminal, or start(code="…"). In the
        ones people buy, your device key, the same in each of them: each one gets a key of its own with it, and a code
        for its owner (on_unclaimed)."""
        body = self.device
        # An async program: its own functions run in its own loop. (asyncio not imported: there is none.)
        aio = sys.modules.get("asyncio")
        try:
            self._loop = aio.get_running_loop() if aio else self._loop
        except RuntimeError:
            pass
        if wait and self._loop is not None:
            raise RuntimeError("inside an async program: robot.start(wait=False)")
        if not body.started:
            self._ready()
            body.aim(code, line, studio)
            body.start()
            threading.Thread(target=self._look, name="chrysty-reads", daemon=True).start()
        if not wait:
            return self
        if body.senses and body.senses.talks:
            threading.Thread(target=self._keys, name="chrysty-keys", daemon=True).start()
        try:
            while not body.over.wait(0.25):
                pass
        except KeyboardInterrupt:
            pass
        self.close()
        if body.failure:
            raise body.failure
        return self

    def close(self) -> None:
        """Stops what runs, and disconnects."""
        if self.device._armed():
            self.device._stop("stop")
        if self.device.senses:
            self.device.senses.close()
        if self.device.face:
            self.device.face.close()
        self.device.close(wait=1.0)

    # ── Its own microphone, loudspeaker, camera and face ──────────────────────────────────

    def _snaps(self, look):
        def snap():
            photo = self._looks_with(look)
            if photo is None:
                raise ValueError("it sees nothing: its camera gave no photo")
            if not self.device.photo(photo, force=True):
                raise ValueError("this photo can't be sent: a JPEG, a PNG or a WebP, at most 512 KB (1024 pixels wide is plenty)")
            return "sent"

        self.device.command("snap", about="Take a photo of what it sees now", risky=False, moves=False, beside=True)(snap)

    def _looks_with(self, look):
        with self._eyes:  # one photo at a time
            return self._call(look)

    def _given(self, fn, *args):
        return self._call(fn, args)

    def _ready(self):
        """Before its first start: what its code gave, and what its computer has for the rest. With chrysty[senses] it
        answers to its name and notices things; without, there is its button (own.py)."""
        body, senses = self.device, _has_senses()
        if body.face:
            body.face.shows()
        if body.senses:
            return body.senses.offer()
        camera, microphone, speaker = (own.chosen(part, self._parts.get(part)) for part in ("CAMERA", "MICROPHONE", "SPEAKER"))
        if isinstance(camera, str) and camera.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            camera = own.camera(camera)
        if camera is not None and not callable(camera) and not senses:
            camera = own.camera(camera)
        if callable(camera) and "snap" not in body._commands:
            self._snaps(camera)
        if microphone is None and speaker is None and (callable(camera) or camera is None):
            body.senses = own.Own(self, None, None) if body.face else None
            return None
        hears, speaks = (functools.partial(self._given, one) if callable(one) else one for one in (microphone, speaker))
        if senses:
            from .senses import Senses

            if speaks is not None and callable(speaks):
                from .voice import for_a_function

                speaks = for_a_function(speaks)
            sees = functools.partial(self._looks_with, camera) if callable(camera) else camera
            body.senses = Senses(self, sees, hears, speaks, interrupt=self._interrupt)
            return None
        body.senses = own.Own(self, hears, speaks, self._interrupt)
        if body.senses.talks:
            body._log('people talk with it when its button is pressed. By its name, too: pip install "chrysty[senses]>=1"')
        return None

    def _keys(self):
        """Enter, in its terminal, is its button."""
        body = self.device
        while not body.connected.wait(0.25):
            if body.over.is_set():
                return
        if terminal.somebody():
            body._log("press Enter, and talk with it")
            terminal.presses(self.talk, lambda: not body.over.wait(0.05))

    # ── Inside ───────────────────────────────────────────────────────────────────────────────────────────────────

    def _look(self):
        """Asks each reading's function in its turn: while connected, and always when it has rules to follow or can talk
        by itself (then somebody may ask how full its battery is)."""
        body = self.device
        while not body.over.is_set():
            if not (body.rules or (body.senses and body.senses.alone)) and not body.connected.wait(0.25):
                continue
            for look in list(self._looks.values()):
                if time.monotonic() >= look.at:
                    look.at = time.monotonic() + look.every
                    try:
                        self.now(look.name, self._call(look.fn))
                        look.trouble = ""
                    except Exception as error:  # your own code: said once, and it is asked again
                        trouble = f"{type(error).__name__}: {error}"
                        if trouble != look.trouble:
                            look.trouble = trouble
                            body._log(f"reads \"{look.name}\": {trouble}")
            body.follow()
            next_one = min([look.at for look in self._looks.values()], default=math.inf)
            body.over.wait(max(0.02, min(0.25, next_one - time.monotonic())))

    def _call(self, fn, args=(), named=None, wait=True):
        """Your function, plain or async."""
        value = fn(*args, **(named or {}))
        if not inspect.isawaitable(value):
            return value
        import asyncio

        async def finish():
            return await value

        try:
            here = asyncio.get_running_loop()
        except RuntimeError:
            here = None
        if here is not None:  # called from the loop's own thread: it can't wait for itself
            here.create_task(finish())
            return None
        with self._loop_lock:
            if self._loop is None:
                self._loop = asyncio.new_event_loop()
                threading.Thread(target=self._loop.run_forever, name="chrysty-async", daemon=True).start()
        later = asyncio.run_coroutine_threadsafe(finish(), self._loop)
        return later.result() if wait else None


class _Look:
    __slots__ = ("name", "fn", "every", "at", "trouble")

    def __init__(self, name, fn, every):
        self.name, self.fn, self.every, self.at, self.trouble = name, fn, every, 0.0, ""


class _Body(Device):
    """The product's end of the line: where its key comes from, and the name it has in the Studio."""

    _tells_claimed = True

    def __init__(self, about, log, program):
        self.program = _program(program)
        super().__init__(name="Product", about=str(about), key_file=key_file(self.program), log=log, line=ONLINE)
        self.named = False
        self.studio = STUDIO
        self._longest_wait = 5  # a Studio that was closed is found again soon after it opens
        self._lost = 0
        self._ask_again = False
        self._said = ""
        self.asks = False
        self._typed = None
        self.rules = []
        self.senses = self.face = None
        self.on_rules = None  # who else hears what the line says about it: which parts hang on its pins (pins.py)

    @property
    def started(self):
        return bool(self._threads)

    @property
    def over(self):
        return self._closed

    def aim(self, code, line, studio):
        self.code = code or os.environ.get("CHRYSTY_CODE") or None
        self.line = self._first_line = (line or os.environ.get("CHRYSTY_LINE") or ONLINE).rstrip("/")
        self.studio = (studio or os.environ.get("CHRYSTY_STUDIO") or STUDIO).rstrip("/")

    def _key(self):
        """The key kept for this program; else one for the code it was given; else one from the Studio on this computer, or
        for the code that somebody types."""
        kept, wait = _kept(self.key_file), 0.5
        # Another code connects it anew. One that somebody bought stays theirs, whatever an update of its program says.
        before = kept if kept and self.code and not kept.get("claim") and kept.get("code") != _mark(self.code) else None
        if before:
            kept = None
        if kept and not self.rules:  # it follows its rules from its first second, also when no line can be reached
            try:
                self._by_itself(json.loads(_read_text(rules_file(self.key_file)) or "{}"))
            except ValueError:
                pass  # a file that was cut: the line gives them again
        while kept is None and not self._closed.is_set():
            try:
                given = self.code or self._typed
                line, code = (self._first_line, given) if given else ask_studio(self.studio, self.program, self.about)
                answer = ask_key(line, code, self.name, self.about, self.lib, studio=True)
                kept = {"line": line, "key": answer["key"]}
                if answer.get("unit") and answer.get("claim"):
                    kept["claim"] = answer["claim"]
                elif given:
                    kept["code"] = _mark(given)
                self._typed = None
                if before:
                    self._forget_rules()
                _keep(self.key_file, json.dumps(kept))
            except (PairError, OSError, ValueError, KeyError) as error:
                if isinstance(error, PairError):
                    if self.code:
                        raise  # a wrong code never works
                    self._log(f"{error}.")  # one that was typed is typed again
                if self.asks and isinstance(error, (PairError, _NoStudio)):
                    self._typed = terminal.ask(f"chrysty: Type {ITS_CODE}:", self._still)
                    self.asks = self._typed is not None
                    if self.asks:
                        continue
                self._unreached(error, wait)
                self._offline(wait * random.uniform(0.8, 1.2))
                wait = min(wait * 2, self._longest_wait)
        if kept:
            newer = kept.get("next")
            self.line, self.claim, self._using_next, self._key_now = kept["line"], kept.get("claim"), bool(newer), newer or kept["key"]
        return self._key_now

    def _still(self):
        self._offline(0.05)
        return not self._closed.is_set()

    def _keep_next(self, key):
        _keep(self.key_file, json.dumps({**(_kept(self.key_file) or {}), "line": self.line, "key": self._key_now, "next": key}))

    def _next_is_key(self):
        kept = _kept(self.key_file) or {"line": self.line}
        kept.pop("next", None)
        _keep(self.key_file, json.dumps({**kept, "key": self._key_now}))

    def _forget_next(self):
        kept = _kept(self.key_file)
        if kept and kept.pop("next", None):
            _keep(self.key_file, json.dumps(kept))

    def reset(self):
        kept = _kept(self.key_file)
        if not kept:
            raise LineRefused("it isn't connected yet", "bad_key")
        if kept.get("next"):  # the line may have taken its new key already, and then the old one opens nothing
            try:
                return _reset_with(kept["line"], kept["next"], 10)
            except (LineRefused, ConnectionError):
                pass
        return _reset_with(kept["line"], kept["key"], 10)

    def _by_itself(self, message):
        """What it does with nobody asking: its rules, and what its senses notice."""
        self.rules = rules_from(message, self.rules)
        if self.face and message.get("look"):
            self.face.look(message["look"])
        if self.senses:
            self.senses.heard_from_line(message)
        if self.on_rules:
            self.on_rules(message)

    def _forget_rules(self):
        self._by_itself({})
        try:
            os.remove(rules_file(self.key_file))
        except OSError:
            pass

    def _answered(self, status, wait):
        self._unreached(ConnectionError(MANY if status == 429 else f"the line answered {status}"), wait)

    def _unreached(self, error, wait):
        why = f"{error}." if type(error) is ConnectionError else str(error) if isinstance(error, _NoStudio) else f"Nobody answers at {self.line} ({error})."
        if why != self._said:  # said once, until something changes
            self._said = why
            self._log(f"{why} Trying again…")

    def _fail(self, error):
        why = getattr(error, "why", "")
        if why in ("bad_key", "removed"):
            self._forget_rules()
        # The key opens nothing any more (its product was deleted, or this Studio is a new one): the Studio on this
        # computer gives another one. With a code of your own: it says so, and stops.
        if why == "bad_key" and not self.code:
            try:
                os.remove(self.key_file)
            except OSError:
                pass
            self._ask_again = True
            self._log("this program is new here, connecting it again…")
            return
        super()._fail(LineRefused(_OVER[why], why) if why in _OVER else error)

    def _line_loop(self):
        while True:
            self._ask_again = False
            super()._line_loop()
            if not self._ask_again:
                return
            self._lost += 1
            self._offline(min(self._longest_wait, 0.25 * 2 ** min(self._lost, 5)))

    def _from_line(self, ws, message):
        if message.get("t") in ("welcome", "name") and message.get("name"):
            self.name, self.named = str(message["name"]), True
            self._said = ""
        if message.get("t") == "welcome":
            self._lost = 0
        if message.get("t") == "unclaimed":
            self._forget_rules()  # what the last one made it do by itself is theirs
        if message.get("t") == "rules":
            self._by_itself(message)
            try:
                _keep(rules_file(self.key_file), json.dumps(message))
            except OSError as error:
                self._log(f"its rules can't be kept: {error}")
        super()._from_line(ws, message)

    def follow(self, told=""):
        """What it does by itself. A rule runs when its conditions turn true, once, and again after they were false; or,
        while they are true, each time your code tells what it waits for (`told`)."""
        for rule in self.rules:
            if told or rule.tells:
                if told and told == rule.tells and rule.holds(self._readings):
                    self._carry(rule)
            else:
                rule.met = rule.holds(self._readings) and (rule.met or self._carry(rule))

    def _carry(self, rule):
        """Does what a rule says, in its turn, as if someone had asked. False: not now, it is looked at again in a moment."""
        command = self._commands.get(rule.can)
        # Not in this program; or something a person must say yes to, each time: never by itself.
        if command is None or command.risky:
            return True
        # What moves needs the line: without it, nobody could stop it.
        if command.moves and not self.connected.is_set():
            return False
        # A value that goes up and down around its limit starts it not so often. What your code tells (a button that is
        # pressed) starts it each time, only never while its last time isn't over.
        if rule.tells:
            with self._wake:
                now = [*self._queue, *([self._running] if self._running else [])]
            if any(one.get("rule") and one["id"] == rule.id for one in now):
                return False
        if time.monotonic() - rule.ran_at < (REST_TOLD if rule.tells else REST):
            return False
        rule.ran_at = time.monotonic()
        self._log(f"by itself: {rule.id}")
        with self._wake:
            self._queue.append({"id": rule.id, "rule": True, "name": rule.can, "args": rule.args, "by": None, "seconds": command.limit or SECONDS})
            self._wake.notify_all()
        return True

    def _do_itself(self, name, args):
        """One of its functions, in its turn, for this program itself (alone.py): what it gave, or why it didn't work."""
        ended, answer = threading.Event(), {}
        seconds = self._commands[name].limit or SECONDS
        with self._wake:
            self._queue.append({"id": f"own {time.monotonic()}", "done": lambda given: (answer.update(given), ended.set()), "name": name, "args": args, "by": None, "seconds": seconds})
            self._wake.notify_all()
        return answer if ended.wait(seconds + 2) else {"ok": False, "err": "it took too long"}

    def _past_limit(self, now):
        running = self._running
        answered = bool(running and running.get("answered"))
        super()._past_limit(now)
        if running and running.get("answered") and not answered:
            self._log(f"when {running['name']} needs longer than {running['seconds']} s: can(…, limit={running['seconds'] * 4})")


def _has_senses():
    """pip install "chrysty[senses]>=1": all of it is here."""
    return all(importlib.util.find_spec(one) for one in ("numpy", "cv2", "mediapipe", "sherpa_onnx", "sounddevice"))


class _NoStudio(ConnectionError):
    pass


def ask_studio(studio, program, about):
    """The Studio on this computer gives a code, for the product it has open: (line, code)."""
    body = json.dumps({"lib": LIB, "about": about, "program": program}).encode()
    request = urllib.request.Request(f"{studio}/api/connect", data=body, method="POST", headers={"Content-Type": "application/json"})
    try:
        with open_url(request, 5) as response:
            answer = json.loads(response.read().decode())
        return answer["line"], answer["code"]
    except urllib.error.HTTPError as error:
        raise ConnectionError(f"the Studio answered {error.code}") from None
    except (OSError, ValueError, KeyError):
        raise _NoStudio(f"It needs {ITS_CODE}: give it once, CHRYSTY_CODE=YOUR-CODE.") from None


def _program(given):
    """One program is one product: the same file started again is the same one. (A notebook: its folder.)"""
    path = os.path.abspath(getattr(sys.modules.get("__main__"), "__file__", None) or os.getcwd())
    return (path.lower() if os.name == "nt" else path) + (f"#{given}" if given else "")


def key_file(program):
    """In your own folder, never in the project, where a key could end up on GitHub."""
    return os.path.join(home(), "products", hashlib.sha256(program.encode()).hexdigest()[:20] + ".json")


def _mark(code):
    """What a code is known by, once it was used: never the code itself."""
    return hashlib.sha256(re.sub(r"[^A-Z0-9]", "", code.upper()).encode()).hexdigest()[:20]


def rules_file(key_path):
    """Next to its key."""
    return key_path[: -len(".json")] + ".rules.json"


def _kept(path):
    try:
        with open(path, encoding="utf-8") as handle:
            kept = json.load(handle)
        return kept if isinstance(kept["line"], str) and isinstance(kept["key"], str) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _options(hint):
    """The values of Literal["kitchen", "bedroom"], also when it is Optional."""
    for part in (hint, *typing.get_args(hint)):
        if typing.get_origin(part) is typing.Literal:
            return [one for one in typing.get_args(part) if one is not None]
    return []


def _option(arg, options, value):
    """The one that is meant: "Hot water" is "hot_water". Your function never gets another one."""
    def bare(one):  # never "-30" for "30"
        return re.sub(r"[\s_]+|(?<=[^\W\d_])-(?=[^\W\d_])", "_", one.strip().lower())

    exact = [one for one in options if one == value or str(one) == str(value)]
    near = exact or [one for one in options if isinstance(one, str) and bare(one) == bare(str(value))]
    if exact or len(near) == 1:
        return near[0]
    raise ValueError(f"{arg}: one of {', '.join(map(str, options))}")


def _plain(name, what):
    """A Python name as Chrysty writes them: goToRoom is go_to_room."""
    plain = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower().strip("_")
    if not p.is_command_name(plain):
        raise ValueError(f"{what}: {name!r} can't be its name. Small letters, digits and _: {what}(…, name=\"drive\")")
    return plain


def _words(fn, name):
    """What a function says about itself, else its name."""
    said = (inspect.getdoc(fn) or "").split("\n\n")[0]
    return " ".join(said.split()) or name.replace("_", " ").capitalize()


def _value(value):
    """What the line takes: a number, True or False, a short text, or None."""
    if getattr(value, "ndim", None) == 0 and callable(getattr(value, "item", None)):  # a number from numpy
        value = value.item()
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value if math.isfinite(value) else None
    return str(value)[: p.READING_STRING]
