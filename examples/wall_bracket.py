"""A printed shelf bracket for a 120mm-deep shelf: a wall leg screwed to the
wall, an arm the shelf rests on, and a gusset web in the corner below the
arm. Two M4 screws hold the leg to the wall, the top one just under the
arm; the shelf is screwed down to the arm from below, through two holes.

It is modelled as it prints: lying on its side, the bracket's L in the x-y
plane and its width along z, one side face on the bed. In use the leg runs
up the wall (+y is up) and the arm sticks out along +x under the shelf.
Lying on its side, the bending load on the arm runs along the layers; stood
upright, the inside corner would be loaded across the layer lines and snap
there (the research's printed-bracket convention). The gusset web is on the
bed face, off the bracket's centre, on purpose: lying on its side, a web
centred across the width would begin in mid-air at its lower face, a
bridge between leg and arm that needs support; on the bed it prints from
the first layer. The screws sit beside it, in the rest of the width.

The shelf port is the arm's flat top face, and its load says the shelf
presses down on it: in the bracket's own axes, down in use is -y. The
mounting-and-bracing skill (`aicad skill mounting-and-bracing`) has the
rules this follows; its checks are below.

It is a single file, with no project: the part says its own process.

    uv run aicad build examples/wall_bracket.py
    uv run python examples/wall_bracket.py"""
from aicad import M4, Bolt, Extrude, Holes, Length, Part, Sketch, build, check, clearance, min_wall, mm


class WallBracket(Part):
    process = "fdm"  # printed: the FDM lints (thin-wall, overhang, build volume, load across layers) apply
    material = "petg"  # PLA creeps under a load it carries for months; PETG or better (typical)
    shelf_depth: Length = 120 * mm
    arm: Length = 90 * mm  # wall to the arm's tip: 3/4 of the shelf's depth (typical: 2/3 to 3/4)
    height: Length = 70 * mm  # the wall leg, up the wall
    width: Length = 30 * mm  # across the bracket: along z, the height it prints
    leg: Length = 5 * mm  # the wall leg's thickness
    thick: Length = 6 * mm  # the arm's thickness
    rib: Length = 6 * mm  # the gusset web, on the bed face
    run: Length = 60 * mm  # the gusset along the arm, from the wall
    rise: Length = 50 * mm  # the gusset down the leg, from the arm
    corner: Length = 3 * mm  # the inside corner's fillet (typical: 2mm or more)
    screw: Bolt = M4  # into the wall, and up into the shelf (a 4mm wood screw fits an M4 clearance hole)

    def build(self):
        under = self.height - self.thick  # the arm's underside
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((self.leg, 0 * mm), key="foot")
            .line_to((self.leg, under), key="inside").fillet(self.corner)
            .line_to((self.arm, under), key="under")
            .line_to((self.arm, self.height), key="tip")
            .line_to((0 * mm, self.height), key="top")
            .close(key="back"),
            self.width)
        # the gusset: a triangle in the corner below the arm, counterclockwise in (x, y), on the bed face
        self.gusset = Extrude(Sketch.polygon(points=[
            (self.leg, under), (self.leg, under - self.rise), (self.leg + self.run, under)]), self.rib)
        # the leg's back, side[back]: n -x, u -y, v +z, origin at its centre; the screws beside the gusset
        beside = (self.rib + self.width) / 2 - self.width / 2
        self.wall_screws = Holes(clearance(self.screw), at=[
            (self.height / 2 - self.top_screw(), beside), (self.height / 2 - 10 * mm, beside)]).through(
            self.profile.side["back"])
        # the arm's top, side[top]: n +y, u -x, v +z; the shelf's screws come up through it from below
        self.shelf_screws = Holes(clearance(self.screw), at=[
            (self.arm / 2 - x, beside) for x in (self.leg + self.run / 2, self.arm - 15 * mm)]).through(
            self.profile.side["top"])
        self.port("shelf", self.profile.side["top"], load="-y")  # the shelf presses down: -y in use
        self.port("wall", self.profile.side["back"], load="+y")  # the wall holds it up, through the screws
        self.port("fixings", self.wall_screws, hardware=self.screw)

    def top_screw(self):
        """The top wall screw's height: its head (and the driver) clear of the arm's underside."""
        return self.height - self.thick - self.screw.head_d / 2 - 4.5 * mm

    def checks(self):
        yield min_wall()
        yield check("the arm is 2/3 to 3/4 of the shelf's depth (typical)",
                    2 / 3 * self.shelf_depth <= self.arm <= 3 / 4 * self.shelf_depth)
        yield check("the brace meets the arm at half its length or more from the wall (typical)",
                    self.leg + self.run >= self.arm / 2)
        yield check("the top wall screw is within 15mm of the arm's top (typical)",
                    self.height - self.top_screw() <= 15 * mm)
        yield check("the screw heads clear the gusset web",
                    (self.rib + self.width) / 2 - self.screw.head_d / 2 > self.rib)


if __name__ == "__main__":
    print(build(WallBracket()))
