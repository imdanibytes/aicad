"""`tip_ok(tip, work, load=, within= or k=, by=[slides])` (R2 spec §4): the tool tip's stiffness against the work, over
the machine's poses, as a band with its terms ranked, a three-way verdict and the target it was judged against.
Measured by `aicad.kernel.tip`.

    cut = cutting_force("hardwood", self.x.cutter, fz=0.04*mm, ap=2.5*mm, ae=6.35*mm)
    yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30*N, cut=cut, within=0.1*mm,
                      by=[self.x.travel, self.y.travel, self.x.ztravel])

The loop is loaded at `load` (the design point, or the cut's mean where that is more): a frame whose modes sit under
tooth passing responds to the mean force. The cutter, its own mode far above, deflects with the cut's peak: its term
is read at the peak (its spring divided by peak/load, exact for the series spring at the tip; the R1 research's
"Router drive parts and tool tip" report, R2 fix B2).

R3 (spec §5): `measured=` a dial test of the built machine, `mech.Dial(along="x", moved=0.06*mm, force=50*N,
resolution=0.01*mm, at=None)` or a list, one a direction: the joint terms' stiffness is fitted by one factor so the
band's centre reads the dial at its pose (`kernel.tip_calibrate`), and the check reads the joints on that factor's
interval, every other term on its own band.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, check_part, declares, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Port, export_target
from aicad.core.units import Quantity, force_text, require, value_text
from aicad.errors import caller_source

# the research's derived targets, k = F/δ (spec §4 "Inputs"): what a missing target is pointed at
TARGETS = ("wood ±0.1mm at 25N is 0.25 N/µm (within=0.1*mm with load=25*N)",
           "aluminium ±0.025mm at 15N is 0.6 N/µm (within=0.025*mm with load=15*N)")


def _bad(message: str, source) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


@dataclass(frozen=True, eq=False)
class TipOk(Declaration):
    """`tip_ok(...)`'s declaration: `tip` a frame port (a cutter's tip), `work` the part the work is held on,
    `loads` ((label, direction (x, y, z) in the checking assembly's axes, force N), ...) applied in turn at the tip
    and, equal and opposite, at the tip's point carried into the work, the target `within` (a length) or `k` (a
    stiffness), the `slides` that move the tip and the work (the poses: each at its two ends and its middle, a
    vertical one at its lowest only), or `poses` ((label, ((slide, position mm), ...)), ...) given by `at=`, and
    `torque` the tightening torque of every face-to-face joint no `screw_fits(torque=)` names; `peak` the cutter's
    term's factors (along the tool, across it), each at least 1: its spring divided by them, so it deflects with the
    cut's peak while the loop carries the load (() when no cut is given), and `peak_text` their words; `teeth_text`
    the cut's effective teeth with the runout that decided them and where it comes from ("assumed:" where the
    research's 30µm is), and its provenance, for the record (fix-B2-rereview m7); `teeth` the cut's effective teeth
    and `runout` its runout (mm), which the cutter's fix reads (R2 fix H1, the final review's I3: a higher feed or a
    lower-runout collet is offered only where it lowers the peak), None with no cut."""

    measured_by = Measured("aicad.kernel.tip:run_tip_ok")

    tip: object = None
    work: object = None
    loads: tuple = ()
    within: Quantity | None = None
    k: Quantity | None = None
    slides: tuple = ()
    poses: tuple = ()
    torque: Quantity | None = None
    load_text: str = ""
    peak: tuple = ()
    peak_text: str = ""
    teeth_text: tuple = ()  # (words, provenance): the cut's effective teeth and the runout that decided them
    teeth: int | None = None  # the cut's effective teeth (1: one effective tooth), None with no cut
    runout: float | None = None  # mm: the runout that decided them
    measured: tuple = ()  # R3: the dial tests (`Dial`s, each `at` read as `_dial_pose`), one a direction

    def default_name(self) -> str:
        return f"tip_ok({short_name(self.tip.owner)}.{self.tip.name}, {short_name(self.work)})"

    def depends_on(self, declared: list) -> list:
        """The `screw_fits(torque=)` of the same checks(): the joints' preloads (`kernel.tip._torques`)."""
        from aicad.checks import ScrewFits

        return [d for d in declared if isinstance(d, ScrewFits) and d.torque is not None]

    @property
    def force(self) -> float:
        """The largest of its loads (N)."""
        return max(f for _, _, f in self.loads)

    @property
    def target(self) -> float:
        """Its target stiffness (N/mm): k, or the largest load over `within`."""
        return self.k.value if self.k is not None else self.force / self.within.value


