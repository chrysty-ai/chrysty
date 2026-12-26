"""Its face on a screen: the one its maker designs in the Studio, drawn here.

    robot.face()                       # the screen of its computer

    @robot.face(240, 240)              # or any other screen: its dots, and your function
    def show(picture):                 # the whole picture: three bytes a dot, red, green and blue
        screen.display(Image.frombytes("RGB", (240, 240), picture))

It blinks, looks around, and moves its mouth while it speaks. A face is a few strokes on a board of 120 by 90, in the middle
of the screen, as big as it goes: ovals, boxes, lines, hearts and stars, for each feeling (docs/protocol.md). The line sends
it with the rules; without any, it is the first one.

The screen of its computer is a window on a PC or a Mac (Esc: the whole screen, and back), and the whole screen on a small
board: through its desktop, or without one (/dev/fb0). It is drawn by a program of its own, `python -m chrysty.face`: so
the drawing never holds up what your code does."""

import json
import math
import os
import platform
import random
import re
import struct
import subprocess
import sys
import threading
import time
import zlib

WIDE, HIGH = 120, 90
FEELS = ("neutral", "happy", "laughing", "loving", "sad", "angry", "surprised", "confused", "sleepy", "winking")
OVAL, BOX, LINE, HEART, STAR = range(5)
FRAME = 0.04  # seconds
FIRST = json.loads(
    '{"feels":{"neutral":[[1,0,1,39,38,12,20,0,6],[1,1,1,81,38,12,20,0,6],[2,2,1,54,62,66,62,0,3]],"happy":[[2,0,1,31.7,41.2,46.3,41.2,-12.4,4.6],[2,1,1,73.7,41.2,88.3,41.2,-1'
    '2.4,4.6],[2,2,1,50,58,70,58,9,3]],"laughing":[[2,0,1,31.7,41.2,46.3,41.2,-12.4,4.6],[2,1,1,73.7,41.2,88.3,41.2,-12.4,4.6],[0,2,1,60,60,25,24,0,0],[1,2,0,60,52,30,14,0,0]]'
    ',"loving":[[3,0,2,39,38,22.4,22.4,0,0],[3,1,2,81,38,22.4,22.4,0,0],[2,2,1,50,58,70,58,9,3]],"sad":[[1,0,1,39,38,12,20,0,6],[1,0,0,39,26.8,22.8,12.4,-18,0],[1,1,1,81,38,12'
    ',20,0,6],[1,1,0,81,26.8,22.8,12.4,18,0],[2,2,1,51,66,69,66,-8,3]],"angry":[[1,0,1,39,38,12,20,0,6],[1,0,0,39,26.8,22.8,12.4,18,0],[1,1,1,81,38,12,20,0,6],[1,1,0,81,26.8,2'
    '2.8,12.4,-18,0],[2,2,1,52,63,68,63,-2,3]],"surprised":[[1,0,1,39,38,14.2,23.6,0,7.1],[1,1,1,81,38,14.2,23.6,0,7.1],[0,2,1,60,65,11,13,0,0],[0,2,0,60,65,5,7,0,0]],"confuse'
    'd":[[1,0,1,39,38,14.2,23.6,0,7.1],[1,1,1,81,38,12,20,0,6],[1,1,0,81,29.6,18,12.4,0,0],[2,2,1,50,63,60,63,-5,3],[2,2,1,60,63,70,63,5,3]],"sleepy":[[2,0,1,31.7,41.6,46.3,41'
    '.6,4.4,4.6],[2,1,1,73.7,41.6,88.3,41.6,4.4,4.6],[2,2,1,56,62,64,62,0,3]],"winking":[[1,0,1,39,38,12,20,0,6],[2,1,1,73.7,41.2,88.3,41.2,-12.4,4.6],[2,2,1,50,58,70,58,9,3]]'
    '},"inks":["101116","a4f7e6","ff8f9f"]}'
)


def right(look):
    """Whether this is a face that can be drawn."""
    inks, feels = (look.get("inks"), look.get("feels")) if isinstance(look, dict) else (None, None)
    return isinstance(inks, list) and len(inks) > 1 and all(re.fullmatch("[0-9a-fA-F]{6}", str(one)) for one in inks) and isinstance(feels, dict) and bool(feels.get("neutral"))


def _rgb(ink):
    return bytes.fromhex(ink)


