"""The framing kit (the garden shed): a frame of sawn timber members, each cut from a stock section to length,
notched or trimmed where it bears on another, and nailed; the checks, the lints and the fab pack's `timber.md` read it.

    from aicad.cards import timber
    from aicad.kits import framing

    STUD = timber.metric(47, 75)

    class Wall(Assembly):
        def build(self):
            self.sole = framing.member((0*m, 0*m, 0*m), (3*m, 0*m, 0*m), spec=STUD, up=(0, 1, 0))   # laid flat
            self.stud = framing.member(..., spec=STUD, up=(0, 1, 0))                             # its depth across the wall
            self.ss = framing.nail(self.sole, self.stud, nails=2, size="3.75x90")                # through the plate into its end
            self.bm = framing.notch(self.rafter, onto=self.plate)                                # a birdsmouth
            self.rr = framing.trim(self.rafter, to=self.ridge)                                   # a plumb cut flush to the ridge

        def checks(self):
            yield from framing.checks(self)
            yield framing.span(self.rafter, supports=[self.plate, self.ridge], dead=0.3*kPa, imposed=0.6*kPa,
                               spacing=600*mm)

**Members.** `framing.member(a, b, spec=, up=)` is a `Member` (a `Part`: `process = "timber"`, its material the spec's
strength class) from point `a` to point `b` of the assembly, cut from the `timber` card's stock `spec`
(`timber.metric(47, 100)`, `timber.dimensional("2x4")`): its own +z along a to b, its origin at a, the section about
the line; its own +x along `up` made square to the line (the section's width, its larger side: its depth), its own +y
the thickness. `up=(0, 0, 1)` stands a horizontal member on edge (a joist, a rafter); a horizontal `up` square to it
lays it flat (a plate); a vertical member (a stud) names the way its depth faces (`up=(0, 1, 0)`: across a wall
along x). The member follows its spec (the card's `section` rule). `cls=` a subclass of `Member` adds its own
features after `super().build()`.

**Joints**, each recorded as core nodes only (`aicad.kits`):
- `nail(through, into, nails=2, size="3.35x75", skew=False)`: `nails` round wire nails of `size` (`framing_rules.NAILS`)
  driven through `through` into `into` where they touch, square to their contact (face nailing; through a plate into
  a stud's end is end nailing), or `skew=True` at an angle through `through`'s side (toe nailing, where no face of
  `through` lies flat on `into`). It makes no node: the check reads the two members as built.
- `notch(member, onto=other)`: `member` is cut by `other`'s section (its envelope, a Tool), so it sits down over it: a
  rafter's birdsmouth on a wall plate, a housing. Overlap the member with `other` by the notch's depth.
- `trim(member, to=other)`: `member`'s end is cut flush to the face of `other` it reaches first from its start `a`: a
  rafter's plumb cut against the ridge, a gable stud's raking top under a rafter. Run the member to or past that face.

**Checks.** `framing.checks(self)` declares one check per joint (`aicad.kernel.framing`): a nail joint's members touch,
its nails go in square to a flat contact (or skew), each reaches 8 diameters into the second member and does not run
out of it (`framing-nail-through`), the member it goes through is thick enough not to split (7d), and the nails fit
the contact at Eurocode 5's spacings and edge distances; a notch or trim leaves the member in one piece touching what
it bears on, and a notch cuts no more than a third of the member's depth (`framing-notch`).
`framing.span(member, supports=, dead=, imposed=, spacing=)` checks a member as a beam on those supports: bending
against its spec's design strength and its sag against span/300.

**The fab pack** (`aicad export --format fab`) writes `timber.md`: the cut list (each member's section, grade, length
and ends), the lengths to buy laid out with a saw kerf, and the nail schedule; the BOM's fasteners count the nails.

Not modelled: the nails as bodies (a joint's nails are a count and a size), screws, bolts and framing anchors, glue,
sheathing and cladding, the timber's moisture and shrinkage, its preservative treatment, and splices.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math

from aicad.checks import Declaration, Measured, declares
from aicad.core.boolean import Cut, Tool
from aicad.core.features import Box
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, Part, PartPattern
from aicad.core.spine import cross, square_to
from aicad.core.units import Length, Quantity, deg, mm, require, to_mm, value_text
from aicad.errors import caller_source
from aicad.framing_rules import NAILS, nail as nail_size
from aicad.kits import KitJoint, check_call, role_of

__all__ = ["Member", "MemberEnvelope", "NailJoint", "CutJoint", "Span", "TrimTool", "checks", "member", "nail",
           "notch", "span", "trim"]


class Member(Part):
    """A sawn timber member, `width` (its depth, the section's larger side, along its own +x) by `thickness` (along +y),
    `length` long along +z from its origin, the section about the z axis: cut from its `spec` (a `timber` card
    stock, set by `framing.member`). `process = "timber"`. Place it with `framing.member(a, b, spec=, up=)`."""

    process = "timber"
    width: Length = 100 * mm
    thickness: Length = 47 * mm
    length: Length = 1000 * mm
    spec = None  # the timber card's spec it is cut from (`framing.member` sets it)

    def build(self):
        self.body = Box(self.width, self.thickness, self.length)  # z 0 to its length
        if self.spec is not None:
            self.follows(self.spec, board=self)


class MemberEnvelope(Tool):
    """A member's section as a solid box where the member is (`width` x `thickness` x `length` along its own +z):
    what a notch cuts with. `bought = False`."""

    bought = False

    width: Length = 100 * mm
    thickness: Length = 47 * mm
    length: Length = 1000 * mm

    def build(self):
        self.body = Box(self.width, self.thickness, self.length)  # z 0 to its length


class TrimTool(Tool):
    """A box in the axes of the member a trim cuts to, from corner (`x0`, `y0`, `z0`) to (`x1`, `y1`, `z1`):
    everything on and beyond the face trimmed to. `bought = False`."""

    bought = False
    x0: Length = 0 * mm
    y0: Length = 0 * mm
    z0: Length = 0 * mm
    x1: Length = 1 * mm
    y1: Length = 1 * mm
    z1: Length = 1 * mm

    def build(self):
        self.body = Box(self.x1 - self.x0, self.y1 - self.y0, self.z1 - self.z0).at(
            (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2, self.z0)  # a Box stands on its z


# --- placing a member ---------------------------------------------------------------------------------------------

def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _unit(v) -> tuple:
    n = math.sqrt(_dot(v, v))
    return tuple(c / n for c in v)


def _point(p, what: str, source) -> tuple:
    if not (isinstance(p, (tuple, list)) and len(p) == 3):
        raise ModelError(f"framing.member {what} is a point (x, y, z) of lengths, like (0*m, 0*m, 2.4*m), got "
                         f"{value_text(p)}", code="bad-feature-args", source=source)
    return tuple(to_mm(c, f"framing.member {what}", source) for c in p)


def _turn_for(axis: tuple, up: tuple) -> float:
    """The turn (deg) about `axis` that lays a part's own +x (as `axis_frame` sets it) on `up` made square to it."""
    from aicad.core.placement import axis_frame

    u, v, _ = axis_frame(axis)
    return math.degrees(math.atan2(_dot(up, v), _dot(up, u)))


def _section(spec, source) -> tuple[float, float]:
    """`(width, thickness)` mm of a timber card spec (its larger side, its smaller)."""
    from aicad.cards.timber import Dimensional, Metric

    if not isinstance(spec, (Dimensional, Metric)):
        raise ModelError(f"framing.member spec= is a timber card stock, timber.metric(47, 100) or "
                         f"timber.dimensional(\"2x4\"), got {value_text(spec)}", code="bad-feature-args",
                         source=source)
    a, b = spec.width.value, spec.thickness.value
    return max(a, b), min(a, b)


def member(a, b, *, spec, up, cls: type = Member, **params) -> Member:
    """A `cls` (a `Member`) of the timber card's stock `spec` from point `a` to point `b` of the assembly: its own +z
    along a to b, its depth (the section's larger side, its own +x) along `up` made square to the line. `params`:
    `cls`'s own parameters. Assign it in an Assembly's `build()`: `self.joist = framing.member((0*m, 0*m, 0.1*m),
    (0*m, 2.4*m, 0.1*m), spec=timber.metric(47, 100), up=(0, 0, 1))`."""
    source = caller_source()
    if not (isinstance(cls, type) and issubclass(cls, Member)):
        raise ModelError(f"framing.member cls= is Member or a subclass of it, got {value_text(cls)}",
                         code="bad-feature-args", source=source)
    p0, p1 = _point(a, "a", source), _point(b, "b", source)
    d = tuple(y - x for x, y in zip(p0, p1))
    length = math.sqrt(_dot(d, d))
    if length < 1e-6:
        raise ModelError(f"framing.member a and b are the same point {value_text(a)}: a member runs between two "
                         f"points", code="bad-feature-args", source=source)
    if not (isinstance(up, (tuple, list)) and len(up) == 3 and all(isinstance(c, (int, float)) for c in up)
            and math.sqrt(_dot(up, up)) > 1e-9):
        raise ModelError(f"framing.member up= is a direction (x, y, z), the way the section's depth faces, got "
                         f"{value_text(up)}", code="bad-feature-args", source=source)
    axis = _unit(d)
    x = square_to(_unit(tuple(float(c) for c in up)), axis)
    if x is None:
        raise ModelError(f"framing.member up={value_text(up)} runs along the member: name the way its depth faces "
                         f"across it (a stud in a wall along x: up=(0, 1, 0))", code="bad-feature-args",
                         source=source)
    width, thickness = _section(spec, source)
    part = cls(width=width * mm, thickness=thickness * mm, length=length * mm, **params)
    object.__setattr__(part, "spec", spec)
    object.__setattr__(part, "material", _material(spec))
    part.at(p0[0] * mm, p0[1] * mm, p0[2] * mm, turn=_turn_for(axis, x) * deg, axis=axis)
    object.__setattr__(part, "_framing", (p0, p1, (x, cross(axis, x), axis)))
    return part


def _material(spec) -> str:
    """The material of a member of `spec`: its strength class's (`c16`, `c24`), else SPF's (`spf`)."""
    grade = (getattr(spec, "grade", None) or "").lower()
    return grade if grade in ("c16", "c24") else "spf"


# --- the joints ---------------------------------------------------------------------------------------------------

def frame_of(part: Part, call: str, source=None) -> tuple:
    """`(a, b, (x, y, z))` of a member placed by `framing.member`, in its assembly's axes (mm, unit vectors)."""
    got = part.__dict__.get("_framing") if isinstance(part, Member) else None
    if got is None:
        raise ModelError(f"{call}: {part.path} is not a member placed by framing.member(a, b, spec=, up=); the "
                         f"framing kit reads where a member runs", code="bad-feature-args", source=source)
    return got


def _reason(call: str, reason, source):
    if reason is not None and not isinstance(reason, str):
        raise ModelError(f"{call}() reason= is a sentence saying why this joint, got {value_text(reason)}",
                         code="bad-feature-args", source=source)


def nail(through: Part, into: Part, *, nails: int = 2, size: str = "3.35x75", skew: bool = False,
         predrill: bool = False, reason: str | None = None) -> KitJoint:
    """Nail `through` to `into`: `nails` round wire nails of `size` (`"3.35x75"`, d x length in mm, one of
    `framing_rules.NAILS`) driven through `through` into `into`, square to the face they touch on (or `skew=True`:
    toe-nailed through `through`'s side). `predrill=True`: pilot holes are drilled in `through`, so the nails may sit
    closer to its ends and edges and to each other (Eurocode 5's pre-drilled spacings). Assigned (`self.ss = framing.nail(self.sole, self.stud)`), it makes no node:
    `framing.checks` checks it."""
    source = caller_source()
    check_call("framing.nail", through, into, reason, source)
    frame_of(through, "framing.nail", source)
    frame_of(into, "framing.nail", source)
    if through is into:
        raise ModelError(f"framing.nail: {through.name} can't be nailed to itself", code="bad-feature-args",
                         source=source)
    if not (isinstance(nails, int) and not isinstance(nails, bool) and nails >= 1):
        raise ModelError(f"framing.nail nails= is how many nails, a whole number of at least 1, got "
                         f"{value_text(nails)}", code="bad-feature-args", source=source)
    if nail_size(size) is None:
        raise ModelError(f"framing.nail size={value_text(size)}: a round wire nail as \"d x length\" in mm, one of "
                         f"{', '.join(repr(k) for k in NAILS)}", code="bad-feature-args", source=source)
    if not isinstance(predrill, bool):
        raise ModelError(f"framing.nail predrill= is True or False, got {value_text(predrill)}",
                         code="bad-feature-args", source=source)
    if not isinstance(skew, bool):
        raise ModelError(f"framing.nail skew= is True or False, got {value_text(skew)}", code="bad-feature-args",
                         source=source)
    return KitJoint("framing.nail", reason, {}, source,
                    {"kind": "nail", "a": through.name, "b": into.name, "nails": nails,
                     "size": "{:g}x{:g}".format(*nail_size(size)), "skew": skew, "predrill": predrill})


def _envelope(of: Member) -> MemberEnvelope:
    tool = MemberEnvelope(width=of.width, thickness=of.thickness, length=of.length)
    object.__setattr__(tool, "_placement", dataclasses.replace(of._placement))
    object.__setattr__(tool, "_placed_by", of._placed_by)
    tool.record()
    return tool


def notch(member: Part, *, onto: Part, reason: str | None = None) -> KitJoint:
    """Notch `member` over `onto`: `member` is cut by `onto`'s section where they overlap (a rafter's birdsmouth on a
    wall plate: its seat on the plate's top, its plumb cut on the plate's inner face). Assigned
    (`self.bm = framing.notch(self.rafter, onto=self.plate)`), it registers `bm_<onto>` (`onto`'s envelope, a Tool)
    and the cut `bm_<member>`."""
    source = caller_source()
    check_call("framing.notch", member, onto, reason, source)
    frame_of(member, "framing.notch", source)
    frame_of(onto, "framing.notch", source)
    if member is onto:
        raise ModelError(f"framing.notch: {member.name} can't be notched over itself", code="bad-feature-args",
                         source=source)
    tool = _envelope(onto)
    return KitJoint("framing.notch", reason, {role_of(onto): tool, role_of(member): lambda: Cut(member, by=tool)},
                    source, {"kind": "notch", "a": member.name, "b": onto.name})


def _local(frame: tuple, p: tuple) -> tuple:
    """`p` (assembly mm) in a member's own axes."""
    a, _, axes = frame
    w = tuple(c - o for c, o in zip(p, a))
    return tuple(_dot(w, e) for e in axes)


def trim_face(member: Part, to: Part, source=None) -> tuple:
    """`(axis, side, plane)`: the face of `to` (in its own axes: `axis` 0, 1 or 2, `side` -1 or +1 its outward
    normal's sign, `plane` its place in mm) that `member`'s line crosses first from its start, within the face, with
    the start outside it. Refused (`bad-feature-args`): a member whose line crosses no face of `to` from outside it."""
    fa = frame_of(member, "framing.trim", source)
    fb = frame_of(to, "framing.trim", source)
    p0, p1 = _local(fb, fa[0]), _local(fb, fa[1])
    half = (to.width.value / 2, to.thickness.value / 2)
    faces = [(0, -1, -half[0]), (0, 1, half[0]), (1, -1, -half[1]), (1, 1, half[1]), (2, -1, 0.0),
             (2, 1, to.length.value)]
    best = None
    for axis, side, plane in faces:
        out0 = (p0[axis] - plane) * side  # how far the start lies outside this face
        out1 = (p1[axis] - plane) * side
        if out0 <= 1e-6 or out1 > 1e-6:
            continue
        t = out0 / (out0 - out1)
        hit = tuple(c0 + t * (c1 - c0) for c0, c1 in zip(p0, p1))
        bounds = ((-half[0], half[0]), (-half[1], half[1]), (0.0, to.length.value))
        if any(i != axis and not (lo - 1e-6 <= hit[i] <= hi + 1e-6) for i, (lo, hi) in enumerate(bounds)):
            continue  # the line crosses the face's plane outside the face
        if best is None or t < best[0]:
            best = (t, axis, side, plane)
    if best is None:
        raise ModelError(f"framing.trim: {member.name} does not reach a face of {to.name} from its start: run it from "
                         f"outside {to.name} to or past the face it is trimmed to", code="bad-feature-args",
                         source=source)
    return best[1:]


def trim(member: Part, *, to: Part, reason: str | None = None) -> KitJoint:
    """Trim `member`'s end flush to `to`: everything of `member` on and beyond the face of `to` its line reaches first
    from its start is cut away (a rafter's plumb cut against the ridge board, a gable stud's raking top under the end
    rafter). Assigned (`self.rr = framing.trim(self.rafter, to=self.ridge)`), it registers `rr_<to>` (a `TrimTool` in
    `to`'s axes) and the cut `rr_<member>`."""
    source = caller_source()
    check_call("framing.trim", member, to, reason, source)
    if member is to:
        raise ModelError(f"framing.trim: {member.name} can't be trimmed to itself", code="bad-feature-args",
                         source=source)
    axis, side, plane = trim_face(member, to, source)
    # the tool spans the member's corners in `to`'s axes, 1mm over, on and beyond the face: no larger, since a cut's
    # no-effect guard reads against the tool's own volume (a tool metres across hides a rafter's end in its noise)
    fa, fb = frame_of(member, "framing.trim", source), frame_of(to, "framing.trim", source)
    a0, _, (ex, ey, ez) = fa
    hw, ht = member.width.value / 2, member.thickness.value / 2
    corners = [_local(fb, tuple(o + i * x + j * y + k * z for o, x, y, z in zip(a0, ex, ey, ez)))
               for i in (-hw, hw) for j in (-ht, ht) for k in (0.0, member.length.value)]
    lo = [min(c[i] for c in corners) - 1.0 for i in range(3)]
    hi = [max(c[i] for c in corners) + 1.0 for i in range(3)]
    if side > 0:  # the face's outward normal +: the tool covers what lies on its inner side and beyond
        hi[axis] = plane
    else:
        lo[axis] = plane
    tool = TrimTool(**{k: v * mm for k, v in zip(("x0", "y0", "z0", "x1", "y1", "z1"), (*lo, *hi))})
    object.__setattr__(tool, "_placement", dataclasses.replace(to._placement))
    object.__setattr__(tool, "_placed_by", to._placed_by)
    tool.record()
    return KitJoint("framing.trim", reason, {role_of(to): tool, role_of(member): lambda: Cut(member, by=tool)},
                    source, {"kind": "trim", "a": member.name, "b": to.name})


# --- the checks ---------------------------------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class NailJoint(Declaration):
    """One `framing.nail` joint of the checking assembly (`aicad.kernel.framing.run_nail`): `nails` nails of `size`
    through `a` into `b`, `skew` or square to their contact; `call` the kit call's name."""

    measured_by = Measured("aicad.kernel.framing:run_nail")

    a: object = None
    b: object = None
    nails: int = 2
    size: str = "3.35x75"
    skew: bool = False
    call: str = ""
    predrill: bool = False

    def default_name(self) -> str:
        how = "skew-nailed" if self.skew else "nailed"
        return f"framing {self.call}: {self.a.name} {how} into {self.b.name} ({self.nails} x {self.size})"


@dataclasses.dataclass(frozen=True)
class CutJoint(Declaration):
    """One `framing.notch` or `framing.trim` of the checking assembly (`aicad.kernel.framing.run_cut`)."""

    measured_by = Measured("aicad.kernel.framing:run_cut")

    kind: str = "notch"
    a: object = None
    b: object = None
    call: str = ""

    def default_name(self) -> str:
        what = "notched over" if self.kind == "notch" else "trimmed to"
        return f"framing {self.call}: {self.a.name} {what} {self.b.name}"


def joints_of(assembly: Assembly) -> list:
    """`(call name, kind, a, b, args)` of each framing kit call `assembly` recorded, in order."""
    out = []
    for call in assembly.__dict__.get("_kit_calls", ()):
        if not call.call.startswith("framing."):
            continue
        a = call.args
        out.append((call.name, a["kind"], getattr(assembly, a["a"]), getattr(assembly, a["b"]), a))
    return out


@declares(many=True)
def checks(assembly: Assembly) -> tuple:
    """A `NailJoint` or `CutJoint` check for each framing kit joint `assembly` made. In the assembly's `checks()`:
    `yield from framing.checks(self)`."""
    source = caller_source()
    if not isinstance(assembly, Assembly) or isinstance(assembly, PartPattern):
        raise ModelError(f"framing.checks takes the assembly whose build() made the joints (self), got "
                         f"{value_text(assembly)}", code="bad-check-args", source=source)
    found = joints_of(assembly)
    if not found:
        raise ModelError(f"framing.checks: {assembly.path} made no framing joint (framing.nail, framing.notch, "
                         f"framing.trim) in its build()", code="bad-check-args", source=source)
    out = []
    for name, kind, a, b, args in found:
        if kind == "nail":
            out.append(NailJoint(a, b, args["nails"], args["size"], args["skew"], name, args.get("predrill", False),
                                 source=source))
        else:
            out.append(CutJoint(kind, a, b, name, source=source))
    return tuple(out)


@dataclasses.dataclass(frozen=True)
class Span(Declaration):
    """`framing.span` (`aicad.kernel.framing.run_span`): `member` as a beam on `supports`, carrying `dead` and
    `imposed` area loads (stresses: kPa) over `spacing` (each member's share of the surface), `imposed` on plan
    (snow) or along the member (`on_plan=False`: a floor's)."""

    measured_by = Measured("aicad.kernel.framing:run_span")

    member: object = None
    supports: tuple = ()
    dead: Quantity | None = None
    imposed: Quantity | None = None
    spacing: Quantity | None = None
    on_plan: bool = True

    def default_name(self) -> str:
        return f"framing span: {self.member.name} on {', '.join(s.name for s in self.supports)}"


@declares
def span(member: Part, *, supports, dead: Quantity, imposed: Quantity, spacing: Quantity, on_plan: bool = True,
         name: str | None = None) -> Span:
    """Check `member` (placed by `framing.member`) as a beam on `supports` (the members it bears on; the longest bay
    between their bearings is read as simply supported), under `dead` and `imposed` area loads (kPa) gathered over
    `spacing` (the members' centres), the imposed load on plan (snow; `on_plan=False`: along the member, a floor's),
    and its own weight: its bending stress against its spec's design strength (a metric stock's EN 1995-1-1 fm_d
    against factored loads, a US stock's NDS Fb against the loads as they are) and its sag under the loads as they
    are against span/300."""
    source = caller_source()
    frame_of(member, "framing.span", source)
    sups = tuple(supports) if isinstance(supports, (list, tuple)) else (supports,)
    if not sups:
        raise ModelError("framing.span supports= names the members it bears on", code="bad-check-args",
                         source=source)
    for s in sups:
        if not isinstance(s, Part) or isinstance(s, PartPattern) or s is member:
            raise ModelError(f"framing.span supports= are the parts {member.name} bears on, got {value_text(s)}",
                             code="bad-check-args", source=source)
    for what, q in (("dead", dead), ("imposed", imposed)):
        require(q, "stress", f"framing.span {what}", source)
    require(spacing, "length", "framing.span spacing", source)
    return Span(member, sups, dead, imposed, spacing, bool(on_plan), name=name, source=source)
