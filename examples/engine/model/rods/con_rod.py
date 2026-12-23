"""The connecting rod: a forged 42CrMo4 I-beam rod, 131mm centres, drawn as the two dies form it: every side leans `DRAFT`
from the parting plane at its middle, its blends are the dies' radii. Machined after: the eyes' faces (the beam's flanges
lie level with them), the split, the bolts' seats and the bores. Its big end split square to its length with the cap
bolted on by two M8 bolts up through the cap into its shoulders' taps. The small end runs on the floating gudgeon pin (F7 over the pin's
h5); the big end carries two shells on the crank pin. Its own axes: the big end's axis on z, the rod along +y."""
import math

from aicad import M8, Extrude, Datum, Fillet, Holes, Part, Sketch, hole, mm
from model.dims import BORE_FIT, GRADES, PIN_BORE, ROD_LEN, ROD_W
from model.rods.dims import (
    BEAM_ROOT,
    BEAM_TIP,
    BLEND_R,
    BOLT_X,
    DIE_R,
    DRAFT,
    EYE_R,
    FLANGE,
    POCKET_R,
    SHOULDER_TOP,
    SHOULDER_X,
    SMALL_END_BORE,
    SMALL_END_R,
    STOCK,
    TAP_THREAD,
    WEB,
    both_dies,
)


def outline():
    """The rod at the parting plane, from the split face up: the shoulders, the big eye, the beam and the small eye, blended
    into each other. Its right side from the split to the small eye's crown, then mirrored."""
    top = ROD_LEN + SMALL_END_R
    seat = SHOULDER_TOP + STOCK  # proud of the bolts' seats, as the split side is of the split
    eye = (math.sqrt(EYE_R ** 2 - seat ** 2), seat)  # where the shoulder's top meets the big eye
    root = (BEAM_ROOT, math.sqrt(EYE_R ** 2 - BEAM_ROOT ** 2))  # the beam's foot on it
    tip = (BEAM_TIP, ROD_LEN - math.sqrt(SMALL_END_R ** 2 - BEAM_TIP ** 2))  # and its head on the small eye
    return (Sketch.path(start=(0 * mm, -STOCK * mm)).line_to((SHOULDER_X * mm, -STOCK * mm))
            .line_to((SHOULDER_X * mm, seat * mm)).line_to(at(eye))
            .arc_to(at(root), center=(0 * mm, 0 * mm)).fillet(BLEND_R * mm)
            .line_to(at(tip)).fillet(BLEND_R * mm)
            .arc_to((0 * mm, top * mm), center=(0 * mm, ROD_LEN * mm)).mirror("v"))


def at(p):
    return (p[0] * mm, p[1] * mm)


def pocket():
    """One side's pocket at its mouth, inside the flanges, its corners `POCKET_R` round: the I-beam's web is left between
    the two."""
    y0, y1 = EYE_R + 3, ROD_LEN - SMALL_END_R - 3
    a, b = BEAM_ROOT - FLANGE, BEAM_TIP - FLANGE
    r = POCKET_R * mm
    return (Sketch.path(start=(-a * mm, y0 * mm)).line_to((a * mm, y0 * mm)).fillet(r).line_to((b * mm, y1 * mm)).fillet(r)
            .line_to((-b * mm, y1 * mm)).fillet(r).close(fillet=r))


class ConRod(Part):
    process = "forge"
    material = "steel_42crmo4"

    def build(self):
        h = ROD_W / 2
        both_dies(self, "body", outline)
        # cut from its cap and faced: the split at y 0
        self.split = Extrude(Sketch.rect(2 * (EYE_R + 6) * mm, 10 * mm).at(0 * mm, -5 * mm, h * mm), ROD_W * mm, cut=True)
        depth = (ROD_W - WEB) / 2
        for half, sign in (("a", 1), ("b", -1)):  # the pockets, in from each face, the web between
            setattr(self, f"face_{half}", Datum.frame(at=(0 * mm, 0 * mm, sign * h * mm), normal="+z" if sign > 0 else "-z"))
            cut = Extrude(pocket().on(getattr(self, f"face_{half}")), depth * mm, cut=True, taper=DRAFT)
            setattr(self, f"pocket_{half}", cut)
            setattr(self, f"pocket_root_{half}", Fillet(DIE_R * mm, edges_of=cut.end))
        self.big_end_at = Datum.frame(at=(0 * mm, 0 * mm, h * mm), normal="+z")
        self.big_end = Holes(PIN_BORE * mm).through(self.big_end_at)
        self.fit(self.big_end, BORE_FIT, grades=GRADES)  # honed with its cap, measured and graded
        self.small_at = Datum.frame(at=(0 * mm, ROD_LEN * mm, h * mm), normal="+z")
        self.small_bore = Holes(SMALL_END_BORE * mm).through(self.small_at)
        self.fit(self.small_bore, "F7")
        self.allow("hole-edge", on=self.big_end, reason="the big end's bore opens at the split face by design")
        # the shoulders' tops: faced down to SHOULDER_TOP through the eye's flanks, where the taps break out
        self.seats = Extrude(Sketch.rect((SHOULDER_X - 21.5 + 1) * mm, 20 * mm).at(((SHOULDER_X + 21.5) / 2 + 0.5) * mm,
                                                                                (SHOULDER_TOP + 10) * mm, h * mm),
                             ROD_W * mm, cut=True)
        self.seats_b = Extrude(Sketch.rect((SHOULDER_X - 21.5 + 1) * mm, 20 * mm).at(-((SHOULDER_X + 21.5) / 2 + 0.5) * mm,
                                                                                  (SHOULDER_TOP + 10) * mm, h * mm),
                               ROD_W * mm, cut=True)
        # the rod bolts' taps, up from the split face through the shoulders
        self.split_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.taps = Holes(hole.tapped(M8, thread_length=TAP_THREAD * mm), depth=SHOULDER_TOP * mm,
                          at=[(BOLT_X * mm, 0 * mm), (-BOLT_X * mm, 0 * mm)]).through(self.split_at)
        self.machined(self.body_a.end, self.body_b.end, self.split, self.seats, self.seats_b)