def _shape(what, w, h, round_):
    """The corners of an oval, a box, a heart or a star around the middle, once around."""
    if what == BOX:
        round_ = max(0, min(round_, w, h))
        return [((w - round_ if i in (0, 3) else round_ - w) + math.cos((i + k / 6) * math.pi / 2) * round_,
                 (h - round_ if i < 2 else round_ - h) + math.sin((i + k / 6) * math.pi / 2) * round_) for i in range(4) for k in range(7)]
    if what == STAR:
        return [(math.sin(i * math.pi / 5) * w * (0.45 if i % 2 else 1), -math.cos(i * math.pi / 5) * w * (0.45 if i % 2 else 1)) for i in range(10)]
    angles = [i * math.pi / 20 for i in range(40)]
    if what == OVAL:
        return [(math.cos(a) * w, math.sin(a) * h) for a in angles]
    return [(math.sin(a) ** 3 * w, -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) / 16 * w - 0.12 * w) for a in angles]


def _corners(what, at):
    """A stroke as a shape with corners, on the board."""
    if what == LINE:
        x, y, x2, y2, bend, wide = at
        mx, my, half = (x + x2) / 2, (y + y2) / 2 + bend, wide / 2
        there, back, along = [], [], (1.0, 0.0)
        ends = []
        for i in range(13):
            t = i / 12
            u = 1 - t
            dx, dy = u * (mx - x) + t * (x2 - mx), u * (my - y) + t * (y2 - my)
            far = math.hypot(dx, dy)
            if far > 0.01:
                along = (dx / far, dy / far)
            px, py = u * u * x + 2 * u * t * mx + t * t * x2, u * u * y + 2 * u * t * my + t * t * y2
            there.append((px - along[1] * half, py + along[0] * half))
            back.append((px + along[1] * half, py - along[0] * half))
            if i in (0, 12):  # its two ends are round
                way = 1 if i else -1
                ends.append([(px + way * half * (-along[1] * math.cos(k * math.pi / 8) + along[0] * math.sin(k * math.pi / 8)),
                              py + way * half * (along[0] * math.cos(k * math.pi / 8) + along[1] * math.sin(k * math.pi / 8))) for k in range(1, 8)])
        return there + ends[1] + back[::-1] + ends[0]
    x, y, w, h, turn, round_, wide = (*at, 0)[:7]
    shape = _shape(what, w / 2, h / 2, round_)
    if wide > 0:  # only its outline: once around, over to the inside, and back around that the other way
        inside = _shape(what, max(0, w / 2 - wide), max(0, h / 2 - wide), round_ - wide)
        shape += [shape[0], inside[0], *inside[:0:-1], inside[0]]
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return [(x + px * c - py * s, y + px * s + py * c) for px, py in shape]


def _around(what, at):
    if what == LINE:
        x, y, x2, y2, bend, wide = at
        return min(x, x2) - wide / 2, min(y, y2) + min(0, bend / 2) - wide / 2, max(x, x2) + wide / 2, max(y, y2) + max(0, bend / 2) + wide / 2
    return at[0] - at[2] / 2, at[1] - at[3] / 2, at[0] + at[2] / 2, at[1] + at[3] / 2


