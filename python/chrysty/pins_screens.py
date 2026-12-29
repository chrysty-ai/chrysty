"""The screen that is wired to a Raspberry Pi or a Jetson (pins.py): its face goes onto it, as face.py draws it.

    with colors, on the quick wires (SPI)     gc9a01 (round), st7789, ili9341, st7735: SCK, MOSI, DC, CS, and maybe RST, light
    small, two colors, on two wires (I²C)     ssd1306, sh1106: SDA, SCL

What each is told as it is switched on, and how a picture is turned on it, are those of M5GFX, which the ready-made program of
a small board uses: github.com/m5stack/M5GFX, src/lgfx/v1/panel (MIT, Copyright (c) 2021 M5Stack; its drivers come from
LovyanGFX, FreeBSD licence, Copyright (c) 2020 lovyan03). So the same project looks the same on both.

One with colors has no wire back: nobody can tell from here whether it is there."""

import threading
import time

from . import face as faces
from .pins_senses import NotDone

HERTZ = 40_000_000
AGAIN = 5.0  # seconds until one that went silent is tried once more

# What each with colors is told first: a word, then what belongs to it, and how many thousandths of a second it needs.
GC9A01 = """EF; EB 14; FE; EF; EB 14; 84 40; 85 FF; 86 FF; 87 FF; 8E FF; 8F FF; 88 0A; 89 21; 8A 00; 8B 80; 8C 01; 8D 01; B6 00 20;
90 08 08 08 08; BD 06; BC 00; FF 60 01 04; C3 13; C4 13; C9 22; BE 11; E1 10 0E; DF 21 0C 02; F0 45 09 08 08 26 2A; F1 43 70 72 36 37 6F;
F2 45 09 08 08 26 2A; F3 43 70 72 36 37 6F; ED 1B 0B; AE 77; CD 63; 70 07 07 04 0E 0F 09 07 08 03; E8 34;
62 18 0D 71 ED 70 70 18 0F 71 EF 70 70; 63 18 11 71 F1 70 70 18 13 71 F3 70 70; 64 28 29 F1 01 F1 00 07; 66 3C 00 CD 67 45 45 10 00 00 00;
67 00 3C 00 00 00 01 54 10 32 98; 74 10 68 80 00 00 4E 00; 98 3E 07; 35 00; 11 @120; 29"""
ST7789 = """B7 35; BB 28; C0 0C; C2 01 FF; C3 10; C4 20; D0 A4 A1; B0 00 C0; E0 D0 00 02 07 0A 28 32 44 42 06 0E 12 14 17;
E1 D0 00 02 07 0A 28 31 54 47 0E 1C 17 1B 1E; 11 @130; 38; 29"""
ILI9341 = "11 @120; B6 0A C2; 38; 29 @100"
ST7735 = """01 @150; 11 @500; B1 01 2C 2D; B2 01 2C 2D; B3 01 2C 2D 01 2C 2D; B4 07; C0 A2 02 84; C1 C5; C2 0A 00; C3 8A 2A; C4 8A EE; C5 0E;
E0 02 1C 07 12 37 32 29 2D 29 25 2B 39 00 01 03 10; E1 03 1D 07 06 2E 2C 29 2D 2E 2E 37 3F 00 00 02 10; 13 @10; 29 @100"""
COLORS = {"gc9a01": (GC9A01, 240, 240, True), "st7789": (ST7789, 240, 240, True), "ili9341": (ILI9341, 240, 320, False), "st7735": (ST7735, 128, 160, False)}
TURNS = (0x00, 0x64, 0xD4, 0xB0, 0x90, 0x20, 0x44, 0xF4)  # which way it reads its memory, turned so many times by a quarter; from 4 on, mirrored
ROUND = (0x00, 0x60, 0xC0, 0xA0, 0x80, 0x20, 0x40, 0xE0)

# The same for the two with two colors.
SSD1306 = "AE D5 80 A8 3F D3 00 40 20 00 A0 C0 DB 10 A4 2E 8D 14 AF 81 00 D9 11"
SH1106 = "AE 40 EE 20 DC 00 D5 50 A8 7F D3 00 AD 8B A0 C0 D9 20 DB 35 A4 81 00 DA 12 AF"
BRIGHT = 127


