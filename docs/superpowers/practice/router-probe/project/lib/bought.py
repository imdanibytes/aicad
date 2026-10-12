"""Bought-in parts aicad's catalog has no entry for, written as specs of its own part kinds.

Every number here is labelled where it came from. None of these is in `aicad catalog`: the SFU1204 ball screw and
its nut, the BK10 / BF10 end supports, the NEMA 23 motor's torque and a spindle are all "typical" or "assumed" values
from this author's memory of vendor drawings, not read from a datasheet in this session.
"""

from aicad import *
from aicad.parts import FlangeNutSpec, LeadScrewSpec, Nema, PillowBlockSpec

# SFU1204 rolled/ground ball screw: 12mm major diameter, 4mm lead, one start, C7 (typical vendor listings; assumed).
SFU1204 = LeadScrewSpec(
    name="SFU1204", d=12 * mm, pitch=4 * mm, starts=1,
    source="assumed: SFU1204 = 12mm dia, 4mm lead, from vendor listings; journals (8mm and 10mm steps) not modelled")

# Its flanged single nut: Ø22 body, Ø40 flange 10mm thick, 42mm long, four holes on a 31mm circle (assumed).
SFU1204_NUT = FlangeNutSpec(
    name="SFU1204_nut", thread_d=12 * mm, flange_d=40 * mm, flange_t=10 * mm, length=42 * mm,
    body_d=22 * mm, hole_d=4.5 * mm, pcd=31 * mm, holes=4,
    source="assumed: SFU1204 single flange nut, body 22, flange 40 x 10, 42 long, 4 holes on 31, vendor listings")

# BK10 (fixed end: a pair of angular-contact bearings) and BF10 (floating end: one deep-groove bearing). Both lie on
# their base; bore along y; two holes ±23mm on x (M5, Ø5.5; a custom pillow block's holes are bare diameters in aicad, so screw_fits and reach cannot read them). Sizes assumed from memory of vendor drawings (the bore is 12mm here
# so the plain Ø12 screw passes: the real journals are Ø10 and Ø8 steps).
BK10 = PillowBlockSpec(
    name="BK10", bore=12 * mm, length=60 * mm, width=25 * mm, height=32 * mm, hole_d=5.5 * mm, hole_pitch=46 * mm,
    axis_h=22 * mm, style="pillow", source="assumed: BK10 60 x 25 x 32, axis 22 high, holes 46 apart (vendor drawings)")
BF10 = PillowBlockSpec(
    name="BF10", bore=12 * mm, length=60 * mm, width=25 * mm, height=32 * mm, hole_d=5.5 * mm, hole_pitch=46 * mm,
    axis_h=22 * mm, style="pillow", source="assumed: BF10 modelled as BK10's envelope (vendor drawings differ a little)")


def nema23(length=55 * mm):
    """A NEMA 23, 55mm body (the catalog's), with a datasheet-typical 1.26N·m holding and 300g·cm² rotor
    (assumed: StepperOnline 23HS22-2804S-class numbers, remembered, not fetched)."""
    return Nema(23, length, torque=1.26 * N * m, inertia=300 * g * cm**2)
