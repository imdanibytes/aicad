"""Ball bearings and housed bearings (D1 spec §1): `BallBearing` (NSK's miniature bearings, open or flanged) and
`PillowBlock` (vendor-typical KFL08 and KP08). Pure Python."""
from aicad.catalog import M5
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import Quantity, mm
from aicad.core.xyz import xyz
from aicad.parts.data import BallBearingSpec, PillowBlockSpec, ball_bearing, pillow_block


def _plain(q: Quantity) -> Quantity:
    return Quantity(q.value, q.dim)


class BallBearing(Part):
    """A deep-groove ball bearing (`BallBearing("608")`, `BallBearing("F688")`), its axis along z, z 0 to its width
    (a flanged one's flange at the bottom, z 0 to flange_w), its bore through. Ports `bottom` (n −z, the flange's
    underside on a flanged one: `hardware` the spec), `top` (n +z)."""

    process = "none"
    material = "steel"
    spec: BallBearingSpec = ball_bearing("608")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = ball_bearing(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.body = Cylinder(_plain(s.od) / 2, _plain(s.width))
        if s.flange_d is not None:
            self.flange = Cylinder(_plain(s.flange_d) / 2, _plain(s.flange_w))
        self.bore = Holes(_plain(s.bore)).through(self.body.top)
        self.port("bottom", self.flange.bottom if s.flange_d is not None else self.body.bottom, hardware=s)
        self.port("top", self.body.top)


class PillowBlock(Part):
    """A housed bearing (`PillowBlock("KFL08")`), its base on z = 0. A flange block (KFL): a `length` (x) x `width`
    (y) plate `height` thick, its bore along +z through, two holes ±hole_pitch/2 on x; `axis` a frame on the bore's
    axis at the base, n +z. A pillow block (KP): `length` (x) x `width` (y, along the shaft) x `height`, its bore along
    +y at z = axis_h, two holes ±hole_pitch/2 on x through its foot; `axis` a frame on the axis at its front face,
    n +y. Ports `base` (n −z), `axis`, `screws` (the two holes: M5)."""

    process = "none"
    material = "steel"
    spec: PillowBlockSpec = pillow_block("KFL08")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = pillow_block(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        W = _plain(s.width)
        self.body = Box(_plain(s.length), W, _plain(s.height))
        half = _plain(s.hole_pitch) / 2
        self.holes = Holes(_plain(s.hole_d), at=[xyz(x=-half, y=0 * mm), xyz(x=half, y=0 * mm)]).through(
            self.body.bottom)
        if s.style == "pillow":
            h = _plain(s.axis_h)
            self.bore = Holes(_plain(s.bore), at=[xyz(x=0 * mm, z=h)]).through(self.body.front)
            self.axis_frame = Datum.frame(at=(0 * mm, -W / 2, h), normal="+y")
        else:
            self.bore = Holes(_plain(s.bore)).through(self.body.top)
            self.axis_frame = Datum.frame(normal="+z")
        self.port("base", self.body.bottom, hardware=s)
        self.port("axis", self.axis_frame)
        self.port("screws", self.holes, hardware=M5)
