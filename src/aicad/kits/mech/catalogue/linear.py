"""Rods, linear bearings, their supports and housings, profile rails (HIWIN MGN, HG) and their carriages (D1 spec
§1). Pure."""
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, mm, value_text
from aicad.core.xyz import xyz
from aicad.errors import caller_source
from aicad.hole import tapped
from aicad.kits.mech.catalogue.data import (BearingBlockSpec, CarriageSpec, LinearBearingSpec, RailSpec, RodSpec,
                                            ShaftSupportSpec, bearing_block, carriage, linear_bearing, rail, rod,
                                            shaft_support)
from aicad.parts.data import PartError, _bare_cbore, _maker_holes, _plain, _screw_hardware


class Rod(Part):
    """A hardened guide rod (`Rod(8*mm, length=173*mm)`), z 0 to `length`. Ports `bottom`, `top`, `centre` (a frame on
    its axis halfway along, n +z: a bearing's place partway along it)."""

    traits = frozenset({"rod", "section"})  # `aicad.traits`

    process = "none"
    material = "steel"
    spec: RodSpec = rod(8 * mm)
    length: Length = 100 * mm

    def __init__(self, d=None, length=None, **params):
        if d is not None:
            params["spec"] = rod(d)
        if length is not None:
            params["length"] = length
        super().__init__(**params)

    def build(self):
        self.body = Cylinder(_plain(self.spec.d) / 2, self.length)
        self.centre_frame = Datum.frame(at=(0 * mm, 0 * mm, self.length / 2), normal="+z")
        self.port("bottom", self.body.bottom, hardware=self.spec)
        self.port("top", self.body.top)
        self.port("centre", self.centre_frame)


class LinearBearing(Part):
    """A linear bushing (`LinearBearing("LM8UU")`), z 0 to its length, its rod's bore through (the rod touches it).
    Ports `bottom`, `top`, `groove_a`, `groove_b` (frames at its grooves' centres, n +z: a clip's place). Its
    material is `rolling_bearing`, an effective density: the solid ring weighs what the bushing does (about 14g for
    an LM8UU, typical)."""

    traits = frozenset({"bushing"})

    process = "none"
    material = "rolling_bearing"
    spec: LinearBearingSpec = linear_bearing("LM8UU")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = linear_bearing(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.body = Cylinder(_plain(s.od) / 2, _plain(s.length))
        self.bore = Holes(_plain(s.bore)).through(self.body.top)
        a, b = s.grooves()
        self.groove_a_frame = Datum.frame(at=(0 * mm, 0 * mm, a), normal="+z")
        self.groove_b_frame = Datum.frame(at=(0 * mm, 0 * mm, b), normal="+z")
        self.port("bottom", self.body.bottom, hardware=s)
        self.port("top", self.body.top)
        self.port("groove_a", self.groove_a_frame)
        self.port("groove_b", self.groove_b_frame)


class ShaftSupport(Part):
    """A rod's end support (`ShaftSupport("SK8")`): its base on z = 0 (W along x, B along y), an upright block, the
    rod's bore along +y at z = axis_h. Ports `base` (n −z), `axis` (n +y), `screws` (two Ø5.5 holes for its spec's
    `screw`, M5, drilled down from the base plate's top, where their heads sit: `screw_fits(M5, 12*mm,
    through=support.holes, into=plate.taps)`)."""

    process = "none"
    material = "aluminium_6061"
    spec: ShaftSupportSpec = shaft_support("SK8")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = shaft_support(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.base_plate = Box(_plain(s.width), _plain(s.thickness), _plain(s.base_t))
        self.block = Box(_plain(s.block_w), _plain(s.thickness), _plain(s.height))
        self.axis_frame = Datum.frame(at=(0 * mm, -_plain(s.thickness) / 2, _plain(s.axis_h)), normal="+y")
        self.rod_bore = Holes(_plain(s.shaft), at=[xyz(x=0 * mm, z=_plain(s.axis_h))]).through(self.block.front)
        half = _plain(s.hole_pitch) / 2
        # from the base plate's top, where the heads sit (the upright splits that face: a frame on it)
        self.holes_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.base_t)), normal="+z")
        self.holes = Holes(_maker_holes(s.screw, s.hole_d), at=[xyz(x=-half, y=0 * mm), xyz(x=half, y=0 * mm)]
                           ).through(self.holes_frame)
        self.port("base", self.base_plate.bottom, hardware=s)
        self.port("axis", self.axis_frame)
        self.port("screws", self.holes, **_screw_hardware(s.screw))


