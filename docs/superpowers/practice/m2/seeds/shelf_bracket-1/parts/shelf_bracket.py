"""An SLS nylon (PA12) shelf bracket: an L of a wall leg and a shelf leg, a
diagonal gusset in the inner corner, and two slotted screw holes in the wall
leg. Modelled as mounted: the wall leg stands at the back, the shelf leg
sticks out at its foot... the gusset rises from the shelf leg to the wall
leg, so a shelf load goes down the gusset into the wall."""
from aicad import Datum, Extrude, Length, Part, Sketch, build, check, deg, min_wall, mm


class ShelfBracket(Part):
    width: Length = 30 * mm  # across the wall (x)
    depth: Length = 100 * mm  # the shelf leg's reach from the wall (y)
    height: Length = 100 * mm  # the wall leg's height (z)
    wall: Length = 5 * mm  # both legs
    rib: Length = 5 * mm  # the gusset's thickness
    slot_w: Length = 5.5 * mm  # for M5 screws
    slot_l: Length = 14 * mm
    slot_spread: Length = 20 * mm  # between the slots' centres, across the leg
    slot_z: Length = 70 * mm  # the slots' centre height above the shelf leg's underside

    def build(self):
        # the shelf leg lies on z=0 (its start); the wall leg stands on its back edge
        self.shelf = Extrude(Sketch.rect(self.width, self.depth), self.wall)
        back = (0 * mm, (self.depth - self.wall) / 2)
        self.upright = Extrude(Sketch.rect(self.width, self.wall).on(self.shelf.end, offset=back), self.height - self.wall)
        # the gusset: a right triangle in a plane square to x, centred on the width
        self.gusset_plane = Datum.frame(at=(-self.rib / 2, 0 * mm, 0 * mm), normal="+x")
        corner = (self.depth / 2 - self.wall, self.wall)  # (y, z): the leg's front meets the shelf's top
        run, rise = (self.depth - self.wall) * 0.8, (self.height - self.wall) * 0.8
        self.gusset = Extrude(Sketch.polygon(points=[
            corner, (corner[0], corner[1] + rise), (corner[0] - run, corner[1]),
        ]).on(self.gusset_plane), self.rib)
        # slotted holes through the wall leg, vertical slots, front face: u +x, v +z
        # the front face of the wall leg: u +x, v +z, origin at its centre (height/2)
        v = self.slot_z - (self.height + self.wall) / 2  # the leg spans z = wall .. height
        for i, u in enumerate((-self.slot_spread / 2, self.slot_spread / 2)):
            slot = Sketch.slot(self.slot_l, self.slot_w)
            setattr(self, f"slot{i}", Extrude(
                slot.on(self.upright.side["-v"], offset=(u, v), turn=90 * deg), self.wall, cut=True))

    def checks(self):
        yield min_wall()
        yield check("slots clear the gusset", self.slot_spread / 2 - self.slot_w / 2 > self.rib / 2)
        yield check("slots stay on the wall leg", self.slot_z + self.slot_l / 2 < self.height)
        yield check("slots clear the shelf leg", self.slot_z - self.slot_l / 2 > self.wall + 5 * mm)


if __name__ == "__main__":
    print(build(ShelfBracket()))
