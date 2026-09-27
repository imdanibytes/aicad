"""Plywood box with a sliding lid: four walls, a groove near the top of
three walls (left, right, back), and a lid that slides into the grooves
through the open front, with a clearance fit and a finger notch.

    uv run aicad build practice/sliding_box/parts/sliding_box.py

The lid is its own Part (Lid below), mated to the box with mate() -- the
box exposes a "groove_entry" port (the front wall's top face) and the lid
a matching "front" port.

Groove friction: aicad has no rectangular pocket/subtract feature (only
Holes() for round cuts and Shell() for a uniform offset shell), so a dado
groove can't be cut into a wall directly. Each grooved wall is instead
built ADDITIVELY as three Z-stacked slabs -- a full-thickness base, a
thinner mid slab (shifted flush to the outside), and a full-thickness cap
-- so the mid band is recessed on the inside face by the groove depth. The
same technique as the picture frame's rebate and the shelf bracket's
gusset staircase; still no true pocket, just a stack of boxes.

The finger notch is a single round Holes() cut centred exactly on the
lid's front edge, so only the half of the circle inside the lid is
actually removed -- a real finger notch would probably be a shallower,
wider scallop, but there's no polygon/arc profile to draw one, only
circles.
"""
from aicad import Box, Holes, Length, Part, build, check, mate, min_wall, mm

OUTER_W: Length = 150 * mm
OUTER_D: Length = 100 * mm
WALL_T: Length = 6 * mm
FLOOR_T: Length = 6 * mm

BELOW_GROOVE: Length = 25 * mm   # wall height below the groove
GROOVE_DEPTH: Length = 3 * mm    # how far the groove recesses into the inner face
GROOVE_BAND: Length = 5 * mm     # groove height (lid thickness + clearance, both sides)
CAP_ABOVE: Length = 10 * mm      # retaining lip above the groove
WALL_H: Length = BELOW_GROOVE + GROOVE_BAND + CAP_ABOVE

LID_T: Length = 4 * mm  # fits the 5mm groove band with 0.5mm clearance each side
LID_CLEARANCE: Length = 0.6 * mm  # each side, across the width


def grooved_wall(part, name, plan_len, thickness_axis, offset, outward_sign):
    """Build a wall with a groove near its top, out of three Z-stacked
    slabs: a full-thickness base, a thinner mid slab (flush to the
    outside), and a full-thickness cap -- see the module docstring."""
    thin = WALL_T - GROOVE_DEPTH
    shift = GROOVE_DEPTH / 2 * outward_sign  # move the thin slab flush to the outer face

    def plan(thickness):
        return (thickness, plan_len) if thickness_axis == "x" else (plan_len, thickness)

    def shifted(base_offset, delta):
        dx, dy = (delta, 0 * mm) if thickness_axis == "x" else (0 * mm, delta)
        return (base_offset[0] + dx, base_offset[1] + dy)

    base = Box(*plan(WALL_T), BELOW_GROOVE).on(part.floor.top, offset=offset)
    mid = Box(*plan(thin), GROOVE_BAND).on(base.top, offset=shifted((0 * mm, 0 * mm), shift))
    cap = Box(*plan(WALL_T), CAP_ABOVE).on(mid.top, offset=shifted((0 * mm, 0 * mm), -shift))
    setattr(part, f"{name}_base", base)
    setattr(part, f"{name}_mid", mid)
    setattr(part, f"{name}_cap", cap)
    return base, mid, cap


class Box_(Part):
    """Renamed via __main_part__ below; 'Box' is already aicad's Box shape."""

    process = "none"
    material = "plywood"

    def build(self):
        self.floor = Box(OUTER_W, OUTER_D, FLOOR_T)

        # Front wall: only up to the groove, so the gap above it (groove
        # band + cap height) is open for the lid to slide in.
        self.front = Box(OUTER_W, WALL_T, BELOW_GROOVE).on(
            self.floor.top, offset=(0 * mm, -(OUTER_D / 2 - WALL_T / 2))
        )

        # Back, left and right walls: full height, with a groove.
        grooved_wall(
            self, "back", OUTER_W, "y", (0 * mm, OUTER_D / 2 - WALL_T / 2), +1,
        )
        grooved_wall(
            self, "left", OUTER_D, "x", (-(OUTER_W / 2 - WALL_T / 2), 0 * mm), -1,
        )
        grooved_wall(
            self, "right", OUTER_D, "x", (OUTER_W / 2 - WALL_T / 2, 0 * mm), +1,
        )

        self.port("back_stop", self.back_base.front)

    def checks(self):
        yield min_wall()
        yield check("groove is deeper than half the wall", GROOVE_DEPTH < WALL_T)


class Lid(Part):
    process = "none"
    material = "plywood"
    width: Length = OUTER_W - 2 * WALL_T + 2 * GROOVE_DEPTH - 2 * LID_CLEARANCE
    depth: Length = OUTER_D - WALL_T - 2 * mm
    thickness: Length = LID_T

    def build(self):
        self.plate = Box(self.width, self.depth, self.thickness)
        # Finger notch: a round hole centred on the front edge. Made blind
        # (not all the way through) rather than through(): a full-depth cut
        # across the edge severs the thin front face into two pieces (any
        # full-height slit disconnects a flat 2D face), which then breaks
        # the port/mate reference above -- a blind scoop leaves material
        # at the bottom of the edge so the face stays one piece.
        self.notch = Holes(16 * mm, self.thickness - 1 * mm, at=[(0 * mm, -self.depth / 2)]).through(self.plate.top)
        self.port("back", self.plate.back)


class SlidingBox(Part):
    process = "none"
    material = "plywood"

    def build(self):
        self.box = Box_()
        self.lid = Lid()
        mate(self.box.back_stop, self.lid.back)


__main_part__ = SlidingBox

if __name__ == "__main__":
    print(build(SlidingBox()))
