"""Ready-made gears (G1 spec §2.5): `SpurGear` and `RingGear`, ordinary
parts built from the kit's sketches, for an agent that needs a plain gear
and no more. Each follows the project's process and material, and has the
ports `bottom` and `top` (its faces) and `axis` (its origin, on the gear's
axis). Place one at a gearbox's pose:

    bore_d = fit(5 * mm, "clearance")  # a 5mm D-shaft, 4.5mm across its flat: the flat grows by the clearance too
    self.sun = mech.SpurGear(GB.sun, 6 * mm, bore=Sketch.d_shape(bore_d, 4.5 * mm + (bore_d - 5 * mm))).at(
        GB.sun_pose(self.crank))
    self.ring = mech.RingGear(GB.ring, 6 * mm, GB.rim_d).at(GB.ring_pose())

A worm pair's `Worm` and `WormWheel` (G2a §3.2) are placed by the pair:

    self.axis = pair.worm_frame()
    self.worm = mech.Worm(pair, 30 * mm).on(self.axis, turn=self.crank)
    self.wheel = mech.WormWheel(pair, 8 * mm).at(pair.pose_wheel(self.crank))

A rack (G2a §3.3) is an assembly of printable pieces, placed by its pair:

    mesh = mech.Mesh(PINION, mech.RackSpec.of(PINION))
    self.rack = mech.Rack(PINION, 120 * mm, 10 * mm).at(mesh.pose_b(angle_a=self.crank, at=-90 * deg))

A part that needs more (a hub, a flange, spokes) draws `gear_sketch` or
`ring_sketch` itself. Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math
from dataclasses import replace

from aicad.checks import Check
from aicad.core.datums import Datum
from aicad.core.features import Extrude, HelicalSweep, Holes, Loft
from aicad.core.part import Assembly, Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, deg, mm, require, value_text
from aicad.core.xyz import xyz
from aicad.errors import caller_source
from aicad.kits.mech.rack import RackSpec
from aicad.kits.mech.spec import GearError, GearSpec, check_of, printed
from aicad.kits.mech.tooth import gear_sketch, ring_sketch
from aicad.kits.mech.worm import WormPair
from aicad.process import print_setting
from aicad.profile import active_profile

RING_WALL = 2.4 * mm  # a RingGear's wall outside its root circle when no rim_d is given (as Planetary's ring_wall)
BORE_FIX = "a smaller bore or a larger gear"
RIM_FIX = "a larger rim_d (GB.rim_d keeps 2.4mm outside the root), or a smaller ring"


def _bore(value: object, source: str | None) -> "Quantity | Sketch | None":
    """A SpurGear's bore: None, a diameter (a length above 0) or a `Sketch`; anything else is `bad-gear`."""
    if value is None:
        return value
    if isinstance(value, Sketch):
        placed = value.placement
        if placed is not None and (placed.ref is not None or placed.poses is not None or placed.targets is not None
                                   or placed.lift or placed.axes is not None):
            raise GearError("a bore Sketch is cut through the gear's top face: give it unplaced, or .at(x, y) off "
                            "the gear's axis (+x along its tooth 0), not .on(), .at_each(), a lift or an axis=",
                            source=source)
        return value
    if isinstance(value, Quantity):
        bore = require(value, "length", "SpurGear bore", source)
        if not bore.value > 0:
            raise GearError(f"SpurGear bore must be more than 0mm, got {bore}: give a diameter like 5*mm, or leave "
                            f"it out for a solid gear", source=source)
        return bore
    raise GearError(f"bore is a diameter like 5*mm or a Sketch like Sketch.d_shape(5*mm, 4.5*mm), got "
                    f"{value_text(value)}", source=source)


