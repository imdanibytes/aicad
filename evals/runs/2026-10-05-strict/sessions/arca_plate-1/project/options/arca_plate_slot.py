# file: options/arca_plate_slot.py
"""Option 2 for parts/arca_plate.py, for `aicad compare`: the same dovetail
plate, but the 1/4-20 screw runs in a 20mm slot (so the camera slides to
balance) and a 1.5mm cork pad on the top face stops the camera turning by
friction: no pin, no hole needed in the camera. Kept out of parts/ only so
`aicad test` builds the chosen design alone; it does build."""
from aicad import Assembly, Box, Extrude, Length, Part, Sketch, check, clearance, mm, no_interference
from parts.arca_plate import Plate


class SlotPlate(Plate):
    travel: Length = 20 * mm  # the screw's travel along the length

    def fixings(self, under, top):
        slot = Sketch.slot(self.cbore_d + self.travel, self.cbore_d, along="v")
        through = Sketch.slot(clearance(self.bolt) + self.travel, clearance(self.bolt), along="v")
        self.counterbore = Extrude(slot.on(under), self.head_depth, cut=True)  # the head's slot
        self.screw_slot = Extrude(through.on(under), self.thickness, cut=True)  # the screw's slot through
        self.port("screw", self.screw_slot.start, hardware=self.bolt)

    def checks(self):
        yield from self.dovetail_checks()
        yield from self.machining_checks()
        yield check("the slot is at least 1.5 times as long as it is wide (typical)",
                    self.travel + clearance(self.bolt) >= 1.5 * clearance(self.bolt))


class Pad(Part):
    """A 1.5mm self-adhesive cork pad on the top face: bought in."""

    process = "none"
    material = "cork"
    length: Length = 90 * mm
    width: Length = 38 * mm
    thickness: Length = 1.5 * mm

    def build(self):
        self.pad = Box(self.width, self.length, self.thickness)
        self.port("seat", self.pad.bottom)


class ArcaPlateSlot(Assembly):
    def build(self):
        self.plate = SlotPlate()
        self.pad = Pad().at(0 * mm, 0 * mm, self.plate.thickness)

    def checks(self):
        yield no_interference(self.plate, self.pad)


__main_part__ = ArcaPlateSlot
