"""Option 2, for aicad compare: the plate with a perimeter skirt, like the
injection-moulded plate. Modelled as it prints, front face on the bed, the
skirt standing up 2mm from the plate's back and lying on the wall."""
from aicad import Extrude, Length, mm

from parts.switch_plate import PLATE_H, PLATE_W, SwitchPlate, rounded


class SkirtedPlate(SwitchPlate):
    skirt_h: Length = 2 * mm  # the skirt's height above the plate's back
    skirt_w: Length = 1.6 * mm  # its wall: four lines of 0.4mm

    def extras(self):
        self.skirt = Extrude(rounded(PLATE_W, PLATE_H, self.corner).on(self.body.end), self.skirt_h)
        self.skirt_hollow = Extrude(
            rounded(PLATE_W - 2 * self.skirt_w, PLATE_H - 2 * self.skirt_w, self.corner - self.skirt_w)
            .on(self.skirt.end), self.skirt_h, cut=True)

    def wall_face(self):
        return self.skirt.end


__main_part__ = SkirtedPlate
