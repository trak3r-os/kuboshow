"""Effects ready before they are needed.

The first frame that uses an effect has to compile its program: about 60 ms on a Pi 4 the first time ever and
about 10 ms once Mesa has it in its disk cache. That is a visible jerk right when somebody presses the button,
so the programs of the hits are used once beforehand, drawn under the real picture: all of them with the first
frame, and one at a time when a look meets another kind of output (zones, a mesh).
"""
from time import monotonic

from effects import active
from instant import HIT_VALUES

EVERY = 12          # frames between two rehearsals while the show runs
START = 1.5         # seconds the first frame may take; what is left is rehearsed later


def wanted(snapshot):
    """{effects: values} of every hit on this picture, with and without the colour fringe that music adds."""
    out = {}
    for fringe in (0.0, 0.1):
        for hit in HIT_VALUES.values():
            values = {"aberration": fringe, **hit}
            out.setdefault(active({**snapshot, **values}), values)
    return out


class Rehearsal:
    """What one output has rehearsed so far."""

    def __init__(self):
        self._done = set()
        self._started = False
        self._next = 0

    def run(self, output, snapshot, frame, draw):
        """Before the real `draw(snapshot)`: it covers whatever this leaves on the output."""
        if snapshot.get("blackout") or snapshot.get("_hits"):
            return
        if not self._started:
            self._started = True
            draw(snapshot)          # tells which kind of output it is
            limit = None
        elif not snapshot.get("_look") or frame < self._next or "sceneTransition" in snapshot:
            return
        else:
            limit = 1
        begun, kind = monotonic(), output.variant
        missing = [(key, values) for key, values in wanted(snapshot).items() if (kind, key) not in self._done]
        for key, values in missing[:limit]:
            if monotonic() - begun > START:
                break
            self._done.add((kind, key))
            draw({**snapshot, **values})
        if missing:
            self._next = frame + EVERY
