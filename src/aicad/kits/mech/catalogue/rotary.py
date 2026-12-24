"""Ball bearings and housed bearings (D1 spec §1): `BallBearing` (NSK's miniature bearings, open or flanged) and
`PillowBlock` (vendor-typical KFL08 and KP08). Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import mm
from aicad.core.xyz import xyz
from aicad.kits.mech.catalogue.data import BallBearingSpec, PillowBlockSpec, ball_bearing, pillow_block
from aicad.cards import plain
from aicad.parts.bought import maker_holes, screw_hardware


class BallBearing(Part):
    """A deep-groove ball bearing (`BallBearing("608")`, `BallBearing("F688")`, or by its spec, `BallBearing(B608)`), its axis along z, z 0 to its width
    (a flanged one's flange at the bottom, z 0 to flange_w), its bore through. Ports `bottom` (n −z, the flange's
    underside on a flanged one: `hardware` the spec), `top` (n +z), `centre` (a frame on its axis halfway through its
    width, n +z: where a shaft's place along it is read). Its material is `rolling_bearing`, an effective density:
    the solid rings weigh what the bearing does (about 12g for a 608, typical)."""

    process = "none"
    material = "rolling_bearing"
    spec: BallBearingSpec = ball_bearing("608")

    def __init__(self, name=None, **params):
        if name is not None:  # its number ("608"), or its spec (B608), as hole.bore takes either
            params["spec"] = name if isinstance(name, BallBearingSpec) else ball_bearing(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.body = Cylinder(plain(s.od) / 2, plain(s.width))
        if s.flange_d is not None:
            self.flange = Cylinder(plain(s.flange_d) / 2, plain(s.flange_w))
        self.bore = Holes(plain(s.bore)).through(self.body.top)
        self.centre_frame = Datum.frame(at=(0 * mm, 0 * mm, plain(s.width) / 2), normal="+z")
        self.port("bottom", self.flange.bottom if s.flange_d is not None else self.body.bottom, hardware=s)
        self.port("top", self.body.top)
        self.port("centre", self.centre_frame)


class PillowBlock(Part):
    """A housed bearing (`PillowBlock("KFL08")`), its base on z = 0. A flange block (KFL): a `length` (x) x `width`
    (y) plate `height` thick, its bore along +z through, two holes ±hole_pitch/2 on x; `axis` a frame on the bore's
    axis at the base, n +z. A pillow block (KP): `length` (x) x `width` (y, along the shaft) x `height`, its bore along
    +y at z = axis_h, two holes ±hole_pitch/2 on x through its foot; `axis` a frame on the axis at its front face,
    n +y. Ports `base` (n −z), `axis`, `screws` (the two holes for its spec's `screw`, M4 (R1: `hole.clearance(M4,
    d=5*mm)`): the vendors' Ø4.8 to 5 holes are ISO 273's loose M4, 4.8, and pass no M5; the listings name no
    screw), drilled down from its top, where their heads sit (`screw_fits(M4, 20*mm, through=block.holes,
    into=plate.taps)` on a KFL08; a KP08's run the block's whole height, its foot not drawn, which screw_fits says
    beside the length it names); a spec of your own with no `screw` draws them bare, and screw_fits names the field."""

    process = "none"
    material = "steel"
    spec: PillowBlockSpec = pillow_block("KFL08")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = pillow_block(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        W = plain(s.width)
        self.body = Box(plain(s.length), W, plain(s.height))
        half = plain(s.hole_pitch) / 2
        self.holes = Holes(maker_holes(s.screw, s.hole_d), at=[xyz(x=-half, y=0 * mm), xyz(x=half, y=0 * mm)]
                           ).through(self.body.top)  # from the top, where the heads sit
        if s.style == "pillow":
            h = plain(s.axis_h)
            self.bore = Holes(plain(s.bore), at=[xyz(x=0 * mm, z=h)]).through(self.body.front)
            self.axis_frame = Datum.frame(at=(0 * mm, -W / 2, h), normal="+y")
        else:
            self.bore = Holes(plain(s.bore)).through(self.body.top)
            self.axis_frame = Datum.frame(normal="+z")
        self.port("base", self.body.bottom, hardware=s)
        self.port("axis", self.axis_frame)
        self.port("screws", self.holes, **screw_hardware(s.screw))

    def grip_note(self) -> str | None:
        """What `screw_fits` says beside a length it names: a KP's screws run its envelope's whole height,
        its foot not drawn (no source gives the foot's thickness), so the length is longer than its foot takes."""
        if self.spec.style != "pillow":
            return None
        return (f"its foot not drawn: the screw runs the block's {self.spec.height.value:g}mm height, longer than a "
                f"real {self.spec.name}'s foot ears take; read the foot's thickness off its drawing")
