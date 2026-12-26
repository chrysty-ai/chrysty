"""Your product's loudspeaker, and a voice of its own that needs no internet: "Eight. Nine. Ten!"."""

import collections
import contextlib
import math
import os
import subprocess
import sys
import threading
import time
import wave

from . import own
from .models import model, plain
from .senses import signals

RATE = 24000                  # samples a second
BLOCK = RATE // 25            # 40 milliseconds
KEPT = 200                    # sentences it has ready


def chime(up=True):
    """Two soft notes: rising, it listens; falling, it no longer does."""
    import numpy

    at = numpy.arange(round(RATE * 0.11)) / RATE
    notes = [numpy.sin(2 * numpy.pi * tone * at) * numpy.minimum(1, at / 0.01) * numpy.exp(-at * 22) for tone in ((660, 880) if up else (880, 587))]
    return (numpy.concatenate(notes) * 0.22).astype(numpy.float32)


class AtAnotherRate:
    """The same sound with another number of samples a second, piece by piece, and nothing that hisses."""

    def __init__(self, now, wanted):
        import numpy

        some = math.gcd(now, wanted)
        self._step, self._places = now // some, wanted // some
        keep = 0.92 * min(1.0, wanted / now)
        half = math.ceil(8 / keep)
        at = numpy.arange(2 * half) - half + 1
        waves = [at - place / self._places for place in range(self._places)]
        waves = [numpy.sinc(keep * x) * (0.5 + 0.5 * numpy.cos(numpy.pi * x / (half + 1))) for x in waves]
        self._waves = numpy.array([one / one.sum() for one in waves], numpy.float32)
        self._kept, self._next = numpy.zeros(half - 1, numpy.float32), 0

    def __call__(self, sound):
        import numpy

        sound, wide = numpy.concatenate([self._kept, sound]), self._waves.shape[1]
        count = max(0, ((len(sound) - wide + 1) * self._places - 1 - self._next) // self._step + 1)
        at = self._next + numpy.arange(count + 1) * self._step
        gone = min(int(at[-1]) // self._places, len(sound))
        self._kept, self._next = sound[gone:], int(at[-1]) - gone * self._places
        if not count:
            return numpy.zeros(0, numpy.float32)
        return (numpy.lib.stride_tricks.sliding_window_view(sound, wide)[at[:-1] // self._places] * self._waves[at[:-1] % self._places]).sum(1)


def for_a_function(play):
    """Your own function that plays: play(sound), 16 bits, 16,000 samples a second."""
    slower = AtAnotherRate(RATE, 16000)

    def sink(samples, rate):
        from .ears import numbers
        from .ears import samples as bytes_of

        return play(bytes_of(slower(numbers(samples))))

    return sink


class Loudspeaker:
    """Plays pieces of voice one after the other, and tells how far it is. `sink`: True for the computer's own
    loudspeaker, a name or a number of another one, a WAV file that keeps what it says, or your own function:
    play(samples, rate), 16-bit samples.

    `told(id, seconds, part)`: what is heard now, five times a second; `part` is None until its end is known.
    `played(samples)`: every block it plays, for what takes the echo out of the microphone."""

    def __init__(self, sink=True, log=print):
        self._file = wave.open(os.fspath(sink), "wb") if isinstance(sink, (str, os.PathLike)) and str(sink).lower().endswith(".wav") else None
        if self._file:
            self._file.setnchannels(1)
            self._file.setsampwidth(2)
            self._file.setframerate(RATE)
        self.sink, self.log = (lambda samples, rate: self._file.writeframes(samples)) if self._file else sink, log
        self.told = self.played = self.loud = None
        self._pieces, self._news = [], threading.Condition()
        self._held = self._over = False
        self._soon = self._thread = None
        self._own = 0

    def add(self, name, sound):
        """More of the piece called `name`: numbers from -1 to 1, 24,000 a second."""
        with self._news:
            self._of(name).sounds.append(sound)
            self._go()

    def end(self, name):
        """All of that piece is here."""
        with self._news:
            self._of(name).ended = True
            self._go()

    def soon(self, name):
        """This one is news: it comes right after the piece that is heard now."""
        self._soon = name

    def say(self, sound):
        """A whole sentence, between two others."""
        with self._news:
            self._own += 1
            name = f"own-{self._own}"
            self._soon = name
            piece = self._of(name)
            piece.sounds.append(sound)
            piece.ended = True
            self._go()
        return len(sound) / RATE

    def hold(self, on=True):
        with self._news:
            self._held = on
            self._news.notify_all()

    def cut(self):
        """Everything it was still going to say is gone; its own short words stay."""
        with self._news:
            self._tell()
            self._pieces = [piece for piece in self._pieces if str(piece.name).startswith("own-") and not piece.at]
            self._held = False
            self._news.notify_all()

    @property
    def busy(self):
        with self._news:
            return bool(self._pieces) and not self._held

    def wait(self, timeout=None):
        """Until nothing is left to say."""
        with self._news:
            return self._news.wait_for(lambda: not self._pieces or self._over, timeout)

    def close(self):
        with self._news:
            self._over = True
            self._news.notify_all()
        if self._thread:
            self._thread.join(timeout=2)
        if self._file:
            self._file.close()

    def _of(self, name):
        for piece in self._pieces:
            if piece.name == name:
                return piece
        piece = _Piece(name)
        if name == self._soon:
            self._pieces.insert(1 if self._pieces and self._pieces[0].at else 0, piece)
        else:
            self._pieces.append(piece)
        return piece

    def _go(self):
        self._news.notify_all()
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="chrysty-loudspeaker", daemon=True)
            self._thread.start()

    def _tell(self):
        if self.told and self._pieces and self._pieces[0].begun:
            piece = self._pieces[0]
            long = sum(map(len, piece.sounds)) + piece.gone
            self.told(piece.name, piece.at / RATE, min(0.999, piece.at / long) if piece.ended and long else None)

    def _run(self):
        import numpy

        out, volume, since, due, trouble, again = None, 1.0, 0, 0.0, "", 0.0
        while True:
            with self._news:
                if not self._pieces and not self._over:
                    if not self._news.wait_for(lambda: self._pieces or self._over, 1.5) and out:
                        out.close()  # a sound card that has nothing to play is let go
                        out = None
                    self._news.wait_for(lambda: self._pieces or self._over)
                if self._over:
                    break
                # It fades in and out of a pause in one block: a sound cut at once makes a click.
                wanted = 0.0 if self._held else 1.0
                if volume == 0.0 == wanted:
                    self._news.wait(0.2)
                    continue
                block = numpy.zeros(BLOCK, numpy.float32)
                filled = 0
                while filled < BLOCK and self._pieces:
                    piece = self._pieces[0]
                    if not piece.begun and (piece.sounds or piece.ended):
                        piece.begun = True
                        if self.told:
                            self.told(piece.name, 0.0, 0.0)
                    got = piece.take(BLOCK - filled)
                    if got is None:  # its next sound is on its way
                        if not piece.ended:
                            break
                        if self.told:
                            self.told(piece.name, piece.at / RATE, 1.0)
                        self._pieces.pop(0)
                        self._news.notify_all()
                        continue
                    block[filled:filled + len(got)] = got
                    filled += len(got)
                since += 1
                if since >= 5:
                    since = 0
                    self._tell()
            if volume != wanted:
                block *= numpy.linspace(volume, wanted, BLOCK, dtype=numpy.float32)
                volume = wanted
            sound = (numpy.clip(block, -1, 1) * 32767).astype("<i2").tobytes()
            if self.played:
                self.played(sound)
            if self.loud:
                self.loud(float(numpy.abs(block[::8]).mean()))
            try:
                if callable(self.sink):
                    self.sink(sound, RATE)
                    trouble = ""
                elif time.monotonic() >= again:
                    out = out or self._open()
                    out.write(sound)
                    trouble = ""
                    continue
            except Exception as error:  # a loudspeaker unplugged: said once, and tried again each second
                if str(error) != trouble:
                    trouble = str(error)
                    self.log(f"its loudspeaker: {plain(error)}")
                if out:
                    with contextlib.suppress(Exception):
                        out.close()
                out, again = None, time.monotonic() + 1
            # As long as it would be heard, with no loudspeaker too: a talk goes on.
            due = max(due, time.monotonic() - BLOCK / RATE) + BLOCK / RATE
            time.sleep(max(0.0, due - time.monotonic()))
        if out:
            out.close()

    def _open(self):
        sounddevice = own.sound_card()
        if not sounddevice:
            return _Program("" if self.sink is True else str(self.sink))
        device, rate = own.sound_device(sounddevice, self.sink, "output"), RATE
        try:
            sounddevice.check_output_settings(device=device, channels=1, samplerate=RATE, dtype="int16")
        except Exception:  # it has a rate of its own
            rate = int(sounddevice.query_devices(device, "output")["default_samplerate"])
        # On Linux "low" is 21 to 40 ms. Measured: with it, speech broke off up to nine times in four seconds, with 0.1 s never.
        keeps = 0.1 if sys.platform.startswith("linux") else "low"
        out = sounddevice.RawOutputStream(device=device, samplerate=rate, channels=1, dtype="int16", blocksize=BLOCK * rate // RATE, latency=keeps)
        out.start()
        return out if rate == RATE else _ItsRate(out, rate)


class _ItsRate:
    """A sound card that only takes a rate of its own, as many on a USB plug do."""

    def __init__(self, out, rate):
        self._out, self._made = out, AtAnotherRate(RATE, rate)

    def write(self, sound):
        from .ears import numbers, samples

        self._out.write(samples(self._made(numbers(sound))))

    def close(self):
        self._out.close()


class _Program:
    """The loudspeaker of a computer whose sound library isn't there: the program that plays gets each block just before its
    time."""

    def __init__(self, name):
        self._plays, self._until = own._started(own.players(name, rate=RATE), own.NEEDS, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL), 0.0

    def write(self, sound):
        self._plays.stdin.write(sound)
        self._plays.stdin.flush()
        now = time.monotonic()
        self._until = max(self._until, now) + len(sound) / 2 / RATE
        time.sleep(max(0.0, self._until - now - 0.08))

    def close(self):
        self._plays.kill()


class _Piece:
    __slots__ = ("name", "sounds", "ended", "begun", "at", "gone")

    def __init__(self, name):
        self.name, self.sounds, self.ended, self.begun, self.at, self.gone = name, collections.deque(), False, False, 0, 0

    def take(self, most):
        if not self.sounds:
            return None
        first = self.sounds[0]
        got = first[:most]
        if len(got) == len(first):
            self.sounds.popleft()
        else:
            self.sounds[0] = first[most:]
        self.at += len(got)
        self.gone += len(got)
        return got


class OwnVoice:
    """A voice in 31 languages, on the product itself. What it is going to say can be made ready before."""

    def __init__(self, voice=0):
        import sherpa_onnx

        here = model("speaks")
        at = lambda file: os.path.join(here, file)
        self._sherpa = sherpa_onnx
        self._tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
            supertonic=sherpa_onnx.OfflineTtsSupertonicModelConfig(
                duration_predictor=at("duration_predictor.int8.onnx"), text_encoder=at("text_encoder.int8.onnx"), vector_estimator=at("vector_estimator.int8.onnx"),
                vocoder=at("vocoder.int8.onnx"), tts_json=at("tts.json"), unicode_indexer=at("unicode_indexer.bin"), voice_style=at("voice.bin")),
            num_threads=max(1, min(4, (os.cpu_count() or 2) - 1)))))
        self.voice = voice % max(1, self._tts.num_speakers)
        self._ready, self._one = collections.OrderedDict(), threading.Lock()

    def sound(self, text, language="en"):
        """The sentence as sound, 24,000 numbers a second."""
        import numpy

        key = (text, language)
        with self._one:
            if key in self._ready:
                self._ready.move_to_end(key)
                return self._ready[key]
            how = self._sherpa.GenerationConfig()
            how.sid, how.num_steps, how.speed = self.voice, 5, 1.05
            how.extra = {"lang": language if language in signals()["voice"]["languages"] else "en"}
            made = self._tts.generate(text, how)
            sound = _resampled(numpy.array(made.samples, dtype=numpy.float32), made.sample_rate, RATE)
            loud = numpy.nonzero(numpy.abs(sound) > 0.01)[0]
            if len(loud):  # "eight" comes at once, without the breath before it
                sound = sound[max(0, loud[0] - RATE // 50):loud[-1] + RATE // 8]
            self._ready[key] = sound
            if len(self._ready) > KEPT:
                self._ready.popitem(last=False)
            return sound


def _resampled(sound, now, wanted):
    """A whole sentence at another rate, with nothing left of the notes the new one can't carry."""
    import numpy

    if now == wanted or not len(sound):
        return sound
    count = round(len(sound) * wanted / now)
    notes = numpy.fft.rfft(sound)[: count // 2 + 1]
    return (numpy.fft.irfft(notes, count) * (count / len(sound))).astype(numpy.float32)
