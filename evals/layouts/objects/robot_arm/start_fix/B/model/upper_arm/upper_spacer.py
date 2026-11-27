from aicad import Box, Part, mm

from model.upper_arm.dims import GAP

class UpperSpacer(Part):
    """A printed (PETG) block between the links that holds them 48mm apart; screwed through the links."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)

    def build(self):
        self.block = Box(20 * mm, GAP, 20 * mm).at(0 * mm, 0 * mm, -10 * mm)