def dot_for(ink):
    """A color as these screens keep it: five bits of red, six of green, five of blue."""
    return ((ink[0] >> 3) << 11 | (ink[1] >> 2) << 5 | ink[2] >> 3).to_bytes(2, "big")


def _light(dot):
    return (dot >> 11) + (dot >> 5 & 63) + (dot & 31)  # 0 to 125


class _Colors:
    """One with colors."""

    def __init__(self, part, board):
        self._board, self._pins = board, part.pins + [-1, -1]
        self._first, wide, high, invert = COLORS[part.kind]
        self._invert, table = part.of("invert", invert), ROUND if part.kind == "gc9a01" else TURNS
        wide, high = int(part.of("wide", wide)), int(part.of("high", high))
        x, y = int(part.of("x")), int(part.of("y"))
        turned = int(part.of("turned", 1 if wide < high else 0)) & 7  # one that stands is laid, so that a face has room on it
        # What it keeps is bigger than its glass on some: an ST7735 with a square glass has a square one.
        keeps = {"gc9a01": (240, 240), "st7789": (240, 320), "ili9341": (240, 320)}.get(part.kind) or (
            132 if x else 128, 132 if high == 128 else 162 if y else 160)
        if turned & 1:
            wide, high, x, y, keeps = high, wide, y, x, keeps[::-1]
        self.wide, self.high, self._way = wide, high, table[turned] | 0x08
        self._x = keeps[0] - wide - x if turned & 2 else x
        self._y = keeps[1] - high - y if turned in (1, 2, 4, 7) else y
        self._bus = board.spi(self._pins[0], self._pins[1], None, self._pins[3], HERTZ)

    def _tell(self, word, about=b""):
        self._board.out(self._pins[2], False)
        self._bus.swap(bytes([word]), False)
        if about:
            self._board.out(self._pins[2], True)
            self._bus.swap(about, False)

    def begins(self):
        reset, light = self._pins[4], self._pins[5]
        if reset >= 0:
            for on, needs in ((False, 0.008), (True, 0.064)):
                self._board.out(reset, on)
                self._board.pause(needs)
        for one in self._first.split(";"):
            words, _, needs = one.partition("@")
            sent = bytes.fromhex(words)
            self._tell(sent[0], sent[1:])
            if needs:
                self._board.pause(int(needs) / 1000)
        self._tell(0x21 if self._invert else 0x20)
        self._tell(0x3A, b"\x55")  # two bytes a dot
        self._tell(0x36, bytes([self._way]))
        if light >= 0:
            self._board.out(light, True)

    def put(self, raw, top, bottom):
        for word, first, last in ((0x2A, self._x, self._x + self.wide - 1), (0x2B, self._y + top, self._y + bottom - 1)):
            self._tell(word, first.to_bytes(2, "big") + last.to_bytes(2, "big"))
        self._tell(0x2C, bytes(raw[top * self.wide * 2:bottom * self.wide * 2]))

    def ends(self):
        self._tell(0x28)
        if self._pins[5] >= 0:
            self._board.out(self._pins[5], False)


