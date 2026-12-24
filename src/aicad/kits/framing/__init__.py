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
            self.tc = framing.end_cut(self.rafter, end="a", cut="plumb")                         # its tail on a fascia's line

        def checks(self):
            yield from framing.checks(self)
            yield framing.span_ok(self.rafter, supports=[self.plate, self.ridge], dead=0.3*kPa, imposed=0.6*kPa,
                               spacing=600*mm)

**Members.** `framing.member(a, b, spec=, up=)` is a `Member` (a `Part`: `process = "timber"`, its material the spec's
strength class) from point `a` to point `b` of the assembly, cut from the `timber` card's stock `spec`
(`timber.metric(47, 100)`, `timber.dimensional("2x4")`): its own +z along a to b, its origin at a, the section about
the line; its own +x along `up` made square to the line (the section's width, its larger side: its depth), its own +y
the thickness. `up=(0, 0, 1)` stands a horizontal member on edge (a joist, a rafter); a horizontal `up` square to it
lays it flat (a plate); a vertical member (a stud) names the way its depth faces (`up=(0, 1, 0)`: across a wall
along x). The member follows its spec (the card's `section` rule). `cls=` a subclass of `Member` adds its own
features after `super().build()`.

**Sheets.** `framing.sheet(a, b, width=, out=, spec=)` is a `SheetPanel` (`process = "board"`: plywood, OSB, a cladding
sheet) of the `timber` card's sheet `spec` (`timber.osb(18)`, `timber.plywood(12)`; or `thickness=`, `product=` and
`material=`), laid by its back face on the members: `a` to `b` the back face's middle line along its length (its
grain), `width` across, its face looking `out`. `outline=` a convex shape in its face (a gable's raked sheet),
`openings=` rectangles through it, `grain=True` keeps the cut list from turning it on the sheet.
`framing.under(sheet, members)` names the members it lies on with a side, read from where the kit placed both.

**Joints**, each recorded as core nodes only (`aicad.kits`):
- `nail(through, into, nails=2, size="3.35x75", skew=False)`: `nails` round wire nails of `size` (`framing_rules.NAILS`)
  driven through `through` into `into` where they touch, square to their contact (face nailing; through a plate into
  a stud's end is end nailing), or `skew=True` at an angle through `through`'s side (toe nailing, where no face of
  `through` lies flat on `into`). It makes no node: the check reads the two members as built. A face-nailed joint's
  nails fit its true contact patch (the common face of the two bodies: a parallelogram where they cross at an angle,
  a notched face's roomiest convex part). Each skew nail is a line (`aicad.kits.framing.kernel.framing_measured.skew_lines`, placed from
  the members as built): started on a side face of `through` (the two most square to the joint, its broad ones
  where both are; alternate faces) `framing_rules.SKEW_START` (a third of its length) back from the joint's face,
  driven at `SKEW_ANGLE` (30deg) to the square of that face, leaning in; each face's nails in a row along the joint,
  centred on it, 10d apart along `through`'s grain (5d across) and 5d from the joint's ends. `through` a sheet: nailed
  square through its face in a row along the member, by default the fewest nails at Eurocode 5's sheathing spacings
  (at most 150mm where the sheet's edge lands, 300mm on an intermediate support; `board_rules`). Never `into` a sheet.
- `notch(member, onto=other)`: `member` is cut by `other`'s section (its envelope, a Tool), so it sits down over it: a
  rafter's birdsmouth on a wall plate, its heel over the wall's cladding (`other` a sheet), a housing. Overlap the member with `other` by the notch's depth.
- `trim(member, to=other)`: `member`'s end is cut flush to the face of `other` it reaches first from its start `a`: a
  rafter's plumb cut against the ridge, a gable stud's raking top under a rafter. Run the member to or past that face.
- `end_cut(member, end="b", cut="plumb", at=None)`: a free end cut `"plumb"` (a vertical plane, square to the member
  on plan: a rafter's tail on a fascia's line), `"level"` (a horizontal one: a tail's soffit) or `"square"` (to
  `at`), through `at` (a point of the assembly) or the end's long point (the corner of its square end the cut keeps
  at full length: a plumb tail's lower edge), by a `TrimTool` sized to what it removes. Run the member's line on so
  that point is where the cut goes (the shed's rafters run on half their depth's slope past the fascia's line).

- `tie(a, b, anchor="H2.5A", face=, a_face=None, offset=None)`: a bought framing anchor (`framing_rules.ANCHORS`: a
  hurricane tie, a stud-plate tie) tying `a` down to `b`, its legs flush on their side faces that look out the way
  `face` does (`a_face` on `a`), where the members' lines come nearest. It registers `<name>_anchor` (the bought
  `Anchor`, its leg on `a`) and `<name>_leg` (its leg on `b`).

**Checks.** `framing.checks(self)` declares one check per joint (`aicad.kits.framing.kernel.framing_measured`): a nail joint's members touch,
its nails go in square to a flat contact (or skew), each reaches 8 diameters into the second member and does not run
out of it (`framing-nail-through`), the member it goes through is thick enough not to split (7d), and the nails fit
the contact at Eurocode 5's spacings and edge distances (its true patch: the message gives its size, area and the
members' angle). A skew nail's line is intersected with both bodies: its length in each (the head side's and the
point's, which `nails_hold`, `uplift` and `racking` read) must reach 8d into `into`, and a nail that runs out of a face
of `into` (`framing-nail-through`) or misses it fails, naming how far; each face's row must fit the joint. A notch or
trim leaves the member in one piece touching what it bears on, and a notch cuts no more than a third of the member's
depth (`framing-notch`); an end cut leaves it one piece and removes something (the angle off square and the volume
named). A sheet's nails lie on a side of the member (never its end grain), reach 8d into it, and their row keeps
within the sheathing spacings.
`framing.span_ok(member, supports=, dead=, imposed=, spacing=)` checks a member as a beam on those supports: bending
against its spec's design strength and its sag against span/300. An anchor's legs lie flush on their members and
clear of both. `framing.uplift_ok(rafter, supports=, wind=, dead=, spacing=, path=[(plate, stud), (stud, sole)])`
checks the wind's net lift on a member against the anchors that tie it down, and on down `path`; a link of the path
nailed and not tied counts its nails' withdrawal (EN 1995-1-1 8.3.2), which a smooth nail in end grain has none of.

**Loads read from the model.** A span's reactions and a sloped span's thrust are `framing.TimberLoad`s, read when the checks
run from the spans they name, so a load follows the design:
- `framing.span_ok(..., point=[(load, at)])` adds point loads, each a `framing.load(dead=, imposed=)` (kN), a bare force
  (imposed), `(dead, imposed, at)`, or another span's `framing.reaction(span, at=support)`; `at` is a length along the
  member from its start or a part bearing on it (the middle of its bearing). By superposition: bending (each bay
  simply supported, an overhang's hogging, a continuous member's hogging over an interior bearing), shear (`k_cr`
  0.67), each bay's sag against span/300 and each overhang's tip against twice its length/300; for each support,
  EN 1995-1-1 6.5.2's notch shear on the h_ef the deepest `framing.notch` of the member there leaves (`k_v`, a square
  notch `i = 0`). A reaction is the member's continuous over its bearings (the three-moment equation), its dead
  load on every bay and its imposed load patterned where it adds to that reaction.
- `framing.thrust(span)`: the outward push at a sloped span's lower bearing (a rafter pair's, which a ceiling tie or
  the nails at its foot carry); loads add (`a + b`) and scale (`2 * a`). With `ridge="board"` (the default) the
  lower bearing takes the rafter's whole vertical load (`framing.reaction` there; at the top it refuses); with
  `span_ok(..., ridge="beam")` (a structural ridge, or one propped under the pair) both bearings take a beam's share and
  there is no thrust.
- `framing.nails_hold_ok(joint, shear=, withdrawal=, duration="medium", service=2, secondary=False)` checks a
  `framing.nail` joint's nails against a load (a `framing.TimberLoad`, a force, or none): Johansen's lateral capacity
  (EN 1995-1-1 8.2.2, the rope effect included), the withdrawal (8.3.2), `n_ef` along a row, `k_mod` for each load
  combination's duration, and shear with withdrawal combined linearly. A smooth nail in end grain takes no lateral
  load (a third, `secondary=True`, in a secondary structure) and no withdrawal. The nails are laid the least
  favourable way for n_ef: each row along the grain filled before the next.

**Racking.** `framing.racking_ok(wall, wind=, face=, shared=2)` checks a wall panel against the wind's push on the parts
in `face` above its half height, `shared` among the walls that carry it, by EN 1995-1-1 9.2.4.2 method A: each
sheet (`framing.sheet`, OSB or plywood) nailed to the wall's sole and top plate and as tall as the wall is a panel,
its nails `F_f,Rd b c / s` (x1.2 at an edge; `s` the widest spacing along its edges, read from its nail joints into
the wall's members, where the sheet's edge lands), b its width over the wall, a sheet narrower than h/4 not counted.
Each sheathed run's ends are held down against F h / b: the anchors (`framing.tie`) from the studs within 100mm of
the end to the sole, or else their nails' withdrawal, or the check fails naming the end (the dead load on it not
counted; the stud's bearing under the down force, and the sole's fixing below, not checked).

**The fab pack** (`aicad export --format fab`) writes `timber.md`: the cut list (each member's section, grade, length
and ends, an end cut named), the lengths to buy laid out with a saw kerf, and the nail schedule with where each skew
nail goes (its face, start, direction and its length in each member); the BOM's fasteners count the nails.
The sheets' cut list and their layouts on the sheets sold are `boards.md` and `boards/` (`aicad.kits.framing.kernel.fab_boards`).

Not modelled: the nails as bodies (a face-nailed joint's nails are a count and a size fitted to its contact; skew
nails are lines, not drawn), a skew nail through a third member on its way, an anchor's bend or twist between its
legs and its own nails' placing, screws, bolts, glue, braces, a roof's diaphragm, the fixing below a sole plate,
racking by method B, an axial force in a sloped member, sheets with an inside corner (split them in two), tongue and
groove, shiplap boards, the timber's moisture and shrinkage, its preservative treatment, and splices.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math

from aicad.checks import Declaration, Measured, declares
from aicad.core.boolean import Cut, Tool
from aicad.core.features import Box, Extrude
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, Part, PartPattern
from aicad.core.sketch import Sketch
from aicad.core.datums import square_to
from aicad.core.vec import cross
from aicad.core.units import Angle, Length, Quantity, SignedLength, deg, mm, require, to_mm, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.framing.framing_rules import ANCHORS, DURATIONS, NAILS, anchor as anchor_spec, hull, nail as nail_size
from aicad.kits import Join, KitJoint, carry, check_call, frame_in, part_at, part_of, path_in, role_of
from aicad.core.vec import dot as _dot
from aicad.core.vec import unit as _unit

__all__ = ["Anchor", "AnchorLeg", "SheetPanel", "Member", "MemberEnvelope", "NailJoint", "CutJoint", "Span", "TieJoint",
           "TrimTool", "Uplift", "checks", "end_cut", "member", "nail", "notch", "sheet", "span_ok", "tie", "trim", "under",
           "uplift_ok",
           "TimberLoad", "NailsHold", "Racking", "load", "nails_hold_ok", "racking_ok", "reaction", "thrust"]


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


class SheetPanel(Part):
    """A sheet-goods panel (plywood, OSB, MDF, a cladding sheet: `process = "board"`), `width` across (its own +x) by
    `thickness` (its own +y, its faces' normal) by `length` along its own +z from its origin (its grain: a plywood
    sheet's face grain, OSB's strong axis), about the z axis as a `Member`'s section is. `outline`: its shape in its
    face, `((along, across), ...)` mm (along its length from its start, across from its middle), convex, when it is
    not the whole rectangle (a gable's raked top); `openings`: `((along0, across0, along1, across1), ...)` mm,
    rectangles cut through it (a window). `grain`: its length must run along the sheet's (a faced or grooved cladding
    sheet, a face grain that shows): the cut list never turns it. `spec` (the timber card's `plywood` or `osb`) or
    `product` names what it is cut from. Place it with `framing.sheet(a, b, width=, out=, spec=)`."""

    process = "board"
    width: Length = 1220 * mm
    thickness: Length = 18 * mm
    length: Length = 2440 * mm
    spec = None  # the timber card's sheet (`framing.sheet` sets it)
    product = None  # its name without a spec ("MDF", "fibre cement")
    outline: tuple = ()
    openings: tuple = ()
    grain = False

    def build(self):
        t = self.thickness / 2
        if self.outline:  # its face's outline, drawn in its own (x, z) and pushed through its thickness along -y:
            # counter-clockwise in (along, across) is clockwise in (x, z), so the points go in reverse
            pts = [(v * mm, u * mm) for u, v in reversed(self.outline)]
            self.body = Extrude(Sketch.polygon(points=pts).at(0 * mm, t, 0 * mm, axis="-y"), self.thickness)
        else:
            self.body = Box(self.width, self.thickness, self.length)  # z 0 to its length
        for i, (u0, v0, u1, v1) in enumerate(self.openings):
            cut = Sketch.rect((v1 - v0) * mm, (u1 - u0) * mm).at((v0 + v1) / 2 * mm, -t, (u0 + u1) / 2 * mm,
                                                                  axis="-y")
            setattr(self, f"opening_{i}", Extrude(cut, self.thickness, cut=True))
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
    x1: SignedLength = 1 * mm
    y1: SignedLength = 1 * mm
    z1: SignedLength = 1 * mm

    def build(self):
        self.body = Box(self.x1 - self.x0, self.y1 - self.y0, self.z1 - self.z0).at(
            (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2, self.z0)  # a Box stands on its z


class AnchorLeg(Part):
    """A framing anchor's leg flush on a face of the member it is nailed to (a steel plate `run` along the member,
    `width` across the face, `t` thick standing out of it), in the member's own axes: the face's outward normal at
    `face` about the member's +z from its +x (0, 90, 180 or 270deg), `h` from the axis, the leg's middle `along` the
    member. The leg `framing.tie` draws on the member tied to: `bought = False` (it is the `Anchor`'s other leg)."""

    process = "none"
    bought = False
    colour = "#5A6068"  # galvanised steel, dark enough to stand out against the timber in a render
    face: Angle = 0 * deg
    h: Length = 50 * mm
    along: Length = 0 * mm
    run: Length = 60 * mm  # not `length`: the BOM reads a bought part's `length` as stock bought by length
    width: Length = 35 * mm
    t: Length = 1.2 * mm

    def build(self):
        f = math.radians(self.face.value)
        n = (math.cos(f), math.sin(f), 0.0)
        h = self.h.value
        self.body = Box(self.run, self.width, self.t).at(n[0] * h * mm, n[1] * h * mm, self.along,
                                                             _turn_for(n, (0.0, 0.0, 1.0)) * deg, axis=n)


class Anchor(AnchorLeg):
    """A bought framing anchor (a hurricane tie, a stud-plate tie: `framing_rules.ANCHORS`), drawn as its leg on the
    member it ties down (its other leg an `AnchorLeg`); the bend or twist between its legs is not drawn. Its
    `designation` and `bought_source` are its listing's."""

    bought = True
    designation = None
    bought_source = None


# --- placing a member ---------------------------------------------------------------------------------------------

def _point(p, what: str, source, call: str = "member") -> tuple:
    if not (isinstance(p, (tuple, list)) and len(p) == 3):
        raise ModelError(f"framing.{call} {what} is a point (x, y, z) of lengths, like (0*m, 0*m, 2.4*m), got "
                         f"{value_text(p)}", code="bad-feature-args", source=source)
    return tuple(to_mm(c, f"framing.{call} {what}", source) for c in p)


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

def frame_of(part: Part, call: str, source=None, board: bool = False) -> tuple:
    """`(a, b, (x, y, z))` of a member placed by `framing.member`, in its assembly's axes (mm, unit vectors); with
    `board`, a board placed by `framing.sheet` too (`a` its own origin, the middle of its thickness). A board where a
    member is asked for is refused: a sheet is only nailed (`framing.nail(board, member)`)."""
    if isinstance(part, SheetPanel):
        got = part.__dict__.get("_framing")
        if not board:
            raise ModelError(f"{call}: {part.path} is a board (a sheet): the framing kit nails a sheet to the members "
                             f"under it (framing.nail(sheet, member)); give it outline= or openings= to shape it",
                             code="bad-feature-args", source=source)
        if got is None:
            raise ModelError(f"{call}: {part.path} is not a board placed by framing.sheet(a, b, width=, out=, "
                             f"spec=); the framing kit reads where a sheet lies", code="bad-feature-args",
                             source=source)
        return got
    got = part.__dict__.get("_framing") if isinstance(part, Member) else None
    if got is None:
        raise ModelError(f"{call}: {part.path} is not a member placed by framing.member(a, b, spec=, up=); the "
                         f"framing kit reads where a member runs", code="bad-feature-args", source=source)
    return got


def _here(assembly: Assembly, part: Part, call: str, source=None, board: bool = False) -> tuple:
    """`frame_of(part)` in `assembly`'s axes: a member of a sub-assembly (a wall panel's plate) read through the
    sub-assembly's placement (`kits.frame_in`)."""
    a, b, axes = frame_of(part, call, source, board)
    if part.owner is assembly:
        return a, b, axes
    f = frame_in(assembly, part)
    return carry(f, a), carry(f, b), tuple(carry(f, e, direction=True) for e in axes)


def _place_like(tool: Part, of: Part, assembly: Assembly) -> None:
    """Place `tool` (a Tool of `assembly`) where `of` stands, in `assembly`'s axes: `of`'s own placement for a direct
    child; for a member of a sub-assembly, its own axes carried through the sub-assembly's (`_here`)."""
    if of.owner is assembly:
        object.__setattr__(tool, "_placement", dataclasses.replace(of._placement))
        object.__setattr__(tool, "_placed_by", of._placed_by)
        return
    from aicad.core.placement import Placement

    a, _, axes = _here(assembly, of, "framing")
    source = of._placed_by[1] if of._placed_by else None
    object.__setattr__(tool, "_placement", Placement(None, (a[0], a[1]), a[2], 0.0, source, axes=axes))
    object.__setattr__(tool, "_placed_by", (".at()", source))


def nail(through: Part, into: Part, *, nails: int | None = None, size: str = "3.35x75", skew: bool = False,
         predrill: bool = False, reason: str | None = None) -> KitJoint:
    """Nail `through` to `into`: `nails` round wire nails (2 by default) of `size` (`"3.35x75"`, d x length in mm, one
    of `framing_rules.NAILS`) driven through `through` into `into`, square to the face they touch on (or `skew=True`:
    toe-nailed through `through`'s side). `predrill=True`: pilot holes are drilled in `through`, so the nails may sit
    closer to its ends and edges and to each other (Eurocode 5's pre-drilled spacings). Assigned
    (`self.ss = framing.nail(self.sole, self.stud)`), it makes no node: `framing.checks` checks it.

    A sheet (`through` a `SheetPanel` placed by `framing.sheet`) is nailed through its face into the member it lies on, in
    a row along the member: by default the fewest nails at most 150mm apart where the sheet's edge lands on the
    member and 300mm on an intermediate one (`board_rules.EC5_SHEATHING`), each inside the sheet's and the member's
    edge distances (`board_rules.nail_row`); `nails=` sets the count, which the check holds to the same spacings."""
    source = caller_source()
    assembly = check_call("framing.nail", through, into, reason, source, nested=True)
    through = part_of(assembly, through, "framing.nail", "through", source)
    into = part_of(assembly, into, "framing.nail", "into", source)
    if isinstance(into, SheetPanel):
        raise ModelError(f"framing.nail: {into.name} is a sheet: nail the sheet onto the member it lies on, "
                         f"framing.nail({into.name}, <member>)", code="bad-feature-args", source=source)
    sheet_ = isinstance(through, SheetPanel)
    frame_of(through, "framing.nail", source, board=True)
    frame_of(into, "framing.nail", source)
    if through is into:
        raise ModelError(f"framing.nail: {through.name} can't be nailed to itself", code="bad-feature-args",
                         source=source)
    if nails is not None and not (isinstance(nails, int) and not isinstance(nails, bool) and nails >= 1):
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
    if sheet_ and (skew or predrill):
        raise ModelError(f"framing.nail: {through.name} is a sheet, nailed square through its face: no skew= or "
                         f"predrill=", code="bad-feature-args", source=source)
    if sheet_ and nails is None:
        nails = _sheet_nails(assembly, through, into, nail_size(size)[0], source)
    return KitJoint("framing.nail", reason, {}, source,
                    {"kind": "nail", "a": path_in(assembly, through), "b": path_in(assembly, into),
                     "nails": 2 if nails is None else nails, "size": "{:g}x{:g}".format(*nail_size(size)),
                     "skew": skew, "predrill": predrill, **({"sheet": True} if sheet_ else {})})


# --- sheets: a board laid on the members by its face ---------------------------------------------------------------

_TOUCH = 0.02  # mm: a member this near a sheet's face lies on it (the kernel's `TOUCH`)
_PLANE = 0.05  # mm: a corner this near the face's plane is on it
_AREA = 1.0  # mm2: a contact smaller than this is an edge, not a face


def _ccw(points: list) -> list:
    """`points` (2D) counter-clockwise."""
    twice = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(points, points[1:] + points[:1]))
    return list(points) if twice >= 0 else list(reversed(points))


def _area2(poly: list) -> float:
    return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))) / 2


