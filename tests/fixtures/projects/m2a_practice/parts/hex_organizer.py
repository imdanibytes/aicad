"""A hex-key organizer: a block with three true hexagonal sockets, each a
hexagon cut (not a round hole sized to the corners), with a chamfered
entry to guide the key in (Tier 1 practice, redone in M2a)."""
from aicad import Box, Chamfer, Extrude, Length, Part, Sketch, min_wall, mm

# the key sizes (across flats) and where each socket sits along the block
KEYS = [(3 * mm, -18 * mm), (4 * mm, 0 * mm), (5 * mm, 18 * mm)]


class HexOrganizer(Part):
    process = "fdm"
    material = "pla"
    clearance: Length = 0.2 * mm
    depth: Length = 20 * mm

    def build(self):
        self.block = Box(60 * mm, 20 * mm, 25 * mm)
        for i, (across_flats, x) in enumerate(KEYS, start=1):
            hexagon = Sketch.polygon(6, across_flats=across_flats + self.clearance)
            socket = Extrude(hexagon.on(self.block.top, offset=(x, 0 * mm)), self.depth, cut=True)
            setattr(self, f"socket{i}", socket)
            setattr(self, f"entry{i}", Chamfer(0.5 * mm, edges_between=(self.block.top, socket.side)))

    def checks(self):
        yield min_wall()