@dataclass(frozen=True, kw_only=True)
class Dial:
    """A dial test of the built machine (R3 spec §5), for `tip_ok(..., measured=)`: the tip moved `moved` (a length)
    relative to the work under `force` (a force) pushed `along` one of the check's directions ("x", "y" or "z"), read
    on a dial of `resolution` (its smallest division, a length), at the pose `at`: a slide's `to()` (or a tuple of
    them) naming one of the check's poses, a pose's label as its report prints it, or None, the check's first pose.

        yield mech.tip_ok(..., measured=[mech.Dial(along="x", moved=0.06*mm, force=50*N, resolution=0.01*mm)])

    Its reading fits the joint terms' stiffness by one factor (`aicad help stiffness`)."""

    along: str = ""
    moved: object = None
    force: object = None
    resolution: object = None
    at: object = None


def _measured(measured, loads: tuple, source) -> tuple:
    """`measured=` as a tuple of `Dial`s with their quantities checked and each `at` read (`_dial_pose`): a Dial or a
    list of them, one a direction the check loads."""
    if measured is None:
        return ()
    dials = list(measured) if isinstance(measured, (list, tuple)) else [measured]
    labels = [label for label, _, _ in loads]
    example = "measured=[mech.Dial(along=\"x\", moved=0.06*mm, force=50*N, resolution=0.01*mm)]"
    out, seen = [], set()
    for dial in dials:
        if not isinstance(dial, Dial):
            raise _bad(f"tip_ok measured= is a mech.Dial or a list of them, one a direction ({example}), got "
                       f"{value_text(dial)}", source)
        if dial.along not in labels or dial.along.startswith("along "):
            raise _bad(f"tip_ok measured= Dial along= is one of the directions this check loads "
                       f"({', '.join(lb for lb in labels if not lb.startswith('along ')) or 'none: a vector load'}"
                       f"), got {value_text(dial.along)}: {example}", source)
        if dial.along in seen:
            raise _bad(f"tip_ok measured= has two dials along {dial.along}: one a direction (calibration fits one "
                       f"factor a direction)", source)
        seen.add(dial.along)
        moved = require(dial.moved, "length", "tip_ok measured= Dial moved= (how far the tip moved: moved=0.06*mm)",
                        source)
        force = require(dial.force, "force", "tip_ok measured= Dial force= (the force pushed: force=50*N)", source)
        res = require(dial.resolution, "length", "tip_ok measured= Dial resolution= (the dial's smallest division: "
                      "resolution=0.01*mm)", source)
        for what, q in (("moved", moved), ("force", force), ("resolution", res)):
            if not q.value > 0:
                raise _bad(f"tip_ok measured= Dial {what}= is over 0, got {q}", source)
        if res.value > moved.value / 2:
            raise _bad(f"tip_ok measured= along {dial.along}: a dial of {res} resolution can't read {moved} to "
                       f"calibrate the joints (its resolution is over half its reading): a finer dial (0.001*mm), or a "
                       f"larger force so the tip moves at least twice the resolution (resolution= at most moved=/2)",
                       source)
        out.append(Dial(along=dial.along, moved=moved, force=force, resolution=res, at=_dial_pose(dial.at, source)))
    return tuple(out)


def _dial_pose(at, source):
    """A dial's `at`: None (the check's first pose), a pose's label (a str, as the report prints it), or a slide's
    `to()` or a tuple of them read as `_poses` reads one (`(label, ((slide, position mm), ...))`), matched against the
    check's poses when it is measured."""
    if at is None or isinstance(at, str):
        return at
    if isinstance(at, list):
        raise _bad("tip_ok measured= Dial at= is one pose: a slide's to() (self.x.travel.to(150*mm)), a tuple of "
                   "them, or the pose's label as the report prints it", source)
    return _poses(at, source)[0]


