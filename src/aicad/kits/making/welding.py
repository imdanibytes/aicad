"""How a weldment is put together, step by step: the parts each step adds, the seams it welds and the torch it uses
(`making.welding`). What it leaves is a route's blank (`making.as_welded`).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.core.graph import Ref
from aicad.core.part import Part
from aicad.core.units import mm, value_text
from aicad.errors import caller_source
from aicad.kits.making.route import Blank, _bad, _length


@dataclass(frozen=True)
class Torch:
    """A welding torch as straight round lengths along its own axis, from the arc back: `stickout` of bare wire, a
    `nozzle` across for `straight`, then the `grip` across for `length`."""

    name: str
    nozzle: float
    stickout: float
    straight: float
    grip: float
    length: float
    source: str | None = field(default=None, compare=False)

    def body(self) -> tuple:
        """`((radius, from, to), ...)`, each from the arc."""
        a = self.stickout + self.straight
        return (self.nozzle / 2, self.stickout, a), (self.grip / 2, a, a + self.length)


@dataclass(frozen=True)
class Fillet:
    """A fillet weld where flat faces `a` and `b`, of two parts, meet at an inside corner."""

    a: Ref
    b: Ref
    leg: float
    source: str | None = field(default=None, compare=False)


@dataclass(frozen=True)
class WeldStep:
    """One step: the parts it `adds` to those already there, then the seams it welds."""

    name: str
    adds: tuple
    seams: tuple
    source: str | None = field(default=None, compare=False)


@dataclass(frozen=True)
class Welding:
    """A torch and the steps it works through, in order."""

    torch: Torch
    steps: tuple
    source: str | None = field(default=None, compare=False)


@dataclass(frozen=True)
class AsWelded(Blank):
    """The weldment as it leaves the bench: `faces` (face refs and features) are still to be cut, each flat or round
    one proud by `allowance`, give or take `varies`, and each hole among them not there yet."""

    welding: Welding
    faces: tuple
    allowance: float
    varies: float
    source: str | None = field(default=None, compare=False)


def torch(name: str, *, nozzle=18 * mm, stickout=15 * mm, straight=60 * mm, grip=35 * mm, length=150 * mm) -> Torch:
    """`making.torch("MIG torch")`: a straight torch, its sizes a typical 300A MIG torch's. A swan neck bends out of the
    way of some corners a straight one can't enter; here it is read as straight."""
    source = caller_source()
    got = [_length(v, f"torch {name!r} {what}", source) for what, v in
           (("nozzle", nozzle), ("stickout", stickout), ("straight", straight), ("grip", grip), ("length", length))]
    return Torch(name, *got, source)


def fillet(a: Ref, b: Ref, *, leg) -> Fillet:
    """`making.fillet(self.left.body.right, self.base.body.top, leg=6*mm)`: a fillet weld along the line where the two
    flat faces meet, on the side both look out to."""
    source = caller_source()
    for f in (a, b):
        if not isinstance(f, Ref):
            raise _bad(f"fillet joins two faces (self.left.body.right), got {value_text(f)}", source)
    return Fillet(a, b, _length(leg, "fillet leg", source), source)


def weld_step(name: str, *, adds=(), seams=()) -> WeldStep:
    """`making.weld_step("left cheek", adds=(self.base, self.left), seams=(making.fillet(...), ...))`."""
    source = caller_source()
    adds, seams = (tuple(v) if isinstance(v, (tuple, list)) else (v,) for v in (adds, seams))
    if not all(isinstance(p, Part) for p in adds) or not all(isinstance(s, Fillet) for s in seams):
        raise _bad(f"weld_step {name!r} adds= parts and welds seams= of making.fillet(...)", source)
    if not adds and not seams:
        raise _bad(f"weld_step {name!r} adds nothing and welds nothing", source)
    return WeldStep(name, adds, seams, source)


def welding(torch: Torch, *steps) -> Welding:
    """`making.welding(making.torch("MIG torch"), making.weld_step(...), ...)`: the steps in order."""
    source = caller_source()
    if not isinstance(torch, Torch) or not steps or not all(isinstance(s, WeldStep) for s in steps):
        raise _bad("welding takes making.torch(...), then its steps, making.weld_step(...)", source)
    names = [s.name for s in steps]
    if len(set(names)) != len(names):
        raise _bad(f"welding's steps share a name ({', '.join(names)})", source)
    return Welding(torch, tuple(steps), source)


def as_welded(welding: Welding, *faces, allowance=0 * mm, varies) -> AsWelded:
    """`making.as_welded(WELDING, self.base.body.bottom, self.left.bore, allowance=3*mm, varies=2*mm)`: the route starts
    from the weldment, with `faces` still to be cut. `varies`: how far heat and fit-up leave its faces from nominal."""
    source = caller_source()
    if not isinstance(welding, Welding):
        raise _bad(f"as_welded takes making.welding(...), got {value_text(welding)}", source)
    a, v = (_length(x, f"as_welded {n}", source, zero=True) for n, x in (("allowance", allowance), ("varies", varies)))
    return AsWelded(welding, tuple(faces), a, v, source)
