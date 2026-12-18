"""Ties between motions (one motion state, W2 spec §2.1): `mech.tie(driven, to=driver, ratio=1.0, phase=0)` makes the
driven motion's coordinate a function of the driver's, `ratio * driver + phase`, so a mechanism has one free
coordinate per family of tied motions and every reader moves the whole family at once (`aicad.mechanism.Mech`).

    mech.tie(self.intake_cams, to=self.cycle, ratio=0.5, phase=-20 * deg)
    mech.tie(self.outer_rotor_turn, to=self.cycle, ratio=8 / 9)        # a Swing turned at a ratio
    mech.tie(self.feed, to=self.screw_turn, ratio=5 / 360)              # mm per deg: a slide on a screw

`phase` is in the driven coordinate's unit (an angle, or a length for a `Slide`; a plain 0 for none), `ratio` a plain
number in the driven unit per the driver's, required when the two units differ. Any posed motion ties, as driven or
driver: a `Slide`, a `Swing`, a `Linkage`, a `CamDrive` (a cam timed to a crank: `mech.tie(cams, to=cycle, ratio=0.5,
phase=timing)`). A `Spin`, a `Train`, a gear pair and a `Follower` keep their own proofs and are refused at either
end.

The tie is recorded on both (`driver.ties`, in order; `driven.tie`), and the driven motion takes its built value and
range from the driver through it: `at` becomes `ratio * driver.at + phase`, the range the driver's mapped. Where its
parts already stand must be that: a given `at=`, and a `Swing` or `Slide` made with its own range and no `at=` (its
part stands at the range's low end), else it is refused, as every pose of it would be off. A `Slide` keeps its own
range, its rails', and is refused where the mapped range leaves it; a `Swing` may be made with `range=None` to be
tied (untied, it is refused where it is first used). A tied `Linkage` must assemble over the whole range it is given.

Refused (`bad-tie`, `TieError`), each naming the fix: a motion tied twice, to itself, or round a cycle; a unit change
with no ratio; and a tie made too late: after either motion was read by a check (`kinematics()`: a sweep, a pose, an
animation read the state untied), or one that moves a linkage's or cam drive's build pose after its `place()` stood
its parts there. Ties belong to the build that makes the motions, before anything reads them.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.checks import short_name
from aicad.core.part import export_target
from aicad.core.units import Quantity, value_text
from aicad.errors import AicadError, caller_source
from aicad.kits.mech.cam_drive import CamDrive
from aicad.kits.mech.linkage import Linkage
from aicad.kits.mech.slide import Exported, Slide
from aicad.kits.mech.spin import Spin
from aicad.kits.mech.swing import Follower, Swing
from aicad.kits.mech.tie_state import READ, STOOD, TOL, root
from aicad.kits.mech.train import Train

class TieError(AicadError):
    """A tie refused at its line, with the fix (`bad-tie`)."""

    code = "bad-tie"


@dataclass(frozen=True, eq=False)
class MotionTie:
    """`driven`'s coordinate is `ratio * driver's + phase` (`phase` in the driven coordinate's unit: deg or mm)."""

    driven: object
    driver: object
    ratio: float
    phase: float
    source: object = None

    def __repr__(self) -> str:
        return (f"MotionTie({_name(self.driven)} = {self.ratio:g} x {_name(self.driver)} + "
                f"{self.phase:g}{_unit(self.driven)})")

    def text(self) -> str:
        """`intake at 0.5x + -20deg`: the driven motion as it follows its driver, for a pass message."""
        return f"{_name(self.driven)} at {self.ratio:g}x + {self.phase:g}{_unit(self.driven)}"

    def value(self, x: float) -> float:
        """The driven coordinate at driver value `x`."""
        return self.ratio * x + self.phase


def _tieable(motion) -> bool:
    """A Slide, Swing, Linkage or CamDrive: a posed motion with a unit to tie in (`Exported.tie_unit`)."""
    return isinstance(motion, Exported) and motion.tie_unit is not None


def _name(motion) -> str:
    """A linkage's or a cam drive's own name, else its part's."""
    return motion.name if isinstance(motion, (Linkage, CamDrive)) else short_name(motion.part)


def _unit(motion) -> str:
    return motion.tie_unit


def _dimension(motion) -> str:
    return "length" if _unit(motion) == "mm" else "angle"


def _refuse_kind(motion, end: str, source) -> None:
    """Refuse a motion that does not tie, naming why."""
    if _tieable(motion):
        return
    what = type(motion).__name__
    if isinstance(motion, (Spin, Train)) or what in ("Mesh", "WormPair", "Planetary", "RackSpec"):
        raise TieError(f"tie {end}: a {what} keeps its own proof (its envelope, or its members' poses by its ratio) "
                       f"and ties to nothing: tie a Slide, Swing, Linkage or CamDrive (a part turned at a ratio is a "
                       f"Swing, range=None, tied)", source=source)
    if isinstance(motion, Follower):
        raise TieError(f"tie {end}: a Follower is solved against the swing it rides on, not moved by a coordinate: "
                       f"tie its swing", source=source)
    raise TieError(f"tie {end} is a posed motion, a mech.Slide, Swing, Linkage or CamDrive (or a motion port "
                   f"exporting one), got {value_text(motion)}", source=source)


def tie(driven, to, ratio=None, phase=0):
    """`mech.tie(driven, to=driver, ratio=1.0, phase=0)`: the module docstring. Returns the `MotionTie`."""
    source = caller_source()
    driven, driver = export_target(driven), export_target(to)
    _refuse_kind(driven, "driven", source)
    _refuse_kind(driver, "to", source)
    if driven is driver:
        raise TieError(f"tie: {_name(driven)} is tied to itself: a tie's driver is another motion", source=source)
    if driven.tie is not None:
        raise TieError(f"tie: {_name(driven)} is tied already, to {_name(driven.tie.driver)} (at "
                       f"{driven.tie.source}): a motion follows one driver; tie the other one to it instead",
                       source=source)
    up = driver
    while up is not None:
        if up is driven:
            raise TieError(f"tie: {_name(driver)} follows {_name(driven)} already (through its ties), so tying "
                           f"{_name(driven)} to it would close a loop: one motion of the family is free, the rest "
                           f"tied down from it", source=source)
        up = up.tie.driver if up.tie is not None else None
    for m in (driven, driver):
        if m in READ:
            raise TieError(f"tie: {_name(m)} was read by a check already (a sweep, a pose or an animation saw it "
                           f"untied): make the tie in the build() that makes the motions, before any check reads "
                           f"them", source=source)
    if ratio is None:
        if _unit(driven) != _unit(driver):
            raise TieError(f"tie: {_name(driven)} moves in {_unit(driven)} and {_name(driver)} in {_unit(driver)}: "
                           f"give the ratio across the units (ratio=5 / 360: {_unit(driven)} per {_unit(driver)})",
                           source=source)
        ratio = 1.0
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not math.isfinite(ratio) or ratio == 0:
        raise TieError(f"tie ratio is a plain number other than 0, the driven coordinate's {_unit(driven)} per the "
                       f"driver's {_unit(driver)} (0.5: half the crank's turn), got {value_text(ratio)}",
                       source=source)
    if isinstance(phase, Quantity):
        if phase.dim != _dimension(driven):
            raise TieError(f"tie phase is in {_name(driven)}'s unit, an {_dimension(driven)} "
                           f"({'-20*deg' if _unit(driven) == 'deg' else '5*mm'}), got {value_text(phase)}",
                           source=source)
        phase = phase.value
    elif isinstance(phase, (int, float)) and not isinstance(phase, bool) and phase == 0:
        phase = 0.0
    else:
        raise TieError(f"tie phase is an {_dimension(driven)} in {_name(driven)}'s unit "
                       f"({'-20*deg' if _unit(driven) == 'deg' else '5*mm'}), or 0, got {value_text(phase)}",
                       source=source)
    if not math.isfinite(phase):
        raise TieError(f"tie phase is finite, got {value_text(phase)}", source=source)
    made = MotionTie(driven, driver, float(ratio), float(phase), source)
    _follow(made, source)  # checked whole before anything is set: a refusal leaves every motion as it was
    driver.ties.append(made)
    driven.tie = made
    return made


def _below(m, r: float, p: float) -> list:
    """`[(motion, r, p)]`: `m` at `r * root + p`, then every motion tied down from it, each composed through its tie."""
    out = [(m, r, p)]
    for t in m.ties:
        out += _below(t.driven, r * t.ratio, p * t.ratio + t.phase)
    return out


def _follow(t: MotionTie, source) -> None:
    """Set the driven motion's built value and range from the driver's root through the tie (the module docstring),
    and every motion tied down from it in turn; each checked (`_check`) before any is set. Nothing is set while the
    root has no range yet (a Swing of range=None, to be tied itself: its own tie sets them all)."""
    top, r, p = root(t.driver)
    family = _below(t.driven, r * t.ratio, p * t.ratio + t.phase)
    if top.lo is None or top.at is None:
        return
    states = []
    for m, rm, pm in family:
        a, b = rm * top.lo + pm, rm * top.hi + pm
        states.append((m, min(a, b), max(a, b), rm * top.at + pm))
    for m, lo, hi, at in states:
        _check(m, lo, hi, at, t, source)
    for m, lo, hi, at in states:
        _set(m, lo, hi, at)


TIE_SAMPLES = 24  # a tied linkage is solved at this many intervals of the range its tie gives it (both ends)


def _check(m, lo: float, hi: float, at: float, t: MotionTie, source) -> None:
    unit = _unit(m)
    if m in READ:
        raise TieError(f"tie: {_name(m)}, which the tie would move, was read by a check already (a sweep, a pose or "
                       f"an animation saw it untied): make the tie in the build() that makes the motions, before any "
                       f"check reads them", source=source)
    stands = STOOD.get(m)
    moved = stands is not None and abs(stands - at) > TOL * max(1.0, abs(at))
    if isinstance(m, (Linkage, CamDrive)) and moved:
        raise TieError(f"tie: {_name(m)}'s place() stood its parts at {stands:g}{unit} already, and the tie builds "
                       f"it at {at:g}{unit}: make the tie before {_name(m)}.place()", source=source)
    if m.at_value is not None and m.at is not None and abs(m.at - at) > TOL * max(1.0, abs(at)):
        raise TieError(f"tie: {_name(m)} was given at={m.at:g}{unit}, and the tie builds it at {at:g}{unit} "
                       f"(where {_name(t.driver)} is built, through the tie): leave at= out (a tied motion is built "
                       f"where its driver puts it), or change the phase", source=source)
    if isinstance(m, (Swing, Slide)) and moved:  # its part stands at the low end of its own range, as made
        fix = ("make it with range=None (a tied swing takes its range and build angle from its tie)"
               if isinstance(m, Swing) else "change the phase")
        raise TieError(f"tie: {_name(m)} is built at {stands:g}{unit}, the low end of its own range (no at= given: "
                       f"its part stands there as built), and the tie builds it at {at:g}{unit} (where "
                       f"{_name(t.driver)} is built, through the tie): give it at={at:g}{unit} if its part stands "
                       f"there, or {fix}", source=source)
    if isinstance(m, Slide) and (lo < m.lo - TOL or hi > m.hi + TOL):
        raise TieError(f"tie: {_name(m)} would run {lo:g} to {hi:g}{unit} as {_name(t.driver)} runs its range, past "
                       f"its own range {m.lo:g} to {m.hi:g}mm (its rails'): a smaller ratio or another phase, or a "
                       f"shorter range on {_name(t.driver)}", source=source)
    if isinstance(m, Linkage):  # refused now, at the tie's line, where it does not close over the range it is given
        for x in (at, *(lo + (hi - lo) * k / TIE_SAMPLES for k in range(TIE_SAMPLES + 1))):
            try:
                m.closes(x)
            except AicadError as e:
                raise TieError(f"tie: {_name(m)} would run {lo:g} to {hi:g}{unit} as {_name(t.driver)} runs its "
                               f"range, and does not assemble at {x:g}{unit} ({e.message}): a smaller ratio or another phase, "
                               f"or a shorter range on {_name(t.driver)}", source=source) from None


def _set(m, lo: float, hi: float, at: float) -> None:
    if not isinstance(m, Slide):  # a slide keeps its own range, its rails'
        m.lo, m.hi = lo, hi
    m.at, m.at_value = at, None