def outline_of(board: SheetPanel) -> list:
    """`board`'s outline in its face, `[(along, across), ...]` mm counter-clockwise: its `outline`, else its whole
    rectangle."""
    if board.outline:
        return _ccw([tuple(p) for p in board.outline])
    w, L = board.width.value / 2, board.length.value
    return [(0.0, -w), (L, -w), (L, w), (0.0, w)]


def contact(assembly: Assembly, board: SheetPanel, member: Part, source=None):
    """`(poly, along)`: where `member` (a framing kit member) lies flat under `board`'s face with a side of it, read
    from where the kit placed both (the members' cuts left out): `poly` the contact in the board's face
    (`[(along, across), ...]` mm, counter-clockwise, inside its outline), `along` the member's grain in the same axes
    (a unit 2D direction). None when it doesn't (a member touching with its end, or standing off the face)."""
    from aicad.kits.framing.board_rules import clip_to

    fb = _here(assembly, board, "framing.sheet", source, board=True)
    a, _, (ex, ey, ez) = _here(assembly, member, "framing.sheet", source)
    hw, ht, L = member.width.value / 2, member.thickness.value / 2, member.length.value
    corners = [(k, _local(fb, tuple(o + i * x + j * y + k * L * z for o, x, y, z in zip(a, ex, ey, ez))))
               for i in (-hw, hw) for j in (-ht, ht) for k in (0, 1)]
    t = board.thickness.value / 2
    bx, _, bz = fb[2]
    for side in (-1, 1):
        plane = side * t
        if min(side * (p[1] - plane) for _, p in corners) < -_TOUCH:
            continue  # the member is not all on this side of the face
        on = [(k, p) for k, p in corners if abs(p[1] - plane) <= _PLANE]
        if {k for k, _ in on} != {0, 1}:
            continue  # its end on the face, or an edge
        poly = clip_to(hull([(p[2], p[0]) for _, p in on]), outline_of(board))
        if len(poly) < 3 or _area2(poly) < _AREA:
            continue
        along = (_dot(ez, bz), _dot(ez, bx))
        n = math.hypot(*along)
        if n < 1e-9:
            continue
        return poly, (along[0] / n, along[1] / n)
    return None


