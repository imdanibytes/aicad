"""A printed wall bracket: a base plate and an upright in an L, braced by a
triangular gusset in the middle. Two M4 screws hold the upright to the wall,
one either side of the gusset; the shelf is screwed down onto the base with
M3 screws into heat-set inserts.

It is a single file, with no project: the part says its own process. It
follows the fdm-enclosures guide (`aicad guide fdm-enclosures`): modelled in
its print orientation, base on the bed, so the gusset's slope faces up and
needs no support.

    uv run aicad build examples/wall_bracket.py
    uv run python examples/wall_bracket.py"""
from aicad import (
    M3_HEATSET, M4, Bolt, Datum, Extrude, Holes, Insert, Length, Part, Sketch, build, check, clearance, insert_hole,
    min_wall, mm,
)


class WallBracket(Part):
    process = "fdm"  # printed: the FDM lints (thin-wall, overhang, build volume) apply
    width: Length = 40 * mm
    depth: Length = 30 * mm
    height: Length = 50 * mm
    wall: Length = 4 * mm  # the upright
    floor: Length = 8 * mm  # the base: thick enough to keep the insert holes blind
    screw: Bolt = M4  # into the wall
    insert: Insert = M3_HEATSET  # for the shelf's screws

    def build(self):
        self.base = Extrude(Sketch.rect(self.width, self.depth), self.floor)
        # the upright stands on the base's end (n +z, u +x, v +y), at its back edge (+y)
        back = (0 * mm, (self.depth - self.wall) / 2)
        self.upright = Extrude(Sketch.rect(self.width, self.wall).on(self.base.end, offset=back), self.height)
        # The gusset is drawn on a plane square to x, 2mm off the middle, and extruded 4mm along +x, so it
        # is centred. In that frame u is +y and v is +z (`aicad help frames`): (u, v) is (y, z).
        self.gusset_plane = Datum.frame(at=(-2 * mm, 0 * mm, 0 * mm), normal="+x")
        corner = (self.depth / 2 - self.wall, self.floor)  # where the upright's front meets the base's top
        run, rise = (self.depth - self.wall) * 2 / 3, self.height * 2 / 3  # two thirds of each leg
        self.gusset = Extrude(Sketch.polygon(points=[
            corner, (corner[0], corner[1] + rise), (corner[0] - run, corner[1]),  # counterclockwise in (u, v)
        ]).on(self.gusset_plane), 4 * mm)
        spread = [(-self.width / 4, 0 * mm), (self.width / 4, 0 * mm)]  # either side of the gusset
        # the upright's front, side["-v"]: n -y, u +x, v +z, origin at its centre
        self.wall_screws = Holes(clearance(self.screw), at=spread).through(self.upright.side["-v"])
        self.inserts = Holes(*insert_hole(self.insert), at=[(u, -self.wall) for u, _ in spread]).through(
            self.base.end
        )
        self.port("wall_mount", self.upright.side["+v"])
        self.port("shelf", self.base.end, hardware=self.insert)

    def checks(self):
        yield min_wall()
        _, depth = insert_hole(self.insert)
        yield check("insert holes stay blind", depth < self.floor)
        # a screw's head (and the driver) needs room beside the 4mm gusset
        yield check("gusset clears the screws", self.width / 4 - self.screw.head_d / 2 > 2 * mm)


if __name__ == "__main__":
    print(build(WallBracket()))
