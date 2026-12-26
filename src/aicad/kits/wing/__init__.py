"""The wing kit, `from aicad.kits import wing`: a straight-edged wing or fin as a solid part, which tells the aero kit its shape.

    self.fin = wing.Wing(root=60 * mm, tip=30 * mm, span=45 * mm, sweep=25 * mm, thick=(0.08, 0.08))

Its checks are the aero kit's (`aero.flies_straight`), which read it wherever the design puts it. Pure Python: never imports OCP or
`aicad.kernel`."""
from aicad import Skin
from aicad.core.datums import Datum
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.units import Length, mm
from aicad.kit import Kit, register
from aicad.kits.aero.steady_wind import Vane
from aicad.kits.aero.wing_sections import outline


class Wing(Part):
    """`wing.Wing(root=60 * mm, tip=30 * mm, span=45 * mm)`: its root lies flat on z 0 with the leading edge on the z axis, the wind along +x and
    its tip up at z `span`. Port `foot` is at that corner, its v along the wind: join it to a `Datum.frame(up=)` that points the same way.

    `sweep`: how far back the tip's leading edge lies. `thick`: how thick it is at the root and the tip, shares of the width there. `camber`: how
    far its middle rises over its width towards -y, 0 to 0.08. `edge`: how thick its trailing edge is left. What stands inside a round body is not
    in the air."""

    root: Length = 60 * mm
    tip: Length = 30 * mm
    span: Length = 45 * mm
    sweep: Length = 0 * mm
    thick: tuple = (0.08, 0.08)
    camber: float = 0.0
    edge: Length = 0.8 * mm

    def _ends(self) -> tuple:
        """`((how far back, chord, height, thickness), ...)` in mm and shares of the chord."""
        return ((0.0, self.root.value, 0.0, self.thick[0]), (self.sweep.value, self.tip.value, self.span.value, self.thick[1]))

    def build(self):
        sizes = self.root.value, self.tip.value, self.span.value
        if min(sizes) <= 0 or len(self.thick) != 2 or not all(0.02 <= t <= 0.25 for t in self.thick) or not 0 <= self.camber <= 0.08:
            raise ModelError("wing.Wing takes a root, a tip and a span over 0mm, thick= two shares of its width from 0.02 to 0.25, and a camber "
                             "from 0 to 0.08", code="bad-feature-args", source=self._source)
        if not 0 < self.edge.value < min(c * t for _, c, _, t in self._ends()):
            raise ModelError("wing.Wing(edge=) is over 0mm and thinner than the wing is", code="bad-feature-args", source=self._source)
        self.blade = Skin([[((back + x * chord) * mm, -y * chord * mm, up * mm) for x, y in outline(thick, self.edge.value / chord, self.camber)]
                           for back, chord, up, thick in self._ends()])
        self.stand = Datum.frame(normal="-z", up="+x")
        self.port("foot", self.stand)

    def in_air(self) -> list:
        """What the aero kit reads of it."""
        ends = self._ends()
        return [Vane(tuple((back, 0.0, up) for back, _, up, _ in ends), tuple((back + chord, 0.0, up) for back, chord, up, _ in ends),
                     tuple(t for *_, t in ends), (self.camber,) * 2)]


KIT = register(Kit(name="wing", module=__name__, requires=("aero",),
                   summary="a wing or a fin as a solid part, which the aero kit reads"))

__all__ = ["KIT", "Wing"]
