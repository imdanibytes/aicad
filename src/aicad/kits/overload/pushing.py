"""`overload.push`: an analysis that moves a face of a part by the distance a sim says, past or against the others it is asked
about, and follows the force that takes all the way, past the most the parts carry. It writes four figures that limits read,
and judges none of them:

    def build(self):
        ...
        limit(self, "push_peak", at_most=60 * N)          # a clip a thumb can push home
        limit(self, "push_used", at_most=1)               # and that doesn't break on the way
    def sims(self):
        yield Sim("snapped in", given(self.clip.root, moved=(0 * mm, 0 * mm, -6 * mm)))
    def checks(self):
        yield overload.push(self.clip, self.box, held=[self.box.back])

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
from aicad.kits.overload.meeting import edges_cross, sharp_edges, through_itself, whose
from aicad.kits.solid.asked import Joined, faces_of_part, joined_parts
from aicad.kits.solid.peaks import MORE
from aicad.kits.vibration import structure_key

PEAK, MEAN, ENERGY, USED = WRITES = ("push_peak", "push_mean", "push_energy", "push_used")
UNITS = ("N", "N", "J", "")
STOPPED = "stopped"  # the input of a record that has no figure, with the code of why
SETTLED = 0.03  # two meshes' figures this near each other are enough
PAST = 2.0  # times the share of the way at which the force peaks: how far the next mesh is looked at closely
LEFT_OUT = "not in it: the parts' sizes, how a metal hardens, friction, and how even the parts and the push are"
BROKE = "a print is past what it bears: it breaks there, and nothing from there on is a real part's"
_KERNEL = "aicad.kits.overload.kernel.pushed"


@dataclass(frozen=True, eq=False)
class PushCase:
    """What `overload.push` solves: `cases`, the same `ccx_run.OverloadCase` on finer and finer meshes, each with its elements'
    `shares` of the first's; the `way` (mm, a vector) its faces are moved; `said` and the `assumed` inputs; or `why` there
    is nothing to solve, and the `code` of the failure that is ("": none, no sim moves a part). `ends`: the first of `cases`
    again, of the weakest or softest material it may be made of and of the strongest or stiffest. `bears`: each of `cases`'
    `worn.Bearer`."""

    cases: tuple = ()
    shares: tuple = ()
    way: tuple = (0.0, 0.0, 0.0)
    said: str = ""
    assumed: tuple = ()
    ends: tuple = ()
    bears: tuple = ()
    why: str = ""
    code: str = ""


@dataclass(frozen=True)
class PushFigures:
    """One way followed on one mesh: the `peak` and `mean` force along it (N), its `energy` (J), how much of the way was gone
    (mm) at the peak (`at`), how far the peak may be from the highest of the steps (`between`, N), `used`, the most of what it may
    bear that a part uses on the way, in words `where`, and `corner`, the same at a sharp inside corner; `doubt`, `(the last
    place on the way, mm, at which all was well, what came then)`, or None."""

    peak: float
    mean: float
    energy: float
    at: float
    between: float
    used: float = 0.0
    where: str = ""
    corner: float = 0.0
    doubt: tuple | None = None
    broke: bool = False


def _wrong(case, way: np.ndarray, shape, bare: float, edges) -> str:
    """What of `case` at `shape` no real part shows, or ""."""
    if len(through_itself(case.mesh, shape.moved)):
        return "a part runs into itself, which is not followed here: it goes on through, and the force from there on is not a real one's"
    if edges is not None and edges_cross(case.mesh, edges, shape.moved, way / np.linalg.norm(way), 2 * case.glide):
        return ("a sharp edge of one part passes over a sharp edge of another, where the force has a spike that no real part "
                "shows: draw the rounding both have as made")
    return BROKE if bare > 1 else ""


def read_push(case, way: np.ndarray, got: Followed, bears=None) -> PushFigures:
    """The figures of `got`, `case`'s faces moved the `way` (mm, a vector), its parts bearing what `bears` (`worn.Bearer`) says."""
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
    edges = sharp_edges(case.mesh, case.fast) if len(case.stuff) > 1 else None
    used, corner, where, doubt, broke, last = 0.0, 0.0, "", None, False, 0.0
    for shape in got.shapes:
        bare = 0.0
        if bears is not None:
            most, node, sharp, _, bare = bears.used(case, shape)
            corner = max(corner, sharp)
            if most > used:
                used, on = most, case.mesh.points[node]
                where = (f"{bears.names[whose(case.mesh)[node]]} at ({', '.join(f'{x:.4g}' for x in on)}), {shape.share * long:.3g}mm "
                         f"along the way")
        if doubt is None and (wrong := _wrong(case, way, shape, bare, edges)):
            doubt, broke = (last * long, wrong), wrong == BROKE
        last = shape.share
    return PushFigures(float(peak), work / long, work / 1000, float(at), float(peak - force[i]), used, where, corner, doubt, broke)


