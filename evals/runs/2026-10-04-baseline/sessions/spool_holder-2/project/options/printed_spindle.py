"""Option 1 of the spool holder, kept out of parts/ for `aicad compare`: the
same wall plate with a printed spindle, a fixed round arm the spool's hole
slides over. One printed part, no bearings: the simplest holder, and the one
the user ruled out ("nothing that wears out"): the spool rubs on printed
plastic every time the printer pulls filament, and a spindle this long
standing out of the plate is loaded across its layers at the root."""
from aicad import M4, Bolt, Chamfer, Cylinder, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance, min_wall, mm


class PrintedSpindle(Part):
    width: Length = 70 * mm
    height: Length = 100 * mm
    plate_t: Length = 6 * mm
    corner: Length = 6 * mm
    arm_d: Length = 50 * mm  # inside the spool's 53mm hole
    arm_len: Length = 80 * mm  # the spool's 70mm and the room to slide it on
    root: Length = 3 * mm
    screws_x: Length = 30 * mm
    screws_y: Length = 58 * mm
    screw: Bolt = M4

    def build(self):
        w, h, c = self.width, self.height, self.corner
        outline = (Sketch.path(start=(-w / 2, -h / 2)).line_to((w / 2, -h / 2)).fillet(c)
                   .line_to((w / 2, h / 2)).fillet(c).line_to((-w / 2, h / 2)).fillet(c).close(fillet=c))
        self.base = Extrude(outline, self.plate_t)
        self.arm = Cylinder(self.arm_d / 2, self.arm_len).on(self.base.end)
        self.root_fillet = Fillet(self.root, edges_between=(self.arm.side, self.base.end))
        xs, ys = self.screws_x / 2, self.screws_y / 2
        self.wall_screws = Holes(clearance(self.screw), at=[(-xs, -ys), (xs, -ys), (-xs, ys), (xs, ys)]).through(
            self.base.end)
        self.tip_edge = Chamfer(2 * mm, edges_of=self.arm.end)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.base.start)
        self.port("wall", self.base.start, load="+y")
        self.port("fixings", self.wall_screws, hardware=self.screw)
        self.port("spool", self.arm.side, load="-y")

    def checks(self):
        yield min_wall()
        yield check("the arm is inside the spool's 53mm hole (given)", self.arm_d < 53 * mm)


__main_part__ = PrintedSpindle
