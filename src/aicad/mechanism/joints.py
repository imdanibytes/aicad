"""Which parts move on which, and how: a mechanical joint, noted in an assembly's build().

    self.foot = Datum.frame(at=(450 * mm, 0 * mm, 48 * mm), normal=(-0.3, 0.1, 0.9))
    moves("spherical", self, self.leg, at=self.foot)

`a` and `b` are direct children (a sub-assembly moves whole), or `a` the assembly itself, for what stands still, and `at` the joint's frame as built: a datum of the
assembly, its z the axis a hinge turns about or a slide runs along. The two are already where the build put them, so a
joint is closed as drawn and places nothing. A child no joint names stands still with the assembly. The kinds are
`aicad.mechanism.spatial.KINDS`; how the parts are held to each other in the model (bolts, `joint()`) says nothing here.

What drives a joint is not the design's to say but a run's: `aicad.kernel.mechanisms`.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.core.graph import ModelError, Node
from aicad.core.noted import Record, note
from aicad.core.units import value_text
from aicad.errors import caller_source
from aicad.mechanism.spatial import KINDS


@dataclass(frozen=True)
class Moves(Record):
    """`b` moves on `a` (a child each; `a` may be the assembly itself: what stands still) as `kind` lets it."""

    kind: str
    a: object
    b: object
    at: object
    name: str = ""

    def check(self, holder) -> None:
        if self.kind not in KINDS:
            raise ModelError(f"moves() takes a kind of joint ({', '.join(KINDS)}), got {value_text(self.kind)}",
                             path=holder.path, code="bad-feature-args", source=self.source)
        for end in (self.a, self.b):
            if end is not holder and not (isinstance(end, Node) and end.owner is holder):
                raise ModelError(f"moves() joins two children of {holder.path}, got {value_text(end)}",
                                 path=holder.path, code="not-a-child", source=self.source)
        if self.a is self.b:
            raise ModelError(f"moves() joins {self.a.path} to itself", path=holder.path, code="bad-feature-args",
                             source=self.source)


def moves(kind: str, a, b, *, at, name: str = "") -> Moves:
    """Note, in a build(), that `b` moves on `a` as a joint of `kind` at the frame `at` lets it."""
    return note(Moves(kind, a, b, at, name, source=caller_source()))
