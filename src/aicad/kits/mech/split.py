"""A split housing bored together (plan rev 2 item 10, the reducer's finding 8): one bore shared by two parts bolted
together, a housing's base and its cap split through the bore's axis, bored in one setup with both on the machine.

    self.base = Base()
    self.cap = Cap().at(0 * mm, 0 * mm, 25 * mm)          # split at z 25, the bore's axis on it
    self.seat = mech.split_bore(self.base, self.cap, start=(0 * mm, -20 * mm, 25 * mm), end=(0 * mm, 20 * mm, 25 * mm),
                                d=47 * mm, fit="H7")

`split_bore(a, b, start=, end=, d=, fit=)`, assigned in an `Assembly`'s build(), registers the boring bar (a `Tool`,
`seat_bar`: a cylinder `d` across from `start` to `end`, in the assembly's own axes) and its cuts in both parts
(`seat_base`, `seat_cap`): one cut, so the two half-bores are one cylinder, as the shop bores them. It records the
call (`fit`, the hole's ISO 286 class, "H7" by default), which the fab pack's hole tables and the drawings read: each
part's table lists its half as a split bore with its fit "bored with <other> bolted on", and its drawing's callout
says so (`aicad.hole.kernel.fab_holes`). `split_bores_ok(self)` in the assembly's `checks()` proves each: the split between
the two parts passes through the bore's axis (each part holds half the bore, the two halves the whole turn); a split
off the axis fails, naming how far off it passes. Refused at the call (`bad-feature-args`): a part bored with
itself, a part that is not a direct child, a bar of no length, a diameter that is not a length over 0 (or a bearing,
its outside), a fit that is not a class name like "H7".

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math

from aicad.checks import Declaration, Measured, declares
from aicad.core.boolean import Cut, Tool
from aicad.core.features import Cylinder
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, PartPattern
from aicad.core.units import Length, Quantity, mm, to_mm, value_text
from aicad.errors import caller_source
from aicad.kits import KitJoint, check_call, role_of

CALL = "mech.split_bore"


class BoringBar(Tool):
    """A split bore's boring bar: a cylinder `d` across and `length` long along its own +z, from its origin."""

    bought = False

    d: Length = 20 * mm
    length: Length = 50 * mm

    def build(self):
        self.body = Cylinder(self.d / 2, self.length)


def _point(p, what: str, source) -> tuple:
    if not (isinstance(p, (tuple, list)) and len(p) == 3):
        raise ModelError(f"mech.split_bore {what}= is a point (x, y, z) of lengths in the assembly's own axes, like "
                         f"(0*mm, -20*mm, 25*mm), got {value_text(p)}", code="bad-feature-args", source=source)
    return tuple(to_mm(c, f"mech.split_bore {what}", source) for c in p)


def _diameter(d, source) -> float:
    od = getattr(d, "od", None)  # a bearing: its outside
    value = od if isinstance(od, Quantity) else d
    if not isinstance(value, Quantity):
        raise ModelError(f"mech.split_bore d= is the bore's diameter, a length like 47*mm (or a bearing, its outside), "
                         f"got {value_text(d)}", code="bad-feature-args", source=source)
    mm_ = to_mm(value, "mech.split_bore d", source)
    if mm_ <= 0:
        raise ModelError(f"mech.split_bore d= must be over 0mm, got {value_text(value)}", code="bad-feature-args",
                         source=source)
    return mm_


def split_bore(a, b, *, start, end, d, fit: str = "H7", reason: str | None = None) -> KitJoint:
    """Bore `a` and `b` (two direct children bolted together, split through the bore's axis) together: one bar `d`
    across from `start` to `end` (points in the assembly's own axes) cuts both (the module docstring). Assign it:
    `self.seat = mech.split_bore(self.base, self.cap, start=..., end=..., d=47*mm, fit="H7")`."""
    source = caller_source()
    check_call(CALL, a, b, reason, source)
    if a is b:
        raise ModelError(f"mech.split_bore: {a.path} can't be bored with itself: give the two halves of the housing "
                         f"(its base and its cap)", code="bad-feature-args", source=source)
    p, q = _point(start, "start", source), _point(end, "end", source)
    length = math.dist(p, q)
    if length < 1e-6:
        raise ModelError("mech.split_bore start= and end= are the bar's two ends, apart along the bore's axis: they "
                         "are the same point", code="bad-feature-args", source=source)
    dia = _diameter(d, source)
    if not isinstance(fit, str) or not fit.strip() or not fit.strip()[0].isalpha():
        raise ModelError(f"mech.split_bore fit= is the bore's ISO 286 class, like \"H7\", got {value_text(fit)}",
                         code="bad-feature-args", source=source)
    axis = tuple((y - x) / length for x, y in zip(p, q))
    bar = BoringBar(d=dia * mm, length=length * mm)
    bar.at(p[0] * mm, p[1] * mm, p[2] * mm, axis=axis)
    bar.record()
    nodes = {"bar": bar, role_of(a): lambda: Cut(a, by=bar), role_of(b): lambda: Cut(b, by=bar)}
    return KitJoint(CALL, reason, nodes, source, {"kind": "split_bore", "a": a.name, "b": b.name, "start": list(p),
                                                  "end": list(q), "d": dia, "fit": fit.strip()})


def bores_of(assembly) -> list:
    """`(call, a, b, start, end, d, fit)` of each split bore `assembly` recorded, in order (`call` its `KitCall`)."""
    out = []
    for call in assembly.__dict__.get("_kit_calls", ()):
        if call.call != CALL:
            continue
        x = call.args
        out.append((call, x["a"], x["b"], tuple(x["start"]), tuple(x["end"]), float(x["d"]), x["fit"]))
    return out


@dataclasses.dataclass(frozen=True)
class SplitBore(Declaration):
    """One split bore of the checking assembly (`aicad.kits.mech.kernel.split_bores.run`): parts `a` and `b`, the bar from
    `start` to `end` (mm, the assembly's own axes), its diameter `d` (mm), and the kit call's name `call`."""

    measured_by = Measured("aicad.kits.mech.kernel.split_bores:run")
    scope = "joint"

    a: object = None
    b: object = None
    start: tuple = ()
    end: tuple = ()
    d: float = 0.0
    call: str = ""

    def default_name(self) -> str:
        return f"split bore {self.call}: {self.a.name} and {self.b.name} bored together, split through its axis"


@declares(many=True)
def split_bores_ok(assembly) -> tuple:
    """A `SplitBore` check for each split bore `assembly` made (`split_bore`). In the assembly's `checks()`:
    `yield from mech.split_bores_ok(self)`."""
    source = caller_source()
    if not isinstance(assembly, Assembly) or isinstance(assembly, PartPattern):
        raise ModelError(f"mech.split_bores_ok takes the assembly whose build() made the split bores (self), got "
                         f"{value_text(assembly)}", code="bad-check-args", source=source)
    found = bores_of(assembly)
    if not found:
        raise ModelError(f"mech.split_bores_ok: {assembly.path} made no split bore (mech.split_bore) in its build()",
                         code="bad-check-args", source=source)
    return tuple(SplitBore(getattr(assembly, a), getattr(assembly, b), start, end, d, call.name, source=source)
                 for call, a, b, start, end, d, _ in found)


__all__ = ["BoringBar", "SplitBore", "bores_of", "split_bore", "split_bores_ok"]
