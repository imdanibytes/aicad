"""G-code read back, line by line, as a machine's control would read it: `read_gcode(text, control)` gives the moves it makes and
everything in it that control would refuse, or would take for something other than what was meant.

It is written apart from the program that wrote the G-code, on the controls' own manuals, and it guesses at nothing: a word
it does not know is a fault. The moves are what `aicad.kits.toolpath.kernel.cutting_run` cuts the stock with, so a slip between the
toolpath and the file (a feed left at zero, a corner the control may round) is caught in the file itself.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.fab.gcode_words import gcode_lines

CHORD = 0.002  # mm: how far an arc's chords may lie off it
AXES = "XYZ"


@dataclass(frozen=True)
class Control:
    """What a control reads: its `g` and `m` codes, whether its G-code changes tools (`changes`: M6 and a length from its
    table, G43), how far an arc's two radii may differ (`arc`, mm), and how it is `named`."""

    name: str
    named: str
    g: frozenset
    m: frozenset
    changes: bool
    arc: float
    source: str


CONTROLS = {
    "linuxcnc": Control(
        "linuxcnc", "LinuxCNC",
        frozenset("0 1 2 3 4 17 21 40 43 49 53 54 61 61.1 64 80 81 82 83 73 84 90 91.1 94 98 99".split()),
        frozenset("0 1 2 3 5 6 7 8 9 30".split()), True, 0.0127, "LinuxCNC's G-code and M-code reference"),
    "grbl": Control(
        "grbl", "grbl 1.1", frozenset("0 1 2 3 4 17 21 40 49 53 54 61 80 90 91.1 94".split()),
        frozenset("0 1 2 3 5 7 8 9 30".split()), False, 0.005, "grbl 1.1's supported commands (its wiki and gcode.c)"),
}
CYCLES = {"81", "82", "83", "73", "84"}
MOTIONS = {"0", "1", "2", "3"} | CYCLES


@dataclass(frozen=True, eq=False)
class Move:
    """One stretch of travel: `path` (n, 3), the tip's points in order (an arc's chords), `rapid` or at `feed` (mm/min),
    by `tool` turning at `rpm`; `line` of the file. `blind`: it comes from where the last tool change was, so its way
    across is not known, only that it ends at the height of `path`. `taps`: a tap's way down and back."""

    path: np.ndarray
    rapid: bool
    feed: float
    tool: int | None
    rpm: float
    line: int
    blind: bool = False
    taps: bool = False

    @property
    def length(self) -> float:
        return float(np.linalg.norm(np.diff(self.path, axis=0), axis=1).sum())


@dataclass
class GcodeFile:
    """What a file does: its `moves`, and its `faults`, `(line, words)`."""

    moves: list = field(default_factory=list)
    faults: list = field(default_factory=list)

    def minutes(self, rapid: float) -> float:
        """How long the moves take, rapids at `rapid` mm/min; getting up to speed is not in it."""
        return sum(m.length / (rapid if m.rapid else m.feed) for m in self.moves if m.rapid or m.feed > 0)


def _code(value: str) -> str:
    v = float(value)
    return f"{v:g}"


def arc_points(a, b, centre, clockwise: bool) -> np.ndarray:
    """The chords of the arc (a helix, where the heights differ) from `a` to `b` about `centre` (x, y), a whole turn where they
    are one point."""
    r = math.hypot(a[0] - centre[0], a[1] - centre[1])
    t0, t1 = (math.atan2(p[1] - centre[1], p[0] - centre[0]) for p in (a, b))
    turn = (t0 - t1 if clockwise else t1 - t0) % (2 * math.pi)
    if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-9 or turn < 1e-9:
        turn = 2 * math.pi
    step = 2 * math.acos(max(1 - CHORD / max(r, CHORD), 0.0)) or 0.1
    n = max(int(math.ceil(turn / step)), 1)
    t = np.linspace(0, 1, n + 1)
    angle = t0 + (-turn if clockwise else turn) * t
    out = np.column_stack([centre[0] + r * np.cos(angle), centre[1] + r * np.sin(angle), a[2] + (b[2] - a[2]) * t])
    out[0], out[-1] = a, b
    return out


