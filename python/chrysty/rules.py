"""What your product does by itself, with the line or without it: "under 18 degrees, the heating goes to 20". Its builder
writes the rules in the Studio's chat; your product keeps them in its own folder, and follows them."""

import json
import math

MOST = 30
REST = 5.0  # seconds between two times of the same rule
REST_TOLD = 0.3  # and of one that starts when your code tells something: a button may be pressed again soon


class Rule:
    """`when`: its conditions on what the product reads. `tells`: it runs when your code tells this, while they are true;
    without it, when they turn true."""

    __slots__ = ("id", "tells", "when", "can", "args", "same", "met", "ran_at")

    def __init__(self, given, same):
        self.id, self.can, self.tells = str(given["id"]), str(given["can"]), str(given.get("tells") or "")
        self.when = [one for one in given.get("when") or [] if isinstance(one, dict)]
        self.args = given["args"] if isinstance(given.get("args"), dict) else {}
        self.same = same  # the rule as it came: one that didn't change goes on where it was
        self.met = False  # its conditions are true, and it has run for that
        self.ran_at = -math.inf

    def holds(self, values):
        """Are all its conditions true now? A reading nobody knows yet makes none true."""
        return all(_true(values.get(one.get("reading")), one.get("is"), one.get("value")) for one in self.when)


def rules_from(message, before=()):
    """The rules of the line's message, or of the file they are kept in. What this kit can't read, it leaves."""
    given = message.get("rules") if isinstance(message, dict) else None
    known = {rule.same: rule for rule in before}
    rules = []
    for one in (given if isinstance(given, list) else [])[:MOST]:
        if isinstance(one, dict) and one.get("id") and one.get("can") and (isinstance(one.get("when"), list) and one["when"] or one.get("tells")):
            same = json.dumps(one, sort_keys=True)
            rules.append(known.get(same) or Rule(one, same))
    return rules


def _true(now, how, value):
    if now is None:
        return False
    number = isinstance(now, (int, float)) and not isinstance(now, bool)
    if how == "below":
        return number and now < _number(value)
    if how == "above":
        return number and now > _number(value)
    same = now == _number(value) if number else str(now).lower() == str(value).lower()
    return same if how == "equal" else how == "not_equal" and not same


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return math.nan  # nothing is above it, below it, or the same
