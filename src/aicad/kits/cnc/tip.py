"""`tip_ok(tip, work, load=, within= or k=, by=[slides])` (R2 spec §4): the tool tip's stiffness against the work, over
the machine's poses, as a band with its terms ranked, a three-way verdict and the target it was judged against. It is
`structure.stiffness_ok` (engine spec §2.6, E6) with a tool at its point: the same loop, measured by
`aicad.kits.structure.kernel.stiffness_measured`, its tool end (the cutter, the spindle's nose, the cut's peak, a dial's
calibration) by `aicad.kits.cnc.kernel.tip_tool`, its words (`Voice`) the machine tool's, its reference figures the
routers'.

    cut = cutting_force("hardwood", self.x.cutter, fz=0.04*mm, ap=2.5*mm, ae=6.35*mm)
    yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=30*N, cut=cut, within=0.1*mm,
                      by=[self.x.travel, self.y.travel, self.x.ztravel])

The loop is loaded at `load` (the design point, or the cut's mean where that is more): a frame whose modes sit under
tooth passing responds to the mean force. The cutter, its own mode far above, deflects with the cut's peak: its term
is read at the peak (its spring divided by peak/load, exact for the series spring at the tip; the R1 research's
"Router drive parts and tool tip" report).

R3 (spec §5): `measured=` a dial test of the built machine, `cnc.Dial(along="x", moved=0.06*mm, force=50*N,
resolution=0.01*mm, at=None)` or a list, one a direction: the joint terms' stiffness is fitted by one factor so the
band's centre reads the dial at its pose (`kits.cnc.kernel.tip_calibrate`), and the check reads the joints on that factor's
interval, every other term on its own band.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.checks import declares
from aicad.core.units import Quantity, force_text, require, value_text
from aicad.errors import caller_source
from aicad.core.graph import bad_check_args as _bad
from aicad.kits.cnc import tip_data as td
from aicad.kits.structure import StiffnessOk
from aicad.kits.structure.stiffness import Voice, arguments, loads_of, poses_of, targets

# the research's derived targets, k = F/δ (spec §4 "Inputs"): what a missing target is pointed at
TARGETS = ("wood ±0.1mm at 25N is 0.25 N/µm (within=0.1*mm with load=25*N)",
           "aluminium ±0.025mm at 15N is 0.6 N/µm (within=0.025*mm with load=15*N)")

# `tip_ok`'s words: the machine tool's (`structure.stiffness.Voice`)
VOICE = Voice(check="tip_ok", point_arg="tip", point="the tip", ground_arg="work", ground="the work",
              port_words="a tool's tip port, a child's frame port (self.x.cutter.tip)",
              ground_words="the part the work is held on: self.y.spoil", load_hint=", the cut you design to",
              load_kinds="a Cut from cutting_force, or ",
              targets=f": the research's derived cases: {TARGETS[0]}; {TARGETS[1]}", whole="the machine",
              dial="a dial at the tip", accuracy=td.ACCURACY, reference=td.CLASSES, mode_omits=td.MODE_OMITS,
              play_fix=("take it out (a preloaded or double nut; firmware backlash compensation acts only on commanded "
                        "reversals, never where the cut's force reverses on the nut) or allow more"),
              fixes=td.FIXES)


@dataclass(frozen=True, eq=False)
class TipOk(StiffnessOk):
    """`tip_ok(...)`'s declaration: a `StiffnessOk` (`point` a frame port, a cutter's tip, as `tip`; `ground` the part
    the work is held on, as `work`; its loads, target, slides or poses and torque) with the tool's terms: `peak` the
    cutter's term's factors (along the tool, across it), each at least 1: its spring divided by them, so it deflects
    with the cut's peak while the loop carries the load (() when no cut is given), and `peak_text` their words;
    `teeth_text` the cut's effective teeth with the runout that decided them and where it comes from ("assumed:"
    where the research's 30µm is), and its provenance, for the record; `teeth` the cut's effective teeth and `runout`
    its runout (mm), which the cutter's fix reads (a higher feed or a lower-runout collet is offered only where it
    lowers the peak), None with no cut; `measured` the dial tests (R3)."""

    voice = VOICE
    end = "aicad.kits.cnc.kernel.tip_tool:ToolEnd"

    peak: tuple = ()
    peak_text: str = ""
    teeth_text: tuple = ()  # (words, provenance): the cut's effective teeth and the runout that decided them
    teeth: int | None = None  # the cut's effective teeth (1: one effective tooth), None with no cut
    runout: float | None = None  # mm: the runout that decided them
    measured: tuple = ()  # R3: the dial tests (`Dial`s, each `at` read as `_dial_pose`), one a direction

    @property
    def tip(self):
        """Its point: the tool's tip port."""
        return self.point

    @property
    def work(self):
        """Its ground: the part the work is held on."""
        return self.ground


