"""Option 1 of parts/battery_box.py, modelled to compare it: a friction lid. Two straight lip walls stand on the lid
plate and carry a continuous bead that clicks into the same groove in the case's long walls. Nothing is cut free: the
walls are the beams, 1.2mm thick and only 4mm tall (the cells leave no more room at the ends), standing on the plate,
so they flex about their root with the stress along the print direction (across the layers), and the strain
check on the 4mm beam fails: this is why the tongues were chosen. Kept out of parts/ so that `aicad test` does not
build it: `aicad compare parts/battery_box.py --option "bead options/battery_box_bead.py"`."""
from aicad import Box, Chamfer, Datum, Extrude, Length, Sketch, check, min_wall, mm
from parts.battery_box import BatteryBox, Lid, PETG_STRAIN


class LidBead(Lid):
    lip_t: Length = 1.2 * mm
    lip_len: Length = 56.0 * mm  # along x, between the cells' ends (the lip cannot reach the ends: the cells' tops)
    groove_len: Length = 28.6 * mm  # the bead matches the case's groove

    def build(self):
        yi = self.width / 2 - self.wall
        self.body = Box(self.length, self.width, self.plate)
        zc = self.plate + self.groove_z
        for name, s in (("back", 1), ("front", -1)):
            yo = s * (yi - self.gap)
            self.add(f"lip_{name}", Box(self.lip_len, self.lip_t, self.lip).on(
                self.body.top, offset=(0 * mm, yo - s * self.lip_t / 2)))
            frame = self.add(f"bead_frame_{name}", Datum.frame(at=(-self.groove_len / 2, 0 * mm, 0 * mm), normal="+x"))
            pts = [(yo - s * 0.2 * mm, zc - 1.2 * mm), (yo + s * self.bump, zc - 0.05 * mm),
                   (yo + s * self.bump, zc + 0.05 * mm), (yo - s * 0.2 * mm, zc + 1.2 * mm)]
            pts = pts if s > 0 else pts[::-1]
            self.add(f"bead_{name}", Extrude(Sketch.polygon(points=pts).on(frame), self.groove_len))
        self.rim_level = Datum.offset(self.origin, self.plate)
        self.port("seat", self.rim_level)
        for face in ("left", "right", "front", "back"):
            self.add(f"bed_edge_{face}", Chamfer(0.5 * mm, edges_between=(self.body.bottom, getattr(self.body, face))))

    def checks(self):
        deflect = self.bump - self.gap
        strain = 1.5 * (self.lip_t / self.lip) * (deflect / self.lip) * 100  # the 4mm wall is the beam
        yield min_wall()
        yield check(f"the 4mm lip wall as a snap beam: root strain 1.5*h*Y/L^2 = {strain:.1f}% against PETG's 1.5%",
                    strain <= PETG_STRAIN)


class BeadBox(BatteryBox):
    lid_class = LidBead


__main_part__ = BeadBox
