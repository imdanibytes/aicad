"""Option B for the fan: the 40mm fan hangs under the lid, over the board, blowing down on it, and the case's back-wall
vents let the air out; the case is the project's own, with no fan hole in its walls.

Kept out of parts/ to compare it with the chosen design (the fan on the +x end wall):

    aicad compare parts/fan_case.py --option "lid options/fan_case_lid.py" --root <project>"""
from aicad import Box, Extrude, Holes, Length, Sketch, check, clearance, deg, joint, mm, no_interference
from parts.fan_case import Case, FanCase, Lid, four


class NoFanCase(Case):
    """The project's own case: nothing in its walls for the fan."""

    wall_fan = False


class FanLid(Lid):
    """The lid, printed plate down, lip up, with an opening and four screw holes for a fan on its lip side."""

    fan_size: Length = 40 * mm
    fan_pitch: Length = 32 * mm
    fan_u: Length = 17.5 * mm  # the fan's centre along the lid's x: the lid is turned over, so the case's x = -17.5mm
    opening_r: Length = 17 * mm  # a round hole through a flat plate prints without support (its axis is vertical)

    def build(self):
        super().build()
        half = self.fan_pitch / 2
        self.opening = Extrude(Sketch.circle(self.opening_r).on(self.seat_plane, offset=(self.fan_u, 0 * mm)),
                               self.thickness, cut=True)
        self.fan_holes = Holes(clearance(self.bolt), self.thickness,
                               at=[(self.fan_u + sx * half, sy * half) for sx in (-1, 1) for sy in (-1, 1)]).through(
            self.lip_pocket.end)  # the pocket's floor, the plate's top inside the lip
        self.port("fan", self.fan_holes, hardware=self.bolt)


class FanCaseLid(FanCase):
    """The case's outside is the user's 120 x 80 x 50mm; the fan is screwed to the lid's underside."""

    def make_case(self, **params):
        return NoFanCase(**params)

    def make_lid(self, **params):
        return FanLid(fan_size=self.fan_size, **params)

    def place_fan(self):
        joint(self.lid.fan, self.fan.mount, turn=0 * deg)

    def fan_checks(self):
        floor = self.wall + self.standoff + self.pcb.thickness + self.pcb.parts_h  # the components' top above the bed
        rim = self.height - self.lid_t
        yield check("the fan clears the board's components by 5mm or more (typical)",
                    rim - self.fan.thickness - floor >= 5 * mm)
        yield check("the fan's screws are the fan's pattern: 32mm", self.lid.fan_pitch == self.fan.pitch)


__main_part__ = FanCaseLid
