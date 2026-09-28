"""A plywood box with a sliding lid's grooves: a shelled box whose back,
left and right walls carry a groove near the top, and whose front wall is
cut down to the grooves so the lid slides in (Tier 2 practice, redone in
M2a: each groove is one rect cut, where the practice part stacked three
slabs per wall).

Each groove is sketched on the wall's outer face, `lift`ed back into the
wall (a negative lift moves the sketch against the face's n) and cut into
the cavity, so it stays put however the shell's inner faces are named."""
from aicad import Box, Extrude, Length, Part, Shell, Sketch, check, mm

OUTER_W = 150 * mm
OUTER_D = 100 * mm
HEIGHT = 40 * mm
WALL = 6 * mm
GROOVE_DEPTH = 3 * mm
GROOVE_BAND = 5 * mm
CAP = 8 * mm  # wall above the groove


class SlidingBox(Part):
    process = "none"
    material = "plywood"

    def build(self):
        self.body = Box(OUTER_W, OUTER_D, HEIGHT)
        self.hollow = Shell(self.body.top, WALL)
        # A negative lift moves the sketch against the face's n, into the wall: the sketch plane lies
        # WALL - GROOVE_DEPTH inside the outer face, and the cut runs on along -n (inward) through the rest of
        # the wall into the cavity. The groove is anchored to the outer face's nominal frame, not to the
        # shell's inner faces. (A cut sketched on the inner face itself would need no lift.)
        lift = -(WALL - GROOVE_DEPTH)
        band_v = HEIGHT / 2 - CAP - GROOVE_BAND / 2  # the groove's centre above each wall face's centre
        depth = GROOVE_DEPTH + 1 * mm  # the wall left to cut, plus 1mm into the cavity
        # body.back: n +y, u -x, v +z; the groove runs into the side walls' grooves
        self.back_groove = Extrude(
            Sketch.rect(OUTER_W - 2 * WALL + 2 * GROOVE_DEPTH, GROOVE_BAND).on(
                self.body.back, offset=(0 * mm, band_v), lift=lift),
            depth, cut=True,
        )
        # the side grooves run from beyond the front to the back groove: y from -OUTER_D/2 - 1mm to the back
        # groove's far side (OUTER_D/2 - WALL + GROOVE_DEPTH)
        y0, y1 = -OUTER_D / 2 - 1 * mm, OUTER_D / 2 - WALL + GROOVE_DEPTH
        side = Sketch.rect(y1 - y0, GROOVE_BAND)
        # body.left: n -x, u -y; body.right: n +x, u +y
        self.left_groove = Extrude(side.on(self.body.left, offset=(-(y0 + y1) / 2, band_v), lift=lift), depth,
                                   cut=True)
        self.right_groove = Extrude(side.on(self.body.right, offset=((y0 + y1) / 2, band_v), lift=lift), depth,
                                    cut=True)
        # the front wall cut down to the grooves' floor, 3mm into each side wall as the grooves are
        # (body.front: n -y, u +x, v +z)
        drop = CAP + GROOVE_BAND + 1 * mm
        self.entry = Extrude(
            Sketch.rect(OUTER_W - 2 * WALL + 2 * GROOVE_DEPTH, drop).on(
                self.body.front, offset=(0 * mm, HEIGHT / 2 - CAP - GROOVE_BAND + drop / 2)),
            WALL + 1 * mm, cut=True,
        )

    def checks(self):
        yield check("the groove leaves most of the wall", GROOVE_DEPTH < WALL)