def _largest_radius(bore: "Quantity | Sketch") -> float:
    """The bore's largest radius from the gear's axis in mm: half a diameter; a sketch's farthest point from its
    own origin (a rect's or polygon's corner, a circle's, slot's or D's radius; a path's farthest span corner, an
    upper bound) plus the distance its `.at()` offset moves it."""
    if isinstance(bore, Quantity):
        return bore.value / 2
    dims = bore.dims
    if bore.kind == "rect":
        r = math.hypot(dims["du"] / 2, dims["dv"] / 2)
    elif bore.kind == "polygon":
        r = max(math.hypot(u, v) for u, v in dims["points"])
    elif bore.kind == "circle":
        r = dims["r"]
    elif bore.kind == "slot":
        r = dims["length"] / 2
    elif bore.kind == "d_shape":
        r = dims["d"] / 2
    else:
        (u0, u1), (v0, v1) = bore.span("v"), bore.span("u")
        r = math.hypot(max(abs(u0), abs(u1)), max(abs(v0), abs(v1)))
    placed = bore.placement
    offset = placed.offset if placed is not None else (0.0, 0.0)
    point = placed.point if placed is not None else None
    if point is not None:  # L1: an xyz in the gear's own axes, its x and y in the top face's plane (n +z)
        offset = (offset[0] + (point.x or 0.0), offset[1] + (point.y or 0.0))
    return r + math.hypot(*offset)


def _bore_sketch(bore: "Quantity | Sketch", face, turned: float = 0.0) -> Sketch:
    """The bore's section on `face` (the gear's top), at its `.at()` offset (or its `xyz` point, L1) and turn, in
    the gear's own (untwisted) axes: `face`'s frame turned `turned` deg (a helical gear's twisted top) is turned
    back, the offset and the sketch's turn with it (an `xyz` point is projected in the gear's axes already)."""
    if isinstance(bore, Quantity):
        return Sketch.circle(bore / 2).on(face)
    placed = bore.placement
    if placed is None:
        return bore.on(face, turn=-turned * deg)
    bore = dataclasses.replace(bore, placement=None)  # its .at() is carried over to the face below: placed once
    if placed.point is not None:
        return bore.on(face, offset=placed.point, turn=(placed.turn - turned) * deg)
    u, v = placed.offset
    if not turned:  # a spur gear's or a herringbone's top: G1's placement, untouched
        return bore.on(face, offset=(u * mm, v * mm), turn=placed.turn * deg)
    c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned))
    return bore.on(face, offset=((c * u + s * v) * mm, (c * v - s * u) * mm), turn=(placed.turn - turned) * deg)


def _bore_check(part: Part, bore: "Quantity | Sketch", root_d: Quantity):
    """`bore inside the root`: the bore's largest radius plus the profile's `min_wall` at most the root radius."""
    wall = print_setting(part, active_profile(), "min_wall")
    radius, root = _largest_radius(bore), root_d.value / 2
    return Check(radius + wall.value <= root + 1e-9, radius * mm,
                 f"<= {root - wall.value:.3f}mm (the root radius {root:.3f}mm less min_wall {wall})",
                 name="bore inside the root", source=part._call_source, fix=BORE_FIX)


