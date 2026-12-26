"""What your product notices by itself, with no internet: "one more squat", "someone fell asleep", "a baby cries".

Its builder asks for it in the Studio's chat; an AI writes it once, as a few conditions on what the product's senses
measure (signals.json). Your product keeps it, and looks by itself from then on. This file only compares numbers: the eyes
and the ears are in senses.py.

    {"id": "squats", "count": {"from": [knee below 105], "to": [knee above 145]}, "again": 30, "says": "{n}"}
    {"id": "asleep", "when": [eyes closed above 0.6], "for": 60}
    {"id": "broken", "when": [glass above 0.4, shatter above 0.4], "any": true}
    {"id": "plank", "lasts": [back above 60, hip above 150]}
    {"id": "people", "shows": "thing.person"}
"""

import json
import math

from .rules import _true

MOST = 30
SLACK = 0.6    # what stops for a shorter moment than this went on (a hand in front of the face, a word between two words)
PAUSE = 2.0    # and for what is timed
SHORT = 3.0    # what lasted less than this wasn't it
BETWEEN = 0.3  # seconds between two of the same: quicker is a camera that trembles


class Notice:
    """`look()` after each look of the eyes and the ears: its value, and whether it has just happened."""

    __slots__ = ("id", "when", "any", "first", "then", "lasts", "shows", "seconds", "again", "says", "lang", "same", "value", "n", "_since", "_seen", "_half", "_last")

    def __init__(self, given, same):
        count = given.get("count") if isinstance(given.get("count"), dict) else {}
        self.id, self.says, self.lang = str(given["id"]), str(given.get("says") or ""), str(given.get("lang") or "")
        self.when, self.any = _some(given.get("when")), given.get("any") is True
        self.first, self.then, self.lasts = _some(count.get("from")), _some(count.get("to")), _some(given.get("lasts"))
        self.shows = str(given.get("shows") or "")
        self.seconds, self.again = _seconds(given.get("for"), 0.0), _seconds(given.get("again"), 60.0)
        self.same = same  # as it came: one that didn't change goes on where it was
        self.value = 0 if self.first or self.lasts else None if self.shows else False
        self.n = None  # the number it told last: how many, or how many seconds
        self._since = self._seen = self._last = None
        self._half = False  # the first half of what it counts was there

    def reads(self):
        """The signals it needs."""
        return [one["reading"] for one in (*self.when, *self.first, *self.then, *self.lasts)] + ([self.shows] if self.shows else [])

    def look(self, values, now):
        """`values`: a function that gives a signal's value now, None when nobody knows. `now`: seconds."""
        if self.shows:
            self.value = _plain(values(self.shows))
            return self.value, False
        if self.first:
            return self._counts(values, now)
        if self.lasts:
            return self._times(values, now)
        if _all(self.when, values, self.any):
            self._since = now if self._since is None else self._since
            self._seen = now
            if not self.value and now - self._since >= self.seconds:
                self.value = True
                return True, True
        elif self._seen is not None and now - self._seen >= SLACK:
            self._since = self._seen = None
            self.value = False
        return self.value, False

    def _counts(self, values, now):
        if not self._half:
            self._half = _all(self.first, values)
            return self.value, False
        if not _all(self.then, values) or (self._last is not None and now - self._last < BETWEEN):
            return self.value, False
        # A new round: after a rest, the next one is the first one again.
        self.value = 1 if self._last is not None and now - self._last > self.again else self.value + 1
        self._half, self._last, self.n = False, now, self.value
        return self.value, True

    def _times(self, values, now):
        """The seconds so far, and once it is over, how many they were."""
        if _all(self.lasts, values):
            self._since = now if self._since is None else self._since
            self._seen, self.value = now, int(now - self._since)
        elif self._seen is not None and now - self._seen >= PAUSE:
            self.n, self._since, self._seen, self.value = self.value, None, None, 0
            return 0, self.n >= SHORT
        return self.value, False

    def said(self):
        """Its words, with the number in them."""
        return self.says.replace("{n}", str(self.n)) if self.says else ""


def notices_from(message, before=()):
    """What the line's message (or the file it is kept in) says it notices. What this kit can't read, it leaves."""
    given = message.get("notices") if isinstance(message, dict) else None
    known = {one.same: one for one in before}
    notices = []
    for one in (given if isinstance(given, list) else [])[:MOST]:
        if not isinstance(one, dict) or not one.get("id"):
            continue
        same = json.dumps(one, sort_keys=True)
        notice = known.get(same) or Notice(one, same)
        if notice.when or notice.shows or notice.lasts or (notice.first and notice.then):
            notices.append(notice)
    return notices


def _some(conditions):
    return [one for one in conditions if isinstance(one, dict) and isinstance(one.get("reading"), str)] if isinstance(conditions, list) else []


def _all(conditions, values, one_is_enough=False):
    return (any if one_is_enough else all)(_true(values(one["reading"]), one.get("is"), one.get("value")) for one in conditions)


def _seconds(given, otherwise):
    return float(given) if isinstance(given, (int, float)) and not isinstance(given, bool) and math.isfinite(given) and given >= 0 else otherwise


def _plain(value):
    """What is worth telling: 172.4 degrees are 172, and 0.734 is 0.73."""
    if isinstance(value, float):
        return round(value) if abs(value) >= 10 else round(value, 2)
    return value