@dataclass(frozen=True, kw_only=True)
class Dial:
    """A dial test of the built machine (R3 spec §5), for `tip_ok(..., measured=)`: the tip moved `moved` (a length)
    relative to the work under `force` (a force) pushed `along` one of the check's directions ("x", "y" or "z"), read
    on a dial of `resolution` (its smallest division, a length), at the pose `at`: a slide's `to()` (or a tuple of
    them) naming one of the check's poses, a pose's label as its report prints it, or None, the check's first pose.

        yield cnc.tip_ok(..., measured=[cnc.Dial(along="x", moved=0.06*mm, force=50*N, resolution=0.01*mm)])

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
    example = "measured=[cnc.Dial(along=\"x\", moved=0.06*mm, force=50*N, resolution=0.01*mm)]"
    out, seen = [], set()
    for dial in dials:
        if not isinstance(dial, Dial):
            raise _bad(f"tip_ok measured= is a cnc.Dial or a list of them, one a direction ({example}), got "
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
    return poses_of(at, source, VOICE)[0]


def _loads(load, source, tip=None) -> tuple[tuple, str]:
    """`load` as `((label, direction, force), ...)` and its words: a `Cut` (`cutting_force`) its in-plane resultant
    along x and along y and its axial force along z; anything else as `structure.stiffness_ok` reads it (a force
    along x, y and z in turn; a `Load` or a vector (x, y, z) that direction only)."""
    from aicad.kits.cnc.cutting import CutForces

    if isinstance(load, CutForces):
        r = (load.feed.value ** 2 + load.across.value ** 2) ** 0.5
        if not r > 0:
            raise _bad("tip_ok load: this cut has no force across the tool", source)
        out = [("x", (1.0, 0, 0), r), ("y", (0, 1.0, 0), r)]
        if load.axial.value > 0:
            out.append(("z", (0, 0, 1.0), load.axial.value))
        return tuple(out), (f"the cut's {Quantity(r, 'force')} across the tool along x and y, its "
                            f"{load.axial} along z")
    return loads_of(load, source, VOICE, tip)


def _n(force: float) -> str:
    return force_text(Quantity(force, "force"))


def _peak(loads: tuple, text: str, load, cut, source) -> tuple[tuple, str, tuple, str]:
    """`(loads, words, peak factors (along the tool, across it), their words)`: the loop at the load, or at the cut's
    mean where that is more; the cutter at the cut's peak (the frame responds to the mean, the cutter to
    the peak). A `Cut` load carries its own peak; `cut=` gives it beside a force or a vector."""
    from aicad.kits.cnc.cutting import AXIAL, RADIAL, CutForces

    if cut is not None and not isinstance(cut, CutForces):
        raise _bad(f"tip_ok cut is a Cut from cutting_force, the cut whose peak the cutter deflects with "
                   f"(cut=cutting_force(\"hardwood\", cutter, fz=0.04*mm, ap=2.5*mm, ae=6.35*mm)), got "
                   f"{value_text(cut)}", source)
    if isinstance(load, CutForces):
        if cut is not None:
            raise _bad("tip_ok takes the cut once: load=cut loads the loop at its mean forces and the cutter at its "
                       "peak; give cut= only beside a force (load=30*N, cut=cut)", source)
        cut = load
    if cut is None or cut.peak is None or not cut.ft.value > 0:
        return loads, text, (), ""
    ft, peak = cut.ft.value, cut.peak.value
    teeth = ("one effective tooth" if cut.teeth == 1 and "one effective tooth" in cut.text else
             f"{cut.teeth} flute{'' if cut.teeth == 1 else 's'}" if cut.teeth else "its flutes")
    rad = math.hypot(1.0, RADIAL.value)  # the tooth's resultant at its peak, with the radial share
    share = (f"{_n(rad * peak)} with its radial share ({rad:.3g}x the tangential {_n(peak)}: Krc/Ktc "
             f"{RADIAL.value:g}, {RADIAL.source.title}" + ("" if cut.hm is not None else ", 6061's ratio applied to "
                                                           "this cut: in wood the radial force can turn negative for "
                                                           "a sharp tool") + ")")  # fix-D-rereview m5
    if load is cut:  # the loop at the cut's means; the cutter across the tool at its peak resultant over the loop's
        # in-plane mean (r, the feed and across means' resultant), along it at its axial peak over the axial mean
        r = loads[0][2]
        across, along = rad * peak / r, peak / ft
        return loads, text, (max(1.0, along), max(1.0, across)), (  # the cutter's peak first (stuck point #2)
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
    # the cutter's peak first: the after-probe's stuck point #2 found it hidden at the end of a long line
    return loads, text, (max(1.0, along), max(1.0, across)), f"{cutter}; {held}"


def _teeth(cut) -> tuple:
    """`(words, provenance)`: a cut's effective teeth as its own text gives them, with the runout that decided them and
    its source (the spindle's listing, stated, or the research's 30µm, "assumed:"); () without a peak."""
    from aicad.kits.cnc.cutting import RUNOUT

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
    `cnc.Dial` or a list, one a direction: the joints' stiffness fitted to the dial (`Dial`, `aicad help
    stiffness`)."""
    source = caller_source()
    tip, work = arguments(VOICE, tip, work, source)
    loads, text = _loads(load, source, tip)
    loads, text, peak, peak_text = _peak(loads, text, load, cut, source)
    from aicad.kits.cnc.cutting import CutForces

    teeth = _teeth(load if isinstance(load, CutForces) else cut) if peak else ()
    within, k, slides, poses, torque = targets(VOICE, within, k, by, at, torque, source)
    the_cut = (load if isinstance(load, CutForces) else cut) if peak else None
    dials = _measured(measured, loads, source)
    return TipOk(point=tip, ground=work, loads=loads, within=within, k=k, slides=slides, poses=poses, torque=torque,
                 load_text=text, peak=peak, peak_text=peak_text, teeth_text=teeth, teeth=getattr(the_cut, "teeth", None),
                 runout=getattr(the_cut, "runout", None), measured=dials, name=name, source=source)