def _loads(load, source) -> tuple[tuple, str]:
    """`load` as `((label, direction, force), ...)` and its words: a force along x, y and z in turn; a `Cut`
    (`cutting_force`) its in-plane resultant along x and along y and its axial force along z; a `Load` or a vector
    (x, y, z) that direction only."""
    from aicad.parts.cutting import Cut
    from aicad.structure.holds import Load

    if isinstance(load, Quantity) and load.dim == "force":
        f = load.value
        if not f > 0:
            raise _bad(f"tip_ok load is a force over 0, the cut you design to, got {load}", source)
        return tuple((axis, d, f) for axis, d in (("x", (1.0, 0, 0)), ("y", (0, 1.0, 0)), ("z", (0, 0, 1.0)))), \
            f"{load} along x, y and z in turn"
    if isinstance(load, Cut):
        r = (load.feed.value ** 2 + load.across.value ** 2) ** 0.5
        if not r > 0:
            raise _bad("tip_ok load: this cut has no force across the tool", source)
        out = [("x", (1.0, 0, 0), r), ("y", (0, 1.0, 0), r)]
        if load.axial.value > 0:
            out.append(("z", (0, 0, 1.0), load.axial.value))
        return tuple(out), (f"the cut's {Quantity(r, 'force')} across the tool along x and y, its "
                            f"{load.axial} along z")
    vector = load.force if isinstance(load, Load) else load
    if isinstance(vector, (tuple, list)) and len(vector) == 3:
        comps = [require(c, "force", "tip_ok load's components", source).value for c in vector]
        f = sum(c * c for c in comps) ** 0.5
        if not f > 0:
            raise _bad("tip_ok load: a vector of no force", source)
        return (("along it", tuple(c / f for c in comps), f),), f"{_n(f)} along ({', '.join(f'{c / f:.3g}' for c in comps)})"
    raise _bad(f"tip_ok load is a force (load=30*N, along x, y and z in turn), a Cut from cutting_force, or a Load "
               f"or (x, y, z) force vector (that direction only), got {value_text(load)}", source)


def _n(force: float) -> str:
    return force_text(Quantity(force, "force"))


