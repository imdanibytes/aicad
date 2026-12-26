"""The toolpath kit's checks as declarations: `gcode_ok` and the three kinds it yields.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.checks import declares
from aicad.core.declaration import Declaration, Measured, check_part
from aicad.core.units import require, value_text
from aicad.errors import caller_source
from aicad.kits.making.route import Route
from aicad.kits.toolpath.cutting_plan import WITHIN, Mill3, ToolCut, bad

ZEROS = ("corner", "centre")


@dataclass(frozen=True, eq=False)
class _OnGcode:
    """What every check of one route's G-code has beside `Declaration`; they share the files and their run (`shares`)."""

    levels = ("heavy",)
    reads_world = False
    typical_seconds: ClassVar[float] = 60.0

    part: object = None
    route: Route | None = None
    machine: Mill3 | None = None
    cuts: tuple = ()
    within: float = 0.0
    zero: tuple = ()
    kc: float | None = None

    def shares(self) -> tuple:
        return ("toolpath.run", id(self.route), id(self.machine), self.cuts, self.within, self.zero)


@dataclass(frozen=True, eq=False)
class GcodeMakes(_OnGcode, Declaration):
    """`gcode_ok`'s first check: all the files run in order leave the part, to `within` of every face."""

    measured_by = Measured("aicad.kits.toolpath.kernel.gcode_checks:gcode_makes")

    def default_name(self) -> str:
        return "the G-code makes the part"


@dataclass(frozen=True, eq=False)
class GcodeClear(_OnGcode, Declaration):
    """`gcode_ok`'s check of one setup's files: the control reads every line of them, and no move runs the tool, its shank
    or its holder into the part, the stock or a clamp."""

    measured_by = Measured("aicad.kits.toolpath.kernel.gcode_checks:gcode_clear")

    setup: str = ""

    def default_name(self) -> str:
        return f"{self.setup}'s G-code runs clear"


@dataclass(frozen=True, eq=False)
class GcodeForce(_OnGcode, Declaration):
    """`gcode_ok`'s check of one setup's cuts: none pushes a mill harder than the route says it does."""

    measured_by = Measured("aicad.kits.toolpath.kernel.gcode_checks:gcode_force")

    setup: str = ""

    def default_name(self) -> str:
        return f"{self.setup}'s cuts stay within their tools' force"


@declares(many=True)
def gcode_ok(part, route: Route, *, machine: Mill3, cuts, within=WITHIN, zero=None, kc=None) -> tuple:
    """`yield from toolpath.gcode_ok(self, made, machine=toolpath.machine(...), cuts=(toolpath.cut(...), ...))`: FreeCAD
    writes the G-code of `route` (`making.route(...)`) for `machine`, each tool cutting as its `toolpath.cut(...)` says.
    Checks, from the files' own text, that they leave the part to `within` (0.05mm) of every face; that each setup's run
    clear of the part, the stock and the clamps, on the machine's travel and speeds; and that no mill cuts harder than the
    force its `making.mill` states. `zero`: where a setup's X0 Y0 is, {"op20": "centre"} (the part's front left corner unless
    said). `kc`: the material's cutting force (N/mm**2), where aicad has none for it. What it does not check, and that
    nothing has been cut on a real machine: `aicad help toolpath`. Heavy alone. Beside `making.route_ok`, never in place
    of it."""
    source = caller_source()
    part = check_part(part, "gcode_ok", source)
    if not isinstance(route, Route):
        raise bad(f"gcode_ok takes making.route(...), got {value_text(route)}", source=source)
    if not isinstance(machine, Mill3):
        raise bad(f"gcode_ok machine= is toolpath.machine(...), got {value_text(machine)}", source=source)
    cuts = tuple(cuts) if isinstance(cuts, (tuple, list)) else (cuts,)
    if not all(isinstance(c, ToolCut) for c in cuts):
        raise bad(f"gcode_ok cuts= is a toolpath.cut(...) for each of the route's tools, got {value_text(cuts)}", source=source)
    for tool in (t for s in route.setups for t in s.tools):
        said = sum(c.tool == tool for c in cuts)
        if said != 1:
            raise bad(f"gcode_ok cuts= has {'no' if not said else 'more than one'} toolpath.cut for {tool.name!r}", source=source)
    zero = {} if zero is None else zero
    names = [s.name for s in route.setups]
    if not isinstance(zero, dict) or not all(k in names and v in ZEROS for k, v in zero.items()):
        raise bad(f'gcode_ok zero= is where a setup\'s X0 Y0 is, {{"{names[0]}": "centre"}}: "corner" or "centre", got '
                  f"{value_text(zero)}", source=source)
    near = require(within, "length", "gcode_ok within", source).value
    if not 0.01 <= near <= 1:
        raise bad(f"gcode_ok within= is from 0.01mm to 1mm, got {value_text(within)}: the files' own rounding takes most of "
                  f"anything closer", source=source)
    push = None if kc is None else float(require(kc, "stress", "gcode_ok kc", source).value)
    if push is not None and not 0 < push < 1e5:
        raise bad(f"gcode_ok kc= is a cutting force over 0, 2500*N/mm**2, got {value_text(kc)}", source=source)
    kw = {"part": part, "route": route, "machine": machine, "cuts": cuts, "within": float(near),
          "zero": tuple(sorted(zero.items())), "kc": push, "source": source}
    return (GcodeMakes(**kw), *(GcodeClear(setup=n, **kw) for n in names), *(GcodeForce(setup=n, **kw) for n in names))


__all__ = ["GcodeClear", "GcodeForce", "GcodeMakes", "gcode_ok"]
