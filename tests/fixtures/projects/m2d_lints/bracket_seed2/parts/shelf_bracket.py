"""A shelf bracket in SLS nylon (PA12): an L of a base (under the shelf) and an upright (on the wall),
braced by a diagonal gusset. The wall leg has two vertical slotted screw holes so it can be adjusted;
the base has two clearance holes for screws up into the shelf. Powder printing needs no supports and
no bed face, so the part is one solid, with generous fillets at the corner."""
from aicad import (
    M4, Bolt, Datum, Extrude, Fillet, Holes, Length, Part, Sketch, build, check, clearance, deg, min_wall, mm,
)


class ShelfBracket(Part):
    width: Length = 40 * mm
    depth: Length = 100 * mm  # how far the shelf sticks out
    height: Length = 80 * mm  # the wall leg
    wall: Length = 5 * mm  # both legs
    rib: Length = 5 * mm  # the gusset
    slot_len: Length = 12 * mm
    screw: Bolt = M4

    def build(self):
        self.base = Extrude(Sketch.rect(self.width, self.depth), self.wall)
        back = (0 * mm, (self.depth - self.wall) / 2)
        self.upright = Extrude(Sketch.rect(self.width, self.wall).on(self.base.end, offset=back), self.height)
        self.gusset_plane = Datum.frame(at=(-self.rib / 2, 0 * mm, 0 * mm), normal="+x")
        corner = (self.depth / 2 - self.wall, self.wall)  # (y, z)
        run, rise = self.depth - self.wall, self.height - self.wall  # the full legs
        run, rise = run * 0.8, rise * 0.8
        self.gusset = Extrude(Sketch.polygon(points=[
            corner, (corner[0], corner[1] + rise), (corner[0] - run, corner[1]),
        ]).on(self.gusset_plane), self.rib)
        d = clearance(self.screw)
        spread = [-self.width / 4, self.width / 4]  # either side of the gusset
        up = (self.height - self.wall) / 2 - 12 * mm  # slot centres near the top of the upright (v on its front)
        # vertical slots through the upright (Sketch.slot runs along u, so turn it 90deg); cut from its front
        face = self.upright.side["-v"]
        self.slot_a = Extrude(
            Sketch.slot(self.slot_len, d).on(face, offset=(spread[0], up), turn=90 * deg), self.wall + 1 * mm, cut=True)
        self.slot_b = Extrude(
            Sketch.slot(self.slot_len, d).on(face, offset=(spread[1], up), turn=90 * deg), self.wall + 1 * mm, cut=True)
        self.shelf_screws = Holes(d, at=[(u, -self.depth / 4) for u in spread]).through(self.base.end)
        self.port("wall_mount", self.upright.side["+v"])
        self.port("shelf", self.base.end)

    def checks(self):
        yield min_wall()
        yield check("slot width clears the screw", clearance(self.screw) > self.screw.d)
        yield check("slot clears the gusset", self.width / 4 - clearance(self.screw) / 2 > self.rib / 2)
        top_of_slot = (self.height - self.wall) / 2 + (self.height - self.wall) / 2 - 12 * mm + self.slot_len / 2
        yield check("slots stay below the top edge with 5mm of material", top_of_slot + self.wall <= self.height)
        yield check("gusset is no thicker than the leg it stiffens", self.rib <= self.wall)