class _Small:
    """A small one with two colors. Each byte is eight dots, one below the other."""

    def __init__(self, part, board):
        self._board, self._pins, self._old = board, part.pins, part.kind == "ssd1306"
        self._at, self._bus = int(part.of("address", 0x3C)), board.two(*part.pins[:2])
        self._glass = int(part.of("wide", 128)), int(part.of("high", 64))
        self._x, self._y = int(part.of("x", 0 if self._old else 2)), int(part.of("y")) >> 3  # an SH1106 keeps more: its glass begins at the third column
        self._turned = int(part.of("turned", 2)) & 7
        self.wide, self.high = self._glass[::-1] if self._turned & 1 else self._glass
        self._shown = None

    def _tell(self, *words):
        self._bus.talk(self._at, b"\0" + bytes(words))

    def begins(self):
        try:
            self._tell(*bytes.fromhex(SSD1306 if self._old else SH1106))
        except OSError:
            raise NotDone(f"nothing answers at 0x{self._at:02X} on the pins {self._pins[0]} and {self._pins[1]}. Look at its wires, then start this again") from None
        self._tell(0xA6)
        if self._old:
            self._tell(0xDA, 0x02 if self._glass[1] == 32 else 0x12, 0xD9, (BRIGHT + 15) // 17 * 0x11, 0xDB, BRIGHT >> 1)
        self._tell(0x81, BRIGHT)
        self._shown = None

    def _where(self, x, y):
        """The place of a dot on its glass, turned as M5GFX turns it."""
        if self._turned in (1, 2, 4, 7):
            y = self.high - 1 - y
        if self._turned & 2:
            x = self.wide - 1 - x
        return (y, x) if self._turned & 1 else (x, y)

    def put(self, raw, top, bottom):
        """Left alone, a screen with two colors makes a pattern of dots out of all the others, and on so few that looks like
        dirt. So what differs from the background, which begins each row, has the one color, and the rest the other."""
        wide, high = self._glass
        pages = [bytearray(one) for one in self._shown] if self._shown else [bytearray(wide) for _ in range((high + 7) // 8)]
        lit = {}
        for y in range(top, bottom):
            row = bytes(raw[y * self.wide * 2:(y + 1) * self.wide * 2])
            back = _light(row[0] << 8 | row[1])
            for x in range(self.wide):
                dot = row[x * 2], row[x * 2 + 1], back
                on = lit.get(dot)
                if on is None:
                    on = lit[dot] = (abs(_light(dot[0] << 8 | dot[1]) - back) > 32) == (back < 63)
                px, py = self._where(x, y)
                if on:
                    pages[py >> 3][px] |= 1 << (py & 7)
                else:
                    pages[py >> 3][px] &= ~(1 << (py & 7)) & 0xFF
        # Two wires are slow: only what is another dot now goes over them.
        for i, page in enumerate(pages):
            changed = [x for x in range(wide) if self._shown is None or page[x] != self._shown[i][x]]
            if not changed:
                continue
            first, last = changed[0], changed[-1]
            if self._old:
                self._tell(0x21, first + self._x, last + self._x, 0x22, i + self._y, i + self._y)
            else:
                self._tell(0xB0 + i + self._y, 0x10 | first + self._x >> 4, first + self._x & 0x0F)
            self._bus.talk(self._at, b"\x40" + bytes(page[first:last + 1]))
        self._shown = pages

    def ends(self):
        self._tell(0xAE)


class Wired(faces.Shown):
    """Its face on a wired screen, drawn on a thread of its own."""

    SMALL = ("ssd1306", "sh1106")
    KINDS = (*COLORS, *SMALL)

    def __init__(self, part, board, log):
        super().__init__()
        self._log, self._thread, self._new, self._closed, self._board = log, None, None, threading.Event(), board
        self._glass = (_Small if part.kind in self.SMALL else _Colors)(part, board)
        self._glass.begins()
        self.wide, self.high = self._glass.wide, self._glass.high

    def shows(self, does=None, feels=None):
        super().shows(does, feels)
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="chrysty-face", daemon=True)
            self._thread.start()

    def look(self, look):
        self._new = look

    def close(self):
        """It goes dark: a picture that stays would say that it is still on."""
        if self._closed.is_set():
            return
        self._closed.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(2.0)
        try:
            self._glass.ends()
        except (OSError, NotDone):
            pass

    def draws(self, drawn, seconds):
        """One look at it: what is new on its face goes onto the screen."""
        look, self._new = self._new, None
        if look:
            drawn.look(look)
        drawn.live(seconds, self.does, self.feels, self._level())
        rows = drawn.draw()
        if rows and rows[1] > rows[0]:
            self._glass.put(drawn.picture.raw, *rows)

    def _run(self):
        drawn, before, silent = faces.Drawn(self.wide, self.high, dot_for), time.monotonic(), False
        while not self._closed.is_set():
            now = time.monotonic()
            try:
                if silent:
                    self._glass.begins()
                    drawn._all, silent = True, False
                    self._log("its screen answers again")
                self.draws(drawn, min(0.2, now - before))
            except (OSError, NotDone):
                if not silent:
                    self._log("its screen has gone silent. Look at its wires")
                silent = True
                self._closed.wait(AGAIN)
            before = now
            self._closed.wait(max(0.005, faces.FRAME - (time.monotonic() - now)))
