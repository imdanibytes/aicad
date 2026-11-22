"""A piston and its pin: the piston, its two compression rings and oil ring in their grooves, the floating gudgeon
pin and its two circlips. One class placed four times; each is the linkage's slider (`parts/engine.py`), placed
turned onto the engine's x (its own z along the gudgeon pin)."""
from aicad import Assembly, deg, joint, mm
from aicad.kits import mech
from aicad.parts import Circlip

from model.pistons.compression_ring import CompressionRing
from model.pistons.dims import CLIP, RING_SIDE, groove_tops
from model.pistons.gudgeon_pin import GudgeonPin
from model.pistons.oil_ring import OilRing
from model.pistons.piston import Piston


class PistonSet(Assembly):
    def build(self):
        self.piston = Piston()
        (_, top_w, top_y), (_, second_w, second_y), (_, oil_w, oil_y) = groove_tops()
        self.top_ring = CompressionRing(height=(top_w - RING_SIDE) * mm).at(0 * mm, (top_y - top_w) * mm, 0 * mm)
        self.second_ring = CompressionRing(height=(second_w - RING_SIDE) * mm).at(0 * mm, (second_y - second_w) * mm,
                                                                                   0 * mm)
        self.oil_ring = OilRing(height=(oil_w - RING_SIDE) * mm).at(0 * mm, (oil_y - oil_w) * mm, 0 * mm)
        self.gudgeon_pin = GudgeonPin()
        self.clip_a = Circlip(CLIP)
        joint(self.piston.clip_a_seat, self.clip_a.bottom)
        self.clip_b = Circlip(CLIP)
        joint(self.piston.clip_b_seat, self.clip_b.bottom)
        for ring in (self.top_ring, self.second_ring, self.oil_ring, self.clip_a, self.clip_b, self.gudgeon_pin):
            self.ride(ring, on=self.piston)
        self.port("crown", self.piston.crown)

    def checks(self):
        yield mech.fits_ok(self)  # the floating pin in the bosses (h5 in H6)
