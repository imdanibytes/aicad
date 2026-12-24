"""Dowel pins as parts (hardware spec §3): `DowelPin("ISO 8734 2", length=12*mm)`, bought, at a stock length of its
spec (`aicad.parts.pin_data`); the hole it goes in is `hole.dowel(pin, fit="press" | "slip")`. Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Cylinder
from aicad.core.part import Part
from aicad.core.units import Length, mm
from aicad.errors import caller_source
from aicad.cards._core import plain
from aicad.parts.bought import PartError, check_size
from aicad.parts.pin_data import DowelPinSpec, dowel_pin


class DowelPin(Part):
    """A parallel (dowel) pin: its axis the part's z, from z = 0 to `length` (a stock length of its spec), drawn at
    its nominal diameter (its m6 or h8 band is on its spec, `spec.limits()`; the end chamfers are not drawn). Ports
    `bottom` (n −z, its hardware the spec), `top` (n +z) and `axis` (on the axis at its middle, n +z). One BOM row by
    its designation (`ISO 8734 2 m6 x 12, type A, hardened steel`)."""

    process = "none"
    material = "steel"
    sold_by_size = True  # its length is in its designation, a row of its own, not a stock length to cut
    spec: DowelPinSpec = dowel_pin("ISO 8734 6")
    length: Length = 20 * mm

    def __init__(self, name=None, length=None, **params):
        if name is not None:
            params["spec"] = name if isinstance(name, DowelPinSpec) else dowel_pin(name)
        if length is not None:
            params["length"] = length
        super().__init__(**params)
        source = caller_source()
        check_size(self.length, f"DowelPin(\"{self.spec.name}\") length", source)
        if not any(abs(self.length.value - v) < 1e-6 for v in self.spec.lengths):
            raise PartError(f"DowelPin(\"{self.spec.name}\") length {self.length} is not a stock length: "
                            f"{self.spec.name} comes in {', '.join(f'{v:g}' for v in self.spec.lengths)}mm",
                            source=source)

    @property
    def designation(self) -> str:
        return self.spec.designation(self.length.value)

    def build(self):
        self.pin = Cylinder(plain(self.spec.d) / 2, self.length)
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, self.length / 2), normal="+z")
        self.port("bottom", self.pin.bottom, hardware=self.spec)
        self.port("top", self.pin.top)
        self.port("axis", self.axis_frame)