class SpurGear(Part):
    """An external spur gear (G1 spec §2.5): an Extrude of `gear_sketch(spec)`,
    `width` along +z from its origin, a tooth on +x; an optional bore, a
    diameter or a Sketch (`Sketch.d_shape` for a D-shaft), cut through.
    Ports `bottom` and `top` (its faces) and `axis` (its origin, on the gear's
    axis). It follows the project's process and material. Place it at a
    gearbox's pose: `.at(gb.sun_pose(self.crank))`.

    A Sketch bore may sit off the axis, `.at(x, y)`.

    A helical spec is twisted from its bottom face by `spec.twist(width)`
    (the section there is `gear_sketch` at turn 0, so `Mesh.pose_b` holds
    for two gears on one plane); a herringbone is one `Extrude(...,
    herringbone=True)`, the section turning by half that over the lower half
    and back over the upper (its top section unturned). The bore is cut in
    the gear's own axes, as on a spur gear, whatever the twist; the `top`
    port is the top face's own frame (a helical gear's turned by the twist).
    A twist over 360deg (a long, steep gear) is `bad-gear` at the
    constructing line.

    Its check, with a bore: `bore inside the root`, the bore's largest radius
    from the axis (a rect's or polygon's corners, its offset included) plus
    the profile's `min_wall` at most the root radius. An internal spec (use
    `RingGear`), or a bore that is neither a diameter nor a Sketch (or a
    Sketch placed other than by `.at(x, y)`), is `bad-gear` at the
    constructing line."""

    traits = frozenset({"gear"})  # `aicad.traits`: slides out of mesh along its axis

    spec: GearSpec = GearSpec(20, 1.5 * mm)
    width: Length = 8 * mm

    def __init__(self, spec=None, width=None, bore=None, **params):
        if spec is not None:
            params["spec"] = spec
        if width is not None:
            params["width"] = width
        super().__init__(**params)
        source = caller_source()
        if self.spec.internal:
            raise GearError(f"{self.spec.label} is a ring: use mech.RingGear", source=source)
        self._twist_fits(source)
        self.bore = _bore(bore, source)

    def _twist_fits(self, source: str | None) -> None:
        """A helical spec's twist over `width` within `Extrude`'s 360deg (a herringbone's turn out, half of it),
        else `bad-gear` naming the widest width that fits."""
        spec = self.spec
        if not spec.helical:
            return
        per_mm = abs(spec.twist(1 * mm).value) / (2 if spec.herringbone else 1)
        turn = per_mm * self.width.value
        if turn > 360:
            how = "turns out and back" if spec.herringbone else "twists"
            raise GearError(f"{spec.label} {how} {turn:.4g}deg over its {self.width} width, more than 360deg: give "
                            f"width <= {math.floor(360 / per_mm * 100) / 100:.2f}mm, or a smaller helix_angle",
                            source=source)

    def build(self):
        spec = self.spec
        turned = 0.0  # the top face frame's turn: a plain helical gear's twist (a herringbone's turns back)
        if spec.herringbone:
            self.teeth = Extrude(gear_sketch(spec), self.width, twist=spec.twist(self.width) / 2, herringbone=True)
        elif spec.helical:
            self.teeth = Extrude(gear_sketch(spec), self.width, twist=spec.twist(self.width))
            turned = self.teeth.twist
        else:
            self.teeth = Extrude(gear_sketch(spec), self.width)
        if self.bore is not None:
            self.hole = Extrude(_bore_sketch(self.bore, self.teeth.end, turned), cut=True)
        self.port("bottom", self.teeth.start)
        self.port("top", self.teeth.end)
        self.port("axis", self.origin)

    def checks(self):
        if self.bore is not None:
            yield _bore_check(self, self.bore, self.spec.root_d)


class RingGear(Part):
    """An internal (ring) gear (G1 spec §2.5): a disc of diameter `rim_d`,
    `width` along +z from its origin, with `ring_sketch(spec)`'s toothed hole
    cut through from its top face (so +u is +x), a tooth space on +x.
    `rim_d=None` is the root diameter and 2.4mm each side (`GB.rim_d` for a
    planetary's ring). Ports `bottom` and `top` (the disc's faces) and `axis`
    (its origin). It follows the project's process and material.

    Its check: `rim wall`, (rim_d - root_d) / 2 at least the profile's
    `min_wall`. An external spec (use `SpurGear`), or a `rim_d` that is not
    a length above the root diameter, is `bad-gear` at the constructing
    line."""

    traits = frozenset({"gear"})  # `aicad.traits`: slides out of mesh along its axis

    spec: GearSpec = GearSpec(60, 1.5 * mm, internal=True)
    width: Length = 8 * mm

    def __init__(self, spec=None, width=None, rim_d=None, **params):
        if spec is not None:
            params["spec"] = spec
        if width is not None:
            params["width"] = width
        super().__init__(**params)
        source = caller_source()
        if not self.spec.internal:
            raise GearError(f"{self.spec.label} is an external gear: use mech.SpurGear, or give a ring's spec "
                            f"(GearSpec(..., internal=True))", source=source)
        if rim_d is not None:
            if not isinstance(rim_d, Quantity):
                raise GearError(f"rim_d is the ring's outside diameter, a length like 60*mm, got "
                                f"{value_text(rim_d)}", source=source)
            rim_d = require(rim_d, "length", "RingGear rim_d", source)
            if not rim_d.value > self.spec.root_d.value:
                raise GearError(f"rim_d {rim_d} is not more than the ring's root diameter {self.spec.root_d}: give "
                                f"rim_d={self.spec.root_d + 2 * RING_WALL} or more (2.4mm of wall), or leave it out",
                                source=source)
        self.rim_d = rim_d

    def _rim(self) -> Quantity:
        return self.rim_d if self.rim_d is not None else self.spec.root_d + 2 * RING_WALL

    def build(self):
        self.body = Extrude(Sketch.circle(self._rim() / 2), self.width)
        self.teeth = Extrude(ring_sketch(self.spec).on(self.body.end), cut=True)
        self.port("bottom", self.body.start)
        self.port("top", self.body.end)
        self.port("axis", self.origin)

    def checks(self):
        wall = print_setting(self, active_profile(), "min_wall")
        rim = (self._rim().value - self.spec.root_d.value) / 2
        yield Check(rim >= wall.value - 1e-9, rim * mm, f">= {wall} (min_wall)", name="rim wall",
                    source=self._call_source, fix=RIM_FIX)


