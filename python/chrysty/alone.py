"""Talking with no internet at all: the board itself hears, thinks and speaks.

    robot.senses(microphone=True, speaker=True, offline=True)

The board needs, once: Ollama (ollama.com), then `ollama pull qwen3:1.7b`. While there is internet, the Studio's models
talk: they are far better. Without it, this small AI answers in simple words. It may only use what can never go wrong with
nobody at the Stop button: the functions that need no yes and move nothing.
"""

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from .models import model

AI = "qwen3:1.7b"   # of those tried, the smallest one that uses the right function and gets its facts right (Apache 2.0)
KEPT = 12           # messages of this talk it still knows
ROOM = 2048         # pieces of words it has in mind at once, or two, three times as many
LANGUAGES = {"en": "English", "fr": "French", "de": "German", "es": "Spanish", "it": "Italian", "pt": "Portuguese", "nl": "Dutch", "pl": "Polish", "cs": "Czech", "sk": "Slovak", "sl": "Slovenian",
             "hr": "Croatian", "ro": "Romanian", "hu": "Hungarian", "bg": "Bulgarian", "el": "Greek", "da": "Danish", "sv": "Swedish", "fi": "Finnish", "et": "Estonian", "lv": "Latvian",
             "lt": "Lithuanian", "ru": "Russian", "uk": "Ukrainian", "tr": "Turkish", "ar": "Arabic", "hi": "Hindi", "ja": "Japanese", "ko": "Korean", "vi": "Vietnamese", "id": "Indonesian"}
STRONG = set("bg hr cs da nl en et fi fr de el hu it lv lt mt pl pt ro sk sl es sv ru uk".split())  # what NVIDIA's Parakeet hears
KINDS = {"text": "string", "number": "number", "bool": "boolean", "any": "string"}
TALK = "talk"