class _Reader:
    def __init__(self, control: Control, tool: int | None, blend: float):
        self.c, self.blend, self.out = control, blend, GcodeFile()
        self.at = [None, None, None]
        self.motion, self.feed, self.speed, self.on = None, None, 0.0, False
        self.tool, self.next, self.long = tool, None, not control.changes
        self.said = {"units": False, "absolute": False}
        self.cycle, self.back, self.ended, self.rounds = {}, "98", False, False
        self.line = 0

    def fault(self, words: str) -> None:
        self.out.faults.append((self.line, words))

    def read(self, text: str) -> GcodeFile:
        for self.line, raw, words in gcode_lines(text):
            if words is None:
                self.fault(f"{raw!r} can't be read")
                continue
            if self.ended:
                self.fault("it goes on after its end")
                break
            self._block(words)
        if not self.ended:
            self.fault("it has no end (M2 or M30)")
        if self.on:
            self.fault("the spindle is left turning at its end")
        return self.out

    def _block(self, words) -> None:
        g = [_code(v) for k, v in words if k == "G"]
        m = [_code(v) for k, v in words if k == "M"]
        rest = {}
        for k, v in words:
            if k in "GMN":
                continue
            if k in rest:
                self.fault(f"{k} is given twice on one line")
            rest[k] = float(v)
        for code in g:
            if code not in self.c.g:
                self.fault(f"{self.c.named} has no G{code}")
        for code in m:
            if code not in self.c.m:
                self.fault(f"{self.c.named} has no M{code}" + (": its tools are changed between files" if code == "6" else ""))
        if "S" in rest:
            self.speed = rest.pop("S")
        if "F" in rest:
            self.feed = rest.pop("F")
        if "T" in rest:
            self.next = int(rest.pop("T"))
        self._modes(g, rest)
        self._machine(m)
        if "4" in g:  # a dwell: its P is a time
            rest.pop("P", None)
        elif "53" in g:
            if not {"0"} & set(g) or set(rest) - {"Z"}:
                self.fault("G53 but for a rapid move up to the machine's own Z is not read")
            rest.clear()
            self.at[2] = None
            self.motion = "0"
        else:
            motion = [code for code in g if code in MOTIONS]
            if len(motion) > 1:
                self.fault("two motions on one line")
            if motion:
                if motion[0] in CYCLES and self.motion not in CYCLES:
                    self.cycle = {"from": self.at[2]}
                self.motion = motion[0]
            if any(k in rest for k in AXES):
                self._move(rest)
        for k in rest:
            self.fault(f"{k} means nothing here")
        if {"2", "30"} & set(m):
            self.ended = True

    def _modes(self, g, rest) -> None:
        self.said["units"] |= "21" in g
        self.said["absolute"] |= "90" in g
        for code in ("98", "99"):
            if code in g:
                self.back = code
        if "80" in g:
            self.motion = None
        if "49" in g:
            self.long = not self.c.changes
        if "43" in g and self.c.changes:
            h = rest.pop("H", self.tool)
            if h != self.tool:
                self.fault(f"it cuts with tool {self.tool} and tool {h:g}'s length (G43 H{h:g})")
            self.long = True
        if "64" in g:
            p = rest.pop("P", None)
            rest.pop("Q", None)
            if p is None or p > self.blend:
                self.fault("G64 " + ("with no P lets the control round corners by any amount" if p is None else
                                     f"P{p:g} lets the control round corners by {p:g}mm") + f": P{self.blend:g} at most here")

    def _machine(self, m) -> None:
        if "6" in m and self.c.changes:
            if self.next is None:
                self.fault("M6 names no tool")
            if self.on:
                self.fault("the tool is changed with the spindle turning")
            self.tool, self.long, self.at = self.next, False, [None, None, None]
        if "3" in m:
            if self.speed <= 0:
                self.fault("the spindle is started at no speed (S)")
            self.on = True
        if {"5", "2", "30"} & set(m):
            self.on = False

    # --- the moves --------------------------------------------------------------------------------------------------

    def _add(self, path, rapid: bool, blind=False, taps=False) -> None:
        self.out.moves.append(Move(np.asarray(path, float), rapid, 0.0 if rapid else float(self.feed or 0.0), self.tool,
                                   self.speed if self.on else 0.0, self.line, blind, taps))

    def _ready(self, cuts: bool) -> None:
        """What must have been said before the tool moves; said once each."""
        for key, ok, words in (("units", self.said["units"], "it moves before it says its units (G21)"),
                               ("absolute", self.said["absolute"], "it moves before it says its sizes are absolute (G90)"),
                               ("tool", self.tool is not None, "it moves with no tool named"),
                               ("long", self.long, f"it moves with tool {self.tool} before taking its length (G43)")):
            if not ok:
                self.fault(words)
                self.said[key] = True
                if key == "long":
                    self.long = True
        if cuts:
            if not self.on:
                self.fault("it cuts with the spindle stopped")
            if not self.feed or self.feed <= 0:
                self.fault("it cuts at no feed (F)")

    def _move(self, rest) -> None:
        to = [rest.pop(k, None) for k in AXES]
        if self.motion is None:
            self.fault("sizes with no motion (G0, G1)")
            return
        if self.motion in CYCLES:
            self._cycle(to, rest)
            return
        self._ready(self.motion != "0")
        end = [t if t is not None else p for t, p in zip(to, self.at)]
        if self.motion in ("2", "3"):
            i, j = rest.pop("I", 0.0), rest.pop("J", 0.0)
            if None in self.at or "R" in rest:
                self.fault("an arc from an unknown place, or by its radius (R), is not read")
                rest.pop("R", None)
            else:
                c = (self.at[0] + i, self.at[1] + j)
                r0, r1 = (math.hypot(p[0] - c[0], p[1] - c[1]) for p in (self.at, end))
                if r0 <= 0 or abs(r0 - r1) > max(self.c.arc, 1e-3 * r0):
                    self.fault(f"an arc whose ends are {r0:.3f} and {r1:.3f}mm from its centre")
                self._add(arc_points(self.at, end, c, self.motion == "2"), False)
        elif None in self.at:
            if self.motion != "0":
                self.fault("it cuts before it is brought anywhere (G0)")
            if end[2] is None:
                pass  # across, at the height tools are changed at
            else:
                xy = [0.0 if v is None else v for v in end[:2]]
                self._add([(*xy, end[2])], True, blind=self.at[0] is None or self.at[1] is None)
        else:
            self._add([self.at, end], self.motion == "0")
        self.at = end

    def _cycle(self, to, rest) -> None:
        """A drilling or tapping cycle, as the moves it makes; the pecks between are one way down."""
        for k in ("R", "Q", "P"):
            if k in rest:
                self.cycle[k] = rest.pop(k)
        if to[2] is not None:
            self.cycle["Z"] = to[2]
        x, y = (t if t is not None else p for t, p in zip(to[:2], self.at[:2]))
        self._ready(True)
        r, z = self.cycle.get("R"), self.cycle.get("Z")
        if None in (x, y, self.at[0], self.at[1], self.at[2], r, z) or z >= r:
            self.fault(f"G{self.motion} needs a place, its R and a Z below it")
            return
        if self.motion in ("83", "73") and self.cycle.get("Q", 0.0) <= 0:
            self.fault(f"G{self.motion} needs its peck (Q)")
        high = max(self.at[2], r)
        top = max(self.cycle.get("from") or high, r) if self.back == "98" else r
        self._add([self.at, (self.at[0], self.at[1], high), (x, y, high), (x, y, r)], True)
        self._add([(x, y, r), (x, y, z)], False, taps=self.motion == "84")
        self._add([(x, y, z), (x, y, top)], self.motion != "84", taps=self.motion == "84")
        self.at = [x, y, top]


def read_gcode(text: str, control: Control, *, tool: int | None = None, blend: float = 0.01) -> GcodeFile:
    """What `text` does on `control`. `tool`: the one in the spindle as it starts (a control that changes none). `blend`: how
    far (mm) the control may round a corner."""
    return _Reader(control, tool, blend).read(text)


__all__ = ["CONTROLS", "Control", "GcodeFile", "Move", "arc_points", "read_gcode"]
