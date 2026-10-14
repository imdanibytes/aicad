"""The two cable anchors, printed: one on the back top beam for the toolhead's cables (their arch over the machine
ends there) and one on the back bottom beam for the bed's cable (it hangs straight down to it)."""
from aicad import M5, Box, Datum, Holes, Part, hole, min_wall, mm, xyz
from aicad.parts import FERRULE_15, JST_XH

from lib import dims as D


class CableAnchor(Part):
    """The toolhead cables' anchor (PETG, printed flat): an 8mm plate 50 x 24 on the back top beam's top, two M5 into
    T-nuts in its slot (x +-17), and two JST XH terminal ports on its top, n +z, the cables arriving from above. Origin:
    on the beam's centre line at its top (z 0 = H)."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(50 * mm, 24 * mm, 8 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.screws = Holes(hole.clearance(M5, seat="counterbore"), at=[xyz(x=x * mm, y=0 * mm) for x in (-17, 17)]
                            ).through(self.plate.top)
        for nm, x in (("a", -8), ("b", 8)):
            setattr(self, f"term_{nm}_frame", Datum.frame(at=(x * mm, 0 * mm, 8 * mm), normal="+z"))
            self.port(f"term_{nm}", getattr(self, f"term_{nm}_frame"), hardware=JST_XH)

    def checks(self):
        yield min_wall()


class BedTerm(Part):
    """The bed cable's terminal (PETG, printed flat): an 8mm plate 30 x 50 on the back bottom beam's top, reaching 27mm
    out over the interior to the cable's vertical line, two M5 into T-nuts in the beam's top slot, a ferrule port on its
    top, n +z. Origin: on the beam's centre line at its top (z 0 = 20), the plate toward -y."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(30 * mm, 50 * mm, 8 * mm).at(0 * mm, -12 * mm, 0 * mm)
        self.screws = Holes(hole.clearance(M5, seat="counterbore"), at=[xyz(x=x * mm, y=0 * mm) for x in (-8, 8)]
                            ).through(self.plate.top)
        self.term_frame = Datum.frame(at=(0 * mm, (D.BED_CABLE_Y - D.FYB) * mm, 8 * mm), normal="+z")
        self.port("term", self.term_frame, hardware=FERRULE_15)

    def checks(self):
        yield min_wall()
