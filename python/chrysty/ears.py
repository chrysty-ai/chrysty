"""What your product's microphone hears, as numbers and words: a baby, a smoke alarm, "hey Coach" (signals.json has them
all). Measured on the product itself: no sound leaves it for this."""

import collections
import csv
import os
import queue
import re
import sys
import tempfile
import threading
import time
import unicodedata
import wave

from . import own
from .models import model, plain

RATE = 16000
PIECE = RATE // 10        # a tenth of a second
WINDOW, STEP = 2.0, 0.5   # sounds: the last two seconds, looked at every half second
QUIET = 0.004             # what is softer is silence: nothing to name in it
SAID = 1.0                # seconds a word counts as "just said"


class Microphone:
    """Pieces of a tenth of a second, as numbers from -1 to 1. `source`: True for the computer's own microphone, a name or a
    number of another one, a WAV file (heard at its own pace), or your own function: fn(samples) returns that many
    samples, 16 bits, 16,000 a second."""

    def __init__(self, source=True):
        self.source, self.file = source, isinstance(source, (str, os.PathLike)) and str(source).lower().endswith(".wav")
        self._stream = self._pieces = self._sound = self._program = None
        self._at = 0

    def open(self):
        import numpy

        if callable(self.source):
            return self
        if self.file:
            with wave.open(os.fspath(self.source)) as file:
                sound = numpy.frombuffer(file.readframes(file.getnframes()), numpy.int16).reshape(-1, file.getnchannels())[:, 0]
                self._sound = at_rate(sound.astype(numpy.float32) / 32768, file.getframerate(), RATE)
            return self
        sounddevice = own.sound_card()
        if not sounddevice:
            self._program = own.Microphone(self.source)
            self._program.open(help=own.NEEDS)
            return self
        device = own.sound_device(sounddevice, self.source, "input")
        self._pieces = queue.Queue(maxsize=50)
        rate = RATE
        try:
            sounddevice.check_input_settings(device=device, channels=1, samplerate=RATE, dtype="int16")
        except Exception:  # it has a rate of its own
            rate = int(sounddevice.query_devices(device, "input")["default_samplerate"])

        def heard(data, frames, when, status):
            piece = numpy.frombuffer(bytes(data), numpy.int16).astype(numpy.float32) / 32768
            try:
                self._pieces.put_nowait((time.monotonic(), at_rate(piece, rate, RATE)))
            except queue.Full:  # nobody listens any more, or the board is too slow: the newest counts
                pass

        # On Linux a card keeps 0.1 s by itself, and a board that is busy for a moment loses words. Measured with work to do:
        # with 0.1 s up to a third of the sound was gone, with 0.3 s none. It comes no later.
        keeps = 0.3 if sys.platform.startswith("linux") else None
        self._stream = sounddevice.RawInputStream(device=device, samplerate=rate, channels=1, dtype="int16", blocksize=rate // 10, latency=keeps, callback=heard)
        self._stream.start()
        return self

    def read(self):
        """(seconds, piece), or None when there is none."""
        import numpy

        if callable(self.source):
            data = self.source(PIECE)
            return None if data is None else (time.monotonic(), numpy.frombuffer(bytes(data), numpy.int16).astype(numpy.float32) / 32768)
        if self.file:
            piece = self._sound[self._at:self._at + PIECE]
            self._at += PIECE
            return (self._at / RATE, piece) if len(piece) == PIECE else None
        if self._program:
            data = self._program.read(PIECE)
            return (time.monotonic(), numbers(data)) if len(data) == 2 * PIECE else None
        try:
            return self._pieces.get(timeout=3)
        except queue.Empty:
            return None

    def close(self):
        if self._stream:
            self._stream.close()  # not stop(): that one waits for ever for a microphone that gives nothing
        if self._program:
            self._program.close()
        self._stream = self._program = None


def samples(piece):
    """Numbers from -1 to 1 as 16-bit samples."""
    import numpy

    return (numpy.clip(piece, -1, 1) * 32767).astype("<i2").tobytes()


def numbers(samples):
    import numpy

    return numpy.frombuffer(samples, "<i2").astype(numpy.float32) / 32768


def at_rate(sound, now, wanted):
    """The same sound at another number of samples a second."""
    import numpy

    if now == wanted or not len(sound):
        return sound
    if now % wanted == 0:  # 48,000 to 16,000: three by three
        many = now // wanted
        return sound[: len(sound) // many * many].reshape(-1, many).mean(1)
    count = int(len(sound) * wanted / now)
    return numpy.interp(numpy.arange(count) * now / wanted, numpy.arange(len(sound)), sound).astype(numpy.float32)


# ── What listens ─────────────────────────────────────────────────────────────────────────────────────────────────


class Words:
    """Any words: a name, "help", "lights off". They are read as letters, so no word has to be learnt first."""

    def __init__(self, words):
        import sentencepiece
        import sherpa_onnx

        here = model("word")
        at = lambda start: os.path.join(here, next(file for file in sorted(os.listdir(here)) if file.startswith(start) and file.endswith(".int8.onnx")))
        pieces = sentencepiece.SentencePieceProcessor(model_file=os.path.join(here, "bpe.model"))
        self._words = {}
        lines = []
        for i, word in enumerate(sorted(words)):
            letters = written(word)
            if letters:
                self._words[f"w{i}"] = word
                # Measured: seven names, eight voices, four ways to say each. 1 and 0.1 hear 212 of 224, 1.5 and 0.2 only 190,
                # and they mistake fewer other words for one ("approach" for "Coach").
                lines.append(f"{' '.join(pieces.encode(letters, out_type=str))} :1.0 #0.1 @w{i}")
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as file:
            file.write("\n".join(lines))
        try:
            self._spotter = sherpa_onnx.KeywordSpotter(
                tokens=os.path.join(here, "tokens.txt"), encoder=at("encoder"), decoder=at("decoder"), joiner=at("joiner"),
                keywords_file=file.name, num_threads=1) if lines else None
        finally:
            os.remove(file.name)
        self._stream, self._left = None, 0
        self._speech, self._before = Speech(0.3, least=0.05, sure=0.3), collections.deque(maxlen=6)

    def hear(self, piece):
        """The words that were just said."""
        said = []
        if not self._spotter:
            return said
        # The listener begins afresh by itself after 1.5 seconds of quiet, and doesn't hear a word that begins just then
        # (measured: "Coach" at 11 moments of 60). So it gets only what is spoken: from a moment before, to a moment after.
        given = [piece]
        if self._speech.hear(piece):
            if not self._left:
                self._stream, given = self._spotter.create_stream(), [*self._before, piece]
            self._left = 8
        else:
            self._left = max(0, self._left - 1)
        while self._speech.said() is not None:
            pass
        self._before.append(piece)
        if not self._left:
            return said
        for one in given:
            self._stream.accept_waveform(RATE, one)
        while self._spotter.is_ready(self._stream):
            self._spotter.decode_stream(self._stream)
            found = self._spotter.get_result(self._stream)
            if found:
                said.append(self._words[found])
                self._spotter.reset_stream(self._stream)
        return said


def written(word):
    """As the listener reads: capital letters of the English alphabet."""
    plain_letters = unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^A-Za-z' ]+", " ", plain_letters).upper().split())


class Sounds:
    """What a sound is, among 527 kinds."""

    def __init__(self):
        import sherpa_onnx

        here = model("sound")
        with open(os.path.join(here, "class_labels_indices.csv"), encoding="utf-8") as file:
            many = sum(1 for _ in csv.reader(file)) - 1
        self._tagger = sherpa_onnx.AudioTagging(sherpa_onnx.AudioTaggingConfig(
            sherpa_onnx.AudioTaggingModelConfig(ced=os.path.join(here, "model.int8.onnx"), num_threads=1),
            labels=os.path.join(here, "class_labels_indices.csv"), top_k=min(40, many)))

    def hear(self, sound):
        stream = self._tagger.create_stream()
        stream.accept_waveform(RATE, sound)
        return {event.name: event.prob for event in self._tagger.compute(stream)}


class Speech:
    """Whether someone speaks now, and each thing they say as one piece of sound. `least`: how short that may be, in
    seconds; `sure`: from 0 to 1, how much like a voice it must sound."""

    def __init__(self, silence=0.5, least=0.2, sure=0.5):
        import sherpa_onnx

        self._vad = sherpa_onnx.VoiceActivityDetector(sherpa_onnx.VadModelConfig(
            sherpa_onnx.SileroVadModelConfig(model=model("speech"), threshold=sure, min_silence_duration=silence, min_speech_duration=least, max_speech_duration=25)), buffer_size_in_seconds=40)
        self._rest = None

    def hear(self, piece):
        import numpy

        self._rest = piece if self._rest is None or not len(self._rest) else numpy.concatenate([self._rest, piece])
        while len(self._rest) >= 512:
            self._vad.accept_waveform(self._rest[:512])
            self._rest = self._rest[512:]
        return self._vad.is_speech_detected()

    def said(self):
        """What someone has just finished saying, or None."""
        import numpy

        if self._vad.empty():
            return None
        sound = numpy.array(self._vad.front.samples, dtype=numpy.float32)
        self._vad.pop()
        return sound


# ── The ears ─────────────────────────────────────────────────────────────────────────────────────────────────────


class Ears:
    """Listens for what is wanted, and nothing else: with nothing to notice and no talk, the microphone is off.
    `heard(kind, signals, seconds)`: hears each result. A talk takes the same microphone (`talk`: a function that gets every
    piece). `hush(seconds)`: its own voice is on: what it hears now is itself."""

    def __init__(self, source, heard, log):
        self.source, self._heard, self._log = source, heard, log
        self._wanted, self._words = frozenset(), frozenset()
        self._change, self._over, self._thread = threading.Condition(), False, None
        self._talk, self._hushed, self._ready = None, 0.0, None
        self._last = collections.deque(maxlen=round(WINDOW * RATE / PIECE))
        self.spent = {}  # milliseconds for each second it hears

    def want(self, kinds, words=(), ready=None):
        """`ready`: called once, when it really hears these words. What listens takes some seconds to be there."""
        with self._change:
            self._wanted, self._words, self._ready = frozenset(kinds), frozenset(words), ready or self._ready
            self._begin()

    def talk(self, hears):
        """Every piece goes to this function too, until talk(None)."""
        with self._change:
            self._talk = hears
            self._begin()

    def just_heard(self, seconds):
        """The last pieces it heard."""
        return list(self._last)[-round(seconds * RATE / PIECE):]

    def hush(self, seconds):
        self._hushed = max(self._hushed, time.monotonic() + seconds)

    def close(self):
        with self._change:
            self._over = True
            self._change.notify_all()
        if self._thread:
            self._thread.join(timeout=3)

    def _begin(self):
        self._change.notify_all()
        if (self._wanted or self._talk) and self._thread is None:
            self._thread = threading.Thread(target=self._run, name="chrysty-ears", daemon=True)
            self._thread.start()

    def _run(self):
        microphone, trouble = None, ""
        words = words_for = sounds = speech = None
        last, due, said, pace = self._last, 0.0, {}, None
        while True:
            with self._change:
                if not (self._wanted or self._talk or self._over) and microphone:
                    microphone.close()
                    microphone = None
                self._change.wait_for(lambda: self._wanted or self._talk or self._over)
                wanted, spell, talk = self._wanted, self._words, self._talk
            if self._over:
                if microphone:
                    microphone.close()
                return
            try:
                if "word" in wanted and spell and spell != words_for:
                    words, words_for = Words(spell), spell
                sounds = sounds or (Sounds() if "sound" in wanted else None)
                speech = speech or (Speech() if "speaking" in wanted else None)
                microphone = microphone or Microphone(self.source).open()
                if words_for == spell:
                    with self._change:
                        ready, self._ready = (self._ready, None) if spell == self._words else (None, self._ready)
                    if ready:
                        ready()
                got = microphone.read()
                if got is None:
                    if microphone.file:
                        self._log("the recording is over")
                        self.want(())
                        self.talk(None)
                        continue
                    raise ValueError("the microphone gives no sound")
                at, piece = got
                if talk:
                    if microphone.file:  # a recording is heard as if it were said now
                        pace = pace or (time.monotonic(), at)
                        time.sleep(max(0.0, at - pace[1] - (time.monotonic() - pace[0])))
                    talk(piece)
                else:
                    pace = None
                if time.monotonic() < self._hushed:
                    last.clear()
                    continue
                last.append(piece)
                if "word" in wanted and spell and words:
                    began = time.perf_counter()
                    for word in words.hear(piece):
                        said[word] = at
                        self._heard("word", {word: True}, at)
                    self._took("word", began, 0.1)
                    over = [word for word, when in said.items() if at - when > SAID]
                    if over:
                        for word in over:
                            del said[word]
                        self._heard("word", {word: False for word in over}, at)
                if "speaking" in wanted:
                    began = time.perf_counter()
                    self._heard("speaking", {"speaking": speech.hear(piece)}, at)
                    speech.said()
                    self._took("speaking", began, 0.1)
                if "sound" in wanted and at >= due and len(last) >= 5:
                    due = at + STEP * 0.95
                    began = time.perf_counter()
                    self._heard("sound", self._named(sounds, last), at)
                    self._took("sound", began, STEP)
                trouble = ""
            except Exception as error:  # a microphone unplugged, a model that isn't there yet: said once, and tried again
                if str(error) != trouble:
                    trouble = str(error)
                    self._log(f"its ears: {plain(error)}")
                if microphone:
                    microphone.close()
                    microphone = None
                with self._change:
                    self._change.wait_for(lambda: self._over, 3)

    def _named(self, sounds, last):
        import numpy

        sound = numpy.concatenate(last)
        loud = float(numpy.sqrt(numpy.mean(sound[-round(STEP * RATE):] ** 2)))
        out = {"loudness": max(0.0, min(100.0, 100 + 20 * float(numpy.log10(max(loud, 1e-5))) * 1.25))}
        if float(numpy.sqrt(numpy.mean(sound ** 2))) >= QUIET:
            out.update(sounds.hear(sound))
        return out

    def _took(self, kind, began, seconds):
        took = (time.perf_counter() - began) * 1000 / seconds
        self.spent[kind] = self.spent.get(kind, took) * 0.95 + took * 0.05
