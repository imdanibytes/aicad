"""The same cut in fewer lines: `shortened(text, off)`. A CAM program writes a curve as thousands of steps a few hundredths of a
millimetre long, each with every size and the feed again. Here a run of such steps becomes one line or arc, `off` from it at
most, and a word that says what the line before said is left out. A small control reads a long file slowly, and starves on
steps shorter than it can keep up with.

It changes only plain `G0` to `G3` lines, as FreeCAD writes them, and leaves every other line as it is. Nothing here is
trusted: what `aicad.kits.toolpath.gcode_reader` reads and the simulation cuts with is the text this gives.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import math
import re

import numpy as np

WIDEST = 500.0  # mm: an arc of more is a line, or not to be told from one
ROUND = 0.002  # mm: how far an arc's two ends may differ from its radius once its centre is written to 0.001mm
SIZE = r"(-?\d+(?:\.\d+)?)"
PLACE = rf"(?: X{SIZE})?(?: Y{SIZE})?(?: Z{SIZE})?(?: F{SIZE})?"
MOVE = re.compile(rf"G([0-3]){PLACE}((?: [IJ]{SIZE})*)\s*$")


def shortened(text: str, off: float) -> str:
    """`text`, G-code in absolute millimetres, with its straight steps joined, `off` (mm) at most from where they went."""
    out, state, run, known, feed = [], _State(), [], {}, None

    def flush():
        if run:
            _write(run, state, out, known, off)
            run.clear()

    for line in text.splitlines():
        got = MOVE.match(line)
        if got is None:
            flush()
            if line.strip() and not line.startswith("("):
                state, feed = _State(), None  # it may move, or set anything
            out.append(line)
            continue
        code, *size, said, centre, _ = got.groups()
        last = run[-1][0] if run else state.at
        to = tuple(new or old for new, old in zip(size, last))
        feed = said or feed
        if code != "1" or None in last or (run and run[-1][1] != feed):
            flush()
        if code != "1" or None in state.at:
            state.say(out, code, to, None if code == "0" else feed, centre)
        else:
            run.append((to, feed))
    flush()
    return "\n".join(out) + "\n"


class _State:
    """What the lines written so far have said: the place the tool is `at`, as text, and its `feed`."""

    def __init__(self):
        self.at, self.feed = (None, None, None), None

    def say(self, out: list, code: str, to: tuple, feed, centre: str = "") -> None:
        """Write a move, less what is known; a straight one to where the tool is already isn't written."""
        words = [f"{k}{new}" for k, new, old in zip("XYZ", to, self.at)
                 if new is not None and (new != old or centre and k != "Z")]
        if words:
            if feed is not None and feed != self.feed:
                self.feed = feed
                centre += f" F{feed}"
            out.append(f"G{code} {' '.join(words)}{centre}")
            self.at = to


def _write(run: list, state: _State, out: list, known: dict, off: float) -> None:
    """The steps `run`, `(place, feed)` at one feed, as few moves; `known`: what was found for the same steps at another depth."""
    places = [state.at]
    for to, _ in run:
        if to != places[-1]:
            places.append(to)
    p = np.array(places, float)
    level = bool(np.ptp(p[:, 2]) == 0)
    key = p[:, :2].tobytes() if level else p.tobytes()
    if key not in known:
        known[key] = _joined(p, level, off)
    for end, centre in known[key]:
        if centre is None:
            state.say(out, "1", places[end], run[0][1])
        else:
            clockwise, i, j = centre
            state.say(out, "2" if clockwise else "3", places[end], run[0][1], f" I{i:.3f} J{j:.3f}")


def _joined(p, level: bool, off: float) -> list:
    """`[(the point it ends at, None or its arc's (clockwise, i, j))]`: the moves that follow the points `p` (n, 3)."""
    out, at, last = [], 0, len(p) - 1
    while at < last:
        line, _ = _furthest(lambda q: _is_line(q, off) or None, p, at, 2)
        arc, centre = _furthest(lambda q: _arc_of(q, off), p[:, :2], at, 3) if level and last - at > 2 else (0, None)
        if arc > line + 1:  # an arc says two words more
            at = arc
            out.append((at, centre))
        else:
            at = line
            out.append((at, None))
    return out


def _furthest(fits, p, at: int, first: int) -> tuple:
    """`(the last point that p[at:] fits to, what fits)`: tried `first` points on, twice as far each time, then between."""
    good, got, step = at + 1, None, first
    while at + step < len(p) and (new := fits(p[at:at + step + 1])) is not None:
        good, got, step = at + step, new, 2 * step
    bad = min(at + step, len(p))
    while got is not None and bad - good > 1:
        k = (good + bad) // 2
        new = fits(p[at:k + 1])
        if new is None:
            bad = k
        else:
            good, got = k, new
    return good, got


def _is_line(q, off: float) -> bool:
    way = q[-1] - q[0]
    length = math.sqrt(way @ way)
    if length < 1e-9:
        return False
    rel = q - q[0]
    along = rel @ way / length
    aside = rel - along[:, None] * way / length
    return bool((np.diff(along) >= 0).all() and (aside * aside).sum(axis=1).max() <= off ** 2)


def _arc_of(q, off: float):
    """The arc from the first to the last of `q` (n, 2) that lies on them and on the straights between: `(clockwise, i, j)`, or None."""
    chord = q[-1] - q[0]
    half = math.hypot(*chord) / 2
    if half < 1e-3 or len(q) < 4:
        return None
    u = chord / (2 * half)
    rel = q - (q[0] + q[-1]) / 2
    x, y = rel @ u, rel @ (-u[1], u[0])
    low = float(y @ y)
    if low < 1e-12:
        return None
    h = float(y @ (x * x + y * y - half * half)) / (2 * low)  # the centre's height over the chord, by least squares
    i, j = (round(float(v), 3) for v in (q[0] + q[-1]) / 2 + h * np.array([-u[1], u[0]]) - q[0])
    r = math.hypot(i, j)
    if not ROUND < r < WIDEST or abs(math.hypot(*(q[-1] - q[0] - (i, j))) - r) > ROUND:
        return None
    out = q - q[0] - (i, j)
    middle = (out[1:] + out[:-1]) / 2
    if max(np.abs(np.hypot(*v.T) - r).max() for v in (out, middle)) > off:
        return None
    turn = np.arctan2(out[:-1, 0] * out[1:, 1] - out[:-1, 1] * out[1:, 0], (out[:-1] * out[1:]).sum(axis=1))
    if not ((turn > 0).all() or (turn < 0).all()) or abs(turn.sum()) > math.pi:
        return None
    return bool(turn[0] < 0), i, j


__all__ = ["shortened"]
