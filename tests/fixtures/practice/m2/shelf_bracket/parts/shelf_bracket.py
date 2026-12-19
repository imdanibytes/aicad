"""A shelf bracket: an L of two legs braced by a diagonal gusset, SLS nylon.

The wall leg stands at the back edge of the shelf leg. Two vertical slotted
holes in the wall leg (M4 screws), one either side of the gusset, let the
bracket be levelled on the wall. The shelf's load goes down the shelf leg
into the gusset, which carries it into the wall leg along its diagonal.
Sintered, so there is no printing direction to design for, but all the legs
and the gusset keep the same 5mm wall for even shrinkage."""
from aicad import M4, Bolt, Datum, Extrude, Length, Part, Pose, Sketch, build, check, clearance, deg, min_wall, mm


class ShelfBracket(Part):
    width: Length = 40 * mm  # along the wall
    depth: Length = 100 * mm  # shelf leg, wall to its free end
    height: Length = 80 * mm  # wall leg, overall, from the shelf leg's underside
    wall: Length = 5 * mm
    rib: Length = 5 * mm  # the gusset
    screw: Bolt = M4
    slot_length: Length = 14 * mm  # overall, vertical play of 14 - slot width

    def build(self):
        self.shelf = Extrude(Sketch.rect(self.width, self.depth), self.wall)
        back = (0 * mm, (self.depth - self.wall) / 2)
        self.upright = Extrude(Sketch.rect(self.width, self.wall).on(self.shelf.end, offset=back),
                               self.height - self.wall)
        # the gusset is drawn on a plane square to x, centred on the width: u is +y, v is +z
        self.gusset_plane = Datum.frame(at=(-self.rib / 2, 0 * mm, 0 * mm), normal="+x")
        corner = (self.depth / 2 - self.wall, self.wall)
        run, rise = (self.depth - self.wall) * 0.8, (self.height - self.wall) * 0.8
        self.gusset = Extrude(Sketch.polygon(points=[
            corner, (corner[0], corner[1] + rise), (corner[0] - run, corner[1]),
        ]).on(self.gusset_plane), self.rib)
        # two vertical slots through the wall leg, either side of the gusset; the upright's front
        # (side["-v"]) has n -y, u +x, v +z, its origin at the middle of the face
        slot_w = clearance(self.screw)
        dx = self.width / 4
        slot = Sketch.slot(self.slot_length, slot_w).on(self.upright.side["-v"], turn=90 * deg)
        self.wall_slots = Extrude(slot.at_each([Pose(-dx, 0 * mm), Pose(dx, 0 * mm)]), self.wall + 2 * mm, cut=True)
        self.port("wall_face", self.upright.side["+v"])
        self.port("seat", self.shelf.end)

    def checks(self):
        yield min_wall()
        yield check("gusset no thicker than the leg it stiffens", self.rib <= self.wall)
        yield check("slots clear the gusset", self.width / 4 - clearance(self.screw) / 2 > self.rib / 2)
        yield check("slot stays inside the leg's height", self.slot_length < self.height - self.wall - 10 * mm)


if __name__ == "__main__":
    print(build(ShelfBracket()))
