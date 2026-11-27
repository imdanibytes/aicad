"""Dimensions the piston's parts share (mm). The piston's own axes (the sub-assembly's): origin on the gudgeon pin's
axis at the piston's middle, y up the bore toward the crown, z along the gudgeon pin (the engine's x), x across (the
engine's y)."""
from model.dims import BORE, COMP_H, GPIN_D, GPIN_L

PISTON_D = BORE - 0.04  # the skirt and lands as modelled: 0.04 under the bore (its running clearance, cold)
SKIRT_BELOW = 22.0      # the skirt's bottom under the pin's axis (clear of the counterweights at BDC)
CROWN_T = 7.0           # the crown's thickness
RING_DEPTH = 3.6        # each ring groove's radial depth (a ring's 3.2 radial width and 0.4 behind it)
TOP_LAND = 5.0          # the crown's edge down to the top groove
# the grooves from the crown down: (name, width) and the land under each
GROOVES = (("top", 1.2), ("second", 1.5), ("oil", 2.5))
LAND = 2.5              # the lands between the grooves
RING_SIDE = 0.04        # a ring's side clearance in its groove (axial)
RING_RADIAL = 3.2       # a compression ring's radial width
OIL_RING_RADIAL = 2.9   # the oil ring's
BELT_INSIDE = 29.0      # the ring belt's inside radius (under the crown)
SKIRT_WALL = 3.5
BOSS_R = 14.0           # the pin bosses' outside radius
BOSS_IN = 11.0          # each boss's inner face from the middle (the rod's small end, 20 wide, between them)
PIN_BORE = GPIN_D       # the pin's bore in the bosses (H6 on the pin's h5: a floating pin)
CLIP = "DIN 472 20"     # the pin's circlips, one in each boss's bore
PIN_FLOAT = 0.2         # the pin's end float between its circlips (each end)


def groove_tops():
    """`[(name, width, top_y)]`: each groove's top flank from the pin's axis."""
    out, y = [], COMP_H - TOP_LAND
    for name, width in GROOVES:
        out.append((name, width, y))
        y -= width + LAND
    return out


PIN_END = GPIN_L / 2    # the pin's ends along z
