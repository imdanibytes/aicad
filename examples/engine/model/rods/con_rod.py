"""The connecting rod: a forged 42CrMo4 I-beam rod, 131mm centres, its big end split square to its length with the cap
bolted on by two M8 bolts up through the cap into its shoulders' taps. The small end runs on the floating gudgeon pin (F7 over the pin's
h5); the big end carries two shells on the crank pin. Its own axes: the big end's axis on z, the rod along +y."""
from aicad import M8, Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, hole, mm
from model.dims import BORE_FIT, GRADES, PIN_BORE, ROD_LEN, ROD_W
from model.rods.dims import (
    BEAM_ROOT,
    BEAM_TIP,
    BOLT_X,
    EYE_R,
    FLANGE,
    SHOULDER_TOP,
    SHOULDER_X,
    SMALL_END_BORE,
    SMALL_END_R,
    TAP_THREAD,
    WEB,
)


def beam(z: float):
    """The beam's outline from the big end's eye to the small end's, at height z."""
    y0, y1 = EYE_R - 4, ROD_LEN - SMALL_END_R + 4
    return Sketch.polygon(points=[(-BEAM_ROOT * mm, y0 * mm), (BEAM_ROOT * mm, y0 * mm), (BEAM_TIP * mm, y1 * mm),
                                  (-BEAM_TIP * mm, y1 * mm)]).at(0 * mm, 0 * mm, z * mm)


def pocket(z: float):
    """One side's pocket, inside the flanges: the I-beam's web left between the two."""
    y0, y1 = EYE_R + 2, ROD_LEN - SMALL_END_R - 2
    a, b = BEAM_ROOT - FLANGE, BEAM_TIP - FLANGE
    return Sketch.polygon(points=[(-a * mm, y0 * mm), (a * mm, y0 * mm), (b * mm, y1 * mm), (-b * mm, y1 * mm)]).at(
        0 * mm, 0 * mm, z * mm)


class ConRod(Part):
    process = "cnc"
    material = "steel_42crmo4"

    def build(self):
        h = ROD_W / 2
        self.eye = Cylinder(EYE_R * mm, ROD_W * mm).at(0 * mm, 0 * mm, -h * mm)
        self.shoulders = Box(2 * SHOULDER_X * mm, SHOULDER_TOP * mm, ROD_W * mm).at(0 * mm, SHOULDER_TOP / 2 * mm, -h * mm)
        self.beam = Extrude(beam(-h), ROD_W * mm)
        self.small_end = Cylinder(SMALL_END_R * mm, ROD_W * mm).at(0 * mm, ROD_LEN * mm, -h * mm)
        # the cap's half of the eye off: the split face at y 0
        self.split = Extrude(Sketch.rect(2 * (EYE_R + 6) * mm, (EYE_R + 6) * mm).at(0 * mm, -(EYE_R + 6) / 2 * mm, h * mm),
                             ROD_W * mm, cut=True)
        depth = (ROD_W - WEB) / 2
        self.pocket_a = Extrude(pocket(h), depth * mm, cut=True)
        self.pocket_b = Extrude(pocket(-h + depth), depth * mm, cut=True)  # down from inside to the -z face
        self.big_end_at = Datum.frame(at=(0 * mm, 0 * mm, h * mm), normal="+z")
        self.big_end = Holes(PIN_BORE * mm).through(self.big_end_at)
        self.fit(self.big_end, BORE_FIT, grades=GRADES)  # honed with its cap, measured and graded
        self.small_at = Datum.frame(at=(0 * mm, ROD_LEN * mm, h * mm), normal="+z")
        self.small_bore = Holes(SMALL_END_BORE * mm).through(self.small_at)
        self.fit(self.small_bore, "F7")
        self.allow("hole-edge", on=self.big_end, reason="the big end's bore opens at the split face by design")
        self.allow("cnc-inside-corner", reason="forged: the beam's blends into the eyes and its I-section pockets are "
                   "the forging die's radii (aicad has no forging process); machined are the eyes' bores and faces, the "
                   "split face and the bolts' seats")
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
