"""A printed flange block that holds a 608 bearing (8mm bore, 22mm outside,
7mm wide) on a panel, its shaft square to the panel.

Every hole is sized from the part that goes in it:
- the seat is drawn in the boss's turned section with its shoulder, so it
  takes `fit(BEARING_608, "press")`, the old helper with an explicit
  allowance: the 608's 22mm plus the project's `[fits] press` (-0.1mm,
  stated in project.toml), so 21.9mm, as deep as the bearing is wide. The
  interference is modelled, so the assembly declares it:
  `no_interference(..., allow=)`. A plain printed seat (no shoulder in the
  section) is `Holes(hole.bore(BEARING_608, fit="press"), depth=...)`:
  22.1mm, never under the ring, and no `allow` (`aicad help holes`);
- behind the seat a 16mm shoulder: smaller than the outer ring (it stops the
  bearing) and larger than the inner ring (about 12mm across), so the
  turning inner ring clears it;
- two removal notches through the shoulder, where it covers the outer ring:
  a drift through them pushes the bearing out by its outer ring (pushed by
  the inner ring, its balls would take the force);
- the seat's inside corner is left sharp (`seat_round` 0mm): a round there
  larger than the bearing's 0.3mm edge chamfer would hold it off the
  shoulder;
- the two M4 holes are `clearance(M4)`.

The interference is also stated in a `check()`, against the typical
range for PETG. The block prints seat up, so the seat and the shoulder are
round holes standing on the bed, with no overhang."""
from aicad import (BEARING_608, M4, Assembly, Bearing, Bolt, Cylinder, Datum, Extrude, Holes, Length, Part, Revolve,
                   Sketch, check, clearance, fit, joint, min_wall, mm, mm3, no_interference)


class Block(Part):
    plate: Length = 56 * mm  # the flange, along x
    plate_w: Length = 30 * mm
    plate_t: Length = 4 * mm
    boss_d: Length = 32 * mm
    boss_h: Length = 12 * mm  # the seat (7mm) over a 5mm floor: the shoulder
    shoulder_d: Length = 16 * mm
    bolts: Length = 44 * mm  # hole centre to hole centre
    seat_round: Length = 0 * mm  # the seat's inside corner round: 0mm leaves it sharp
    notch: Length = 2.5 * mm  # each removal notch's width
    bearing: Bearing = BEARING_608
    bolt: Bolt = M4

    def build(self):
        self.flange = Extrude(Sketch.rect(self.plate, self.plate_w), self.plate_t)
        # the boss, the seat and the shoulder in one turned half-section (u: the radius, v: up), so the seat's
        # floor is a face of the boss itself: `aicad help features`, Revolve
        self.axis = Datum.axial("+z")
        seat, floor = fit(self.bearing, "press") / 2, self.boss_h - self.bearing.width
        section = (Sketch.path(start=(self.shoulder_d / 2, 0 * mm))
                   .line_to((self.boss_d / 2, 0 * mm), key="foot")
                   .line_to((self.boss_d / 2, self.boss_h), key="outside")
                   .line_to((seat, self.boss_h), key="top")
                   .line_to((seat, floor), key="seat_wall"))
        if self.seat_round > 0 * mm:
            section = section.fillet(self.seat_round)  # the seat's inside corner
        section = section.line_to((self.shoulder_d / 2, floor), key="seat_floor").close(key="shoulder")
        self.boss = Revolve(section.on(self.axis), axis="v")
        # the shoulder's bore on through the flange: a cut exactly the flange's thickness, meeting the boss's own bore
        self.bore = Extrude(Sketch.circle(self.shoulder_d / 2).on(self.flange.start), self.plate_t, cut=True)
        # two removal notches through the shoulder, from the shoulder's bore out to 0.5mm inside the seat's wall
        # (and its round), so a drift reaches the outer ring and the seat's floor stays one ring
        out = seat - self.seat_round - 0.5 * mm
        self.notches = Extrude(Sketch.rect(out - self.shoulder_d / 2 + 1 * mm, self.notch).on(self.flange.start)
                               .at_each([(-(out + self.shoulder_d / 2 - 1 * mm) / 2, 0 * mm),
                                         ((out + self.shoulder_d / 2 - 1 * mm) / 2, 0 * mm)]), None, cut=True)
        self.mounting = Holes(clearance(self.bolt), at=[(-self.bolts / 2, 0 * mm), (self.bolts / 2, 0 * mm)]).through(
            self.flange.start)  # drilled from the underside, the face that sits on the panel
        # the bearing sits on the shoulder; the shaft's weight and the push of fitting it press down on it
        self.port("seat", self.boss.side["seat_floor"], hardware=self.bearing, load="down")
        self.port("mount", self.mounting, hardware=self.bolt)

    def checks(self):
        yield min_wall()
        press = self.bearing.od - fit(self.bearing, "press")
        yield check("press fit: the seat is 0.05 to 0.15mm under the bearing's OD (typical for PETG)",
                    0.05 * mm <= press <= 0.15 * mm)
        yield check("the shoulder stops the outer ring and clears the inner ring (608: about 12.1mm)",
                    12.1 * mm < self.shoulder_d < self.bearing.od - 2 * mm)
        yield check("the seat's corner round is under the 608's 0.3mm chamfer (typical: see its datasheet)",
                    self.seat_round < 0.3 * mm)
        notch_out = fit(self.bearing, "press") / 2 - self.seat_round - 0.5 * mm
        yield check("the removal notches reach past the shoulder onto the outer ring (608: from about 9.5mm out), "
                    "inside the seat", self.shoulder_d / 2 < 9.5 * mm < notch_out)
        yield check("a floor of 3mm or more under the seat holds the shoulder",
                    self.boss_h - self.bearing.width >= 3 * mm)
        yield check("the boss wall round the seat is at least 2mm", (self.boss_d - self.bearing.od) / 2 >= 2 * mm)


class Bearing608(Part):
    """The bearing, bought in: a ring as wide as it is, for its place and mass."""

    process = "none"
    material = "steel"
    bearing: Bearing = BEARING_608

    def build(self):
        self.ring = Cylinder(self.bearing.od / 2, self.bearing.width)
        self.bore = Holes(self.bearing.bore).through(self.ring.top)
        self.port("face", self.ring.bottom)


class Mounted(Assembly):
    """The block with its bearing pressed in. The bearing overlaps the seat by
    the press fit's 0.05mm a side, on purpose (a seat drawn at an explicit
    `[fits] press`), so the overlap is declared: about 24mm³ (the 0.05mm ring
    over the 7mm-wide bearing), allowed up to 30mm³."""

    def build(self):
        self.block = Block()
        self.bearing = Bearing608()
        joint(self.block.seat, self.bearing.face)

    def checks(self):
        yield no_interference(self.block, self.bearing, allow=30 * mm3)


__main_part__ = Mounted
