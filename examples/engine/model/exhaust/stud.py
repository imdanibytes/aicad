"""A stud: DIN 835 (the metal end 2d long, for aluminium), steel 8.8: its metal end screwed into a tapped hole, its
nut end standing out. Its own axes: the face it stands from at z 0, the metal end down to -2d, the nut end up to
`length` (the stud's length past the metal end, DIN 835's l). Bought. Ports `axis` (n +z). Threaded (`aicad.traits`):
its metal end in the tapped hole and its nut on the other end are found thread relations, their engagement (and the
end standing past the nut) the `thread-engagement` lint's."""
from aicad import Cylinder, Datum, Length, Part, mm, thread
from aicad.core.sources import Source

DIN_835 = Source("DIN 835, studs with the metal end about 2d", "b1 (the metal end) 2d; l, the length past it, in "
                 "steps of 5mm from 25 for M8", "standard", note="from memory of the standard's table")


class Stud(Part):
    process = "none"
    material = "steel"
    bought_source = DIN_835
    d: Length = 8 * mm
    length: Length = 25 * mm
    traits = frozenset({"threaded"})  # `aicad.traits`: in its tapped hole and in its nut, found thread relations
    modelled = False  # drawn at its major diameter

    def thread_spec(self):
        """Its thread, metric coarse."""
        return thread.metric(f"M{self.d.value:g}")

    def thread_span(self) -> tuple[float, float]:
        """Where its thread runs along its own z: its whole length, the metal end's tip to the nut end's."""
        return -2 * self.d.value, self.length.value

    def build(self):
        e = 2 * self.d.value
        self.rod = Cylinder(self.d / 2, (self.length.value + e) * mm).at(0 * mm, 0 * mm, -e * mm)
        self.axis_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("axis", self.axis_at)

    @property
    def designation(self) -> str:
        return f"DIN 835 M{self.d.value:g} x {self.length.value:g} stud, 8.8"
