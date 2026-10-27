"""The weld kit (the bicycle frame): a frame of round tubes, each cut from tube stock and coped to the tubes it meets,
joined by fillet welds; and the checks and the fab pack's `welds/` that read it.

    from aicad.kits import weld

    class Frame(Assembly):
        def build(self):
            self.head = weld.tube((385*mm, 0*mm, 565*mm), (429*mm, 0*mm, 421*mm), od=38.1*mm, wall=2.11*mm)
            self.down = weld.tube((0*mm, 0*mm, 0*mm), (417*mm, 0*mm, 460*mm), od=31.75*mm, wall=0.89*mm)
            self.dt = weld.cope(self.down, onto=self.head)          # its end ground to the head tube's outside
            self.stay_drop = weld.slot(self.stay, onto=self.dropout)  # a slotted stay over a plate's tab
            self.crown_blade = weld.socket(self.blade, into=self.crown)  # a tube in a bored block

        def checks(self):
            yield from weld.checks(self)

**Tubes.** `weld.tube(a, b, od=, wall=)` is a `Tube` (a `Part`: `process = "tube"`, cut from tube stock) placed from
point `a` to point `b` of the assembly: its own +z along a to b, its origin at a, its own +x toward `up` (the
world's +z, made square to the tube; +x when the tube is upright), which is where a cope template's 0deg line is.
`cls=` a subclass of `Tube` adds its own features (bottle-boss holes) after `super().build()`. A tube that ends on
another runs to that tube's axis: the cope takes the rest away.

**Joints**, each recorded as core nodes only, a `Tool` and a `Cut` (`aicad.kits`):
- `cope(branch, onto=run)`: the branch's end is cut by the run's outside (a `TubeEnvelope`, the run's solid
  cylinder): the fish-mouth a notcher or a template and a grinder makes. `onto=[a, b]` copes one end onto two tubes
  (a down tube onto the bottom bracket shell and the seat tube). `vent=True` drills a 2mm vent through the run's wall
  into the branch's bore (the bottom bracket shell's holes). The branch's OD must not pass its first run's
  (`bad-joinery`: a saddle can't wrap a smaller tube); a later run may be smaller, trimming one side.
- `slot(tube, onto=plate)`: the plate's tab cuts a slot in the tube's end (a slotted stay over a dropout's tab); the
  weld runs round the slot's edges.
- `socket(tube, into=block)`: the block is bored by the tube's outside (a fork blade in its crown); the weld runs
  round the socket's mouth.

**Checks.** `weld.checks(self)` declares one check per joint (`aicad.kernel.welds`): the tube touches what it is
welded to and leaves no stub past it; a cope's weld length and its smallest and largest dihedral angle (the angle
between the two tubes' surfaces along the weld, which a fillet weld fills: under 30deg warns `weld-acute`, under 15deg
fails, Dowswell / AWS D1.1); and `weld vents`: a tube both of whose ends are sealed by welds, with no hole into it,
warns `weld-vent` (the air in it blows through the closing weld).

**The fab pack** (`aicad export --format fab`) writes `welds.md` (the cut list: each tube's stock, its cut length,
each end's cope; the weld schedule; the tube to buy) and `welds/<id>-<tube>-<end>.svg`, each cope's template at 1:1
to print, wrap round the tube on its 0deg line and grind to.

Not modelled: butted walls, bent or ovalised tubes, the weld beads' own metal, lugs, mitres between tubes of one OD
(a saddle at beta 1 is a knife edge), and the frame's distortion as it cools (alignment).

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math

from aicad.checks import Declaration, Measured, declares
from aicad.core.boolean import Cut, Tool
from aicad.core.features import Cylinder, Extrude
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, Part, PartPattern
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, deg, mm, to_mm, value_text
from aicad.errors import caller_source
from aicad.kits import KitJoint, check_call, role_of
from aicad.tube_rules import VENT

__all__ = ["Tube", "TubeEnvelope", "Vent", "WeldJoint", "WeldVents", "checks", "cope", "slot", "socket", "tube"]

KINDS = ("cope", "slot", "socket")
FIT = 0.01  # mm: a cope's and a socket's fit-up gap, each side: a branch as wide as its run (beta 1) cuts clean,
# where a cope to the run's exact outside leaves zero-volume slivers at its flanks


class Tube(Part):
    """A round tube cut from stock, `od` x `wall`, `length` long along its own +z from its origin (its own +x the
    0deg line of its copes' templates). `process = "tube"`: the `tube-stock` lint names the stock size and the cut
    length; a weld kit joint copes, slots or sockets it in its assembly. Place it with `weld.tube(a, b, ...)`."""

    process = "tube"
    od: Length = 25.4 * mm
    wall: Length = 0.889 * mm
    length: Length = 100 * mm

    def build(self):
        r = self.od / 2
        if not 0 < self.wall.value < r.value:
            raise ModelError(f"a Tube's wall is more than 0mm and less than its radius ({r}), got {self.wall}",
                             path=self.path, code="bad-feature-args", source=self._call_source)
        self.outer = Extrude(Sketch.circle(r), self.length)
        self.bore = Extrude(Sketch.circle(r - self.wall).at(0 * mm, 0 * mm, self.length), self.length, cut=True)


class TubeEnvelope(Tool):
    """A tube's outside as a solid cylinder, `od` x `length` along its own +z: what a cope cuts a branch with and a
    socket bores a block with. The weld kit places it where the tube is."""

    bought = False

    od: Length = 25.4 * mm
    length: Length = 100 * mm

    def build(self):
        self.body = Cylinder(self.od / 2, self.length)


class Vent(Tool):
    """A vent drill, `d` x `length` along its own +z: `weld.cope(vent=True)` drills it through the run's wall into
    the branch, on the branch's axis."""

    bought = False

    d: Length = VENT * mm
    length: Length = 50 * mm

    def build(self):
        self.body = Cylinder(self.d / 2, self.length)


# --- placing a tube ---------------------------------------------------------------------------------------------

def _point(p, what: str, source) -> tuple:
    if not (isinstance(p, (tuple, list)) and len(p) == 3):
        raise ModelError(f"weld.tube {what} is a point (x, y, z) of lengths, like (0*mm, 0*mm, 0*mm), got "
                         f"{value_text(p)}", code="bad-feature-args", source=source)
    return tuple(to_mm(c, f"weld.tube {what}", source) for c in p)


def _unit(v) -> tuple:
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _turn_for(axis: tuple, up: tuple) -> float:
    """The turn (deg) about `axis` that lays a part's own +x (as `axis_frame` sets it) on `up` made square to the
    axis, or on +x when `up` runs along the axis."""
    from aicad.core.placement import axis_frame

    u, v, n = axis_frame(axis)
    want = tuple(c - _dot(up, n) * a for c, a in zip(up, n))
    if math.sqrt(_dot(want, want)) < 1e-6:
        want = tuple(c - _dot((1.0, 0.0, 0.0), n) * a for c, a in zip((1.0, 0.0, 0.0), n))
    want = _unit(want)
    return math.degrees(math.atan2(_dot(want, v), _dot(want, u)))


def tube(a, b, *, od: Quantity, wall: Quantity, cls: type = Tube, up=(0, 0, 1), **params) -> Tube:
    """A `cls` (a `Tube`), `od` x `wall`, from point `a` to point `b` of the assembly: its own +z along a to b and
    its own +x toward `up` (made square to it). `params`: `cls`'s own parameters. Assign it in an Assembly's
    `build()`: `self.top = weld.tube((x0, y0, z0), (x1, y1, z1), od=28.6*mm, wall=0.9*mm)`."""
    source = caller_source()
    if not (isinstance(cls, type) and issubclass(cls, Tube)):
        raise ModelError(f"weld.tube cls= is Tube or a subclass of it, got {value_text(cls)}",
                         code="bad-feature-args", source=source)
    p0, p1 = _point(a, "a", source), _point(b, "b", source)
    d = tuple(y - x for x, y in zip(p0, p1))
    length = math.sqrt(_dot(d, d))
    if length < 1e-6:
        raise ModelError(f"weld.tube a and b are the same point {value_text(a)}: a tube runs between two points",
                         code="bad-feature-args", source=source)
    if not (isinstance(up, (tuple, list)) and len(up) == 3 and math.sqrt(_dot(up, up)) > 1e-9):
        raise ModelError(f"weld.tube up= is a direction (x, y, z), got {value_text(up)}", code="bad-feature-args",
                         source=source)
    axis = _unit(d)
    turn = _turn_for(axis, _unit(tuple(float(c) for c in up)))
    part = cls(od=od, wall=wall, length=length * mm, **params)
    part.at(p0[0] * mm, p0[1] * mm, p0[2] * mm, turn=turn * deg, axis=axis)
    object.__setattr__(part, "_weld_line", (p0, p1))
    return part


# --- the joints ---------------------------------------------------------------------------------------------------

def _line(part: Part, call: str, source) -> tuple:
    """`(start, end)` of a tube placed by `weld.tube`, in its assembly's axes (mm)."""
    line = part.__dict__.get("_weld_line")
    if line is None or not isinstance(part, Tube):
        raise ModelError(f"{call}: {part.path} is not a tube placed by weld.tube(a, b, ...); a {call.split('.')[1]} "
                         f"reads where the tube runs", code="bad-feature-args", source=source)
    return line


def _envelope(of: Tube) -> TubeEnvelope:
    """A `TubeEnvelope` placed where `of` is (its placement, copied)."""
    tool = TubeEnvelope(od=of.od + 2 * FIT * mm, length=of.length)
    object.__setattr__(tool, "_placement", dataclasses.replace(of._placement))
    object.__setattr__(tool, "_placed_by", of._placed_by)
    tool.record()
    return tool


def _reason(call: str, reason, source):
    if reason is not None and not isinstance(reason, str):
        raise ModelError(f"{call}() reason= is a sentence saying why this joint, got {value_text(reason)}",
                         code="bad-feature-args", source=source)


def _closest_on(run: tuple, p: tuple) -> tuple:
    """The point of `run`'s infinite axis nearest `p`."""
    d = _unit(tuple(y - x for x, y in zip(*run)))
    t = _dot(tuple(a - b for a, b in zip(p, run[0])), d)
    return tuple(x + t * c for x, c in zip(run[0], d))


def cope(branch: Part, *, onto, vent: bool = False, reason: str | None = None) -> KitJoint:
    """Cope `branch`'s end onto `onto` (a tube, or a list of tubes one end meets): the branch is cut by each run's
    outside, so its end fits the run's surface; welded all round. Its end is the one nearer the first run's axis.
    `vent=True` drills a 2mm vent through the first run's wall into the branch's bore, on the branch's axis.

    Assigned (`self.dt = weld.cope(self.down, onto=self.head)`), it registers `dt_<run>` (each run's envelope, a
    Tool), `dt_vent` (with vent=True) and the cuts `dt_<branch>` (and `dt_<run>_vented`). Refused (`bad-joinery`): a
    branch wider than its first run (a saddle can't wrap a smaller tube; a later run only trims a side, as the seat tube
    does a down tube's end at the shell); (`bad-feature-args`) a part not placed by
    `weld.tube`, a branch coped onto itself."""
    source = caller_source()
    runs = list(onto) if isinstance(onto, (list, tuple)) else [onto]
    if not runs:
        raise ModelError("weld.cope onto= names at least one tube", code="bad-feature-args", source=source)
    for run in runs:
        check_call("weld.cope", branch, run, reason, source)
        if run is branch:
            raise ModelError(f"weld.cope: {branch.path} can't be coped onto itself", code="bad-feature-args",
                             source=source)
    if not isinstance(vent, bool):
        raise ModelError(f"weld.cope vent= is True or False, got {value_text(vent)}", code="bad-feature-args",
                         source=source)
    b_line = _line(branch, "weld.cope", source)
    for i, run in enumerate(runs):
        _line(run, "weld.cope", source)
        if i == 0 and branch.od.value > run.od.value + 1e-9:  # a later run only trims a side: a partial cope
            raise ModelError(f"weld.cope: {branch.name} (Ø{branch.od.value:g}) is wider than {run.name} "
                             f"(Ø{run.od.value:g}): a cope wraps the branch round a run at least as wide; cope "
                             f"{run.name} onto {branch.name}, or use a larger run", code="bad-joinery",
                             source=source)
    tools = [_envelope(run) for run in runs]
    nodes = {role_of(run): tool for run, tool in zip(runs, tools)}
    nodes[role_of(branch)] = lambda: Cut(branch, by=tools)
    if vent:
        run = runs[0]
        r_line = _line(run, "weld.cope", source)
        end = min((0, 1), key=lambda i: _off_axis(r_line, b_line[i]))
        tip = b_line[end]
        inward = _unit(tuple(y - x for x, y in zip(b_line[end], b_line[1 - end])))
        r_axis = _unit(tuple(y - x for x, y in zip(*r_line)))
        sin = math.sqrt(max(1 - _dot(inward, r_axis) ** 2, 1e-6))
        reach = (run.od.value / 2 + 1.0) / sin + _off_axis(r_line, tip)
        drill = Vent(length=reach * mm)
        drill.at(tip[0] * mm, tip[1] * mm, tip[2] * mm, axis=inward)
        drill.record()
        nodes["vent"] = drill
        nodes[f"{role_of(run)}_vented"] = lambda: Cut(run, by=drill)
    return KitJoint("weld.cope", reason, nodes, source,
                    {"kind": "cope", "branch": branch.name, "onto": [r.name for r in runs], "vent": vent})


def _off_axis(line: tuple, p: tuple) -> float:
    """How far `p` lies from `line`'s infinite axis (mm)."""
    q = _closest_on(line, p)
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(p, q)))