class Worm(Part):
    """A worm (G2a spec §3.2): a core at the root diameter and the axial tooth swept along a true helix
    (`HelicalSweep`, `starts` of them), `length` long. Its own origin is its mid-length on its axis (own z), so
    `.on(pair.worm_frame(), turn=...)` places it: at turn 0 a thread is centred on its +x (toward the wheel) at
    its mid-length. An optional `bore`, as `SpurGear`'s, cut through. Ports `start`, `end` (the core's faces),
    `axis` (its origin). Printed axis-vertical, its flanks overhang by 90deg less the axial pressure angle: allow
    potential-overhang on its thread with that reason.

    Its check, with a bore: `bore inside the root`, as `SpurGear`'s, against the worm's root diameter."""

    traits = frozenset({"teeth"})  # `aicad.traits`: meshes, its overlap there by design

    pair: WormPair = WormPair(1.5 * mm, 1, 30, 14 * mm)
    length: Length = 30 * mm

    def __init__(self, pair=None, length=None, bore=None, **params):
        if pair is not None:
            params["pair"] = pair
        if length is not None:
            params["length"] = length
        super().__init__(**params)
        self.bore = _bore(bore, caller_source())

    def build(self):
        worm, half = self.pair.worm, self.length / 2
        self.core = Extrude(Sketch.circle(worm.root_d / 2).at(0 * mm, 0 * mm, -half), self.length)
        self.thread = HelicalSweep(worm.profile(v=half), worm.lead, self.length, hand=worm.hand,
                                   starts=worm.starts).at(0 * mm, 0 * mm, -half)
        if self.bore is not None:
            self.hole = Extrude(_bore_sketch(self.bore, self.core.end), cut=True)
        self.port("start", self.core.start)
        self.port("end", self.core.end)
        self.port("axis", self.origin)

    def checks(self):
        if self.bore is not None:
            yield _bore_check(self, self.bore, self.pair.worm.root_d)


class WormWheel(Part):
    """A worm's wheel (G2a spec §3.2): `pair.wheel` (a helical gear of the worm's lead angle and hand)
    extruded `width` and twisted about its mid-plane (the section there is `gear_sketch` at turn 0, tooth 0 on
    +x), its own origin there on its axis, so `.at(pair.pose_wheel(worm_angle))` places it. Non-throated: point
    contact with the worm (a throated wheel is later). Ports `bottom`, `top`, `axis`; a `bore` as `SpurGear`'s,
    cut in the wheel's own (untwisted) axes, and its check."""

    traits = frozenset({"teeth"})  # `aicad.traits`: meshes, its overlap there by design

    pair: WormPair = WormPair(1.5 * mm, 1, 30, 14 * mm)
    width: Length = 8 * mm

    def __init__(self, pair=None, width=None, bore=None, **params):
        if pair is not None:
            params["pair"] = pair
        if width is not None:
            params["width"] = width
        super().__init__(**params)
        self.bore = _bore(bore, caller_source())

    def build(self):
        spec = self.pair.wheel
        twist = spec.twist(self.width)
        self.teeth = Extrude(gear_sketch(spec).at(0 * mm, 0 * mm, -self.width / 2, turn=-twist / 2), self.width,
                             twist=twist)
        if self.bore is not None:  # the top face's frame is turned by half the twist: the bore is turned back
            self.hole = Extrude(_bore_sketch(self.bore, self.teeth.end, self.teeth.twist / 2), cut=True)
        self.port("bottom", self.teeth.start)
        self.port("top", self.teeth.end)
        self.port("axis", self.origin)

    def checks(self):
        if self.bore is not None:
            yield _bore_check(self, self.bore, self.pair.wheel.root_d)


