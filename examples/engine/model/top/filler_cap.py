"""The oil filler cap: a bought glass-filled PA66 moulding (its bayonet lugs not drawn): a knurled disc on the
cover's filler boss, a spigot down the bore sealed by an O-ring in a piston gland. In the engine's axes."""
from aicad import Cylinder, Part, Revolve, mm
from model.frames import axial
from model.seals import seated_section
from model.top.dims import (
    CAP_D,
    CAP_RING,
    CAP_T,
    COVER_TOP,
    FILLER,
    FILLER_BOSS_H,
    FILLER_GLAND,
    SPIGOT_L,
)

TOP = COVER_TOP + FILLER_BOSS_H


def spigot_foot() -> float:
    return TOP - SPIGOT_L


class FillerCap(Part):
    process = "none"
    material = "pa66"

    def build(self):
        x, y = FILLER
        self.disc = Cylinder(CAP_D / 2 * mm, CAP_T * mm).at(x * mm, y * mm, TOP * mm)
        self.spigot = Cylinder(FILLER_GLAND.part_d / 2, (SPIGOT_L + 0.5) * mm).at(x * mm, y * mm, spigot_foot() * mm)
        self.groove = Revolve(seated_section(FILLER_GLAND, CAP_RING).on(axial(self, "+z", x, y, spigot_foot())), cut=True)

    @property
    def designation(self) -> str:
        return "oil filler cap, PA66 GF, bayonet, O-ring sealed"
