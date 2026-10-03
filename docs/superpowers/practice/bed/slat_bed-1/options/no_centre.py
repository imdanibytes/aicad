"""Option B for the compare: no centre beam or legs, the slats alone spanning the 61in opening. Kept out of parts/."""
from parts.slat_bed import SlatBed


class NoCentre(SlatBed):
    CENTRE = False


__main_part__ = NoCentre
