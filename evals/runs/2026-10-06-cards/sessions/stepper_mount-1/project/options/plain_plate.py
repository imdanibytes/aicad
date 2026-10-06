"""Option 2 for the stepper mount (kept out of parts/: `aicad test` builds every file there): the same bracket as a
plain plate, 10mm thick, no ribs, stiff by its thickness alone. It is compared with the ribbed plate (the chosen
design) by `aicad compare parts/stepper_mount.py --option "plain options/plain_plate.py"`.

The plate is thick enough for the same second moment (50 x 10^3 / 12 = 4167mm^4 against the ribbed section's
3948mm^4); its M3 screws are 14mm (10mm of plate and 4mm of thread) and its M5 heads sit flush in 5mm pockets."""
from aicad import Length, Sketch, mm
from parts.stepper_mount import Bracket, StepperMount


class PlainBracket(Bracket):
    t: Length = 10 * mm
    motor_screw_len: Length = 14 * mm
    cb_depth: Length = 5 * mm
    rib_t: Length = 0 * mm
    rib_h: Length = 0 * mm

    def section(self):
        w = self.height / 2
        return (Sketch.path(start=(-w, 0 * mm)).line_to((w, 0 * mm), key="bed").line_to((w, self.t), key="side_r")
                .line_to((-w, self.t), key="floor").close(key="side_l"))

    def section_numbers(self):
        w, t = self.height.value, self.t.value
        return w * t, t / 2, w * t ** 3 / 12


class PlainMount(StepperMount):
    bracket_cls = PlainBracket


__main_part__ = PlainMount
