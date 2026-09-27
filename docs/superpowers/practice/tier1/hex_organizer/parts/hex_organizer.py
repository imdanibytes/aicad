"""A block holding a row of metric hex keys (1.5, 2, 2.5, 3, 4, 5, 6mm),
each hole sized to the key's across-corners (circumscribed) diameter plus
clearance, with a chamfered entry to guide the key in.

Honest approximation, twice over: aicad's public API has no hexagon /
polygon primitive, only round Holes, Box, Cylinder, Fillet and Shell -- so
each socket is a round hole sized to the key's across-corners diameter
(the smallest circle the hex cross-section fits inside). That is bigger
than a real hex socket, and a round hole does not index the key's flats,
so the key can spin in its hole; a genuinely snug socket needs a hexagonal
cut aicad cannot express. Second, there is no chamfer feature (edge
bevel), and Fillet only takes edges_between two named faces, which a round
hole's own rim does not offer here -- so the "chamfered entry" is left
off; the closest true substitute would be a small round countersink,
which also isn't available (see practice/REPORT.md)."""
from aicad import Box, Holes, Length, Part, build, check, min_wall, mm

# (label, across-flats size in mm)
KEYS = [("1_5", 1.5), ("2", 2), ("2_5", 2.5), ("3", 3), ("4", 4), ("5", 5), ("6", 6)]
ACROSS_CORNERS = 1 / 0.8660254  # circumscribed / across-flats, for a regular hexagon


class HexOrganizer(Part):
    clearance: Length = 0.3 * mm
    depth: Length = 25 * mm  # hole depth (blind)
    block_height: Length = 30 * mm
    pad: Length = 5 * mm  # block margin around the row of holes
    gap: Length = 4 * mm  # minimum wall between adjacent holes

    def build(self):
        diameters = [round(size * ACROSS_CORNERS + float(self.clearance / mm), 3) * mm for _, size in KEYS]
        xs = []
        x = 0 * mm
        for i, d in enumerate(diameters):
            if i == 0:
                x = d / 2
            else:
                x += diameters[i - 1] / 2 + self.gap + d / 2
            xs.append(x)
        width = xs[-1] + diameters[-1] / 2 + self.pad
        block_width = width + self.pad
        self.block = Box(block_width, self.depth + self.pad, self.block_height)
        centers = [(x - block_width / 2, 0 * mm) for x in xs]
        # Holes() takes one diameter (and one depth) shared by every point in
        # `at`, so with seven different sizes each socket is its own feature.
        for (label, size), d, at in zip(KEYS, diameters, centers):
            setattr(self, f"hole_{label}", Holes(d, self.depth, at=[at]).through(self.block.top))

    def checks(self):
        yield min_wall()
        yield check("block covers the whole row", self.block_height > self.depth)


if __name__ == "__main__":
    print(build(HexOrganizer()))
