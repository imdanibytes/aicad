"""Bought-in parts aicad.parts does not carry (GT2 pulleys and belts, the SG90 servo and its horn, the controller
board, the pen, rubber feet, a socket-head screw). Each size is labelled with where it came from:

  memory   a typical vendor listing recalled from experience, not looked up this session (the build cannot fetch it)
  assumed  chosen here because the brief gives no number

Every one is `process = "none"`: bought, not printed."""
from aicad import Box, Cylinder, Datum, Extrude, Holes, Length, M2, M3, Part, Sketch, hole, mm, xyz
from aicad import deg

# GT2 geometry (memory: Gates/Misumi GT2 2mm pitch, 6mm belt, 20 teeth)
GT2_PITCH = 2 * mm
PULLEY_TEETH = 20
PULLEY_PD = PULLEY_TEETH * GT2_PITCH / 3.14159265   # 12.73mm pitch diameter, from the pitch and tooth count
BELT_T = 1.4 * mm        # memory: GT2 belt thickness 1.38mm
BELT_W = 6 * mm          # given by the brief's choice of a 6mm belt (assumed)


class RubberFoot(Part):
    """A self-adhesive rubber bumper, 16mm across and 5mm thick (assumed: no catalog entry; a common size)."""
    process = "none"
    material = "rubber"

    def build(self):
        self.body = Cylinder(8 * mm, 5 * mm)


class Gt2Pulley(Part):
    """A 20-tooth GT2 pulley for a 6mm belt, 5mm bore (memory, a typical vendor listing: 16mm long overall; hub
    16mm across and 8mm long, flanges 16mm across and 1mm thick, toothed section 12.2mm across and 6mm long).
    Local z = 0 is the hub's outer end; the belt's centre is `belt_z` along from it."""
    process = "none"
    material = "aluminium_6061"
    belt_z = 12 * mm

    def build(self):
        self.hub = Cylinder(8 * mm, 8 * mm)
        self.flange_a = Cylinder(8 * mm, 1 * mm).on(self.hub.top)
        self.teeth = Cylinder(6.1 * mm, 6 * mm).on(self.flange_a.top)
        self.flange_b = Cylinder(8 * mm, 1 * mm).on(self.teeth.top)
        self.bore = Holes(5.05 * mm).through(self.hub.bottom)


class BeltRun(Part):
    """One straight run of a GT2 belt: `length` long, 6mm wide (z), 1.4mm thick (y). The arcs round the pulleys are
    not modelled (a stuck point): the run stops 3mm short of each pulley's centre line."""
    process = "none"
    material = "rubber"
    length: Length = 100 * mm

    def build(self):
        self.strip = Box(self.length, BELT_T, BELT_W)


class Screw(Part):
    """A socket-head cap screw as a body (used only where its body matters): shank d, length under the head
    (ISO 4762: head 1.5 d across, d tall; assumed from the standard's proportions)."""
    process = "none"
    material = "steel"
    d: Length = 3 * mm
    length: Length = 20 * mm

    def build(self):
        self.shank = Cylinder(self.d / 2, self.length)
        self.head = Cylinder(self.d * 0.8, self.d).at(0 * mm, 0 * mm, -self.d)   # the head below z = 0


class Sg90(Part):
    """An SG90 micro servo (memory: Tower Pro SG90 datasheet figures, not looked up here). Local z = 0 the body's
    bottom, the output shaft up from z = 22.7mm at x = +5.5mm; body 22.2 x 11.8, the tab flange (32.2 x 11.8 x 2.5mm)
    with its underside at z = 16, two tab holes 27.5mm apart (assumed: the usual 2mm screws)."""
    process = "none"
    material = "abs"

    def build(self):
        self.body = Box(22.2 * mm, 11.8 * mm, 22.7 * mm)
        self.tabs = Box(32.2 * mm, 11.8 * mm, 2.5 * mm).at(0 * mm, 0 * mm, 16 * mm)
        self.shaft = Cylinder(2.4 * mm, 4.2 * mm).on(self.body.top, offset=(5.5 * mm, 0 * mm))
        self.tab_plane = Datum.frame(at=(0 * mm, 0 * mm, 18.5 * mm), normal="+z")
        self.tab_holes = Holes(hole.clearance(M2, "close"), at=[xyz(x=-13.75 * mm, y=0 * mm), xyz(x=13.75 * mm, y=0 * mm)]
                               ).through(self.tab_plane)
        self.port("tab_screws", self.tab_holes, hardware=M2)


class ServoHorn(Part):
    """A single-arm servo horn (assumed: a 12mm arm from the shaft, 4.2mm wide, 1.5mm thick, on a 7mm hub). Local z = 0
    the face that sits on the shaft's tip; the arm points +x."""
    process = "none"
    material = "abs"
    arm = 12 * mm

    def build(self):
        self.hub = Cylinder(3.5 * mm, 2 * mm)
        self.beam = Box(self.arm + 2.1 * mm, 4.2 * mm, 1.5 * mm).at((self.arm - 2.1 * mm) / 2 + 2.1 * mm - 2.1 * mm, 0 * mm, 0.5 * mm)


class Pen(Part):
    """A pen, 11mm across (inside the brief's 8 to 12mm) and 130mm long, its tip at local z = 0 (assumed)."""
    process = "none"
    material = "abs"
    d: Length = 11 * mm

    def build(self):
        self.body = Cylinder(self.d / 2, 130 * mm)


class ControllerBoard(Part):
    """The controller board: 60 x 55mm (given), 1.6mm FR4 (assumed), four M3 holes 3.5mm in from each corner (assumed:
    the brief gives no hole pattern), parts on top 14mm tall over a 40 x 30mm area (assumed)."""
    process = "none"
    material = "fr4"

    def build(self):
        self.board = Box(60 * mm, 55 * mm, 1.6 * mm)
        pts = [xyz(x=sx * 26.5 * mm, y=sy * 24 * mm) for sx in (-1, 1) for sy in (-1, 1)]
        self.mounting = Holes(hole.clearance(M3, "close"), at=pts).through(self.board.top)
        self.parts_on_top = Box(40 * mm, 30 * mm, 14 * mm).on(self.board.top, offset=(0 * mm, 0 * mm))
        self.port("mount", self.mounting, face=self.board.bottom, hardware=M3)
        self.port("underside", self.board.bottom, load="up")


class Spacer(Part):
    """A plain steel spacer tube, 6mm across, 3.2mm bore, `length` long (assumed: a common M3 spacer)."""
    process = "none"
    material = "steel"
    length: Length = 8 * mm

    def build(self):
        self.tube = Cylinder(3 * mm, self.length)
        self.bore = Holes(3.2 * mm).through(self.tube.top)
