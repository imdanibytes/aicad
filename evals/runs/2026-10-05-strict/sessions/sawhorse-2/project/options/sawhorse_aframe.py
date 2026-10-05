"""Option 2 for the sawhorse: "A" end frames that lean across the beam only
(rake 0), their rails joined by a long 2x4 stretcher on edge, screwed through
each rail into the stretcher's end. The ends stand upright on their own; the
stretcher stops them folding along the beam. Compared with the chosen trestle
(parts/sawhorse.py) by `aicad compare`; it is kept out of parts/ as the chosen
design is the one built and tested."""
from aicad import Angle, Box, Length, Part, deg, mm
from aicad.kits import wood
from parts.sawhorse import Sawhorse, T, W


class Stretcher(Part):
    process = "none"
    material = "pine"
    length: Length = 746 * mm

    def build(self):
        self.board = Box(self.length, T, W)  # on edge, its ends against the rails' inner faces


class AFrame(Sawhorse):
    rake: Angle = 0 * deg

    def build(self):
        super().build()
        reach = self.length / 2 - 70 * mm - T / 2 - T  # the rails' inner faces, from the beam's middle
        self.stretcher = Stretcher(length=2 * reach).at(0 * mm, 0 * mm, self.rail_z - W / 2)
        self.butt_a = wood.butt(self.rails[0], self.stretcher,
                                reason="screwed through the rail into the stretcher's end: 3 x 100mm screws each end")
        self.butt_b = wood.butt(self.rails[1], self.stretcher,
                                reason="screwed through the rail into the stretcher's end: 3 x 100mm screws each end")


__main_part__ = AFrame
