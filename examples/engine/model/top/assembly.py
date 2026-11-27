"""The top: the cam cover on the head's top face, its NBR cord gasket in the foot's groove, eight M6s through its lugs
into the head's, the four chimneys' O-rings on the plug towers' tops, and the oil filler cap with its O-ring. In the
engine's axes. Its ports: `filler` (the filler's mouth) and `cover` (its bolts' screw_fits into the head, in the
engine's checks)."""
from aicad import Assembly, bar, mm
from aicad.kits import fluid
from aicad.parts import Screw
from model.dims import CYL_X
from model.head.dims import COVER_LUG_X, COVER_LUG_Y, TOP_Z
from model.top.cam_cover import CamCover
from model.top.cover_gasket import CoverGasket
from model.top.dims import (
    CAP_RING,
    COVER_BOLT,
    FILLER,
    FILLER_GLAND,
    LUG_T,
    PEAK_CRANKCASE,
    TOWER_GLAND,
)
from model.top.filler_cap import FillerCap, spigot_foot


class Top(Assembly):
    def build(self):
        self.gasket = CoverGasket()
        self.cover = CamCover()
        self.bolts = [Screw("ISO 4017 M6", length=COVER_BOLT * mm).at(x * mm, side * COVER_LUG_Y * mm,
                                                                       (TOP_Z + LUG_T) * mm, axis="-z")
                      for side in (1, -1) for x in COVER_LUG_X]
        self.tower_rings = [fluid.ORing(TOWER_GLAND, 0 * mm).at(x * mm, 0 * mm, TOP_Z * mm, axis="-z") for x in CYL_X]
        self.cap = FillerCap()
        self.cap_ring = fluid.ORing(FILLER_GLAND, CAP_RING * mm).at(FILLER[0] * mm, FILLER[1] * mm,
                                                                     spigot_foot() * mm, axis="+z")
        self.ride(self.cap_ring, on=self.cap)  # in the cap's spigot groove: it goes on with the cap
        for bolt in self.bolts:
            self.allow("parts-overlap", on=bolt, reason="a bolt drawn at its major diameter in its tapped hole (the "
                       "tap drill's bore): its engagement is screw_fits'")
        for ring in (*self.tower_rings, self.cap_ring):
            self.allow("parts-overlap", on=ring, reason="an O-ring drawn squeezed: it overlaps both faces it seals")
        self.allow("parts-overlap", on=self.gasket, reason="the cord drawn squeezed to the groove's depth: it "
                   "overlaps the head's face it seals on")
        self.port("filler", self.cover.filler)
        self.port("cover", self.cover)

    def checks(self):
        yield from TOWER_GLAND.checks(PEAK_CRANKCASE * bar, name="plug chimneys' O-rings on the towers")
        yield from FILLER_GLAND.checks(PEAK_CRANKCASE * bar, name="oil filler cap's O-ring")
