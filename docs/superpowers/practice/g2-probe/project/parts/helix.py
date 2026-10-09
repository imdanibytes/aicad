"""Helical solids built from twisted loft sections (aicad has no thread, worm or helical sweep).

A single-start helical rib of axial lead L whose axial thickness at radius r is t(r): the cross-section across
the axis at height 0 is the root disc plus a lump spanning +-pi*t(r)/L radians at radius r. The section at height z
is that one turned by 360deg*z/L (right-handed). Lofting enough of them gives the helix; a long loft is slow
(superlinear), so `helix_turns` lofts one turn per feature, the turns sharing their end sections.
"""
import math

from aicad import Loft, Sketch, deg, mm


def rib_section(root_r, tip_r, t_root, t_tip, lead, steps=4):
    """One closed section of the rib at height 0 (numbers in mm): root arc, flank a, tip arc, flank b."""
    def pt(r, th):
        return (r * math.cos(th) * mm, r * math.sin(th) * mm)

    def theta(r):  # half-angle of the lump at radius r
        t = t_root + (t_tip - t_root) * (r - root_r) / (tip_r - root_r)
        return math.pi * t / lead

    rs = [root_r + (tip_r - root_r) * i / steps for i in range(steps + 1)]
    p = Sketch.path(start=pt(root_r, -theta(root_r)))
    p = p.spline_through([pt(r, -theta(r)) for r in rs[1:]], key="flank_a")
    p = p.arc_to(pt(tip_r, theta(tip_r)), center=(0 * mm, 0 * mm), key="tip")
    p = p.spline_through([pt(r, theta(r)) for r in reversed(rs[:-1])], key="flank_b")
    p = p.arc_to(pt(root_r, -theta(root_r)), center=(0 * mm, 0 * mm), key="root")
    return p.close()


def helix_turns(part, name, section_fn, lead, length, per_turn=8, cut=False, z0=0.0, phase=0.0):
    """`section_fn()`'s rib as one Loft per turn on `part`, named `<name>_<k>`; height z (from z0) turns
    360deg*z/lead + phase."""
    turns = math.ceil(length / lead - 1e-9)
    for k in range(turns):
        seg0 = k * lead
        seg1 = min(length, (k + 1) * lead)
        n = max(2, round((seg1 - seg0) / lead * per_turn) + 1)
        secs = []
        for i in range(n):
            z = seg0 + (seg1 - seg0) * i / (n - 1)
            secs.append(section_fn().at(0 * mm, 0 * mm, (z0 + z) * mm, turn=(360.0 * z / lead + phase) * deg))
        part.add(f"{name}_{k}", Loft(secs, cut=cut))
