"""Option B for the compare: the same bed with no centre beam, cleats or legs, the slats spanning the full width
between the two ledgers. Not part of the bed (aicad test builds parts/ only)."""
from parts.slat_bed import SlatBed


class NoBeamBed(SlatBed):
    centre_beam = False


__main_part__ = NoBeamBed