def _sheet_nails(assembly: Assembly, board: SheetPanel, member: Part, d: float, source) -> int:
    """The fewest nails of `d` mm that keep `board`'s row on `member` within the sheathing spacings."""
    from aicad.kits.framing.board_rules import nail_row

    got = contact(assembly, board, member, source)
    if got is None:
        raise ModelError(f"framing.nail: {board.name} doesn't lie flat on a side of {member.name} (where the kit "
                         f"placed them): nail a sheet to the members under its face (framing.under(sheet, members) "
                         f"names them)", code="bad-feature-args", source=source)
    row = nail_row(got[0], got[1], outline_of(board), d)
    if not row.fewest:
        raise ModelError(f"framing.nail: {board.name}'s contact with {member.name} is too narrow for a {d:g}mm nail "
                         f"at its edge distances (3d from the sheet's edge, 5d from the member's): a thinner nail, "
                         f"or a wider bearing for the sheet's edge", code="bad-feature-args", source=source)
    return row.fewest


def sheet(a, b, *, width, out, spec=None, thickness=None, product=None, material=None, outline=None, openings=(),
          grain: bool = False, cls: type = SheetPanel, **params) -> SheetPanel:
    """A `cls` (a `SheetPanel`) of the timber card's sheet `spec` (`timber.osb(18)`, `timber.plywood(12)`; or `thickness=`
    and `product=` with a `material=`: an MDF or fibre-cement sheet) laid by its back face on the members under it:
    `a` to `b` the back face's middle line along its length (points of the assembly), `width` across it, its face
    looking out the way `out` does (made square to the line: its thickness stands out of the members). `outline`:
    `[(along, across), ...]` lengths (from `a`, across from the middle line), a convex shape in the face when it is
    not the whole rectangle (a gable's raked top); `openings`: `[(along0, across0, along1, across1), ...]` lengths,
    rectangles cut through it; `grain=True`: the cut list keeps its length along the sheet's (a face grain or
    grooves that show). Assign it in an Assembly's `build()`, then nail it to each member it lies on:
    `for m in framing.under(self.deck, joists): framing.nail(self.deck, m, size="2.65x50")`."""
    source = caller_source()
    if not (isinstance(cls, type) and issubclass(cls, SheetPanel)):
        raise ModelError(f"framing.sheet cls= is SheetPanel or a subclass of it, got {value_text(cls)}",
                         code="bad-feature-args", source=source)
    p0, p1 = _point(a, "a", source, "sheet"), _point(b, "b", source, "sheet")
    d = tuple(y - x for x, y in zip(p0, p1))
    length = math.sqrt(_dot(d, d))
    if length < 1e-6:
        raise ModelError(f"framing.sheet a and b are the same point {value_text(a)}: a sheet's length runs between "
                         f"two points", code="bad-feature-args", source=source)
    w = to_mm(width, "framing.sheet width", source)
    if not w > 0:
        raise ModelError(f"framing.sheet width= is more than 0mm, got {value_text(width)}", code="bad-feature-args",
                         source=source)
    if not (isinstance(out, (tuple, list)) and len(out) == 3 and all(isinstance(c, (int, float)) for c in out)
            and math.sqrt(_dot(out, out)) > 1e-9):
        raise ModelError(f"framing.sheet out= is a direction (x, y, z), the way the sheet's face looks, got "
                         f"{value_text(out)}", code="bad-feature-args", source=source)
    axis = _unit(d)
    y = square_to(_unit(tuple(float(c) for c in out)), axis)
    if y is None:
        raise ModelError(f"framing.sheet out={value_text(out)} runs along the sheet: name the way its face looks, "
                         f"across it", code="bad-feature-args", source=source)
    t, what, mat = _sheet_stock(spec, thickness, product, material, source)
    shape = _sheet_outline(outline, length, w, source)
    holes = _sheet_openings(openings, length, w, source)
    if not isinstance(grain, bool):
        raise ModelError(f"framing.sheet grain= is True or False, got {value_text(grain)}", code="bad-feature-args",
                         source=source)
    x = cross(y, axis)
    part = cls(width=w * mm, thickness=t * mm, length=length * mm, **params)
    object.__setattr__(part, "spec", spec)
    object.__setattr__(part, "material", mat)
    part.product = what
    if shape:
        part.outline = shape
    if holes:
        part.openings = holes
    if grain:
        part.grain = True
    o = tuple(c + t / 2 * e for c, e in zip(p0, y))  # its own origin: the middle of its thickness
    part.at(o[0] * mm, o[1] * mm, o[2] * mm, turn=_turn_for(axis, x) * deg, axis=axis)
    object.__setattr__(part, "_framing", (o, tuple(c + length * e for c, e in zip(o, axis)), (x, y, axis)))
    return part


