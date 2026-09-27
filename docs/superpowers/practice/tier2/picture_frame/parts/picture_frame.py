"""5x7 inch picture frame, oak (woodwork, process none). Four rails forming
a closed rectangular ring, a rebate at the back for glass/mat/print/backing,
and a hanging slot on the back of the top rail.

    uv run aicad build practice/picture_frame/parts/picture_frame.py

The rails are NOT separate parts. Child Part instances have no .on() (only
plain features do), and mate() has no offset argument (confirmed by trying
both -- see the errors kept in this file's history / the report), so there
is no way in aicad today to assemble four independently-placed sibling
Parts into a rectangle. The whole frame is one Part instead, and the four
rails are Box features chained corner-to-corner with .on(), which DOES
reorient a box to match whatever face it's attached to (remapping its local
x/y/z to the target face's own two in-plane axes plus its normal) -- so
90-degree corners are achievable this way even though there is no explicit
rotate.

Mitres are NOT achievable at all: there is no Chamfer, no arbitrary-angle
placement, and no polygon/sketch/extrude primitive, only axis-aligned Box
faces. So corners here are square butt joints (each rail's end face flush
against the next rail's side), not 45-degree mitres. That is the single
biggest mismatch with a conventional picture frame, whose defining feature
is the mitred corner.

The rebate is built by ADDING a narrower, raised "face" lip on the outer
part of each backing rail (not by cutting a pocket -- there's no generic
rectangular subtract, only Holes() for round holes and Shell() for a
uniform offset shell), leaving the inner strip of the backing exposed as
the shelf that carries the glass/mat/print/backing stack.

The hanging slot is, again, not a real slot: two separate round holes
stand in for it, for the same invalid-solid reason as the other Tier 2
parts (overlapping Holes() fail the cut instead of merging).
"""
from aicad import Box, Holes, Length, Part, build, check, min_wall, mm

RAIL: Length = 20 * mm       # visible frame width (outer edge to opening)
BASE_T: Length = 6 * mm      # backing thickness (full rail width)
FACE_H: Length = 9 * mm      # raised face lip height (the rebate depth)
REBATE: Length = 8 * mm      # exposed inner shelf width, for glass+mat+print+backing
LIP: Length = RAIL - REBATE  # face lip width
SHIFT: Length = REBATE / 2   # lip's shift toward the outer edge vs. the backing's centreline

OPENING_W: Length = 127 * mm  # 5 inches
OPENING_H: Length = 178 * mm  # 7 inches
OUTER_H: Length = OPENING_H + 2 * RAIL


class PictureFrame(Part):
    process = "none"
    material = "oak"

    def build(self):
        # The backing ring: four rails, full RAIL width, BASE_T thick.
        self.left = Box(RAIL, OUTER_H, BASE_T)
        self.bottom = Box(RAIL, BASE_T, OPENING_W).on(self.left.right, offset=(-(OUTER_H / 2 - RAIL / 2), 0 * mm))
        self.top_rail = Box(RAIL, BASE_T, OPENING_W).on(self.left.right, offset=(OUTER_H / 2 - RAIL / 2, 0 * mm))
        self.right = Box(OUTER_H, BASE_T, RAIL).on(self.bottom.top, offset=(OUTER_H / 2 - RAIL / 2, 0 * mm))

        # The face lip: narrower (LIP wide, not RAIL), stacked BASE_T -> +FACE_H,
        # shifted SHIFT towards the outer edge so the inner REBATE-wide strip
        # of each backing rail stays exposed as the rebate shelf.
        self.left_lip = Box(LIP, OUTER_H, FACE_H).on(self.left.top, offset=(-SHIFT, 0 * mm))
        self.bottom_lip = Box(OPENING_W, LIP, FACE_H).on(self.bottom.back, offset=(0 * mm, -SHIFT))
        self.top_lip = Box(OPENING_W, LIP, FACE_H).on(self.top_rail.back, offset=(0 * mm, SHIFT))
        self.right_lip = Box(LIP, OUTER_H, FACE_H).on(self.right.back, offset=(SHIFT, 0 * mm))

        # Hanging slot, approximated (see module docstring) as two round
        # holes through the back of the top rail.
        gap = 12 * mm
        self.hang_holes = Holes(6 * mm, at=[(-gap / 2, 0 * mm), (gap / 2, 0 * mm)]).through(self.top_rail.front)

        self.port("opening_back", self.bottom.front)

    def checks(self):
        yield min_wall()
        yield check("rebate is wide enough for 2mm glass + mat + print + 3mm backing", REBATE >= 6 * mm)
        yield check("face lip leaves a rebate shelf", LIP < RAIL)


if __name__ == "__main__":
    print(build(PictureFrame()))
