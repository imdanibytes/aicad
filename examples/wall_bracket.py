"""A printed shelf bracket: a base plate and an upright in an L, braced by a
triangular gusset in the inside corner. Two M4 screws hold the upright to
the wall, one either side of the gusset; the shelf is screwed to the base
with M3 screws into heat-set inserts.

It is modelled, and printed, base down: the base on the bed, the upright
standing at its back edge, the gusset in the corner above the base, so the
gusset's slope faces up and needs no support. It is mounted the other way
up: the upright runs down the wall, the base sticks out at its top, and the
gusset is underneath, under the base. The shelf lies on the base's outer
face, the one printed on the bed (`base.start`, the `shelf` port), and the
inserts go in from that face, clear of the gusset.

The 11mm base is a deliberate departure from the guide's uniform-walls rule:
a small, stiff block that will not warp (the alternative is a thin base with
insert bosses). Printing base down puts the layer lines across the
base-to-upright joint, and the gusset carries that corner.

It is a single file, with no project: the part says its own process. It
follows the fdm-enclosures guide (`aicad guide fdm-enclosures`): insert
holes 1mm deeper than the insert over at least a wall of plastic, and a
0.5mm chamfer on the bed edge.

    uv run aicad build examples/wall_bracket.py
    uv run python examples/wall_bracket.py"""
from aicad import (
    M3_HEATSET, M4, Bolt, Chamfer, Datum, Extrude, Holes, Insert, Length, Part, Sketch, build, check, clearance,
    insert_hole, min_wall, mm,
)


class WallBracket(Part):
    process = "fdm"  # printed: the FDM lints (thin-wall, overhang, build volume) apply
    width: Length = 40 * mm
    depth: Length = 30 * mm
    height: Length = 50 * mm
    wall: Length = 4 * mm  # the upright
    floor: Length = 11 * mm  # the base: the insert holes stay blind over a wall of plastic
    rib: Length = 4 * mm  # the gusset's thickness, no more than the wall it stiffens
    screw: Bolt = M4  # into the wall
    insert: Insert = M3_HEATSET  # for the shelf's screws

    def build(self):
        self.base = Extrude(Sketch.rect(self.width, self.depth), self.floor)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.base.start)  # against the first layer's flare
        # the upright stands on the base's end (n +z, u +x, v +y), at its back edge (+y)
        back = (0 * mm, (self.depth - self.wall) / 2)
        self.upright = Extrude(Sketch.rect(self.width, self.wall).on(self.base.end, offset=back), self.height)
        # The gusset is drawn on a plane square to x, half a rib off the middle, and extruded one rib along +x,
        # so it is centred. In that frame u is +y and v is +z (`aicad help frames`): (u, v) is (y, z).
        self.gusset_plane = Datum.frame(at=(-self.rib / 2, 0 * mm, 0 * mm), normal="+x")
        corner = (self.depth / 2 - self.wall, self.floor)  # where the upright's front meets the base's top
        run, rise = (self.depth - self.wall) * 2 / 3, self.height * 2 / 3  # two thirds of each leg
        self.gusset = Extrude(Sketch.polygon(points=[
            corner, (corner[0], corner[1] + rise), (corner[0] - run, corner[1]),  # counterclockwise in (u, v)
        ]).on(self.gusset_plane), self.rib)
        spread = [(-self.width / 4, 0 * mm), (self.width / 4, 0 * mm)]  # either side of the gusset
        # the upright's front, side["-v"]: n -y, u +x, v +z, origin at its centre
        self.wall_screws = Holes(clearance(self.screw), at=spread).through(self.upright.side["-v"])
        # the inserts go up into the base from its bed face, base.start (n -z, u -x, v +y), 1mm deeper than
        # the insert to take the plastic it displaces. Each hole's roof prints as a 4mm bridge.
        self.allow("potential-overhang", reason="each insert hole's roof prints as a short bridge")
        d, length = insert_hole(self.insert)
        self.inserts = Holes(d, length + 1 * mm, at=[(u, -self.wall) for u, _ in spread]).through(self.base.start)
        self.port("wall_mount", self.upright.side["+v"])
        self.port("shelf", self.base.start, hardware=self.insert)  # the shelf lies here, the gusset under it

    def checks(self):
        yield min_wall()
        _, length = insert_hole(self.insert)
        yield check("insert holes stay blind over a wall-thick floor", self.floor - (length + 1 * mm) >= self.wall)
        # a screw's head (and the driver) needs room beside the gusset
        yield check("gusset clears the screws", self.width / 4 - self.screw.head_d / 2 > self.rib / 2)


if __name__ == "__main__":
    print(build(WallBracket()))