def _sheet_stock(spec, thickness, product, material, source) -> tuple:
    """`(thickness mm, product words, material)` of a sheet: from the timber card's `spec`, else as given."""
    from aicad.cards.timber import OSB, Plywood

    if spec is not None:
        if not isinstance(spec, Plywood):
            raise ModelError(f"framing.sheet spec= is a timber card sheet, timber.osb(18) or timber.plywood(12), got "
                             f"{value_text(spec)}", code="bad-feature-args", source=source)
        if thickness is not None or product is not None:
            raise ModelError("framing.sheet takes spec= or thickness= and product=, not both: the spec names its "
                             "thickness", code="bad-feature-args", source=source)
        osb = isinstance(spec, OSB)
        return (spec.thickness.value, spec.label if osb else f"{spec.label} plywood",
                material or ("osb3" if osb else "plywood"))
    if thickness is None or not isinstance(product, str) or not product or not isinstance(material, str):
        raise ModelError("framing.sheet names what the sheet is: spec= (timber.osb(18), timber.plywood(12)), or "
                         "thickness=, product= (\"MDF\") and material= (\"mdf\")", code="bad-feature-args",
                         source=source)
    t = to_mm(thickness, "framing.sheet thickness", source)
    if not t > 0:
        raise ModelError(f"framing.sheet thickness= is more than 0mm, got {value_text(thickness)}",
                         code="bad-feature-args", source=source)
    return t, product, material


def _lengths(p, what: str, n: int, source) -> tuple:
    if not (isinstance(p, (tuple, list)) and len(p) == n):
        raise ModelError(f"framing.sheet {what} takes {n} lengths each, got {value_text(p)}", code="bad-feature-args",
                         source=source)
    return tuple(to_mm(c, f"framing.sheet {what}", source) for c in p)


def _sheet_outline(outline, length: float, w: float, source) -> tuple:
    """`outline` as `((along, across), ...)` mm, counter-clockwise: a convex shape inside the sheet's rectangle."""
    if outline is None:
        return ()
    if not isinstance(outline, (tuple, list)) or len(outline) < 3:
        raise ModelError(f"framing.sheet outline= is three or more points (along, across), got {value_text(outline)}",
                         code="bad-feature-args", source=source)
    pts = _ccw([_lengths(p, "outline", 2, source) for p in outline])
    for u, v in pts:
        if not (-1e-6 <= u <= length + 1e-6 and abs(v) <= w / 2 + 1e-6):
            raise ModelError(f"framing.sheet outline point ({u:g}, {v:g})mm lies outside the sheet's {length:g} x "
                             f"{w:g}mm (along 0 to its length, across within half its width)",
                             code="bad-feature-args", source=source)
    if len(hull(pts)) != len(pts) or _area2(pts) < _AREA:
        raise ModelError("framing.sheet outline= is a convex shape, its points in order round it: split a shape "
                         "with an inside corner into two sheets", code="bad-feature-args", source=source)
    return tuple(pts)


def _sheet_openings(openings, length: float, w: float, source) -> tuple:
    if not isinstance(openings, (tuple, list)):
        raise ModelError(f"framing.sheet openings= is a list of (along0, across0, along1, across1), got "
                         f"{value_text(openings)}", code="bad-feature-args", source=source)
    out = []
    for o in openings:
        u0, v0, u1, v1 = _lengths(o, "openings", 4, source)
        u0, u1, v0, v1 = min(u0, u1), max(u0, u1), min(v0, v1), max(v0, v1)
        if not (u1 - u0 > 0 and v1 - v0 > 0 and u0 > 1e-6 and u1 < length - 1e-6 and v0 > -w / 2 + 1e-6 and
                v1 < w / 2 - 1e-6):
            raise ModelError(f"framing.sheet opening ({u0:g}, {v0:g}) to ({u1:g}, {v1:g})mm is not a rectangle "
                             f"inside the sheet's {length:g} x {w:g}mm: an opening at an edge is the outline's",
                             code="bad-feature-args", source=source)
        out.append((u0, v0, u1, v1))
    return tuple(out)


def under(board: Part, members, size: str = "2.65x50") -> list:
    """The members of `members` (framing kit members of the assembly, or ones its sub-assemblies export) that
    `board` (assigned, placed by `framing.sheet`) lies on with its face along a side of them, in the order given:
    the members to nail it to. Read from where the kit placed them, the members' notches and trims left out; a
    contact too narrow for one nail of `size` at its edge distances (a sliver where a member's end meets the sheet's
    edge) is left out too."""
    from aicad.kits.framing.board_rules import nail_row

    source = caller_source()
    assembly = check_call("framing.under", board, board, None, source, nested=True)
    board = part_of(assembly, board, "framing.under", "board", source)
    frame_of(board, "framing.under", source, board=True)
    out = []
    for m in members:
        m = part_of(assembly, m, "framing.under", "members", source)
        if isinstance(m, SheetPanel) or m is board:
            continue
        got = contact(assembly, board, m, source)
        d = nail_size(size)
        if d is None:
            raise ModelError(f"framing.under size={value_text(size)}: a round wire nail, one of "
                             f"{', '.join(repr(k) for k in NAILS)}", code="bad-feature-args", source=source)
        if got is not None and nail_row(got[0], got[1], outline_of(board), d[0]).fewest:
            out.append(m)
    return out


def _envelope(of: Member, assembly: Assembly) -> MemberEnvelope:
    tool = MemberEnvelope(width=of.width, thickness=of.thickness, length=of.length)
    _place_like(tool, of, assembly)
    tool.record()
    return tool


def notch(member: Part, *, onto: Part, reason: str | None = None) -> KitJoint:
    """Notch `member` over `onto`: `member` is cut by `onto`'s section where they overlap (a rafter's birdsmouth on a
    wall plate: its seat on the plate's top, its plumb cut on the plate's inner face). Assigned
    (`self.bm = framing.notch(self.rafter, onto=self.plate)`), it registers `bm_<onto>` (`onto`'s envelope, a Tool)
    and the cut `bm_<member>`."""
    source = caller_source()
    assembly = check_call("framing.notch", member, onto, reason, source, nested=True)
    member = _cut_member(assembly, member, "framing.notch", source)
    onto = part_of(assembly, onto, "framing.notch", "onto", source)
    frame_of(member, "framing.notch", source)
    frame_of(onto, "framing.notch", source, board=True)  # a sheet too: a rafter's heel over a wall's cladding
    if member is onto:
        raise ModelError(f"framing.notch: {member.name} can't be notched over itself", code="bad-feature-args",
                         source=source)
    tool = _envelope(onto, assembly)
    return KitJoint("framing.notch", reason, {role_of(onto): tool, role_of(member): lambda: Cut(member, by=tool)},
                    source, {"kind": "notch", "a": member.name, "b": path_in(assembly, onto)})


def _cut_member(assembly: Assembly, member, call: str, source) -> Part:
    """The member a notch or trim cuts: a direct child (a cut is its assembly's), refused (`bad-feature-args`) as one
    of a sub-assembly, whose own build() cuts it."""
    got = part_of(assembly, member, call, "member", source)
    if got.owner is not assembly:
        raise ModelError(f"{call}: {got.path} is a part of {got.owner.path}, which cuts it: notch or trim it in "
                         f"{type(got.owner).__name__}.build() (the member it bears on may be another assembly's)",
                         path=assembly.path, code="bad-feature-args", source=source)
    return got


def _local(frame: tuple, p: tuple) -> tuple:
    """`p` (assembly mm) in a member's own axes."""
    a, _, axes = frame
    w = tuple(c - o for c, o in zip(p, a))
    return tuple(_dot(w, e) for e in axes)


def trim_face(member: Part, to: Part, source=None) -> tuple:
    """`(axis, side, plane)`: the face of `to` (in its own axes: `axis` 0, 1 or 2, `side` -1 or +1 its outward
    normal's sign, `plane` its place in mm) that `member`'s line crosses first from its start, within the face, with
    the start outside it. Refused (`bad-feature-args`): a member whose line crosses no face of `to` from outside it."""
    fa = _here(member.owner, member, "framing.trim", source)
    fb = _here(member.owner, to, "framing.trim", source)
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
    assembly = check_call("framing.trim", member, to, reason, source, nested=True)
    member = _cut_member(assembly, member, "framing.trim", source)
    to = part_of(assembly, to, "framing.trim", "to", source)
    if member is to:
        raise ModelError(f"framing.trim: {member.name} can't be trimmed to itself", code="bad-feature-args",
                         source=source)
    axis, side, plane = trim_face(member, to, source)
    # the tool spans the member's corners in `to`'s axes, 1mm over, on and beyond the face: no larger, since a cut's
    # no-effect guard reads against the tool's own volume (a tool metres across hides a rafter's end in its noise)
    fa, fb = _here(assembly, member, "framing.trim", source), _here(assembly, to, "framing.trim", source)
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
    _place_like(tool, to, assembly)
    tool.record()
    return KitJoint("framing.trim", reason, {role_of(to): tool, role_of(member): lambda: Cut(member, by=tool)},
                    source, {"kind": "trim", "a": member.name, "b": path_in(assembly, to)})