class Picture:
    """The dots of a screen: three bytes each. `pack`: also as the screen itself wants them."""

    def __init__(self, wide, high, pack=None):
        self.wide, self.high, self._pack = wide, high, pack
        self.dots = bytearray(wide * high * 3)
        self.raw = bytearray(wide * high * len(pack((0, 0, 0)))) if pack else None

    def clear(self, ink, top, bottom):
        self.dots[top * self.wide * 3:bottom * self.wide * 3] = ink * (self.wide * (bottom - top))
        if self._pack:
            dot = self._pack(ink)
            self.raw[top * self.wide * len(dot):bottom * self.wide * len(dot)] = dot * (self.wide * (bottom - top))

    def fill(self, corners, ink):
        """The dots inside of these corners, with soft edges: each row is cut by four thin lines."""
        cuts, wide = {}, self.wide
        before = corners[-1]
        for corner in corners:
            (ax, ay), (bx, by), way = before, corner, 1
            before = corner
            if ay > by:
                ax, ay, bx, by, way = bx, by, ax, ay, -1
            first, last = max(0, math.ceil(ay * 4 - 0.5)), min(self.high * 4, math.ceil(by * 4 - 0.5))
            if first >= last:
                continue
            step = (bx - ax) / (by - ay)
            for k in range(first, last):
                cuts.setdefault(k, []).append((ax + ((k + 0.5) / 4 - ay) * step, way))
        rows = {}
        for k, crossed in cuts.items():
            crossed.sort()
            turns, spans = 0, rows.setdefault(k >> 2, [])
            for (a, way), (b, _) in zip(crossed, crossed[1:]):
                turns += way
                if turns and b > 0 and a < wide:
                    spans.append((max(0.0, a), min(float(wide), b)))
        dots, pack = self.dots, self._pack
        dot = pack(ink) if pack else b""
        size = len(dot)
        for y, spans in rows.items():
            parts, start = {}, y * wide
            for a, b in spans:
                first, last = int(a), int(b)
                if first == last:
                    parts[first] = parts.get(first, 0) + b - a
                    continue
                parts[first] = parts.get(first, 0) + first + 1 - a
                if last < wide:
                    parts[last] = parts.get(last, 0) + b - last
            # What all four lines cover is filled at once; only its edges are mixed, dot by dot.
            whole = (max(math.ceil(a) for a, _ in spans), min(int(b) for _, b in spans)) if len(spans) == 4 else (0, 0)
            if whole[1] > whole[0]:
                i, j = start + whole[0], start + whole[1]
                dots[i * 3:j * 3] = ink * (j - i)
                if size:
                    self.raw[i * size:j * size] = dot * (j - i)
            for a, b in spans:
                for x in (*range(int(a) + 1, min(int(b), whole[0])), *range(max(int(a) + 1, whole[1]), int(b))) if whole[1] > whole[0] else range(int(a) + 1, int(b)):
                    parts[x] = parts.get(x, 0) + 1
            for x, part in parts.items():
                if part < 0.02 or (whole[0] <= x < whole[1]):
                    continue
                part, i = min(1.0, part / 4), (start + x) * 3
                mixed = [round(dots[i + k] + (ink[k] - dots[i + k]) * part) for k in range(3)]
                dots[i:i + 3] = bytes(mixed)
                if size:
                    self.raw[(start + x) * size:(start + x + 1) * size] = pack(mixed)