class Alone:
    """`robot.senses(offline=True)` makes it; `offline="qwen3:4b"` takes that AI of Ollama's."""

    def __init__(self, senses, wanted=True):
        self._senses, self._body = senses, senses._body
        self.at = (os.environ.get("OLLAMA_HOST") or "127.0.0.1:11434").rstrip("/")
        self.at = self.at if self.at.startswith("http") else f"http://{self.at}"
        self.ai = AI if wanted is True else str(wanted)
        self._ears, self._ears_for, self._room = None, None, ROOM
        self.said = []

    # ── Ready ────────────────────────────────────────────────────────────────────────────────────────────────────

    def ready(self):
        """'' when it can talk, else what is missing."""
        try:
            with urllib.request.urlopen(f"{self.at}/api/tags", timeout=3) as answer:
                here = [one["name"] for one in json.load(answer)["models"]]
        except (OSError, ValueError, KeyError):
            return f"Ollama isn't running on this board: ollama.com, then ollama pull {self.ai}"
        return "" if {self.ai, f"{self.ai}:latest"} & set(here) else f"its small AI isn't here: ollama pull {self.ai}"

    def warm(self):
        """Everything is in the memory before someone speaks: the first answer is as quick as the others."""
        why = self.ready()
        if why:
            return why
        # Room for its briefing and a talk, and no more: it is the board's memory.
        self._room = max(ROOM, (len(self._brief(self._functions()[0])) // 3 + 1200) // ROOM * ROOM + ROOM)
        for _ in self.answer("Hello"):
            pass
        self.said = []
        self._listener()
        self._senses._own_voice()
        return ""

    # ── It hears ─────────────────────────────────────────────────────────────────────────────────────────────────

    @property
    def language(self):
        return self._senses.language or "en"

    @property
    def hears_with(self):
        """The model for its language: a small one for English; for others NVIDIA's, where the board has room for it."""
        return "hears-english" if self.language == "en" else "hears-strong" if self.language in STRONG and memory() > 7e9 else "hears"

    def _listener(self):
        wanted = (self.hears_with, self.language)
        if self._ears_for != wanted:
            import sherpa_onnx

            here, one = model(wanted[0]), sherpa_onnx.OfflineRecognizer
            at = lambda file: os.path.join(here, file)  # noqa: E731
            threads = max(1, min(4, (os.cpu_count() or 2) - 1))
            if wanted[0] == "hears-english":
                self._ears = one.from_moonshine_v2(encoder=at("encoder_model.ort"), decoder=at("decoder_model_merged.ort"), tokens=at("tokens.txt"), num_threads=threads)
            elif wanted[0] == "hears-strong":
                self._ears = one.from_transducer(encoder=at("encoder.int8.onnx"), decoder=at("decoder.int8.onnx"), joiner=at("joiner.int8.onnx"), tokens=at("tokens.txt"), num_threads=threads, model_type="nemo_transducer")
            else:
                self._ears = one.from_whisper(encoder=at("base-encoder.int8.onnx"), decoder=at("base-decoder.int8.onnx"), tokens=at("base-tokens.txt"), language=self.language, num_threads=threads)
            self._ears_for = wanted
        return self._ears

    def hears(self, sound):
        """What was said, as text; '' when it was nothing."""
        ears = self._listener()
        stream = ears.create_stream()
        if self._ears_for[0] == "hears":  # it stops after 6 pieces of a word a second: too few for someone quick, or for Arabic
            stream.set_option("max_tokens_per_second", "30")
        stream.accept_waveform(16000, sound)
        ears.decode_stream(stream)
        text = stream.result.text.strip()
        return text if any(letter.isalnum() for letter in text) else ""

    # ── It thinks ────────────────────────────────────────────────────────────────────────────────────────────────
    # A small AI likes to say "I turn it blue" and to do nothing. So its answer has a fixed shape: first what it does,
    # one of its functions or nothing, then what it says.

    def _functions(self):
        """All it has, {name: (what it does, {argument: kind})}; and which of them are safe now. The rest it may want, too:
        the answer is no."""
        given = self._senses.itself.get("can")
        all_of_them, safe = {}, set()
        for one in list(self._body._commands.values()):
            if one.name in ("snap", "senses"):
                continue
            # The Studio read each function: only those it found safe, and that may go on when nobody can press Stop.
            if not one.moves and not one.risky and isinstance(given, list) and one.name in given:
                safe.add(one.name)
            all_of_them[one.name] = (one.about, dict(zip(one.args, one.kinds or ["any"] * len(one.args))))
        return all_of_them, safe

    def _reads(self):
        return {one.get("about") or name: f"{self._body._readings[name]}{one.get('unit') or ''}" for name, one in dict(self._body._declared_readings).items() if self._body._readings.get(name) is not None}

    def _brief(self, functions):
        """The same from one sentence to the next: the small AI reads it once, and after that only what is new."""
        itself = self._senses.itself
        wanted, reads = itself.get("language"), self._reads()
        listed = "\n".join(f"- {name}({', '.join(args)}): {about}" for name, (about, args) in functions.items())
        return "\n".join(filter(None, [
            f"You are {itself.get('name') or 'a robot'}: {self._body.about or 'a device'}. {itself.get('job') or ''}",
            f"You talk out loud with someone in the room, in {wanted or LANGUAGES.get(self.language, 'English')}, in one or two short sentences. {('You speak like this: ' + itself['manner'] + '.') if itself.get('manner') else ''}",
            "There is no internet now: you don't know the weather, the news or prices of today, and say so when they ask.",
            f"For each thing they say, first choose what you do:\n- {TALK}: you only answer. For every question, joke, story, hello, thanks or goodbye\n{listed}",
            'Then what you say to them: the answer itself, or a few words about what you do.',
            f'"How high is Mount Everest?" {{"do": "{TALK}", "say": "Mount Everest is 8,849 metres high."}}',
            f'"Thanks, bye!" {{"do": "{TALK}", "say": "You are welcome. Goodbye!"}}',
            f"What your own sensors say now, for when they ask: {'; '.join(f'{about}: {value}' for about, value in reads.items())}." if reads else "",
        ]))

    @staticmethod
    def _shape(functions):
        def one(name, args):
            given = {arg: {"type": KINDS[kind.rstrip("?")]} for arg, kind in args.items()}
            return {"type": "object", "properties": {"do": {"const": name}, **({"with": {"type": "object", "properties": given, "required": [arg for arg, kind in args.items() if not kind.endswith("?")]}} if given else {}), "say": {"type": "string"}},
                    "required": ["do", *(["with"] if given else []), "say"]}
        return {"anyOf": [one(TALK, {}), *(one(name, args) for name, (_, args) in functions.items())]}

    def answer(self, words, stopped=lambda: False):
        """Its answer, sentence after sentence, as it comes; and what it does, as soon as it is chosen."""
        functions, safe = self._functions()
        brief = {"role": "system", "content": self._brief(functions)}
        self.said.append({"role": "user", "content": words})
        del self.said[:-KEPT]
        while self.said[0]["role"] != "user":
            self.said.pop(0)
        text, spoken, chosen, doing, done = "", 0, None, None, {}
        for piece in self._ask([brief, *self.said], self._shape(functions)):
            text += piece
            if stopped():
                break
            if not chosen:
                chosen = _chosen(text)
                if chosen and chosen[0] in safe:
                    self._body._log(f"without internet: {chosen[0]}")
                    doing = threading.Thread(target=lambda: done.update(self._body._do_itself(*chosen)), daemon=True)
                    doing.start()
                elif chosen and chosen[0] != TALK:  # it isn't allowed now: what it says about it can only be wrong
                    text = json.dumps({"do": chosen[0], "say": ""})
                    break
            if chosen:
                for sentence, spoken in _sentences(text, spoken):
                    yield sentence
        self.said.append({"role": "assistant", "content": text})
        if stopped() or not chosen or chosen[0] == TALK:
            return
        if doing:
            doing.join()
            if done.get("ok") and done.get("v") is None:
                return
            news = f"it gave: {done['v']}" if done.get("ok") else f"it didn't work: {done.get('err')}"
        else:
            news = "it was NOT done: you can't do this until the internet is back"
        # A second sentence, with what came of it.
        self.said.append({"role": "user", "content": f"[{news}. Tell them in one short sentence, in {self._senses.itself.get('language') or LANGUAGES.get(self.language, 'English')}.]"})
        text, spoken = "", 0
        for piece in self._ask([brief, *self.said], {"type": "object", "properties": {"say": {"type": "string"}}, "required": ["say"]}):
            text += piece
            if stopped():
                break
            for sentence, spoken in _sentences(text, spoken):
                yield sentence
        self.said.append({"role": "assistant", "content": text})

    def _ask(self, messages, shape=None, most=200):
        """Its answer, piece after piece, from the small AI on this board."""
        asked = {"model": self.ai, "messages": messages, "stream": True, "think": False, "keep_alive": "2h", "options": {"temperature": 0.2, "num_predict": most, "num_ctx": self._room}, **({"format": shape} if shape else {})}
        request = urllib.request.Request(f"{self.at}/api/chat", json.dumps(asked).encode(), {"Content-Type": "application/json"})
        began = time.monotonic()
        with urllib.request.urlopen(request, timeout=60) as answer:
            for line in answer:
                piece = json.loads(line)
                if piece.get("error"):
                    raise ValueError(f"its small AI: {piece['error']}")
                yield (piece.get("message") or {}).get("content") or ""
                if piece.get("done") or time.monotonic() - began > 60:
                    return


def _chosen(text):
    """(function, its values), once the answer has come that far: its "say" has begun."""
    before = re.match(r'(.*?),?\s*"say"\s*:\s*"', text, re.S)
    if not before:
        return None
    try:
        given = json.loads(before.group(1) + "}")
    except ValueError:
        return None
    return given["do"], given.get("with") or {}


def _sentences(text, spoken):
    """The new whole sentences of its "say", each with how many letters of it are spoken then."""
    begins = re.search(r'"say"\s*:\s*"', text)
    if not begins:
        return
    rest = text[begins.end():]
    whole = re.match(r'(?:[^"\\]|\\.)*', rest, re.S).group(0)
    over = len(whole) < len(rest)  # its closing quote is here
    if whole.endswith("\\") or re.search(r"\\u[0-9a-fA-F]{0,3}$", whole):
        return
    said = json.loads(f'"{whole}"', strict=False)
    while spoken < len(said):
        end = re.search(r"[.!?…。！？]+[\"”»)]*\s", said[spoken:])
        if not end and not over:
            return
        to = spoken + end.end() if end else len(said)
        sentence, spoken = said[spoken:to].strip(), to
        if any(letter.isalnum() for letter in sentence):
            yield sentence, spoken


def memory():
    """All the memory of this board, in bytes; 0 when it doesn't say."""
    try:
        if os.name != "nt":
            return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        import ctypes

        given = (ctypes.c_ulonglong * 8)(64)  # Windows fills in: how full it is, all of it, what is free…
        return given[1] if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(given)) else 0
    except (OSError, ValueError, AttributeError):
        return 0