_CUTS = ("plumb", "level", "square")
_SHALLOW = 0.1  # the least sine of a cut's plane to the member's length (about 6deg): flatter cuts along it


def end_cut(member: Part, *, end: str = "b", cut: str = "plumb", at=None, reason: str | None = None) -> KitJoint:
    """Cut `member`'s free end `end` (`"a"`, its start, or `"b"`) `cut`: `"plumb"` (a vertical plane square to the
    member on plan: a rafter's tail on a fascia's line), `"level"` (a horizontal plane: a tail's soffit) or
    `"square"` (square to its length: shortening it to `at`), vertical being the assembly's +z. The plane goes
    through `at` (a point of the assembly) or, by default, the end's long point: the corner of its square end the
    cut keeps at full length (a plumb-cut tail's lower edge, a plumb-cut top's upper one), so the whole end is cut.
    Everything of `member` beyond the plane is cut away by a `TrimTool` sized to what it removes. Assigned
    (`self.tc = framing.end_cut(self.rafter, end="a")`), it registers `tc_tool` and the cut `tc_<member>`;
    `framing.checks` checks the member stays one piece and the cut removes something. Refused (`bad-feature-args`):
    a plumb cut on a vertical member or a level one on a horizontal member (that is `"square"`), a cut nearly along
    the member, a square cut with no `at`."""
    from aicad.core.placement import axis_frame

    source = caller_source()
    assembly = check_call("framing.end_cut", member, member, reason, source, nested=True)
    member = _cut_member(assembly, member, "framing.end_cut", source)
    if end not in ("a", "b"):
        raise ModelError(f"framing.end_cut end= is \"a\" (the member's start) or \"b\" (its end), got "
                         f"{value_text(end)}", code="bad-feature-args", source=source)
    if cut not in _CUTS:
        raise ModelError(f"framing.end_cut cut= is one of {', '.join(repr(c) for c in _CUTS)}, got {value_text(cut)}",
                         code="bad-feature-args", source=source)
    a0, _, (ex, ey, ez) = _here(assembly, member, "framing.end_cut", source)
    L = member.length.value
    out = tuple(-c for c in ez) if end == "a" else ez  # the end's outward way along the member
    tip = a0 if end == "a" else tuple(o + L * c for o, c in zip(a0, ez))
    if cut == "plumb":
        flat = math.hypot(out[0], out[1])
        if flat < _SHALLOW:
            raise ModelError(f"framing.end_cut: {member.name} stands vertical, so a plumb cut runs along it: cut its "
                             f"end square (cut=\"square\", at=)", code="bad-feature-args", source=source)
        m = (out[0] / flat, out[1] / flat, 0.0)
    elif cut == "level":
        if abs(out[2]) < _SHALLOW:
            raise ModelError(f"framing.end_cut: {member.name} lies level, so a level cut runs along it: cut its end "
                             f"square (cut=\"square\", at=), or plumb", code="bad-feature-args", source=source)
        m = (0.0, 0.0, 1.0 if out[2] > 0 else -1.0)
    else:
        if at is None:
            raise ModelError("framing.end_cut cut=\"square\" names where: at=, a point of the assembly the cut goes "
                             "through (a square end is already square)", code="bad-feature-args", source=source)
        m = out
    hw, ht = member.width.value / 2, member.thickness.value / 2
    sides = [(i * hw, j * ht) for i in (-1, 1) for j in (-1, 1)]
    ends = [tuple(t + i * x + j * y for t, x, y in zip(tip, ex, ey)) for i, j in sides]
    p = _point(at, "at", source, "end_cut") if at is not None else min(ends, key=lambda c: _dot(m, c))
    u, v, _ = axis_frame(m, source)
    # what lies beyond the plane: the member's corners there and where its long edges cross it
    beyond = []
    for i, j in sides:
        e0 = tuple(o + i * x + j * y for o, x, y in zip(a0, ex, ey))
        e1 = tuple(c + L * z for c, z in zip(e0, ez))
        s0, s1 = (_dot(m, c) - _dot(m, p) for c in (e0, e1))
        beyond += [c for c, s in ((e0, s0), (e1, s1)) if s >= 0]
        if (s0 >= 0) != (s1 >= 0):
            t = s0 / (s0 - s1)
            beyond.append(tuple(x0 + t * (x1 - x0) for x0, x1 in zip(e0, e1)))
    local = [tuple(_dot(tuple(c - q for c, q in zip(pt, p)), axis) for axis in (u, v, m)) for pt in beyond] or \
        [(0.0, 0.0, 0.0)]
    lo = [min(c[k] for c in local) - 1.0 for k in range(2)]
    hi = [max(c[k] for c in local) + 1.0 for k in range(2)]
    deep = max(max(c[2] for c in local), 0.0) + 1.0
    tool = TrimTool(x0=lo[0] * mm, y0=lo[1] * mm, z0=0 * mm, x1=hi[0] * mm, y1=hi[1] * mm, z1=deep * mm)
    tool.at(p[0] * mm, p[1] * mm, p[2] * mm, axis=m)
    tool.record()
    return KitJoint("framing.end_cut", reason, {"tool": tool, role_of(member): lambda: Cut(member, by=tool)},
                    source, {"kind": "end_cut", "a": member.name, "b": member.name, "end": end, "cut": cut})


def _anchor_face(m: Part, frame: tuple, d: tuple, what: str, source) -> tuple:
    """`(face deg, h, across)`: the side face of `m` whose outward normal is nearest the direction `d`: its angle
    about `m`'s +z from its +x, its distance from the axis, and its width across."""
    _, _, (ex, ey, _) = frame
    if not (isinstance(d, (tuple, list)) and len(d) == 3 and all(isinstance(c, (int, float)) for c in d)
            and math.sqrt(_dot(d, d)) > 1e-9):
        raise ModelError(f"framing.tie {what} is a direction (x, y, z), the way the anchor's leg on {m.name} faces "
                         f"out, got {value_text(d)}", code="bad-feature-args", source=source)
    u = _unit(tuple(float(c) for c in d))
    faces = [(0.0, _dot(u, ex)), (90.0, _dot(u, ey)), (180.0, -_dot(u, ex)), (270.0, -_dot(u, ey))]
    angle, best = max(faces, key=lambda f: f[1])
    if best < 0.5:
        raise ModelError(f"framing.tie {what}={value_text(d)} runs along {m.name}: name the way its side face "
                         f"looks, across it", code="bad-feature-args", source=source)
    deep = angle in (0.0, 180.0)
    return angle, (m.width.value if deep else m.thickness.value) / 2, (m.thickness.value if deep else m.width.value)


def _crossing(fa: tuple, fb: tuple, source) -> tuple:
    """`(s, u)`: where the lines of two members come nearest, mm along each from its start."""
    (pa, _, (_, _, ea)), (pb, _, (_, _, eb)) = fa, fb
    w0 = tuple(x - y for x, y in zip(pa, pb))
    b, d, e = _dot(ea, eb), _dot(ea, w0), _dot(eb, w0)
    den = 1 - b * b
    if den < 1e-9:
        raise ModelError("framing.tie ties members that cross or meet at an angle, not two that run side by side",
                         code="bad-feature-args", source=source)
    return (b * e - d) / den, (e - b * d) / den


def _leg(cls, m: Part, frame: tuple, angle: float, h: float, at: float, run: float, width: float, t: float,
         assembly: Assembly):
    leg = cls(face=angle * deg, h=h * mm, along=at * mm, run=run * mm, width=width * mm, t=t * mm)
    _place_like(leg, m, assembly)
    return leg