class RackPiece(Part):
    """One printable piece of a `Rack`, from x = `start` to `end` in the rack's frame (the rack places it), with
    its share of the rack's `back_holes`: `holes` `(hole, (x, ...), depth)` (mm), drilled into its back face
    (`bar.side["back"]`) at mid-width, `back_holes` the feature."""

    traits = frozenset({"teeth"})  # `aicad.traits`: meshes, its overlap there by design

    spec: RackSpec = RackSpec(1.5 * mm)
    start: Length = 0 * mm
    end: Length = 100 * mm
    height: Length = 10 * mm
    width: Length = 8 * mm

    def __init__(self, holes=None, **params):
        super().__init__(**params)
        self.holes = holes

    def build(self):
        section = self.spec.sketch(self.start, self.end, self.height)
        if self.spec.helix_angle.value:
            self.bar = Loft([section, section.at(self.spec.shear(self.width) * mm, 0 * mm, self.width)], ruled=True)
        else:
            self.bar = Extrude(section, self.width)
        if self.holes is not None:
            spec, xs, depth = self.holes
            self.back_holes = Holes(spec, depth * mm, at=[xyz(x=x * mm, z=self.width / 2) for x in xs]).through(
                self.bar.side["back"])


BACK_HOLES = ("back_holes is (a hole spec or a diameter, [x positions along the rack]) or (..., depth), like "
              "back_holes=(hole.pilot(M3, kind='forming'), [20*mm, 60*mm])")


def _back_holes(value, rack: "Rack", source) -> tuple | None:
    """`back_holes` as `(hole, (x, ...), depth)` (mm), each x on one piece, else `bad-gear` at the user's line: a
    hole off the rack's end, across a joint between pieces, or deeper than the bar under the tooth roots keeps
    `min_wall` (its depth is the spec's own, else that limit)."""
    from aicad.hole.spec import HoleSpec  # aicad.hole imports the catalog

    if value is None:
        return None
    if (not isinstance(value, (tuple, list)) or len(value) not in (2, 3)
            or not isinstance(value[1], (tuple, list)) or not value[1]):
        shown = (f"({', '.join(str(v) if isinstance(v, HoleSpec) else value_text(v) for v in value)})"
                 if isinstance(value, (tuple, list)) else value_text(value))
        raise GearError(f"{BACK_HOLES}, got {shown}", source=source)
    hole, xs, *rest = value
    if isinstance(hole, HoleSpec):
        r = max(seg.d.value for seg in hole.segments) / 2
        own, seat = hole.depth, hole.seat_length.value
    elif isinstance(hole, Quantity) and hole.dim == "length" and hole.value > 0:
        r, own, seat = hole.value / 2, None, 0.0
    else:
        raise GearError(f"{BACK_HOLES}, got {value_text(hole)} for the hole", source=source)
    spec, length = rack.spec, rack.length.value
    bar = rack.height.value - (spec.addendum + spec.dedendum) * spec.module.value
    wall = print_setting(rack, active_profile(), "min_wall").value
    limit = bar - wall
    if rest:
        depth = require(rest[0], "length", "Rack back_holes depth", source).value
    else:
        depth = own.value if own is not None else limit
    name = str(hole) if isinstance(hole, HoleSpec) else f"a {hole} hole"
    if not depth <= limit + 1e-9:
        raise GearError(f"back_holes: {name} {depth:g}mm deep would cut into the tooth roots: give a depth at most "
                        f"{limit:.2f}mm (the {bar:g}mm of bar under the tooth roots less min_wall {wall:g}mm), "
                        f"back_holes=(hole, xs, depth), or a taller rack", source=source)
    if not depth > seat + 1e-9:
        raise GearError(f"back_holes: {name} is {depth:g}mm deep, no deeper than its seat ({seat:g}mm): a taller "
                        f"rack, or a hole with a shallower seat", source=source)
    pieces = spec.cuts(length, rack.segments, source=source)
    out = []
    for x in xs:
        x = require(x, "length", "Rack back_holes x", source).value
        if not (r - 1e-9 <= x <= length - r + 1e-9):
            raise GearError(f"back_holes x {x:g}mm: {name} (radius {r:g}mm) runs off the rack's end: give x from "
                            f"{r:g}mm to {length - r:g}mm", source=source)
        for i, (_, x1) in enumerate(pieces[:-1]):
            if x - r < x1 < x + r:
                raise GearError(f"back_holes x {x:g}mm: {name} crosses the joint between piece_{i} and "
                                f"piece_{i + 1} at {x1:.4g}mm: move it at least {r:g}mm off the joint", source=source)
        out.append(x)
    return hole, tuple(out), depth