@dataclass(frozen=True)
class PushSolve:
    """The plugin of `overload.push`: the four figures of the assembly at `scope`, from the `PushCase` in the view `asked`."""

    scope: str
    asked: str
    source: str | None = None
    name: ClassVar[str] = "overload.push"
    version: ClassVar[int] = 4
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
        for case, share, bears in zip(ask.cases, ask.shares, ask.bears):
            closely = 1.0 if now is None else min(1.0, PAST * now.at / long)
            try:
                answer = followed(case, closely)
            except ProgramError as err:
                if err.code != "program-unsettled":
                    raise
                if was is None:
                    return none(str(err), err.code)
                break  # too fine to solve: the two before it stand, and their range says how far they may be out
            was, now, left, last = now, read_push(case, way, answer.value, bears), share / (last - share), share
            first = first or now
            if was is not None and all(abs(a - b) <= SETTLED * abs(b) for a, b in _figures(was, now)):
                break
        doubt, broke, ends = "", False, []
        for case, end in zip(ask.ends, ("weakest", "strongest")):
            try:
                ends.append(read_push(case, way, followed(case, 1.0).value, ask.bears[0]))
            except ProgramError as err:
                if err.code != "program-unsettled":
                    raise
                doubt = f"of the {end} material it may be made of, it can't be followed: {err}"
        shares = [(1.0,) * len(WRITES), *(tuple(b / a if a else 1.0 for a, b in _figures(first, end)) for end in ends)]
        if wrongs := [f.doubt for f in (now, *ends) if f.doubt is not None]:
            clear, wrong = min(wrongs)
            broke = not doubt and all(f.broke for f in (now, *ends) if f.doubt is not None)  # what it used is still what it used
            doubt = f"{clear:.3g}mm of the {long:g}mm on, {wrong}"
        words = f"{ask.said}: the force peaks {now.at:.3g}mm along the way" + (", at its end" if now.at >= long else "")
        worst = f"the most used is {now.where}" + (f"; at a sharp inside corner {now.corner:.2g}, and more on any finer mesh: draw its fillet"
                                                   if now.corner > now.used else "")
        out = {}
        for facet, (a, b), by in zip(WRITES, _figures(was, now), zip(*shares)):
            off = abs(a - b) * max(left, 1.0) + (now.between if facet == PEAK else 0.0)
            low, high = (b - off) * min(by), (b + off) * max(by)
            if facet == USED:
                high = max(high, MORE * now.corner)
            metal = f"the material by {min(by) - 1:+.1%} to {max(by) - 1:+.1%}, " if ask.ends else ""
            inputs = (Input("push", words, "derived", "the solve"), Input("used", worst, "derived", "the solve"),
                      Input("range", f"{metal}the meshes by {off / abs(b) if b else 0.0:.1%} either way; {LEFT_OUT}", "derived", "the solve"),
                      *ask.assumed, *answer.inputs[1:])  # which version ran, the core says
            out[facet] = FacetValue({key: b}, self.name, {key: origin}, inputs, bands={key: (low, high)},
                                    doubts={key: doubt} if doubt and not (broke and facet == USED) else {})
        return out


def _figures(a: PushFigures, b: PushFigures) -> tuple:
    return (a.peak, b.peak), (a.mean, b.mean), (a.energy, b.energy), (a.used, b.used)


@dataclass(frozen=True, eq=False)
class Pushed(Joined, Declaration):
    """`overload.push(...)`'s declaration (`solid.asked.Joined`): the four figures of the checking assembly, in each case."""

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
        return f"overload.push({', '.join(p.name for p in self.parts)})"


def push(*parts, held, free=(), mirrors=(), slides=(), curve=None, friction: float = 0.15, name: str | None = None,
         runs_at: str | None = None) -> Pushed:
    """The force it takes to move a face of one of `parts`, `held` fast by those of their face ports, as far as each of this
    assembly's `sims()` says (`given(self.clip.root, moved=(0 * mm, 0 * mm, -6 * mm))`), however they bend, buckle, yield and
    press on each other on the way: `push_peak`, the most (N), `push_mean`, the average (N), `push_energy`, the work it takes
    (J), and `push_used`, the most of its strength that a part uses, 1 being all of it, all along that way, as figures of this
    assembly for a `limit`. The face is gripped: it keeps its shape and turns nowhere; one that is `free` is pushed evenly,
    that far on average, and may turn, and slide across the way. Each part is held or moved by a face of its own; where two
    meet they rub with `friction`. A metal yields; a print never does here: it is held to its strength along its layers and
    across them, with aicad's safety factor for a load soon gone. `mirrors`: a face port on each plane the whole is alike
    across, where only a piece of it is drawn; the forces are the piece's. `slides`: face ports that move only straight out of
    themselves. `curve`: how the metal hardens, as `overload.carries_ok`'s."""
    line = caller_source()
    asked = joined_parts("overload.push", parts, None, held, None, friction, (), (), line, mirrors, slides)
    return moved(Pushed(**asked, free=faces_of_part("overload.push", "free", free, "that may turn and slide as they are moved", line),
                        curve=hardens("overload.push", curve, parts, line), name=name, source=line, function="overload.push"),
                 runs_at)


__all__ = ["ENERGY", "MEAN", "PEAK", "UNITS", "USED", "WRITES", "PushCase", "PushFigures", "PushSolve", "Pushed", "push", "read_push"]