def tie(a: Part, b: Part, *, anchor: str = "H2.5A", face, a_face=None, offset=None, reason: str | None = None) -> KitJoint:
    """Tie `a` down to `b` with a bought framing anchor (`framing_rules.ANCHORS`: `"H2.5A"`, a hurricane tie from a
    rafter to its wall plate; `"SSP"` or `"SP1"`, a stud-plate tie from a stud to its plate). Its legs lie flush on
    the side faces of `a` and `b` that look out the way `face` (a direction, `(0, 1, 0)`) does (on `a`, `a_face`'s
    way where given: a rafter's side, `(1, 0, 0)`, where the plate's leg faces into the shed), each across the middle
    of its face and along its member where the two members' lines come nearest, kept within the member's ends;
    `offset=(on_a, on_b)` (lengths) moves each leg on along its member from there (two anchors on one plate face
    beside each other: a rafter's tie and the stud's under it).
    Assigned (`self.rt = framing.tie(self.rafter, self.plate, face=(0, 1, 0), a_face=(1, 0, 0))`), it registers
    `rt_anchor` (the bought `Anchor`, its leg on `a`) and `rt_leg` (its leg on `b`); `framing.checks` checks it lies
    flush and clear, `framing.uplift_ok` what it carries."""
    source = caller_source()
    assembly = check_call("framing.tie", a, b, reason, source, nested=True)
    a, b = part_of(assembly, a, "framing.tie", "a", source), part_of(assembly, b, "framing.tie", "b", source)
    fa, fb = _here(assembly, a, "framing.tie", source), _here(assembly, b, "framing.tie", source)
    if a is b:
        raise ModelError(f"framing.tie: {a.name} can't be tied to itself", code="bad-feature-args", source=source)
    spec = anchor_spec(anchor)
    if spec is None:
        raise ModelError(f"framing.tie anchor={value_text(anchor)}: one of {', '.join(repr(k) for k in ANCHORS)}",
                         code="bad-feature-args", source=source)
    s, u = _crossing(fa, fb, source)
    if offset is not None:
        if not (isinstance(offset, (tuple, list)) and len(offset) == 2):
            raise ModelError(f"framing.tie offset= is (on_a, on_b), two lengths, got {value_text(offset)}",
                             code="bad-feature-args", source=source)
        s, u = s + to_mm(offset[0], "framing.tie offset", source), u + to_mm(offset[1], "framing.tie offset", source)
    nodes = {}
    for role, cls, m, frame, d, at, (run, width) in (("anchor", Anchor, a, fa, a_face if a_face is not None else face,
                                                       s, spec.legs[0]),
                                                      ("leg", AnchorLeg, b, fb, face, u, spec.legs[1])):
        angle, h, across = _anchor_face(m, frame, d, "a_face" if m is a and a_face is not None else "face", source)
        if width > across + 1e-6 or run > m.length.value + 1e-6:
            raise ModelError(f"framing.tie: the {spec.name}'s {width:g} x {run:g}mm leg doesn't fit {m.name}'s "
                             f"{across:g}mm face {m.length.value:g}mm long: a wider face or another anchor",
                             code="bad-feature-args", source=source)
        at = min(max(at, run / 2), m.length.value - run / 2)
        leg = _leg(cls, m, frame, angle, h, at, run, width, spec.t, assembly)
        if cls is Anchor:
            object.__setattr__(leg, "designation", spec.title)
            object.__setattr__(leg, "bought_source", spec.source)
        nodes[role] = leg
    return KitJoint("framing.tie", reason, nodes, source,
                    {"kind": "tie", "a": path_in(assembly, a), "b": path_in(assembly, b), "anchor": spec.name},
                    rides=(("leg", "anchor"),))  # one bought anchor: its other leg goes on with it


# --- the checks ---------------------------------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class NailJoint(Declaration):
    """One `framing.nail` joint of the checking assembly (`aicad.kits.framing.kernel.framing_measured.run_nail`): `nails` nails of `size`
    through `a` into `b`, `skew` or square to their contact; `call` the kit call's name."""

    measured_by = Measured("aicad.kits.framing.kernel.framing_measured:run_nail")
    scope = "joint"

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
    """One `framing.notch` or `framing.trim` of the checking assembly (`aicad.kits.framing.kernel.framing_spans.run_cut`)."""

    measured_by = Measured("aicad.kits.framing.kernel.framing_spans:run_cut")
    scope = "joint"

    kind: str = "notch"
    a: object = None
    b: object = None
    call: str = ""
    end: str = ""  # an end cut's: its end ("a" or "b") and how it is cut ("plumb", "level", "square")
    cut: str = ""

    def default_name(self) -> str:
        if self.kind == "end_cut":
            return f"framing {self.call}: {self.a.name}'s end {self.end} cut {self.cut}"
        what = "notched over" if self.kind == "notch" else "trimmed to"
        return f"framing {self.call}: {self.a.name} {what} {self.b.name}"


@dataclasses.dataclass(frozen=True)
class TieJoint(Declaration):
    """One `framing.tie` of the checking assembly (`aicad.kits.framing.kernel.framing_measured.run_tie`): `anchor` (its listing's name)
    tying `a` to `b`, its legs the parts `on_a` and `on_b`."""

    measured_by = Measured("aicad.kits.framing.kernel.framing_measured:run_tie")
    scope = "joint"

    a: object = None
    b: object = None
    anchor: str = ""
    on_a: object = None
    on_b: object = None
    call: str = ""

    def default_name(self) -> str:
        return f"framing {self.call}: {self.a.name} tied to {self.b.name} ({self.anchor})"


def joints_of(assembly: Assembly) -> list:
    """`(call name, kind, a, b, args)` of each framing kit call `assembly` recorded, in order."""
    out = []
    for call in assembly.__dict__.get("_kit_calls", ()):
        if not call.call.startswith("framing."):
            continue
        a = call.args
        out.append((call.name, a["kind"], part_at(assembly, a["a"]), part_at(assembly, a["b"]), a))
    return out


def joins(assembly: Assembly) -> list:
    """Each nailed or tied pair, and a framing anchor nailed to the two members it ties (`Kit(joins=...)`)."""
    out = []
    for name, kind, a, b, _ in joints_of(assembly):
        if kind in ("nail", "tie"):
            out.append(Join(a, b, "nailed" if kind == "nail" else "tied"))
        if kind == "tie":
            out += [Join(getattr(assembly, f"{name}_anchor"), m, "nailed") for m in (a, b)]
    return out