def _peak(loads: tuple, text: str, load, cut, source) -> tuple[tuple, str, tuple, str]:
    """`(loads, words, peak factors (along the tool, across it), their words)`: the loop at the load, or at the cut's
    mean where that is more; the cutter at the cut's peak (R2 fix B2: the frame responds to the mean, the cutter to
    the peak). A `Cut` load carries its own peak; `cut=` gives it beside a force or a vector."""
    from aicad.parts.cutting import AXIAL, RADIAL, Cut

    if cut is not None and not isinstance(cut, Cut):
        raise _bad(f"tip_ok cut is a Cut from cutting_force, the cut whose peak the cutter deflects with "
                   f"(cut=cutting_force(\"hardwood\", cutter, fz=0.04*mm, ap=2.5*mm, ae=6.35*mm)), got "
                   f"{value_text(cut)}", source)
    if isinstance(load, Cut):
        if cut is not None:
            raise _bad("tip_ok takes the cut once: load=cut loads the loop at its mean forces and the cutter at its "
                       "peak; give cut= only beside a force (load=30*N, cut=cut)", source)
        cut = load
    if cut is None or cut.peak is None or not cut.ft.value > 0:
        return loads, text, (), ""
    ft, peak = cut.ft.value, cut.peak.value
    teeth = ("one effective tooth" if cut.teeth == 1 and "one effective tooth" in cut.text else
             f"{cut.teeth} flute{'' if cut.teeth == 1 else 's'}" if cut.teeth else "its flutes")
    rad = math.hypot(1.0, RADIAL.value)  # the tooth's resultant at its peak, with the radial share (fix-B2-rereview m1)
    share = (f"{_n(rad * peak)} with its radial share ({rad:.3g}x the tangential {_n(peak)}: Krc/Ktc "
             f"{RADIAL.value:g}, {RADIAL.source.title}" + ("" if cut.hm is not None else ", 6061's ratio applied to "
                                                           "this cut: in wood the radial force can turn negative for "
                                                           "a sharp tool") + ")")  # fix-D-rereview m5
    if load is cut:  # the loop at the cut's means; the cutter across the tool at its peak resultant over the loop's
        # in-plane mean (r, the feed and across means' resultant), along it at its axial peak over the axial mean
        r = loads[0][2]
        across, along = rad * peak / r, peak / ft
        return loads, text, (max(1.0, along), max(1.0, across)), (  # the cutter's peak first (R2 fix H1, stuck point #2)
            f"the cutter at its peak ({teeth}): across the tool {share}, x{across:.3g} the loop's {_n(r)}; along it "
            f"its {_n(AXIAL.value * peak)} axial peak, x{along:.3g} its mean; "
            f"the loop at the cut's mean forces (a frame whose modes sit under tooth passing responds to the mean)")
    f = max(force for _, _, force in loads)
    loop_f = max(f, ft)
    if loop_f > f:  # the cut's mean is over the stated load: the frame sees the mean
        loads = tuple((label, d, force * loop_f / f) for label, d, force in loads)
        text = f"{text}, raised to the cut's {_n(ft)} mean"
        held = f"the loop at the cut's {_n(ft)} mean, over the {_n(f)} stated"
    else:
        held = (f"the loop at the {_n(f)} stated (the cut's mean {_n(ft)}: a frame "
                f"whose modes sit under tooth passing responds to the mean)")
    across, along = rad * peak / loop_f, AXIAL.value * peak / loop_f
    if across > 1:
        cutter = (f"the cutter across the tool at the cut's peak, {share}, x{across:.3g} ({teeth}; its own mode far "
                  f"above tooth passing)")
    else:
        cutter = f"the cutter across the tool at the load too (the cut's peak, {share}, is under it)"
    axial = f"{_n(AXIAL.value * peak)} axial peak ({AXIAL.value:g} x, {AXIAL.source.title})"
    cutter += (f", along it at its {axial}, x{along:.3g}" if along > 1 else
               f", along it at the load (its {axial} is under it)")
    # the cutter's peak first: the after-probe's stuck point #2 found it hidden at the end of a long line (R2 fix H1)
    return loads, text, (max(1.0, along), max(1.0, across)), f"{cutter}; {held}"


def _teeth(cut) -> tuple:
    """`(words, provenance)`: a cut's effective teeth as its own text gives them, with the runout that decided them and
    its source (the spindle's listing, stated, or the research's 30µm, "assumed:"); () without a peak."""
    from aicad.parts.cutting import RUNOUT

    if cut is None or cut.peak is None:
        return ()
    text, lead = cut.text, ", derived; "
    start = text.find(lead)
    end = text.find("; with the radial share", start)
    words = text[start + len(lead):end] if 0 <= start < end else f"{cut.teeth} effective teeth"
    if cut.runout is not None and "runout" not in words:
        words += f" (runout {cut.runout:g}mm)"
    provenance = "typical" if "assumed" in words else "declared" if "(stated)" in words else "datasheet"
    return (f"{words}; {RUNOUT.title}: {RUNOUT.url}" if "runout" in words else words), provenance


def _poses(at, source) -> tuple:
    """`at=` as `((label, ((slide, position mm), ...)), ...)`: a list of poses, each a slide's `to()` or a tuple of
    them (a combination: `(self.x.travel.to(150*mm), self.y.travel.to(-150*mm))`)."""
    from aicad.checks import Moved

    out = []
    for pose in (at if isinstance(at, list) else [at]):
        parts = pose if isinstance(pose, tuple) else (pose,)
        positions = []
        for item in parts:
            if not isinstance(item, Moved) or len(item.motions) != 1 or not item.moves:
                raise _bad(f"tip_ok at= is a list of poses, each a slide's to() (self.x.travel.to(150*mm)) or a tuple "
                           f"of them, got {value_text(item)}", source)
            slide, shift = item.motions[0], item.moves[0][1]
            positions.append((slide, round(slide.at + sum(a * b for a, b in zip(shift.vector, slide.vector)), 9)))
        out.append((" and ".join(m.label for m in parts), tuple(positions)))
    return tuple(out)