class Drawn:
    """Its face, as it is at one moment, on a screen of so many dots."""

    def __init__(self, wide, high, pack=None):
        self.picture = Picture(wide, high, pack)
        self._scale = min(wide / WIDE, high / HIGH)
        self._x, self._y = (wide - WIDE * self._scale) / 2, (high - HIGH * self._scale) / 2
        self._look, self._strokes, self._boxes, self.feels = FIRST, [], {}, "neutral"
        self.shut, self.say, self._eyes = 0.0, 0.0, [0.0, 0.0]
        self._blink, self._change, self._next, self._glance = 2.0, 0.0, 3.0, (0.0, 0.0)
        self._last, self._rows, self._all = None, (0, 0), True
        self._learn()

    def look(self, look):
        self._look, self._all = look if right(look) else FIRST, True
        self._learn()

    def _learn(self):
        inks = [_rgb(one) for one in self._look["inks"]]
        self._back, self._strokes, self._boxes = inks[0], [], {}
        for one in self._look["feels"].get(self.feels) or self._look["feels"]["neutral"]:
            if not isinstance(one, list) or len(one) < 9 or one[0] not in range(5) or not all(isinstance(n, (int, float)) for n in one):
                continue
            what, part, ink, at = int(one[0]), int(one[1]), int(one[2]), [float(n) for n in one[3:10]]
            self._strokes.append((part, inks[ink] if 0 <= ink < len(inks) else inks[1], _corners(what, at)))
            if part < 3 and ink > 0:  # what is cut away doesn't count
                left, top, right_, bottom = _around(what, at)
                was = self._boxes.get(part)
                self._boxes[part] = (min(was[0], left), min(was[1], top), max(was[2], right_), max(was[3], bottom), was[4]) if was else (left, top, right_, bottom, self._strokes[-1][1])

    def live(self, seconds, does, feels, loud):
        """How it moves by itself: it blinks, looks around, looks up while it thinks, moves its mouth with its voice, and
        closes its eyes for a moment to feel something else."""
        if feels != self.feels and self._change <= 0:
            self._change = 0.24
        was, self._change = self._change, max(0.0, self._change - seconds)
        if was > 0.12 >= self._change:
            self.feels = feels
            self._learn()
        self._blink -= seconds
        if self._blink < -0.16:
            self._blink = 1.8 + random.random() * 4
        self._next -= seconds
        if self._next < 0:
            self._next = 1.6 + random.random() * 4
            self._glance = (0.0, 0.0) if random.random() < 0.45 else ((random.random() - 0.5) * 9, (random.random() - 0.5) * 4)
        to = {"thinking": (5.0, -5.0), "idle": self._glance}.get(does, (0.0, 0.0))
        for i in (0, 1):
            self._eyes[i] += (to[i] - self._eyes[i]) * (1 - math.exp(-seconds / 0.09))
        self.say += (min(1.0, loud * 8) - self.say) * (1 - math.exp(-seconds / 0.045))
        self.shut = max(math.sin(self._change / 0.24 * math.pi) if self._change else 0.0, math.sin(-self._blink / 0.16 * math.pi) if self._blink < 0 else 0.0)

    def draw(self):
        """The rows that changed (the first one, and the one after the last), or None: nothing did."""
        says, mouth = self.say > 0.04, self._boxes.get(2)
        now = (round(self.shut, 2), round(self.say, 2) if says and mouth else 0, round(self._eyes[0], 1), round(self._eyes[1], 1), self.feels)
        if now == self._last and not self._all:
            return None
        self._last, shapes = now, []
        for part, ink, corners in self._strokes:
            if part == 2 and says and mouth:
                continue
            if part in self._boxes and part < 2:
                left, top, right_, bottom, _ = self._boxes[part]
                mx, my, w, h = (left + right_) / 2, (top + bottom) / 2, 1 + self.shut * 0.08, 1 - self.shut * 0.92
                corners = [(mx + self._eyes[0] + (x - mx) * w, my + self._eyes[1] + (y - my) * h) for x, y in corners]
            shapes.append((corners, ink))
        if says and mouth:  # while it speaks, its mouth is one that opens, where the other one was
            wide = max(13.0, min(34.0, (mouth[2] - mouth[0]) * 0.72))
            shapes.append((_corners(OVAL, ((mouth[0] + mouth[2]) / 2, (mouth[1] + mouth[3]) / 2, wide * (1 + self.say * 0.2), 3 + self.say * max(15.0, wide * 0.9), 0, 0)), mouth[4]))
        scale, left, up, high = self._scale, self._x, self._y, self.picture.high
        shapes = [([(left + x * scale, up + y * scale) for x, y in corners], ink) for corners, ink in shapes]
        top = max(0, int(min((y for corners, _ in shapes for _, y in corners), default=0)) - 1)
        bottom = min(high, int(max((y for corners, _ in shapes for _, y in corners), default=0)) + 2)
        rows = (0, high) if self._all else (min(top, self._rows[0]), max(bottom, self._rows[1]))
        self._rows, self._all = (top, bottom), False
        self.picture.clear(self._back, *rows)
        for corners, ink in shapes:
            self.picture.fill(corners, ink)
        return rows


class Shown:
    """What every face of a product has: what it does now, how it feels, how loud it speaks, and how it looks."""

    def __init__(self):
        self.does, self.feels, self._loud, self._loud_at = "idle", "neutral", 0.0, 0.0

    def shows(self, does=None, feels=None):
        self.does, self.feels = does or self.does, feels or ("neutral" if does == "idle" else self.feels)

    def look(self, look):
        pass

    def loud(self, level):
        self._loud, self._loud_at = level, time.monotonic()

    def _level(self):
        return self._loud if self.does == "speaking" and time.monotonic() - self._loud_at < 0.15 else 0.0

    def close(self):
        pass


class Drawing(Shown):
    """Its face on a screen that your function fills. It is drawn on a thread of its own, once your product starts."""

    def __init__(self, wide, high, show, log):
        super().__init__()
        if not all(isinstance(one, int) and 0 < one <= 4096 for one in (wide, high)):
            raise ValueError("face(240, 240): how many dots its screen has, across and down")
        self._size, self._show, self._log, self._thread, self._new, self._closed = (wide, high), show, log, None, None, False

    def shows(self, does=None, feels=None):
        super().shows(does, feels)
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="chrysty-face", daemon=True)
            self._thread.start()

    def look(self, look):
        self._new = look

    def close(self):
        self._closed = True

    def _run(self):
        drawn, before, told = Drawn(*self._size), time.monotonic(), ""
        while not self._closed:
            now = time.monotonic()
            look, self._new = self._new, None
            if look:
                drawn.look(look)
            drawn.live(min(0.2, now - before), self.does, self.feels, self._level())
            before = now
            if drawn.draw():
                try:
                    self._show(bytes(drawn.picture.dots))
                except Exception as error:  # the maker's own code
                    said = f"face: {type(error).__name__}: {error}"
                    if said != told:
                        self._log(said)
                    told = said
            time.sleep(max(0.005, FRAME - (time.monotonic() - now)))