@declares(many=True)
def checks(assembly: Assembly) -> tuple:
    """A `NailJoint`, `CutJoint` or `TieJoint` check for each framing kit joint `assembly` made. In the assembly's `checks()`:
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
        elif kind == "tie":
            out.append(TieJoint(a, b, args["anchor"], getattr(assembly, f"{name}_anchor"),
                                getattr(assembly, f"{name}_leg"), name, source=source))
        elif kind == "end_cut":
            out.append(CutJoint(kind, a, a, name, args["end"], args["cut"], source=source))
        else:
            out.append(CutJoint(kind, a, b, name, source=source))
    return tuple(out)


@dataclasses.dataclass(frozen=True)
class Span(Declaration):
    """`framing.span_ok` (`aicad.kits.framing.kernel.framing_spans.run_span`): `member` as a beam on `supports`, carrying `dead` and
    `imposed` area loads (stresses: kPa) over `spacing` (each member's share of the surface), `imposed` on plan
    (snow) or along the member (`on_plan=False`: a floor's)."""

    measured_by = Measured("aicad.kits.framing.kernel.framing_spans:run_span")
    scope = "assembly"

    member: object = None
    supports: tuple = ()
    dead: Quantity | None = None
    imposed: Quantity | None = None
    spacing: Quantity | None = None
    on_plan: bool = True
    point: tuple = ()  # `(Load, at)`: at mm along the member, or the part bearing on it
    ridge: str = "board"  # a sloped member on two supports: "board" (a pair leaning at the top) or "beam"

    def default_name(self) -> str:
        return f"framing span: {self.member.name} on {', '.join(s.name for s in self.supports)}"


@dataclasses.dataclass(frozen=True)
class TimberLoad:
    """A load read from the model when a check runs (`framing.load`, `framing.reaction`, `framing.thrust`), as its
    characteristic dead (G) and imposed (Q) parts: `terms` `(kind, a, b, factor)`, each `("force", G N, Q N, k)`,
    `("reaction", span, support, k)` or `("thrust", span, None, k)`. Loads add (`a + b`) and scale (`2 * a`)."""

    terms: tuple = ()

    def __add__(self, other):
        if not isinstance(other, TimberLoad):
            return NotImplemented
        return TimberLoad(self.terms + other.terms)

    def __mul__(self, k):
        if isinstance(k, bool) or not isinstance(k, (int, float)):
            return NotImplemented
        return TimberLoad(tuple((kind, a, b, f * k) for kind, a, b, f in self.terms))

    __rmul__ = __mul__

    def __str__(self) -> str:
        words = []
        for kind, a, b, f in self.terms:
            k = "" if f == 1 else f"{f:g} x "
            if kind == "force":
                words.append(f"{k}{a / 1000:.3g}kN dead + {b / 1000:.3g}kN imposed")
            elif kind == "reaction":
                words.append(f"{k}{a.member.name}'s reaction on {b.name}")
            else:
                words.append(f"{k}{a.member.name}'s thrust")
        return " + ".join(words)


def load(*, dead: Quantity = None, imposed: Quantity = None) -> TimberLoad:
    """A point load of characteristic `dead` and `imposed` forces (`framing.load(dead=0.1*kN, imposed=0.2*kN)`),
    for `framing.span_ok(point=)` or added to a `framing.reaction`."""
    source = caller_source()
    g, q = (0.0 if x is None else require(x, "force", f"framing.load {w}", source).value
            for x, w in ((dead, "dead"), (imposed, "imposed")))
    return TimberLoad((("force", g, q, 1.0),))


def _span_decl(span, call: str, source) -> Span:
    if not isinstance(span, Span):
        raise ModelError(f"{call} reads a framing.span_ok check: give the declaration a span made "
                         f"(e = framing.span_ok(...); yield e; then {call}(e, ...)), got {value_text(span)}",
                         code="bad-check-args", source=source)
    return span


def reaction(span: Span, *, at) -> TimberLoad:
    """The reaction (vertical, characteristic dead and imposed) that the beam `span` checks (a `framing.span_ok`
    declaration) puts on `at`, one of its supports, read from the model when the check that uses it runs: the member
    continuous over its bearings (`aicad.kits.framing.kernel.framing_spans.continuous`, the three-moment equation), its dead load on
    every bay and its imposed load patterned where it adds to this reaction. A sloped member on two supports with
    `ridge="board"` (the default: one of a rafter pair leaning on each other) puts its whole vertical load on its
    lower support, as `framing.thrust` reads it, and none on the top, which refuses; with `ridge="beam"` both take
    their share as a beam's. A point load on another span (`point=[(framing.reaction(rafter, at=self.ridge),
    self.post)]`) or a nail joint's load (`framing.nails_hold_ok(joint, shear=...)`)."""
    from aicad.core.part import export_target

    source = caller_source()
    span = _span_decl(span, "framing.reaction", source)
    at = export_target(at)
    if not any(at is s for s in span.supports):
        raise ModelError(f"framing.reaction at= is one of {span.member.name}'s supports "
                         f"({', '.join(s.name for s in span.supports)}), got {value_text(at)}",
                         code="bad-check-args", source=source)
    return TimberLoad((("reaction", span, at, 1.0),))


def thrust(span: Span) -> TimberLoad:
    """The horizontal thrust (characteristic dead and imposed) of the sloped member `span` checks (a rafter on its
    plate and a ridge board), read as one of a pair leaning on each other at the top: the moment of its vertical
    loads about its lower bearing over the rise between its bearings, the lower bearing taking the whole vertical
    load (`framing.reaction`). What its ceiling tie, or its nails to the plate where it has none, carry
    (`framing.nails_hold_ok(joint, shear=framing.thrust(e))`). A span with `ridge="beam"` has none, and refuses."""
    source = caller_source()
    return TimberLoad((("thrust", _span_decl(span, "framing.thrust", source), None, 1.0),))


def _as_load(x, call: str, what: str, source, design: bool):
    """A `Load`, or a force: as given (`design`: a design value), or as an imposed characteristic `Load`."""
    if isinstance(x, TimberLoad):
        return x
    q = require(x, "force", f"{call} {what}", source)
    return q if design else TimberLoad((("force", 0.0, q.value, 1.0),))


@declares
def span_ok(member: Part, *, supports, dead: Quantity, imposed: Quantity, spacing: Quantity, on_plan: bool = True,
         point=(), ridge: str = "board", name: str | None = None) -> Span:
    """Check `member` (placed by `framing.member`) as a beam on `supports` (the members it bears on), under `dead`
    and `imposed` area loads (kPa) gathered over
    `spacing` (the members' centres), the imposed load on plan (snow; `on_plan=False`: along the member, a floor's),
    and its own weight, and `point` loads: `[(load, at)]` or `[(dead, imposed, at)]`, each a characteristic force
    (a lone force counted as imposed) or a `framing.TimberLoad` (`framing.reaction` of another span: the gable post on a
    door header), `at` a length along the member from its start or a part bearing on it (the middle of its stretch
    along the member). By superposition: its bending stress (the worst of each bay simply supported, an overhang's
    hogging at its bearing and, continuous, the hogging over an interior bearing) against its spec's design
    strength (a metric stock's EN 1995-1-1 fm_d against 1.35G + 1.5Q, a US stock's NDS Fb against the loads as they
    are), its shear stress 1.5V/(k_cr b h) against f_v,d (`framing_rules.EC5_SHEAR`; NDS Fv), its sag under the
    loads as they are against span/300 (each bay simply supported) and each overhang's tip against twice its
    length/300, and, at each support `member` is notched over (`framing.notch`, a birdsmouth), EN 1995-1-1 6.5.2's
    notch shear (`framing_rules.EC5_NOTCH`) on the h_ef the deepest of its notches there leaves. `ridge=` reads a
    sloped member on two supports: "board" (a rafter pair leaning on each other at a ridge board: a thrust, the
    lower bearing taking the vertical load) or "beam" (its top carried by a ridge beam, or a ridge propped under it:
    no thrust)."""
    from aicad.core.part import export_target

    source = caller_source()
    member = export_target(member)
    frame_of(member, "framing.span_ok", source)
    sups = tuple(export_target(s) for s in (supports if isinstance(supports, (list, tuple)) else (supports,)))
    if not sups:
        raise ModelError("framing.span_ok supports= names the members it bears on", code="bad-check-args",
                         source=source)
    for s in sups:
        if not isinstance(s, Part) or isinstance(s, PartPattern) or s is member:
            raise ModelError(f"framing.span_ok supports= are the parts {member.name} bears on, got {value_text(s)}",
                             code="bad-check-args", source=source)
    for what, q in (("dead", dead), ("imposed", imposed)):
        require(q, "stress", f"framing.span_ok {what}", source)
    require(spacing, "length", "framing.span_ok spacing", source)
    points = []
    if not isinstance(point, (list, tuple)):
        raise ModelError(f"framing.span_ok point= is a list of (load, at) or (dead, imposed, at), got "
                         f"{value_text(point)}", code="bad-check-args", source=source)
    for p in point:
        if not (isinstance(p, (list, tuple)) and len(p) in (2, 3)):
            raise ModelError(f"framing.span_ok point= entries are (load, at) or (dead, imposed, at), got "
                             f"{value_text(p)}", code="bad-check-args", source=source)
        if len(p) == 3:
            g, q = (require(x, "force", f"framing.span_ok point {w}", source).value for x, w in
                    ((p[0], "dead"), (p[1], "imposed")))
            got = TimberLoad((("force", g, q, 1.0),))
        else:
            got = _as_load(p[0], "framing.span_ok", "point load", source, design=False)
        at = p[-1]
        if isinstance(at, Quantity):
            at = to_mm(at, "framing.span_ok point at", source)
        else:
            at = export_target(at)
            if not isinstance(at, Part) or isinstance(at, PartPattern) or at is member:
                raise ModelError(f"framing.span_ok point at= is a length along {member.name} or the part bearing on "
                                 f"it, got {value_text(p[-1])}", code="bad-check-args", source=source)
        points.append((got, at))
    if ridge not in ("board", "beam"):
        raise ModelError(f"framing.span_ok ridge= is \"board\" (a rafter pair leaning on each other at the top) or "
                         f"\"beam\" (the top carried by a ridge beam), got {value_text(ridge)}", code="bad-check-args",
                         source=source)
    return Span(member, sups, dead, imposed, spacing, bool(on_plan), tuple(points), ridge, name=name, source=source)


@dataclasses.dataclass(frozen=True)
class Uplift(Declaration):
    """`framing.uplift_ok` (`aicad.kits.framing.kernel.framing_measured.run_uplift`): the wind lifting `member` off `supports`, held down by
    the anchors that tie it to them and on down `path` (pairs of members, each tied to the next)."""

    measured_by = Measured("aicad.kits.framing.kernel.framing_measured:run_uplift")
    scope = "assembly"

    member: object = None
    supports: tuple = ()
    wind: Quantity | None = None
    dead: Quantity | None = None
    spacing: Quantity | None = None
    path: tuple = ()
    duration: str = "instantaneous"
    service: int = 2

    def default_name(self) -> str:
        return f"framing uplift: {self.member.name} on {', '.join(s.name for s in self.supports)}"


@declares
def uplift_ok(member: Part, *, supports, wind: Quantity, dead: Quantity, spacing: Quantity, path=(),
              duration: str = "instantaneous", service: int = 2, name: str | None = None) -> Uplift:
    """Check that the wind can't lift `member` (placed by `framing.member`, a rafter) off `supports` (the members it
    bears on): `wind` the net uplift pressure on the roof (kPa, outside less inside, square to the member: the
    characteristic EN 1991-1-4 value; from ASCE 7's strength-level pressure give 0.6W), `dead` the roof's dead load
    (kPa over the slope) and the member's own weight holding it down, over `spacing` (the members' centres). The net
    lift is shared among the supports `member` is tied to (`framing.tie`), each the stretch of the member nearer its
    bearing than any other's (`framing_rules.tributary`; a support with no anchor takes none: a ridge board), and
    each tie's anchors must resist its share: a safe working load against the wind less 0.6 of the dead load, a
    characteristic capacity against 1.5W - 0.9G (`framing_rules.WIND_UPLIFT`). `path`: `[(plate, stud),
    (stud, sole)]`, the members it is carried down through, each pair's anchors resisting the same lift (no more
    dead load counted). A link of `path` with no anchor but nailed counts its nails' withdrawal
    (`framing_rules.EC5_WITHDRAWAL`: none in end grain) against 1.5W - 0.9G; a support's nails are not counted. A
    characteristic capacity, an anchor's or a nail's, takes k_mod for the wind's `duration` in service class
    `service` (3: timber out in the weather)."""
    from aicad.core.part import export_target

    source = caller_source()
    member = export_target(member)
    frame_of(member, "framing.uplift_ok", source)
    sups = tuple(export_target(s) for s in (supports if isinstance(supports, (list, tuple)) else (supports,)))
    if not sups:
        raise ModelError("framing.uplift_ok supports= names the members it bears on", code="bad-check-args",
                         source=source)
    for s in sups:
        if not isinstance(s, Part) or isinstance(s, PartPattern) or s is member:
            raise ModelError(f"framing.uplift_ok supports= are the parts {member.name} bears on, got {value_text(s)}",
                             code="bad-check-args", source=source)
    links = tuple(tuple(export_target(m) for m in p) for p in path) if isinstance(path, (list, tuple)) else None
    if links is None or not all(len(p) == 2 and all(isinstance(m, Part) for m in p) for p in links):
        raise ModelError(f"framing.uplift_ok path= is pairs of members, [(plate, stud), (stud, sole)], each tied to the "
                         f"next, got {value_text(path)}", code="bad-check-args", source=source)
    for what, q in (("wind", wind), ("dead", dead)):
        require(q, "stress", f"framing.uplift_ok {what}", source)
    require(spacing, "length", "framing.uplift_ok spacing", source)
    _duration(duration, service, "framing.uplift_ok", source)
    return Uplift(member, sups, wind, dead, spacing, links, duration, service, name=name, source=source)


@dataclasses.dataclass(frozen=True)
class NailsHold(Declaration):
    """`framing.nails_hold_ok` (`aicad.kits.framing.kernel.framing_measured.run_nails_hold`): the nails of one `framing.nail` joint (`nails`
    of `size` through `a` into `b`) against `shear` and `withdrawal`, each a design force or a `Load`."""

    measured_by = Measured("aicad.kits.framing.kernel.framing_measured:run_nails_hold")
    scope = "assembly"

    a: object = None
    b: object = None
    nails: int = 2
    size: str = "3.35x75"
    skew: bool = False
    predrill: bool = False
    call: str = ""
    shear: object = None
    withdrawal: object = None
    duration: str = "medium"
    service: int = 2
    secondary: bool = False

    def default_name(self) -> str:
        return f"framing nails_hold: {self.call}, {self.nails} x {self.size} {self.a.name} into {self.b.name}"


def _joint_parts(joint, call: str, source) -> tuple:
    """`(a, b, args)` of a `framing.nail` joint (`self.tl`) the checking assembly or a sub-assembly of it made."""
    from aicad.checks import part_in_checks

    kit = getattr(joint, "kit", None)
    if getattr(joint, "call", None) != "framing.nail" or kit is None:
        raise ModelError(f"{call} reads a framing.nail joint, assigned in build() (self.tl = framing.nail(...); then "
                         f"{call}(self.tl, ...)), got {value_text(joint)}", code="bad-check-args", source=source)
    stack = [part_in_checks()]
    while stack:
        level = stack.pop()
        if not isinstance(level, Assembly):
            continue
        for found in level.__dict__.get("_kit_calls", ()):
            if found is kit:
                a = found.args
                return part_at(level, a["a"]), part_at(level, a["b"]), a
        stack += [c for c in level.__dict__.get("_children", {}).values() if c.kind == "assembly"]
    raise ModelError(f"{call}: {kit.path} is not a joint of {getattr(part_in_checks(), 'path', 'this part')} or its "
                     f"sub-assemblies: check it in the assembly that made it", code="bad-check-args", source=source)


def _duration(duration, service, call: str, source) -> None:
    if duration not in DURATIONS:
        raise ModelError(f"{call} duration= is how long the load lasts, one of {', '.join(DURATIONS)} (EN 1995-1-1 "
                         f"2.3.1.2), got {value_text(duration)}", code="bad-check-args", source=source)
    if service not in (1, 2, 3) or isinstance(service, bool):
        raise ModelError(f"{call} service= is EN 1995-1-1's service class, 1, 2 or 3 (a shed: 2), got "
                         f"{value_text(service)}", code="bad-check-args", source=source)


@declares
def nails_hold_ok(joint, *, shear=None, withdrawal=None, duration: str = "medium", service: int = 2,
               secondary: bool = False, name: str | None = None) -> NailsHold:
    """Check that the nails of `joint` (a `framing.nail` this assembly or a sub-assembly made: `self.tl`) carry
    `shear` (across them) and `withdrawal` (pulling them out): each a design force (`1.2*kN`, factored, under
    `duration`), or a `framing.TimberLoad` read from the model (`framing.reaction`, `framing.thrust`: its characteristic
    dead and imposed parts, checked as 1.35G permanent and 1.35G + 1.5Q under `duration`). Each nail's lateral
    capacity by Johansen's equations (EN 1995-1-1 eq. 8.6, `framing_rules.EC5_LATERAL`: timber to timber, the
    rope effect capped at 15%; none into end grain, or a third with `secondary=True`), its withdrawal
    (`EC5_WITHDRAWAL`: smooth nails, f_ax,k = 20e-6 rho_k^2, none in end grain, none under a permanent or long-term
    load), n_ef for the rows along the grain of the member nailed through (the load read as along it), k_mod for
    `duration` and service class `service`, gamma_M 1.3, and the two combined (8.3.3)."""
    source = caller_source()
    a, b, args = _joint_parts(joint, "framing.nails_hold_ok", source)
    if shear is None and withdrawal is None:
        raise ModelError("framing.nails_hold_ok names the load the nails carry: shear=, withdrawal= or both",
                         code="bad-check-args", source=source)
    got = [None if x is None else _as_load(x, "framing.nails_hold_ok", w, source, design=True)
           for x, w in ((shear, "shear"), (withdrawal, "withdrawal"))]
    _duration(duration, service, "framing.nails_hold_ok", source)
    return NailsHold(a, b, args["nails"], args["size"], args["skew"], args.get("predrill", False), joint.kit.name,
                     got[0], got[1], duration, service, bool(secondary), name=name, source=source)


@dataclasses.dataclass(frozen=True)
class Racking(Declaration):
    """`framing.racking_ok` (`aicad.kits.framing.kernel.framing_measured.run_racking`): the wind along `wall` (a wall panel assembly) on
    `face`, over `shared` walls, against its sheathing's racking resistance."""

    measured_by = Measured("aicad.kits.framing.kernel.framing_measured:run_racking")
    scope = "assembly"

    wall: object = None
    wind: Quantity | None = None
    face: tuple = ()
    shared: int = 2
    duration: str = "instantaneous"
    service: int = 2

    def default_name(self) -> str:
        return f"framing racking: {self.wall.name} under the wind on {', '.join(p.name for p in self.face)}"


@declares
def racking_ok(wall, *, wind: Quantity, face, shared: int = 2, duration: str = "instantaneous", service: int = 2,
            name: str | None = None) -> Racking:
    """Check a wall panel (`wall`, an assembly of framing members, the way its longest horizontal member runs) against
    racking: the wind `wind` (the net horizontal pressure, windward and leeward, kPa, characteristic) on `face` (the
    parts it blows on, square to the wall: a gable and its studs and rafters), its convex outline above half the
    wall's height carried to the wall's top, shared among `shared` walls alike, 1.5 on the wind; against EN 1995-1-1
    9.2.4.2's method A (`framing_rules.EC5_RACKING`): each sheet (`framing.sheet`, OSB or plywood, in the checking
    assembly or the wall) nailed to the wall's sole and top plate a panel, F_f,Rd b c / s, its edge nails' lateral
    capacity (the sheet on timber, k_mod for `duration` and service class `service`, times 1.2) at `s`, the widest
    spacing of its nail rows where its edges land on the wall's members, b its width over the wall, c = b / (h/2)
    under half the height; a sheet short of the wall's height or narrower than h/4 is not counted; each sheet's clear
    span between studs at most 100 times its thickness. A wall with no sheathing fails: nailed studs carry no racking.
    Each run of sheets' ends must be held down to the sole against F_v h / b, by anchors or nails (a characteristic
    capacity takes the same k_mod)."""
    from aicad.core.part import export_target

    source = caller_source()
    wall = export_target(wall)
    if not isinstance(wall, Assembly) or isinstance(wall, PartPattern):
        raise ModelError(f"framing.racking_ok takes a wall panel, an assembly of framing members (self.l_wall), got "
                         f"{value_text(wall)}", code="bad-check-args", source=source)
    require(wind, "stress", "framing.racking_ok wind", source)
    faces = tuple(export_target(p) for p in (face if isinstance(face, (list, tuple)) else (face,)))
    if not faces or not all(isinstance(p, Part) and not isinstance(p, PartPattern) for p in faces):
        raise ModelError(f"framing.racking_ok face= is the parts the wind blows on (the gable: [self.f_wall, ...]), got "
                         f"{value_text(face)}", code="bad-check-args", source=source)
    if isinstance(shared, bool) or not isinstance(shared, int) or shared < 1:
        raise ModelError(f"framing.racking_ok shared= is how many walls alike share the wind, a whole number of at "
                         f"least 1, got {value_text(shared)}", code="bad-check-args", source=source)
    _duration(duration, service, "framing.racking_ok", source)
    return Racking(wall, wind, faces, shared, duration, service, name=name, source=source)

from aicad.kits.framing.framing_process import PROCESSES  # noqa: E402 (its processes, declared beside it)
from aicad.kits.framing.framing_settings import SETTINGS  # noqa: E402 (its settings, declared beside it)
from aicad.kits.framing import framing_materials  # noqa: E402 (its materials, declared beside it)

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/framing.kit`
KIT = register(Kit(
    name="framing", module=__name__, joins=("aicad.kits.framing:joins",), requires=("wood",),
    summary="sawn timber frames: members cut from stock, notched or trimmed, nailed; spans and racking",
    processes=PROCESSES, settings=SETTINGS,
    # its checks' warnings (`kernel.framing`): a nail out of the far side, a member a nail may split, a deep notch
    warnings=("framing-nail-through", "framing-nail-split", "framing-notch"),
    properties=framing_materials.PROPERTIES, materials=framing_materials.MATERIALS))
