"""`threads_mate` (G2a spec §2.3): a check declaration for an assembly's checks(). Pure Python: the kernel measures
it (`aicad.kernel.thread_checks`)."""
from aicad.checks import ThreadsMate
from aicad.core.features import Holes
from aicad.core.graph import ModelError
from aicad.core.units import value_text
from aicad.errors import caller_source
from aicad.thread.feature import Thread


def threads_mate(screw, nut, *, name: str | None = None) -> ThreadsMate:
    """The screw's thread mates with the nut's (G2a spec §2.3): `screw` a `Thread` of one direct child
    (`self.screw.thread`), `nut` a `Holes` made from `hole.tapped(...)` of another (`self.nut.tapped`). Measured
    on the placed assembly: coaxial within 0.05mm and one thread; engaged at least 0.8·d (typical, for a printed
    nut); and clear of each other over a window of at least 20deg of a turn of the screw, 36 rotations of the
    evaluated screw about its axis searched (no phase to compute by hand): else `threads-interfere`, naming the
    window, the worst phase and the clearance to add."""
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
    return ThreadsMate(screw=screw, nut=nut, name=name, source=source)