class Window(Shown):
    """Its face on the screen of its computer, drawn by a program of its own."""

    def __init__(self, title, log):
        super().__init__()
        self._title, self._log, self._program, self._lock, self._said, self._look = title, log, None, threading.Lock(), None, None

    def _tell(self, **what):
        with self._lock:
            if self._program is None or self._program.stdin is None:
                return
            try:
                self._program.stdin.write(json.dumps(what).encode() + b"\n")
                self._program.stdin.flush()
            except (OSError, ValueError):
                self._program.stdin = None  # its window was closed: it goes on without

    def shows(self, does=None, feels=None):
        super().shows(does, feels)
        with self._lock:
            begins = self._program is None
            if begins:
                self._program = subprocess.Popen([sys.executable, "-m", "chrysty.face", self._title], stdin=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, "PYTHONPATH": os.pathsep.join([os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.environ.get("PYTHONPATH", "")])})
                threading.Thread(target=self._listen, name="chrysty-face", daemon=True).start()
        if begins and self._look:
            self._tell(look=self._look)
        self._tell(does=self.does, feels=self.feels)

    def _listen(self):
        for line in self._program.stderr:
            said = line.decode("utf-8", "replace").strip()
            if said.startswith("face: "):
                self._log(said)

    def look(self, look):
        self._look = look
        self._tell(look=look)

    def loud(self, level):
        self._tell(loud=round(level, 3))

    def close(self):
        with self._lock:
            program, self._program = self._program, None
        if program:
            program.terminate()


# ── The screen of its computer: a program of its own ─────────────────────────────


def _bare_screens(folder="/sys/class/graphics", devices="/dev"):
    """The screens of a small board that has no desktop: the smallest first (the one that was added to it)."""
    found = []
    try:
        names = sorted(name for name in os.listdir(folder) if name.startswith("fb") and name[2:].isdigit())
    except OSError:
        return []
    for name in names:
        try:
            said = {}
            for what in ("virtual_size", "bits_per_pixel", "stride"):
                with open(os.path.join(folder, name, what), encoding="ascii") as file:
                    said[what] = file.read().strip()
            wide, high = (int(one) for one in said["virtual_size"].split(","))
            bits, stride = int(said["bits_per_pixel"]), int(said["stride"])
        except (OSError, ValueError):
            continue
        if bits in (16, 24, 32) and 0 < wide <= 4096 and 0 < high <= 4096:
            found.append((wide * high, os.path.join(devices, name), wide, high, bits, stride))
    return [one[1:] for one in sorted(found)]


_PACKS = {
    16: lambda c: ((c[0] >> 3) << 11 | (c[1] >> 2) << 5 | c[2] >> 3).to_bytes(2, "little"),
    24: lambda c: bytes((c[2], c[1], c[0])),
    32: lambda c: bytes((c[2], c[1], c[0], 255)),
}


