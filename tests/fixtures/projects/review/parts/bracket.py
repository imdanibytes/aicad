"""A fixture for aicad review: an L bracket printed on its base, with a gusset standing on the base's top
face, which is the shelf's port, so the port is obstructed (port-obstructed). Its min_wall() passes."""
from aicad import Datum, Extrude, Length, Part, Sketch, min_wall, mm


class Bracket(Part):
    width: Length = 30 * mm
    depth: Length = 60 * mm
    height: Length = 60 * mm
    wall: Length = 5 * mm
    rib: Length = 5 * mm

    def build(self):
        self.base = Extrude(Sketch.rect(self.width, self.depth), self.wall)
        back = (0 * mm, (self.depth - self.wall) / 2)
        self.upright = Extrude(Sketch.rect(self.width, self.wall).on(self.base.end, offset=back), self.height)
        self.gusset_plane = Datum.frame(at=(-self.rib / 2, 0 * mm, 0 * mm), normal="+x")
        corner = (self.depth / 2 - self.wall, self.wall)  # (y, z)
        run, rise = (self.depth - self.wall) * 0.8, self.height * 0.8
        self.gusset = Extrude(Sketch.polygon(points=[
            corner, (corner[0], corner[1] + rise), (corner[0] - run, corner[1]),
        ]).on(self.gusset_plane), self.rib)
        self.port("shelf", self.base.end)

    def checks(self):
        yield min_wall()