@declares
def tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, cut=None, measured=None,
           name: str | None = None) -> TipOk:
    """The tool tip's stiffness against the work (R2 spec §4). `tip` a frame port (`self.x.cutter.tip`; a dial at the
    collet: tip=<head>.nut, `self.x.spindle.nut`, its nose still read between the spindle's body and it); `work` the
    part the work is held on (the spoilboard, a table): the force acts at the tip and, equal and opposite, at the
    tip's point carried into it, so the loop between them is what is checked (ISO 230-1), wherever the machine stands.
    `load` a force (along the checking assembly's x, y and z in turn), a `Cut` (`cutting_force`: the loop at its mean
    forces, the cutter at its peak), or a `Load` or (x, y, z) vector; `cut=` a `Cut` beside a force: the loop at the
    force (or the cut's mean where that is more), the cutter at the cut's peak (`.peak`: one effective tooth under
    twice the runout; its own mode far above tooth passing, where a frame's sit under it); `within=` the deflection allowed (k = F/δ) or `k=` a stiffness, one of them; `by=` the slides
    that move the tip and the work (each at its two ends and its middle, a vertical one at its lowest only), or `at=`
    poses of your own; `torque=` the tightening torque of every face-to-face joint no `screw_fits(torque=)` in the
    same checks() names (none stated: each such joint's band runs from closed to zero preload); R3: `measured=` a
    `mech.Dial` or a list, one a direction: the joints' stiffness fitted to the dial (`Dial`, `aicad help
    stiffness`)."""
    source = caller_source()
    if not (isinstance(tip, Port) and tip.kind in ("frame", "datum")):
        raise _bad(f"tip_ok tip is a tool's tip port, a child's frame port (self.x.cutter.tip), got "
                   f"{value_text(tip)}", source)
    work = check_part(export_target(work), "tip_ok work (the part the work is held on: self.y.spoil)", source)
    loads, text = _loads(load, source)
    loads, text, peak, peak_text = _peak(loads, text, load, cut, source)
    from aicad.parts.cutting import Cut

    teeth = _teeth(load if isinstance(load, Cut) else cut) if peak else ()
    if (within is None) == (k is None):
        raise _bad(f"tip_ok needs one target, within= (the deflection allowed at the load) or k= (a stiffness), not "
                   f"{'both' if within is not None else 'neither'}: the research's derived cases: {TARGETS[0]}; "
                   f"{TARGETS[1]}", source)
    if within is not None:
        within = require(within, "length", "tip_ok within (the deflection allowed: within=0.1*mm)", source)
        if not within.value > 0:
            raise _bad(f"tip_ok within is a deflection over 0, got {within}", source)
    if k is not None:
        k = require(k, "stiffness", "tip_ok k (a stiffness: k=0.3*N/um)", source)
        if not k.value > 0:
            raise _bad(f"tip_ok k is a stiffness over 0, got {k}", source)
    from aicad.kits.mech.checks import motion_of
    from aicad.kits.mech.slide import Slide

    slides = tuple(motion_of(s, "tip_ok by", source) for s in (by if isinstance(by, (list, tuple)) else [by]))
    if not all(isinstance(s, Slide) for s in slides):
        raise _bad(f"tip_ok by is the slides that move the tip and the work, [self.x.travel, self.y.travel], got "
                   f"{value_text(by)}", source)
    poses = _poses(at, source) if at is not None else ()
    if torque is not None:
        torque = require(torque, "torque", "tip_ok torque (every face-to-face joint's: torque=0.5*N*m)", source)
        if not torque.value > 0:
            raise _bad(f"tip_ok torque is the torque the screws are tightened to, over 0, got {torque}", source)
    the_cut = (load if isinstance(load, Cut) else cut) if peak else None
    dials = _measured(measured, loads, source)
    return TipOk(tip, work, loads, within, k, slides, poses, torque, text, peak, peak_text, teeth,
                 getattr(the_cut, "teeth", None), getattr(the_cut, "runout", None), dials, name=name, source=source)