class BearingBlock(Part):
    """A linear bearing's housing (`BearingBlock("SC8UU")`): its base on z = 0 (`width` along x, `length` along y),
    the rod's bore along +y at z = axis_h. Ports `base` (n −z), `top` (n +z), `axis` (a frame on the axis at its
    front face, n +y), `screws` (the four taps in its top, the Holes `taps`: `screw_fits(M4, 8*mm, through=plate.holes,
    into=block.taps)`), `through` (the same four as MYT's `hole_d` holes through the block for its spec's `screw`: an
    SC8UU's Ø3.4 takes an M3 from below, an SC10UU's Ø4.3 an M4)."""

    process = "none"
    material = "aluminium_6061"
    spec: BearingBlockSpec = bearing_block("SC8UU")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = bearing_block(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.body = Box(_plain(s.width), _plain(s.length), _plain(s.height))
        self.rod_bore = Holes(_plain(s.shaft), at=[xyz(x=0 * mm, z=_plain(s.axis_h))]).through(self.body.front)
        u, v = _plain(s.pitch_across) / 2, _plain(s.pitch_along) / 2
        self.taps = Holes(tapped(s.tap), _plain(s.tap_depth),
                          at=[xyz(x=x, y=y) for x, y in ((-u, -v), (u, -v), (u, v), (-u, v))]).through(self.body.top)
        # the taps' drill goes on through the block (MYT's through holes), so an M3 bolts it down from below
        # the whole block's height: a spec hole would stop where it first comes out (into a tap's drill)
        self.through_holes = Holes(_maker_holes(s.screw, s.hole_d), _plain(s.height),
                                   at=[xyz(x=x, y=y) for x, y in ((-u, -v), (u, -v), (u, v), (-u, v))]
                                   ).through(self.body.bottom)
        self.axis_frame = Datum.frame(at=(0 * mm, -_plain(s.length) / 2, _plain(s.axis_h)), normal="+y")
        self.port("base", self.body.bottom, hardware=s)
        self.port("top", self.body.top)
        self.port("axis", self.axis_frame)
        self.port("screws", self.taps, hardware=s.tap)
        self.port("through", self.through_holes, **_screw_hardware(s.screw))


class Rail(Part):
    """A profile rail (`Rail("MGN12", length=200*mm)`; HIWIN MGN, and R1's HGR15 and HGR20): along +x from x = 0 to
    `length`, centred on y = 0, its base on z = 0. Ports `base` (n −z), `top` (n +z: a carriage's seat), `screws`
    (its counterbored holes, at `pitch` and centred: `spec.holes(length)`; HIWIN's own Ø3.5 under its Ø6.0 x 4.5
    counterbore for the rail table's M3, `hole.clearance(M3, d=3.5*mm, cbore=(6*mm, 4.5*mm))` (R1), so
    `screw_fits(through=rail.holes)` reads them)."""

    traits = frozenset({"rail"})

    process = "none"
    material = "steel"
    spec: RailSpec = rail("MGN12")
    length: Length = 200 * mm

    def __init__(self, name=None, length=None, **params):
        if name is not None:
            params["spec"] = rail(name)
        if length is not None:
            params["length"] = length
        super().__init__(**params)

    def build(self):
        s = self.spec
        L = self.length
        self.body = Box(L, _plain(s.width), _plain(s.height)).at(L / 2, 0 * mm, 0 * mm)
        # R1: HIWIN's own hole and counterbore (MGN12: Ø3.5 under Ø6.0 x 4.5) for the rail table's screw
        made = _maker_holes(s.screw, s.hole_d, (s.cbore_d, s.cbore_h))
        at = [xyz(x=x, y=0 * mm) for x in s.holes(L)]
        self.holes = Holes(made, at=at).through(self.body.top)
        bare = _bare_cbore(s.screw, s.cbore_d, s.cbore_h)
        if bare is not None:  # a spec of your own naming no screw: the counterbore is its own blind hole
            self.counterbores = Holes(*bare, at=at).through(self.body.top)
        self.port("base", self.body.bottom, hardware=s)
        self.port("top", self.body.top)
        self.port("screws", self.holes, **_screw_hardware(s.screw))


class Carriage(Part):
    """A profile rail's block (`Carriage("MGN12C")`; R1: and the HG blocks), in its rail's frame: z = 0 the rail's base,
    the block centred on x = 0, y = 0, its underside `clearance` over the base, a channel the rail's width and height
    cut from it (the rail touches it), its top at `height`. Ports `rail` (a frame on the channel's ceiling, where the
    rail's top meets it, n −z: `joint(self.rail.top, self.block.rail)` seats it on the rail's middle, along it), `top`
    (n +z), `screws` (the four taps in its top). R2: `preload=` its preload class ("Z0", Hiwin's default; "Z1"), or
    "unbranded" (a clone: Hiwin Z0's stiffness, no measured data), for its guide spring in `holds` and `tip_ok`."""

    traits = frozenset({"carriage"})

    process = "none"
    material = "steel"
    spec: CarriageSpec = carriage("MGN12C")
    preload = "Z0"  # R2: its preload class (the spec's `rigidity`), or "unbranded"

    def __init__(self, name=None, *, preload="Z0", **params):
        if name is not None:
            params["spec"] = carriage(name)
        super().__init__(**params)
        classes = [c for c, _ in self.spec.rigidity]
        if preload != "unbranded" and (not isinstance(preload, str) or (classes and preload not in classes)):
            raise PartError(f"Carriage({self.spec.name}) preload is its preload class, one of "
                            f"{', '.join(classes + ['unbranded'])} (a clone with no maker's data: \"unbranded\"), "
                            f"got {value_text(preload)}", source=caller_source())
        if preload != "Z0":  # external state, as Nema(holding=): a copy, a pattern and the build cache keep it
            self.preload = preload

    def build(self):
        s = self.spec
        r = rail(s.rail)
        c, L = _plain(s.clearance), _plain(s.length)
        self.body = Box(L, _plain(s.width), _plain(s.height) - c).at(0 * mm, 0 * mm, c)
        self.channel = Extrude(Sketch.rect(L, _plain(r.width)).on(self.body.bottom), _plain(r.height) - c, cut=True)
        u, v = _plain(s.pitch_along) / 2, _plain(s.pitch_across) / 2
        self.taps = Holes(tapped(s.tap), _plain(s.tap_depth),
                          at=[xyz(x=x, y=y) for x, y in ((-u, -v), (u, -v), (u, v), (-u, v))]).through(self.body.top)
        self.rail_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(r.height)), normal="-z")
        self.port("rail", self.rail_frame)
        self.port("top", self.body.top, hardware=s)
        self.port("screws", self.taps, hardware=s.tap)
