"""A printed organizer for a set of hex keys: a block with a row of hexagonal
holes, one per key, each sized to its key, the block stepping up with the key
size, and every hole's entry chamfered.

Intake (given = from the task, assumed = my choice):
- purpose: keep a set of metric hex keys (Allen keys) upright on a bench, each
  in its own hole, where the right one can be found and pulled out (given:
  "a hex-key / screwdriver organizer"; "a row of holes sized to each tool");
- what it holds: the eight keys 1.5, 2, 2.5, 3, 4, 5, 6 and 8mm across the
  flats, short arm down (assumed: a standard metric set; no sizes were given;
  no screwdrivers, which would be round holes of the same kind);
- plain or fancy: plain, one printed part, no fixings (assumed);
- constraints: FDM, PLA (given), 0.4mm nozzle (assumed); it stands on a bench
  and is not carried or loaded (assumed): a stiff, cool, indoor part, which is
  what PLA is for (designing-for-fdm).

Options considered:
1. one block, its top stepping up with the key size (chosen): every hole is a
   pocket from the top, stopping above the bed; the step is the label (see
   below), and the larger key, whose short arm is longer, gets the deeper
   hole;
2. a plain flat-topped block with holes of one depth: simpler, but a row of
   alike holes tells nothing about which is which, and the deepest hole sets
   the block's height for every hole;
3. a rack with the keys lying on their sides in slots: less to print, but
   the keys fall out when knocked.
Chosen: 1, the conventional design the task names (holes sized to the tool,
labelled by depth or size, chamfered entries). aicad has no text, so the
labels the task mentions (a size engraved by each hole) cannot be written
into the model: the label is the stair itself, each hole one step higher and
deeper than the last, left to right, in the size order, and the sizes are
listed in this docstring and in `SIZES` below for the printer's slicer (a
sticker or a slicer's text modifier would be added there).

Printing (designing-for-fdm): bottom face on the bed, the block as it stands:
every hole is hexagonal and upright, so no round top or overhang; the holes
stop 3mm above the bed (a solid floor) and are cut down from the top, not a
Shell; a 0.5mm chamfer round the bed face.

Sizes: each hole is `fit(key, "clearance")` across the flats: the key plus the
project's 0.3mm printer allowance (a 4mm key gets a 4.3mm hole, which prints
about 4.1). Holes are 3mm apart (the wall between two) and 6mm from the ends
and sides. Each hole is 3mm shallower than its step is high."""
import math

from aicad import Chamfer, Datum, Extrude, Length, Part, Sketch, check, fit, min_wall, mm

SIZES = [1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0]  # metric hex keys, across the flats, mm (ISO 2936: assumed set)


class HexOrganizer(Part):
    wall: Length = 3 * mm  # between two holes: the riser sits half way, so each side keeps half
    margin: Length = 6 * mm  # from the end holes to the ends, and from every hole's corners to the sides
    base: Length = 20 * mm  # the first step's height
    rise: Length = 3 * mm  # each step above the one before
    floor: Length = 3 * mm  # solid under every hole's bottom
    entry: Length = 0.6 * mm  # the chamfer on each hole's rim

    def build(self):
        keys = [s * mm for s in SIZES]
        flats = [fit(k, "clearance") for k in keys]  # each hole across its flats
        # x of each hole's left side, and of each step's boundary (half way through the wall)
        left, x = [], self.margin
        for f in flats:
            left.append(x)
            x += f + self.wall
        length = x - self.wall + self.margin
        bounds = [0 * mm] + [left[i] + flats[i] + self.wall / 2 for i in range(len(flats) - 1)] + [length]
        heights = [self.base + i * self.rise for i in range(len(flats))]
        depth_y = 2 * self.margin + max(flats) * (2 / math.sqrt(3))  # the biggest hex's corners, across y
        # the stepped profile, in the x-z plane, drawn on a plane square to y (n -y, u +x, v +z), moved half the depth
        # to +y so the extrude along -y is centred on y = 0; its top rises with the key size, left to right
        self.side_plane = Datum.frame(at=(0 * mm, depth_y / 2, 0 * mm), normal="-y")
        n = len(flats)
        path = (Sketch.path(start=(0 * mm, 0 * mm)).line_to((length, 0 * mm), key="bottom")
                .line_to((length, heights[-1]), key="right"))
        for i in reversed(range(n)):
            path = path.line_to((bounds[i], heights[i]), key=f"top_{i}")
            if i > 0:
                path = path.line_to((bounds[i], heights[i - 1]), key=f"riser_{i}")
        self.body = Extrude(path.close(key="left").on(self.side_plane), depth_y)
        # one pocket per key, from its step's top down, each its own size and depth
        self.pockets = []
        for i in range(n):
            centre = left[i] + flats[i] / 2
            mid = (bounds[i] + bounds[i + 1]) / 2  # the step top's own centre, where an offset is measured from
            pocket = self.add(f"hole_{i}", Extrude(
                Sketch.polygon(6, across_flats=flats[i]).on(self.body.side[f"top_{i}"], offset=(centre - mid, 0 * mm)),
                heights[i] - self.floor, cut=True))
            self.pockets.append(pocket)
        for i in range(n):  # a 45deg lead-in on each rim
            self.add(f"entry_{i}", Chamfer(self.entry, edges_between=(self.body.side[f"top_{i}"], self.pockets[i].side)))
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.side["bottom"])  # against the first layer's flare

    def checks(self):
        yield min_wall()
        flats = [fit(s * mm, "clearance") for s in SIZES]
        yield check("every hole is its key's size plus 0.2 to 0.5mm (typical printed clearance)",
                    all(0.2 * mm <= f - s * mm <= 0.5 * mm for f, s in zip(flats, SIZES)))
        depth_y = 2 * self.margin + max(flats) * (2 / math.sqrt(3))
        tallest = self.base + (len(SIZES) - 1) * self.rise
        yield check("the block's depth is at least half its tallest step, so pulling a key does not tip it (typical)",
                    depth_y >= tallest / 2)
        yield check("a solid floor of 2mm or more under every hole (typical)", self.floor >= 2 * mm)
        yield check("each wall between two holes is 2mm or more, and half of it (what a riser leaves the lower "
                    "hole above its step) is at least min_wall 1.2mm",
                    self.wall >= 2 * mm and self.wall / 2 >= 1.2 * mm)
        yield check("the shallowest hole is 15mm deep or more, so a key's short arm sits upright (typical)",
                    self.base - self.floor >= 15 * mm)
        yield check("the entry chamfer leaves a flat of 0.5mm or more on the thinnest wall's top",
                    self.wall / 2 - self.entry >= 0.5 * mm)


__main_part__ = HexOrganizer
