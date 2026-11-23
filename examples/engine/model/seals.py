"""A piston gland's groove as the engine draws it."""
from aicad import Sketch, mm

GRIP = 0.05             # mm: a groove's floor drawn this much over the gland's, so its ring (drawn tangent to the floor)
                        # overlaps it: `passages_ok` reads a ring only tangent to its groove's floor as a gap (the
                        # issues list, I13); the gland's checks keep the gland's own figures


def seated_section(gland, z: float):
    """`gland.section(z mm)`, its floor GRIP shallower (the ring's grip on it drawn)."""
    pts = gland.section(z * mm).dims["points"]
    floor = min(r for r, _ in pts)
    return Sketch.polygon(points=[((r + GRIP if r == floor else r) * mm, v * mm) for r, v in pts])
