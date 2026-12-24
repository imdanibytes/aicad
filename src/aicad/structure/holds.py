"""Loads, supports and `holds_ok()` (E1 spec §2, §3): the declarations a part yields from `checks()`; the kernel
measures them (`aicad.structure.kernel.structure_measured`).

    yield holds_ok(self.x_motor_tower, self.base, self.x_idler_tower,      # the parts on the load path
                loads=self.x_belt, deflection=0.5 * mm)                  # or loads=all (the default)
    yield holds_ok(self.bracket, loads=Load(self.bracket.tip, 20 * N, kind="short"), supports=Support(self.wall))

Loads come from the model: what its parts and checks publish (`aicad.structure.loading`: a `mech.Belt`'s tension, a
`mech.drives_ok` check's peak force), each part's weight ("weight"), and the agent's own `Load`s. A load on a part off the path reaches it
through what joins them (screws, contacts, a press-fit rod, a joint()). Supports: `Support`s, else the feet under the
path and the parts off it that stand on feet. Errors are `bad-load`, at the line.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, check_part, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern, Port, export_target
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.structure import loading
from aicad.structure.data import KINDS
from aicad.checks import declares

SUPPORTS = ("fixed", "pinned", "feet")
WEIGHT = "weight"


class LoadError(ModelError):
    """A load, support or path `holds` cannot take (E1 spec §7): `bad-load`, at the line, naming the fix."""

    code = "bad-load"


def _bad(message: str, source) -> LoadError:
    return LoadError(message, source=source)


class Load:
    """`Load(port, force, *, moment=None, kind="sustained")`: an external load on `port` (a face, datum or frame port
    of a child; the agent's own: a pen pressing, a hand pushing). `force` a force (along the port's `load=`
    direction, else into its face: along -n) or three forces (x, y, z in the assembly's axes); `moment` three
    torques, or None; `kind` "sustained" (it stays: weight, tension) or "short" (an impact, a push)."""

    def __init__(self, port, force, *, moment=None, kind: str = "sustained"):
        source = caller_source()
        if not isinstance(port, Port) or port.kind not in ("face", "datum", "frame"):
            raise _bad(f"Load takes a child's face, datum or frame port (self.pen.tip), got {value_text(port)}: a load "
                       f"on no port; give the part a port where the load acts (self.port('tip', ...))", source)
        if isinstance(force, Quantity):
            require(force, "force", "Load force", source)
        elif isinstance(force, (tuple, list)) and len(force) == 3:
            force = tuple(require(f, "force", "Load force", source) for f in force)
        else:
            raise _bad(f"Load force is a force (2*N, along the port's load direction) or three (x, y, z: "
                       f"(0*N, 0*N, -2*N)), got {value_text(force)}", source)
        if moment is not None:
            if not (isinstance(moment, (tuple, list)) and len(moment) == 3):
                raise _bad(f"Load moment is three torques (x, y, z: (0*N*m, 0*N*m, 0.1*N*m)), got "
                           f"{value_text(moment)}", source)
            moment = tuple(require(t, "torque", "Load moment", source) for t in moment)
        values = [q.value for q in (force if isinstance(force, tuple) else (force,)) + (moment or ())]
        if not all(math.isfinite(v) for v in values):
            raise _bad(f"Load takes finite forces and torques, got {value_text(force)}"
                       f"{'' if moment is None else ' and ' + value_text(moment)}", source)
        if not any(abs(v) > 0 for v in values):
            raise _bad(f"Load carries nothing: its force {value_text(force)} and no moment; give the force it "
                       f"puts on the port (2*N), or leave the Load out", source)
        if kind not in KINDS:
            raise _bad(f"Load kind is 'sustained' (it stays: weight, tension) or 'short' (a push, an impact), got "
                       f"{value_text(kind)}", source)
        self.port, self.force, self.moment, self.kind, self.source = port, force, moment, kind, source

    def __repr__(self) -> str:
        return f"Load({self.port}, {value_text(self.force)}, kind={self.kind!r})"


class Support:
    """`Support(target, kind="fixed")`: what holds the path. `target` a port of a part on the path (held there:
    "fixed" all six ways, "pinned" in place but free to turn), or a child off the path that holds it (a wall, a
    desk: the path held where it joins it, "fixed" or "pinned"; a sub-assembly holds it where its parts do), or a part
    on the path with "feet" (held at each `aicad.parts.Foot` under it). A part port (an export) stands for its part."""

    def __init__(self, target, kind: str = "fixed"):
        source = caller_source()
        if kind not in SUPPORTS:
            raise _bad(f"Support kind is 'fixed', 'pinned' or 'feet', got {value_text(kind)}", source)
        if isinstance(target, Port) and target.kind == "part":  # A1: an exported part, as the part itself
            target = check_part(target, "Support target", source)
        elif isinstance(target, Port):
            if kind == "feet":
                raise _bad(f"Support(..., 'feet') takes a part (the feet under it), got the port {target}", source)
        elif isinstance(target, (Part, PartPattern)):
            check_part(target, "Support target", source)
        else:
            raise _bad(f"Support takes a port of a part on the path (self.base.mount), a child that holds the path "
                       f"(self.wall), or a part with 'feet', got {value_text(target)}: a support on nothing", source)
        self.target, self.kind, self.source = target, kind, source

    def __repr__(self) -> str:
        what = str(self.target) if isinstance(self.target, Port) else short_name(self.target)
        return f"Support({what}, {self.kind!r})"


@dataclass(frozen=True, eq=False)
class Holds(Declaration):
    """`holds_ok(...)`'s declaration (E1 spec §3): the `path` (child parts, a pattern's instances, a split's pieces),
    `loads` (None: all the model's; else parts and checks that load the frame, `Load`s and "weight"), `supports` (`Support`s; () for
    the defaults), `deflection` (a limit, or None)."""

    measured_by = Measured("aicad.structure.kernel.structure_measured:run_holds")
    scope = "assembly"

    path: tuple = ()
    loads: tuple | None = None
    supports: tuple = ()
    deflection: Quantity | None = None

    def facet_reads(self) -> tuple:
        """Its parts' `modulus`, `strength` and `temperature` (analysis layer §2.8: read through `backbone_reader.facet`, so an
        analysis that solves one reaches it; the check cache leaves it unkept in a run that does)."""
        return (("modulus", None), ("strength", None), ("temperature", None))

    def default_name(self) -> str:
        names = [short_name(p) for p in self.path]
        return f"holds({', '.join(names[:4])}{', ...' if len(names) > 4 else ''})"

    def depends_on(self, declared: list) -> list:
        """The checks of the same checks() that load the frame (a drive's peak): each one of the path's load cases."""
        return [d for d in declared if loading.of(d) is not None]


def _path(items, source) -> tuple:
    from aicad.kits import KitJoint

    out = []
    for item in items:
        if isinstance(item, KitJoint) and item.load_path():  # an fdm.split: its pieces
            out.extend(item.load_path())
            continue
        item = check_part(item, "holds path", source)  # A1: a part port is the part it exports
        out.extend(item.instances if isinstance(item, PartPattern) else (item,))
    if not out:
        raise _bad("holds takes the parts on the load path, in order: holds_ok(self.tower, self.base, self.idler_tower)",
                   source)
    if len({id(p) for p in out}) != len(out):
        raise _bad("holds' path names a part twice: each part on it once", source)
    return tuple(out)


def _loads(loads, source) -> tuple | None:
    if loads is None or loads is all:
        return None
    items = list(loads) if isinstance(loads, (list, tuple)) else [loads]
    items = [export_target(item) for item in items]  # A1: a belt through its part port
    for item in items:
        if not (isinstance(item, Load) or loading.of(item) is not None or item == WEIGHT):
            raise _bad(f"holds loads= takes a child that loads the frame (a mech.Belt, its tension), a Load, a check "
                       f"that does (mech.drives_ok, its peak force), 'weight', or a list of them (default: all of the "
                       f"model's), got {value_text(item)}", source)
        if isinstance(item, Part):
            check_part(item, "holds loads", source)
    if not items:
        raise _bad("holds loads= is empty: leave it out for all of the model's loads", source)
    return tuple(items)


@declares
def holds_ok(*path, loads=None, supports=None, deflection=None, name: str | None = None) -> Holds:
    """The parts of `path` (in order along the load path: child parts, part patterns, an `fdm.split`) hold their
    `loads` (default all: what the parts and checks publish, every belt's tension and every `drives` check's peak
    force; the parts' weight; every `Load` given; a belt, a Load, a drives check or "weight", or a list of them), held by `supports` (default: the feet under
    the path, then the parts off it that stand on feet), each part deflecting at most `deflection` at its loads when
    given. Measured as a frame (spec §3): each part sliced into beams, solved with its joints rigid and pinned (the
    two bounds), each member's stress against its print direction's allowable, each joint against its fasteners'
    capacity, each answer with its validity."""
    source = caller_source()
    parts = _path(path, source)
    items = _loads(loads, source)
    held = () if supports is None else (tuple(supports) if isinstance(supports, (list, tuple)) else (supports,))
    for s in held:
        if not isinstance(s, Support):
            raise _bad(f"holds supports= takes Support(...)s, got {value_text(s)}", source)
    if deflection is not None:
        deflection = require(deflection, "length", "holds deflection", source)
        if not deflection.value > 0:
            raise _bad(f"holds deflection is a limit over 0, got {deflection}", source)
    return Holds(path=parts, loads=items, supports=held, deflection=deflection, name=name, source=source)