class Rack(Assembly):
    """A rack (G2a spec §3.3): `spec` a `RackSpec`, or a pinion's `GearSpec` (`RackSpec.of` it: its module, angles
    and backlash, the opposite hand), `length` along +x from its origin, `height` from its back face to its tooth
    tips, `width` along +z. Its own frame: the pitch line on +x at y = 0, teeth toward +y, a tooth space centred at
    x = 0 (so `.at(mesh.pose_b(angle_a, at))` places it, the space facing the pinion's tooth); +x is the way it
    travels as the pinion turns counterclockwise (`mesh.travel`). `segments=n` prints it in n pieces (`piece_0`
    ...), cut at space centres so their teeth stay in phase, each at least one pitch long.

    Ports, both at x = 0 on the face z = 0, u along +x (the travel), so an offset along u is a travel:
    `pitch`, on the pitch line (y = 0; u +x, v −z, n +y toward the pinion); `back`, the mounting face opposite the
    teeth (y = h_a·m_n − height; u +x, v +z, n −y outward): `joint(self.rack.back, self.carriage.mount)` puts a
    carriage on it. Printed lying on its side (its face width along z, as modelled).

    `back_holes=(hole, [x, ...])` drills mounting holes into the back face at mid-width, at each
    x along the rack, on the piece that holds it: `hole` a hole spec (`hole.pilot(M3, kind="forming")`,
    `hole.insert(...)`, `hole.clearance(...)`) or a diameter; `(hole, [x, ...], depth)` sets the depth, else the
    spec's own, else as deep as allowed: the bar under the tooth roots less the profile's `min_wall`. A hole deeper
    than that, off the rack's end, or across a joint between pieces is `bad-gear` at the constructing line. The
    holes are each piece's `back_holes` feature, with a spec's own checks.

    Its checks: the spec's (the top land; on FDM the module), and on FDM `fits the bed`, the longest piece as cut
    against `[fdm] build_volume`, a passing check with the warning note `rack-longer-than-bed` naming the fewest
    segments whose pieces all fit."""

    spec: RackSpec = RackSpec(1.5 * mm)
    length: Length = 100 * mm
    height: Length = 10 * mm
    width: Length = 8 * mm

    def __init__(self, spec=None, length=None, height=None, width=None, segments=1, back_holes=None, **params):
        source = caller_source()
        if isinstance(spec, GearSpec):
            spec = RackSpec.of(spec)
        if spec is not None:
            if not isinstance(spec, RackSpec):
                raise GearError(f"Rack takes a RackSpec or a pinion's GearSpec, got {value_text(spec)}", source=source)
            params["spec"] = spec
        for name, value in (("length", length), ("height", height), ("width", width)):
            if value is not None:
                params[name] = value
        super().__init__(**params)
        depth = (self.spec.addendum + self.spec.dedendum) * self.spec.module.value
        if not self.height.value > depth:
            raise GearError(f"a rack's height runs from its back to its tips: {self.height} leaves no bar under its "
                            f"{depth:g}mm teeth; give height > {depth:g}mm", source=source)
        for name in ("length", "width"):
            value = getattr(self, name)
            if not (value.value > 0 and math.isfinite(value.value)):
                raise GearError(f"a rack's {name} must be more than 0mm, got {value}", source=source)
        self.spec.cuts(self.length.value, segments, source=source)  # a sliver or a bad count: at the user's line
        self.segments = segments
        self.back_holes = _back_holes(back_holes, self, source)

    def params(self) -> dict:
        """The declared params and `segments` (the tree shows it; a copy, `Rack(**rack.params())`, keeps it)."""
        return {**super().params(), "segments": self.segments}

    def build(self):
        for i, (x0, x1) in enumerate(self.spec.cuts(self.length.value, self.segments)):
            holes = None
            if self.back_holes is not None:
                hole, xs, depth = self.back_holes
                mine = tuple(x for x in xs if x0 <= x <= x1)  # each on one piece: none crosses a joint
                holes = (hole, mine, depth) if mine else None
            self.add(f"piece_{i}", RackPiece(spec=self.spec, start=x0 * mm, end=x1 * mm, height=self.height,
                                              width=self.width, holes=holes))
        self.pitch_line = Datum.frame(normal="+y", turn=180 * deg)  # u +x (the travel), v -z, n +y
        self.port("pitch", self.pitch_line)
        back = self.spec.addendum * self.spec.module - self.height
        self.back_face = Datum.frame(at=(0 * mm, back, 0 * mm), normal="-y")  # u +x, v +z, n -y
        self.port("back", self.back_face)

    def checks(self):
        # at the line that made the rack (the kernel runs a part's checks with no user frame on the stack)
        fdm = printed("Rack.checks", ("rack",), self)[0]
        yield from (replace(c, source=self._call_source) for c in self.spec._checks(None, fdm))
        profile = active_profile()
        if not fdm:
            return
        volume = profile.settings("fdm").build_volume
        bed = max(volume[0].value, volume[1].value)
        longest = max(x1 - x0 for x0, x1 in self.spec.cuts(self.length.value, self.segments))
        note = None
        if longest > bed + 1e-9:
            what = f"{longest:g}mm" if self.segments == 1 else f"its longest piece, {longest:.5g}mm,"
            note = f"warning: rack-longer-than-bed: {what} is longer than the bed's {bed:g}mm: " + self._fit(bed)
        yield replace(check_of(f"{self.spec.label}: fits the bed", True, measured=round(longest, 3) * mm,
                               expected=f"<= {bed:g}mm ([fdm] build_volume)", note=note), source=self._call_source)

    def _fit(self, bed: float) -> str:
        """The fewest segments whose pieces, as cut, all fit `bed` (mm), as advice."""
        length = self.length.value
        n = max(self.segments + 1, math.ceil(length / bed))
        while True:
            try:
                pieces = self.spec.cuts(length, n)
            except GearError:
                return "a shorter rack, or a larger bed"
            longest = max(x1 - x0 for x0, x1 in pieces)
            if longest <= bed + 1e-9:
                return (f"Rack(..., segments={n}) prints it in {n} pieces (at most {longest:.5g}mm) cut at tooth "
                        f"spaces, their teeth in phase")
            n += 1

    @classmethod
    def for_stroke(cls, spec, stroke, pinion, margin=None) -> Quantity:
        """The rack length that keeps `pinion` (a `GearSpec`) engaged over `stroke` (D1, a G2a carry-over): the
        stroke + the pinion's tip diameter + 2·`margin` (default one transverse pitch), rounded up to whole pitches,
        so the pinion's tip circle stays over teeth at both ends. `spec` a `RackSpec` or the pinion's spec."""
        source = caller_source()
        rack = RackSpec.of(spec) if isinstance(spec, GearSpec) else spec
        if not isinstance(rack, RackSpec) or not isinstance(pinion, GearSpec):
            raise GearError(f"Rack.for_stroke takes a RackSpec (or a pinion's GearSpec) and the pinion's GearSpec, got "
                            f"{value_text(spec)}, {value_text(pinion)}", source=source)
        s = require(stroke, "length", "Rack.for_stroke stroke", source).value
        if not s > 0:
            raise GearError(f"Rack.for_stroke stroke must be more than 0mm, got {stroke}", source=source)
        p = rack.transverse_pitch.value
        m = p if margin is None else require(margin, "length", "Rack.for_stroke margin", source).value
        if m < 0:
            raise GearError(f"Rack.for_stroke margin is 0mm or more (the pinion's tip past the stroke's ends), got "
                            f"{margin}", source=source)
        return math.ceil((s + pinion.tip_d.value + 2 * m) / p - 1e-9) * p * mm
