"""A street of LEGO cottages: `house.py`'s cottage (24 x 12 studs, 8 courses, 257 elements with its baseplate) as a
sub-assembly, patterned along x on baseplates laid edge to edge. aicad's scale step for patterned sub-assemblies:
the four cottages are one cottage instanced, 1,028 elements in all.

    uv run aicad build parts/street.py --root examples/lego"""
from parts.house import GROUND, house

from aicad import Assembly, Length, check, mm
from aicad.parts.lego import PITCH, Baseplate32, Layout


class Cottage(Assembly):
    """One cottage on its baseplate (`house.house`, 24 x 12 studs, walls 8 courses tall)."""

    def build(self):
        lay = Layout(base=Baseplate32, base_colour=GROUND)
        house(lay, 4, 10, 24, 12, 8)
        lay.place(self)
        self._layout = lay

    def checks(self):
        clashes, unheld = self._layout.clashes(), self._layout.unheld()
        yield check("every element on the stud grid, one to a cell", not clashes, measured=len(clashes), expected=0)
        yield check("every element held to the baseplate through studs", not unheld, measured=len(unheld), expected=0)


class LegoStreet(Assembly):
    count: Length = 4 * 32 * PITCH * mm  # the street's length: a cottage per 32 studs (a baseplate)

    def build(self):
        n = max(1, round(self.count.value / (32 * PITCH)))
        self.cottages = Cottage().at_each([(i * 32 * PITCH * mm, 0 * mm, 0 * mm) for i in range(n)])


__main_part__ = LegoStreet
