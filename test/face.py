"""Every feeling of a look, drawn by the Python kit: ten pictures of 160 by 120 dots, three bytes each, one after the other."""
import json
import sys

sys.path.insert(0, sys.argv[1])
from chrysty.face import FEELS, Drawn  # noqa: E402

with open(sys.argv[2], encoding="utf-8") as file:
    look = json.load(file)
with open(sys.argv[3], "wb") as out:
    for feels in FEELS:
        drawn = Drawn(160, 120)
        drawn.look({"inks": look["inks"], "feels": {"neutral": look["feels"][feels]}})
        drawn.draw()
        out.write(bytes(drawn.picture.dots))
