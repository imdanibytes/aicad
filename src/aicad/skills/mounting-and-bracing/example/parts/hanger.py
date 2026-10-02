"""A printed headphone hanger, screwed to a wall.

Intake:
- purpose: hang one pair of over-ear headphones by the headband (given);
- what it carries: the headphones' weight, about 0.4kg, pressing down on the
  arm where the band rests (assumed; any pair up to about 1kg is fine);
- plain or fancy: plain, a printed part (given);
- constraints: PETG on a 0.4mm printer, two 4mm screws into wall plugs (given);
  a band up to about 45mm wide (assumed).

Options considered:
1. an L with a gusset web below the arm, printed on its side (chosen);
2. a hook bent from one strip, printed flat: less plastic, but its bend is
   loaded across the layer lines when printed flat, and it has no brace.

It is the mounting convention: a plate screwed flat to the wall, an arm whose
flat top face carries the load (the `rest` port, `load="down"`), and the
brace below the arm, meeting it more than halfway out. It is modelled as it
hangs (z up, x out of the wall) and printed on its side (`[fdm]
print_direction` in project.toml), so the arm's bending runs along the layers.
A lip at the tip keeps the band on. The arm is not sized to a shelf (the
2/3-to-3/4 rule is for shelves): it is as long as the band is wide, plus the lip."""
from aicad import (M4, Assembly, Bolt, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, joint, min_wall,
                   mm, no_interference)


class Hanger(Part):
    width: Length = 24 * mm  # across, along y: the height it prints
    plate: Length = 5 * mm  # the wall plate's thickness, along x
    height: Length = 80 * mm  # the wall plate, up the wall
    under: Length = 50 * mm  # the arm's underside above the plate's foot
    thick: Length = 8 * mm  # the arm
    reach: Length = 55 * mm  # the wall to the lip's outer face
    lip: Length = 5 * mm  # the lip's thickness
    lip_rise: Length = 12 * mm  # how far the lip stands above the rest
    run: Length = 30 * mm  # the brace along the arm, from the plate
    drop: Length = 35 * mm  # the brace down the plate, from the arm
    corner: Length = 3 * mm  # the inside corners' fillets (typical: 2mm or more)
    screw: Bolt = M4

    def build(self):
        top = self.under + self.thick
        # drawn on a plane square to y (n -y, u +x, v +z: `aicad help frames`) through the middle of the width,
        # moved half the width to +y, so the extrude along -y is centred
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((self.plate, 0 * mm), key="foot")
            .line_to((self.plate, self.under), key="front_low").fillet(self.corner)
            .line_to((self.reach, self.under), key="under")
            .line_to((self.reach, top + self.lip_rise), key="tip")
            .line_to((self.reach - self.lip, top + self.lip_rise), key="lip_top")
            .line_to((self.reach - self.lip, top), key="lip_inside").fillet(self.corner)
            .line_to((self.plate, top), key="rest").fillet(self.corner)
            .line_to((self.plate, self.height), key="front_high")
            .line_to((0 * mm, self.height), key="head")
            .close(key="back")
            .on(self.side_plane),
            self.width)
        # the brace: a solid web in the corner below the arm, the full width
        self.brace = Extrude(Sketch.polygon(points=[
            (self.plate, self.under), (self.plate, self.under - self.drop), (self.plate + self.run, self.under)])
            .on(self.side_plane), self.width)
        # the plate's back, side[back]: n -x, u -y, v +z, at its centre; one screw above the arm, one below the brace
        mid = self.height / 2
        at = [(0 * mm, self.top_screw() - mid), (0 * mm, 8 * mm - mid)]
        self.screws = Holes(clearance(self.screw), at=at).through(self.profile.side["back"])
        self.port("rest", self.profile.side["rest"], load="down")  # the band presses down on the arm's flat top
        self.port("wall", self.profile.side["back"], load="up")  # the wall holds it up, through the screws
        self.port("fixings", self.screws, hardware=self.screw)

    def top_screw(self):
        """The top screw's height: just above the arm, its head clear of the rest's fillet."""
        return self.under + self.thick + self.corner + self.screw.head_d / 2 + 1 * mm

    def checks(self):
        yield min_wall()
        yield check("the brace meets the arm at half its length or more from the wall (typical)",
                    self.plate + self.run >= self.reach / 2)
        yield check("the top screw is within 15mm of the arm's top (typical)",
                    self.top_screw() - (self.under + self.thick) <= 15 * mm)
        yield check("the bottom screw's head clears the brace",
                    8 * mm + self.screw.head_d / 2 < self.under - self.drop)
        yield check("the rest takes a 45mm band", self.reach - self.lip - self.plate >= 45 * mm)


class Headphones(Part):
    """The headband where it rests, as a block: what the hanger carries."""

    process = "none"  # bought in
    material = "pla"  # a stand-in for its mass
    band: Length = 36 * mm

    def build(self):
        self.block = Extrude(Sketch.rect(self.band, 30 * mm), 6 * mm)
        self.port("underside", self.block.start)


class Mounted(Assembly):
    """The hanger with the band resting on it, to check that it fits and clears."""

    def build(self):
        self.hanger = Hanger()
        self.band = Headphones()
        joint(self.hanger.rest, self.band.underside)

    def checks(self):
        yield no_interference(self.band, self.hanger)


__main_part__ = Mounted