def slot(tube: Part, *, onto: Part, reason: str | None = None) -> KitJoint:
    """Slot `tube`'s end over `onto` (a plate's tab: a dropout): the plate's body cuts the slot, and the weld runs
    round the slot's edges. Assigned (`self.cs = weld.slot(self.stay, onto=self.dropout)`), it registers the cut
    `cs_<tube>`."""
    source = caller_source()
    check_call("weld.slot", tube, onto, reason, source)
    _line(tube, "weld.slot", source)
    if isinstance(onto, Tool):
        raise ModelError(f"weld.slot onto= is the part the tube is welded to, not a Tool ({onto.path})",
                         code="bad-feature-args", source=source)
    return KitJoint("weld.slot", reason, {role_of(tube): lambda: Cut(tube, by=onto)}, source,
                    {"kind": "slot", "branch": tube.name, "onto": [onto.name], "vent": False})


def socket(tube: Part, *, into: Part, reason: str | None = None) -> KitJoint:
    """Set `tube`'s end in a socket bored in `into` (a block: a fork crown), the bore the tube's outside; the weld
    runs round the socket's mouth. Assigned (`self.cb = weld.socket(self.blade, into=self.crown)`), it registers
    `cb_<tube>` (the tube's envelope, a Tool) and the cut `cb_<into>`."""
    source = caller_source()
    check_call("weld.socket", tube, into, reason, source)
    _line(tube, "weld.socket", source)
    if isinstance(into, Tube):
        raise ModelError(f"weld.socket into= is a block bored for the tube; {into.name} is a tube: weld.cope "
                         f"{tube.name} onto it", code="bad-feature-args", source=source)
    tool = _envelope(tube)
    return KitJoint("weld.socket", reason, {role_of(tube): tool, role_of(into): lambda: Cut(into, by=tool)}, source,
                    {"kind": "socket", "branch": tube.name, "onto": [into.name], "vent": False})