def _fewer(wide, high):
    """A big screen: fewer dots, each of them so many times bigger. A small board draws them in time, too."""
    return max(1, min(-(-wide // 480), -(-high // 360)))


class _Bare:
    """A screen with no desktop: its dots are written where the system keeps them."""

    def __init__(self, path, wide, high, bits, stride):
        self._file, self._bytes, self._stride = open(path, "r+b", buffering=0), bits // 8, stride
        self._times = _fewer(wide, high)
        self.wide, self.high, self.pack = wide // self._times, high // self._times, _PACKS[bits]

    def show(self, picture, back, rows):
        size, dot, times = self.wide * self._bytes, self._bytes, self._times
        for y in range(*rows):
            row = bytes(picture.raw[y * size:(y + 1) * size])
            if times > 1:
                row = b"".join([row[i:i + dot] * times for i in range(0, size, dot)])
            for k in range(times):
                self._file.seek((y * times + k) * self._stride)
                self._file.write(row)

    def goes(self):
        return True


class _Desk:
    """A window, or the whole screen of a small board."""

    pack = None

    def __init__(self, title):
        import tkinter

        self._tk = tkinter
        self._root = root = tkinter.Tk(className="chrysty")
        root.title(title)
        self._full = platform.machine().lower().startswith(("aarch64", "arm")) and sys.platform.startswith("linux")
        wide, high = (root.winfo_screenwidth(), root.winfo_screenheight()) if self._full else (480, 360)
        self._times = _fewer(wide, high)
        self.wide, self.high = max(60, wide // self._times), max(45, high // self._times)
        root.geometry(f"{wide}x{high}")
        root.attributes("-fullscreen", self._full)
        self._image = tkinter.PhotoImage(width=self.wide * self._times, height=self.high * self._times)
        self._label = tkinter.Label(root, borderwidth=0, highlightthickness=0, image=self._image)
        self._label.pack(expand=True, fill="both")
        self._open = True
        root.protocol("WM_DELETE_WINDOW", self._closes)
        root.bind("<Escape>", self._turns)

    def _closes(self):
        self._open = False

    def _turns(self, _event):
        self._full = not self._full
        self._root.attributes("-fullscreen", self._full)
        self._root.configure(cursor="none" if self._full else "")

    def show(self, picture, back, rows):
        self._root.configure(background="#" + back.hex())
        self._label.configure(background="#" + back.hex())
        (top, bottom), row = rows, picture.wide * 3
        some = self._tk.PhotoImage(data=b"P6 %d %d 255\n" % (picture.wide, bottom - top) + picture.dots[top * row:bottom * row], format="PPM")
        self._root.tk.call(self._image, "copy", some, "-zoom", self._times, "-to", 0, top * self._times)

    def goes(self):
        if self._open:
            self._root.update()
        return self._open


def _png(wide, high, dots):
    def part(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    rows = b"".join(b"\0" + dots[y * wide * 3:(y + 1) * wide * 3] for y in range(high))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows, 1)) + part(b"IEND", b"")


class _Kept:
    """A picture file in the place of a screen (CHRYSTY_SCREEN=face.png): to try it with nobody there."""

    wide, high, pack = 320, 240, None

    def __init__(self, path):
        self._path, self._new, self._next = path, None, 0

    def show(self, picture, back, rows):
        self._new = picture

    def goes(self):
        if self._new and time.monotonic() > self._next:
            try:
                with open(self._path + ".new", "wb") as file:
                    file.write(_png(self.wide, self.high, bytes(self._new.dots)))
                os.replace(self._path + ".new", self._path)
                self._new = None
            except PermissionError:  # somebody looks at it just now
                pass
            self._next = time.monotonic() + 0.2
        return True


def _screen(title):
    given = os.environ.get("CHRYSTY_SCREEN", "").strip()  # another one of its screens, or a file in its place
    if given.lower().endswith(".png"):
        return _Kept(given)
    desk = not given and (sys.platform in ("win32", "darwin") or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    why = f"there is no screen {given}" if given else "this computer has no screen"
    if desk:
        try:
            return _Desk(title)
        except ImportError:
            why = "a window needs one more part of Python here: sudo apt install python3-tk"
        except Exception as error:  # no window can be opened from here
            why = f"no window can be opened: {error}"
    for one in _bare_screens():
        if given not in ("", one[0]):
            continue
        try:
            return _Bare(*one)
        except PermissionError:
            why = f"{one[0]} may not be used yet: sudo usermod -aG video $USER, then start it again"
        except OSError as error:
            why = f"{one[0]}: {error.strerror}"
    raise SystemExit(f"face: {why}. Or give face() the size of its screen and your own function")


def main(title="Chrysty", source=None):
    """Draws what it is told, line by line, until that ends."""
    screen = _screen(title)
    shown, news, over = Shown(), [], threading.Event()

    def hear():
        for line in source or sys.stdin.buffer:
            try:
                told = json.loads(line)
            except ValueError:
                continue
            if "look" in told:
                news.append(told["look"])
            if "does" in told or "feels" in told:
                shown.shows(told.get("does"), told.get("feels"))
            if "loud" in told:
                shown.loud(told["loud"])
        over.set()

    threading.Thread(target=hear, daemon=True).start()
    drawn, before = Drawn(screen.wide, screen.high, screen.pack), time.monotonic()
    while not over.is_set() and screen.goes():
        now = time.monotonic()
        while news:
            drawn.look(news.pop(0))
        drawn.live(min(0.2, now - before), shown.does, shown.feels, shown._level())
        before = now
        rows = drawn.draw()
        if rows:
            screen.show(drawn.picture, drawn._back, rows)
        time.sleep(max(0.005, FRAME - (time.monotonic() - now)))


if __name__ == "__main__":
    main(*sys.argv[1:2])
