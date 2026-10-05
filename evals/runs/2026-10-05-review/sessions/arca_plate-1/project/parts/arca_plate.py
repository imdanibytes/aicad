"""An Arca-Swiss camera plate, as made: the machined plate (parts/plate.py,
whose docstring holds the intake, the options and the design for machining)
and its bought-in anti-twist dowel (parts/dowel.py), pressed in 6mm of its 8mm
so 2mm stands proud of the camera face.

Pieces:
- ArcaPlate: 6061 aluminium, CNC machined from 12 x 40mm flat bar (process
  and material from project.toml);
- Dowel: ISO 2338 steel pin, 3 x 8mm, bought in (process "none"), pressed
  into the plate's blind H7 hole.
The 1/4-20 screw is hardware, named in plate.py's bill of materials and
modelled as the plate's clearance hole and counterbore (aicad has no thread).

Use: the camera sits on the plate's camera face, the screw through the plate
into its tripod socket, the pin in its anti-rotation hole; the dovetail slides
into the tripod head's Arca-Swiss clamp."""
from aicad import Assembly, gap, joint, mm, no_interference
from parts.dowel import Dowel
from parts.plate import ArcaPlate


class ArcaPlateSet(Assembly):
    def build(self):
        self.plate = ArcaPlate()
        # the dowel stands in the plate's pin hole, its foot on the hole's floor, 6mm below the camera face
        self.pin = Dowel()
        joint(self.plate.pin_seat, self.pin.foot)

    def checks(self):
        yield no_interference(self.pin, self.plate)
        yield gap(self.pin.foot, self.plate.pin_seat, at_most=0.001 * mm)  # the dowel is seated on the hole's floor


__main_part__ = ArcaPlateSet
