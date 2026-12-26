"""`overload.push`: an analysis that moves a face of one part by the distance a sim says, and follows the force that takes all
the way, past the most the part carries. It writes three figures that limits read, and judges none of them:

    def build(self):
        ...
        limit(self, "push_peak", at_most=60 * N)          # a clip a thumb can push home
    def sims(self):
        yield Sim("snapped in", given(self.clip.nose, moved=(0 * mm, 0 * mm, -3 * mm)))
    def checks(self):
        yield overload.push(self.clip, held=[self.clip.root])

Each is solved on finer and finer meshes until two in a row agree, the second looking closely at where the first saw the
force peak. Pure Python: `aicad.kits.overload.kernel.pushed` meshes."""
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from aicad.analysis.plugin import FacetValue
from aicad.analysis.program import ProgramError
from aicad.checks import Declaration, Input, Measured, moved
from aicad.core.surroundings import HEAVY
from aicad.errors import caller_source
from aicad.kits.overload.ccx_run import CALCULIX, Followed, followed
from aicad.kits.overload.hardening import hardens
from aicad.kits.overload.meeting import through_itself
from aicad.kits.solid.asked import Joined, faces_of_part, joined_parts
from aicad.kits.vibration import structure_key

PEAK, MEAN, ENERGY = WRITES = ("push_peak", "push_mean", "push_energy")
STOPPED = "stopped"  # the input of a record that has no figure, with the code of why
SETTLED = 0.03  # two meshes' figures this near each other are enough
PAST = 2.0  # times the share of the way at which the force peaks: how far the next mesh is looked at closely
LEFT_OUT = "not in it: the part's sizes, how the metal hardens, and how even the part and the push are"
_KERNEL = "aicad.kits.overload.kernel.pushed"


@dataclass(frozen=True, eq=False)
class PushCase:
    """What `overload.push` solves: `cases`, the same `ccx_run.OverloadCase` on finer and finer meshes, each with its elements'
    `shares` of the first's; the `way` (mm, a vector) its faces are moved; `said` and the `assumed` inputs; or `why` there
    is nothing to solve, and the `code` of the failure that is ("": none, no sim moves the part). `ends`: the first of `cases`
    again, of the weakest metal it may be made of and of the strongest."""

    cases: tuple = ()
    shares: tuple = ()
    way: tuple = (0.0, 0.0, 0.0)
    said: str = ""
    assumed: tuple = ()
    ends: tuple = ()
    why: str = ""
    code: str = ""


@dataclass(frozen=True)
class PushFigures:
    """One way followed on one mesh: the `peak` and `mean` force along it (N), its `energy` (J), how much of the way was gone
    (mm) at the peak (`at`), how far the peak may be from the highest of the steps (`between`, N), and the last place on the
    way at which the part was clear of itself (`clear`, mm; None: all of it)."""

    peak: float
    mean: float
    energy: float
    at: float
    between: float
    clear: float | None


def read_push(case, way: np.ndarray, got: Followed) -> PushFigures:
    """The figures of `got`, `case`'s faces moved the `way` (mm, a vector)."""
    long = float(np.linalg.norm(way))
    gone, force = got.shares * long, got.force @ way / long
    work = float(np.trapezoid(force, gone))
    i = int(force.argmax())
    peak = at = None
    if 0 < i < len(force) - 1:  # the parabola through the highest step and its neighbours
        a, b, _ = np.polyfit(gone[i - 1:i + 2] - gone[i], force[i - 1:i + 2] - force[i], 2)
        if a < 0:
            peak, at = force[i] - b * b / (4 * a), gone[i] - b / (2 * a)
    if peak is None:
        peak, at = force[i], gone[i]
    clear, last = None, 0.0
    for share, shape in got.shapes:
        if len(through_itself(case.mesh, shape)):
            clear = last * long
            break
        last = share
    return PushFigures(float(peak), work / long, work / 1000, float(at), float(peak - force[i]), clear)