# --- the checks ---------------------------------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class WeldJoint(Declaration):
    """One weld kit joint of the checking assembly (`aicad.kernel.welds.run_joint`): `kind` ("cope", "slot",
    "socket"), the `branch` tube, the parts it is welded `onto`, and the kit call's `call` name."""

    measured_by = Measured("aicad.kernel.welds:run_joint")

    kind: str = "cope"
    branch: object = None
    onto: tuple = ()
    call: str = ""

    def default_name(self) -> str:
        what = {"cope": "coped onto", "slot": "slotted onto", "socket": "socketed into"}[self.kind]
        return f"weld {self.call}: {self.branch.name} {what} {', '.join(p.name for p in self.onto)}"


@dataclasses.dataclass(frozen=True)
class WeldVents(Declaration):
    """`weld vents` (`aicad.kernel.welds.run_vents`): every tube of the checking assembly's weld joints has a way
    out for its air: an end no joint seals, a hole into it, or a vent a cope drilled."""

    measured_by = Measured("aicad.kernel.welds:run_vents")

    joints: tuple = ()  # `(kind, branch, onto parts, vent)` of each joint

    def default_name(self) -> str:
        return "weld vents"


def joints_of(assembly: Assembly) -> list:
    """`(call, kind, branch, onto, vent)` of each weld kit call `assembly` recorded, in order."""
    out = []
    for call in assembly.__dict__.get("_kit_calls", ()):
        if not call.call.startswith("weld."):
            continue
        a = call.args
        out.append((call.name, a["kind"], getattr(assembly, a["branch"]),
                    tuple(getattr(assembly, n) for n in a["onto"]), bool(a.get("vent"))))
    return out


@declares(many=True)
def checks(assembly: Assembly) -> tuple:
    """A `WeldJoint` check for each weld kit joint `assembly` made, and `weld vents` over its tubes. In the
    assembly's `checks()`: `yield from weld.checks(self)`."""
    source = caller_source()
    if not isinstance(assembly, Assembly) or isinstance(assembly, PartPattern):
        raise ModelError(f"weld.checks takes the assembly whose build() made the joints (self), got "
                         f"{value_text(assembly)}", code="bad-check-args", source=source)
    found = joints_of(assembly)
    if not found:
        raise ModelError(f"weld.checks: {assembly.path} made no weld joint (weld.cope, weld.slot, weld.socket) in "
                         f"its build()", code="bad-check-args", source=source)
    out = [WeldJoint(kind, branch, onto, name, source=source) for name, kind, branch, onto, _ in found]
    out.append(WeldVents(tuple((kind, branch, onto, vent) for _, kind, branch, onto, vent in found), source=source))
    return tuple(out)
