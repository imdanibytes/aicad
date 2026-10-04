"""Option 2 for the spool holder, modelled so `aicad compare` can set it beside the chosen design: one printed part,
a wall plate and a fixed peg the spool's bore slides over, with a lip at its tip. Nothing in it turns: the spool
drags round the printed peg, which is the wear the user asked not to print. It stays in parts/ so it keeps building
(see spool_holder.py for the design chosen and why).

Printed standing on its plate (the plate's front face on the bed, the peg up the print): the peg is modelled up
+z, the print direction; in use it points out of the wall. A spool's weight bends the peg's root across the layers
when it stands like this, which is the second reason against it: lying down it would need a plate on its edge."""
from aicad import Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Revolve, Sketch, check, clearance, mm, min_wall

WOOD4 = Bolt(name="WOOD4", d=4 * mm, head_d=8 * mm, head_h=2.4 * mm, nut_af=7 * mm, nut_h=3.2 * mm,
             clearances={"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})


class PegHolder(Part):
    width: Length = 80 * mm
    height: Length = 100 * mm
    thick: Length = 10 * mm
    peg_r: Length = 25 * mm  # 50mm across, in a 53mm bore
    peg_len: Length = 77 * mm  # the plate's face to the lip's underside: 70mm of spool and 7mm to spare
    lip_r: Length = 34 * mm
    lip_t: Length = 3 * mm
    screw_x: Length = 28 * mm
    screw_y: Length = 40 * mm
    screw: Bolt = WOOD4

    def build(self):
        self.plate = Extrude(Sketch.rect(self.width, self.height), self.thick)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.start)
        # the peg and its lip in one turned half-section, on the plate's back (up the print); the lip's underside is a
        # 45deg cone, so it prints without support
        cone = self.lip_r - self.peg_r
        section = (Sketch.path(start=(0 * mm, self.thick))
                   .line_to((self.peg_r, self.thick), key="root")
                   .line_to((self.peg_r, self.thick + self.peg_len), key="peg")
                   .line_to((self.lip_r, self.thick + self.peg_len + cone), key="cone")
                   .line_to((self.lip_r, self.thick + self.peg_len + cone + self.lip_t), key="lip")
                   .line_to((0 * mm, self.thick + self.peg_len + cone + self.lip_t), key="tip")
                   .close(key="axis"))
        self.axis = Datum.axial("+z")
        self.pegbody = Revolve(section.on(self.axis), axis="v")
        at = [(sx * self.screw_x, sy * self.screw_y) for sx in (-1, 1) for sy in (-1, 1)]
        self.screws = Holes(clearance(self.screw), at=at).through(self.plate.end)
        self.sink = Chamfer(1.5 * mm, edges_between=(self.plate.end, self.screws.wall))
        self.port("wall", self.plate.start, load="+y")  # the face on the bed is the wall face; the wall holds it up
        self.port("rest", self.pegbody.side["peg"], load="-y")  # the spool's bore hangs on the peg's top
        self.port("fixings", self.screws, hardware=self.screw)

    def checks(self):
        yield min_wall()
        yield check("the peg's 50mm is under the spool's 53mm bore (given)", 2 * self.peg_r < 53 * mm)