@dataclass(frozen=True)
class PushSolve:
    """The plugin of `overload.push`: the three figures of the assembly at `scope`, from the `PushCase` in the view `asked`."""

    scope: str
    asked: str
    source: str | None = None
    name: ClassVar[str] = "overload.push"
    version: ClassVar[int] = 2
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = WRITES
    program: ClassVar = CALCULIX

    @property
    def views(self) -> tuple:
        return (self.asked,)

    def solve(self, view) -> dict:
        key = structure_key(self.scope)
        ask, origin = view.attribute(self.asked)[key]

        def none(why: str, code: str) -> dict:  # kept as an answer: a push that can't be followed is not followed again
            stopped = (Input(STOPPED, code, "derived", "the solve"),) if code else ()
            return {f: FacetValue({}, self.name, missing={key: f"{f}[{self.scope}]: {why}"}, assumed=stopped) for f in WRITES}

        if ask.why:
            return none(ask.why, ask.code)
        way, first, was, now, last, answer = np.array(ask.way), None, None, None, np.inf, None
        long = float(np.linalg.norm(way))
        for case, share in zip(ask.cases, ask.shares):
            closely = 1.0 if now is None else min(1.0, PAST * now.at / long)
            try:
                answer = followed(case, closely)
            except ProgramError as err:
                if err.code != "program-unsettled":
                    raise
                if was is None:
                    return none(str(err), err.code)
                break  # too fine to solve: the two before it stand, and their range says how far they may be out
            was, now, left, last = now, read_push(case, way, answer.value), share / (last - share), share
            first = first or now
            if was is not None and all(abs(a - b) <= SETTLED * abs(b) for a, b in _figures(was, now)):
                break
        doubt, ends = "", []
        for case, metal in zip(ask.ends, ("weakest", "strongest")):
            try:
                ends.append(read_push(case, way, followed(case, 1.0).value))
            except ProgramError as err:
                if err.code != "program-unsettled":
                    raise
                doubt = f"of the {metal} metal it may be made of, it can't be followed: {err}"
        shares = [(1.0, 1.0, 1.0), *(tuple(b / a if a else 1.0 for a, b in _figures(first, end)) for end in ends)]
        clear = min((f.clear for f in (now, *ends) if f.clear is not None), default=None)
        if clear is not None:
            doubt = (f"{clear:.3g}mm of the {long:g}mm on, the part runs into itself, which is not followed here: it goes on through "
                     f"itself, and the force from there on is not a real one's")
        words = f"{ask.said}: the force peaks {now.at:.3g}mm along the way" + (", at its end" if now.at >= long else "")
        out = {}
        for facet, (a, b), by in zip(WRITES, _figures(was, now), zip(*shares)):
            off = abs(a - b) * max(left, 1.0) + (now.between if facet == PEAK else 0.0)
            metal = f"the metal's strength by {min(by) - 1:+.1%} to {max(by) - 1:+.1%}, " if ask.ends else ""
            inputs = (Input("push", words, "derived", "the solve"),
                      Input("range", f"{metal}the meshes by {off / abs(b) if b else 0.0:.1%} either way; {LEFT_OUT}", "derived", "the solve"),
                      *ask.assumed, *answer.inputs[1:])  # which version ran, the core says
            out[facet] = FacetValue({key: b}, self.name, {key: origin}, inputs, bands={key: ((b - off) * min(by), (b + off) * max(by))},
                                    doubts={key: doubt} if doubt else {})
        return out


def _figures(a: PushFigures, b: PushFigures) -> tuple:
    return (a.peak, b.peak), (a.mean, b.mean), (a.energy, b.energy)


@dataclass(frozen=True, eq=False)
class Pushed(Joined, Declaration):
    """`overload.push(...)`'s declaration (`solid.asked.Joined`): the three figures of the checking assembly, in each case."""

    surrounded_by = (HEAVY,)
    measured_by = Measured(f"{_KERNEL}:measure_push")
    curve: tuple = ()
    free: tuple = ()
    analysis = True
    follows = True
    typical_seconds = 600.0

    def said(self) -> tuple:
        return (*super().said(), self.curve, tuple(map(str, self.free)))

    def default_name(self) -> str:
        return f"overload.push({self.parts[0].name})"


def push(part, *, held, free=(), mirrors=(), slides=(), curve=None, name: str | None = None,
         runs_at: str | None = None) -> Pushed:
    """The force it takes to move a face of `part`, `held` fast by those of its face ports, as far as each of this assembly's
    `sims()` says (`given(self.clip.nose, moved=(0 * mm, 0 * mm, -3 * mm))`), however it bends, buckles and yields on the
    way: `push_peak`, the most (N), `push_mean`, the average (N), and `push_energy`, the work it takes (J), all along that
    way, as figures of this assembly for a `limit`. The face is gripped: it keeps its shape and turns nowhere; one that is
    `free` is pushed evenly, that far on average, and may turn, and slide across the way, as a clip's nose does. `mirrors`:
    a face port on each plane the whole is alike across, where only a piece of it is drawn; the figures are the piece's.
    `slides`: face ports that move only straight out of themselves. `curve`: how the metal hardens, as
    `overload.carries_ok`'s."""
    line = caller_source()
    asked = joined_parts("overload.push", (part,), None, held, None, 0.0, (), (), line, mirrors, slides)
    return moved(Pushed(**asked, free=faces_of_part("overload.push", "free", free, "that may turn and slide as they are moved", line),
                        curve=hardens("overload.push", curve, line), name=name, source=line, function="overload.push"),
                 runs_at)


__all__ = ["ENERGY", "MEAN", "PEAK", "WRITES", "PushCase", "PushFigures", "PushSolve", "Pushed", "push", "read_push"]
