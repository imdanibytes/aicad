"""Ready-made gears (G1 spec §2.5): `SpurGear` and `RingGear`, ordinary
parts built from the kit's sketches, for an agent that needs a plain gear
and no more. Each follows the project's process and material, and has the
ports `bottom` and `top` (its faces) and `axis` (its origin, on the gear's
axis). Place one at a gearbox's pose:

    self.sun = mech.SpurGear(GB.sun, 6 * mm, bore=Sketch.d_shape(fit(5 * mm, "clearance"), 4.5 * mm)).at(
        GB.sun_pose(self.crank))
    self.ring = mech.RingGear(GB.ring, 6 * mm, GB.rim_d).at(GB.ring_pose())

A part that needs more (a hub, a flange, spokes) draws `gear_sketch` or
`ring_sketch` itself. Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.checks import Check
from aicad.core.features import Extrude
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.spec import GearError, GearSpec
from aicad.kits.mech.tooth import gear_sketch, ring_sketch
from aicad.profile import active_profile

RING_WALL = 2.4 * mm  # a RingGear's wall outside its root circle when no rim_d is given (as Planetary's ring_wall)
BORE_FIX = "a smaller bore or a larger gear"
RIM_FIX = "a larger rim_d (GB.rim_d keeps 2.4mm outside the root), or a smaller ring"


def _bore(value: object, source: str | None) -> "Quantity | Sketch | None":
    """A SpurGear's bore: None, a diameter (a length above 0) or a `Sketch`; anything else is `bad-gear`."""
    if value is None or isinstance(value, Sketch):
        return value
    if isinstance(value, Quantity):
        bore = require(value, "length", "SpurGear bore", source)
        if not bore.value > 0:
            raise GearError(f"SpurGear bore must be more than 0mm, got {bore}: give a diameter like 5*mm, or leave "
                            f"it out for a solid gear", source=source)
        return bore
    raise GearError(f"bore is a diameter like 5*mm or a Sketch like Sketch.d_shape(5*mm, 4.5*mm), got "
                    f"{value_text(value)}", source=source)


def _made_here(part: Part) -> None:
    """Attribute the features and ports a ready-made gear's `build()` declared to the line that constructed it
    (`part._call_source`), as diagnostics name them: they are recorded after the user's `build()` returned, so their
    own innermost user frame is aicad's caller (the CLI or a worker), not the user's file."""
    for node in [*part._features, *part._ports.values()]:
        object.__setattr__(node, "_source", part._call_source)


def _largest_radius(bore: "Quantity | Sketch") -> float:
    """The bore's largest radius in mm: half a diameter, or a sketch's farthest extent from its origin along u or v
    (the ends of its `span`s)."""
    if isinstance(bore, Quantity):
        return bore.value / 2
    return max(abs(end) for axis in ("u", "v") for end in bore.span(axis))


class SpurGear(Part):
    """An external spur gear (G1 spec §2.5): an Extrude of `gear_sketch(spec)`,
    `width` along +z from its origin, a tooth on +x; an optional bore, a
    diameter or a Sketch (`Sketch.d_shape` for a D-shaft), cut through.
    Ports `bottom` and `top` (its faces) and `axis` (its origin, on the gear's
    axis). It follows the project's process and material. Place it at a
    gearbox's pose: `.at(gb.sun_pose(self.crank))`.

    Its check, with a bore: `bore inside the root`, the bore's largest radius
    plus the profile's `min_wall` at most the root radius. An internal spec
    (use `RingGear`), or a bore that is neither a diameter nor a Sketch, is
    `bad-gear` at the constructing line."""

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
        self.bore = _bore(bore, source)

    def build(self):
        self.teeth = Extrude(gear_sketch(self.spec), self.width)
        if self.bore is not None:
            hole = Sketch.circle(self.bore / 2) if isinstance(self.bore, Quantity) else self.bore
            self.hole = Extrude(hole.on(self.teeth.end), cut=True)
        self.port("bottom", self.teeth.start)
        self.port("top", self.teeth.end)
        self.port("axis", self.origin)
        _made_here(self)

    def checks(self):
        if self.bore is None:
            return
        wall = active_profile().min_wall
        bore = _largest_radius(self.bore)
        root = self.spec.root_d.value / 2
        yield Check(bore + wall.value <= root + 1e-9, bore * mm,
                    f"<= {root - wall.value:.3f}mm (the root radius {root:.3f}mm less min_wall {wall})",
                    name="bore inside the root", source=self._call_source, fix=BORE_FIX)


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
        _made_here(self)

    def checks(self):
        wall = active_profile().min_wall
        rim = (self._rim().value - self.spec.root_d.value) / 2
        yield Check(rim >= wall.value - 1e-9, rim * mm, f">= {wall} (min_wall)", name="rim wall",
                    source=self._call_source, fix=RIM_FIX)
