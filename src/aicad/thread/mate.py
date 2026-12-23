"""`threads_mate` (G2a spec §2.3): a check declaration for an assembly's checks(). Pure Python: the kernel measures
it (`aicad.thread.kernel.thread_checks`)."""
from aicad.check_run import current
from aicad.checks import ThreadsMate, declares
from aicad.core.features import Holes
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.process import named
from aicad.thread.feature import Thread


@declares
def threads_mate(screw, nut, *, engagement=None, name: str | None = None) -> ThreadsMate:
    """The screw's thread mates with the nut's (G2a spec §2.3): `screw` a `Thread` of one direct child
    (`self.screw.thread`), `nut` a `Holes` made from `hole.tapped(...)` of another (`self.nut.tapped`). Measured
    on the placed assembly: coaxial within 0.05mm and one thread; the screw's crest at least a quarter of the
    thread's depth over the nut's bore, and at least 0.8·d of thread in the tapped hole along the axis (both aicad's
    judgement, typical, for a printed pair); else `threads-misfit`, naming the fix. Then clear of each other over a
    window of at least 20deg of a turn of the screw: 36 rotations of the evaluated screw about its axis are searched
    (no phase to compute by hand), measuring the whole screw where it lies in the nut, so a plain shank there is
    named. Else `threads-interfere`, naming the window, the worst phase (the middle of the longest overlapping run)
    and the fix: `[fits] thread` on a printed part. A machined pair (neither part printed) is not searched: its
    basic profiles always touch, and it passes by class (6g/6H metric, 7e/7H Tr) once its thread, axis and axial
    engagement hold, the nut modelled or cosmetic, naming the least clearance the class leaves. A trapezoidal thread's
    window is about a third of a metric one's at one clearance (its 15deg flanks: Tr10x2 30deg at 0.2mm, M10x1.5
    100deg). `engagement=` (a length) sets the least axial engagement instead of 0.8·d, where the joint's own
    strength check sets it (a fine-pitch bonnet thread holding a pressure's end load: `fluid.thread_holds_ok`)."""
    source = caller_source()
    if not isinstance(screw, Thread):
        raise ModelError(f"threads_mate screw: expected a Thread feature of a child part, like self.screw.thread, "
                         f"got {value_text(screw)}", code="bad-check-args", source=source)
    if not isinstance(nut, Holes) or nut.spec is None or nut.spec.purpose != "tapped":
        raise ModelError(f"threads_mate nut: expected a Holes made from hole.tapped(...), like self.nut.tapped, got "
                         f"{value_text(nut)}", code="bad-check-args", source=source)
    if screw.owner is nut.owner:
        raise ModelError(f"threads_mate: {screw.path} and {nut.path} are one part's: a screw and a nut are two "
                         f"parts", code="bad-check-args", source=source)
    if engagement is not None:
        engagement = require(engagement, "length", "threads_mate engagement", source)
        if not engagement.value > 0:
            raise ModelError(f"threads_mate engagement is more than 0mm, got {engagement}", code="bad-check-args",
                             source=source)
    return ThreadsMate(screw=screw, nut=nut, engagement=engagement, name=name, source=source)


def engaged(screw, nut, over=None) -> Quantity:
    """The length of thread `screw` engages in `nut` (parts or their thread features: `self.screw.thread`,
    `self.jaw.nut`), read from the evaluated model inside `checks()`: as built, or the least over the range of the
    motion `over` (a `mech.Slide`, a `mech.Swing`, ...): what a strength check of the pair rates
    (`thread.clamp_checks(engaged=thread.engaged(self.screw.thread, self.jaw.nut, over=slide))`). `bad-check-args`
    outside a build's checks, or for two that share no thread where they are built."""
    source, run = caller_source(), current()
    if run is None or run.mass is None:
        raise ModelError("thread.engaged(...) reads the evaluated model: call it inside checks() while a build runs",
                         code="bad-check-args", source=source)
    if over is not None and not hasattr(over, "kinematics"):
        raise ModelError(f"thread.engaged over= is a motion (a mech.Slide), got {value_text(over)}",
                         code="bad-check-args", source=source)
    found = named("aicad.kernel.thread_travel:least_engaged")(run.mass, screw, nut, over)
    if found is None:
        raise ModelError(f"thread.engaged: {value_text(screw)} and {value_text(nut)} share no thread where they are "
                         f"built: one thread, on one axis, the one inside the other", code="bad-check-args",
                         source=source)
    return Quantity(found, "length")
