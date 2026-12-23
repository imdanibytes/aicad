# Castings: decision rules

## The pull and the parting

- Lay the part in the sand so that its largest section is the parting line
  and it narrows both ways from it. A flat-bottomed part parts at its
  bottom: the whole of it is in one half, and the bottom is flat sand.
- A face that leans back under another needs a core or a loose piece. Turn
  the part, or open the hollow downwards, before adding either.
- `pull_direction = (0, 0, 1)` on the class is a flat parting wherever the
  up- and down-facing faces meet. `mould = Mould.two_plate(pull,
  parting=...)` (`from aicad.kits.formed import Mould`) states the line.

## Walls, ribs and sections

- Choose one wall and keep to it. A stronger part is a deeper rib, not a
  thicker wall.
- A rib is a little thinner than the wall it stands on, so it cools with
  it, and it is drafted both sides.
- Ribs meet the wall staggered or in a T. A cross of four makes a lump.
- A boss for a screw is about twice the hole across, and a rib ties it to
  the nearest wall.

## Machined pads

- What is machined stands proud by a few millimetres: the cutter runs off
  its edge, and the rough face round it is never touched.
- A base is machined on its rim or on pads at the corners, never all over.
- `self.machined(face)` carries the shop's allowance; a hole is drilled
  without a mark; `self.cored(hole)` is one the foundry casts.

## The look

- Radii come in a family of about three: large where walls flow into each
  other, half that on the outside edges, small round a pad.
- Machined faces and bores are the only crisp edges. The contrast is what
  makes a casting look like one.
- Render from below as well: a hollow underside with ribs is the usual
  sign of a real casting, and a solid one of a block.
- Where a fillet fails, the shape is asking for it to be drawn: loft or
  skin the two walls into one rather than leaving the corner sharp.
