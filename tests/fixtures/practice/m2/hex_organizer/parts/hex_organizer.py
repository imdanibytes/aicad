"""A hex-key organizer: a block with a row of hex pockets, one per key size, smallest at -x.

Each pocket is a hexagon across flats = key size + a clearance, and its depth grows with the key (12mm + 3mm
per mm of key size), so the keys stand at a height that sorts them by feel and by eye, which is the label (aicad
has no text). Mouths are chamfered to lead the key in. Printed as modelled, base down."""
from aicad import Chamfer, Extrude, Length, Part, Sketch, check, min_wall, mm


class HexOrganizer(Part):
    SIZES = (1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0)  # the keys, mm across flats
    clearance: Length = 0.3 * mm  # pocket over key, across flats
    web: Length = 4 * mm  # wall between pockets and at the ends
    depth: Length = 22 * mm  # front to back
    height: Length = 45 * mm
    floor: Length = 5 * mm
    base_depth: Length = 12 * mm  # a pocket's depth for a 0-size key
    per_size: Length = 3 * mm  # added pocket depth per mm of key size
    mouth: Length = 0.8 * mm  # the pocket's entry chamfer

    def flat(self, size):
        return size * mm + self.clearance

    def pocket_depth(self, size):
        return self.base_depth + self.per_size * size

    def build(self):
        flats = [self.flat(s) for s in self.SIZES]
        length = sum(flats, 0 * mm) + (len(flats) + 1) * self.web
        self.body = Extrude(Sketch.rect(length, self.depth), self.height)
        x = -length / 2 + self.web
        for i, (s, f) in enumerate(zip(self.SIZES, flats)):
            setattr(self, f"pocket_{i}", Extrude(
                Sketch.polygon(6, across_flats=f).on(self.body.end, offset=(x + f / 2, 0 * mm)),
                self.pocket_depth(s), cut=True))
            x = x + f + self.web
        self.mouths = Chamfer(self.mouth, edges_of=self.body.end)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.start)

    def checks(self):
        yield min_wall()
        yield check("the deepest pocket leaves a solid floor",
                    self.pocket_depth(max(self.SIZES)) <= self.height - self.floor)
        yield check("the widest pocket fits the block's depth with a wall each side",
                    self.flat(max(self.SIZES)) * 2 / 3 ** 0.5 + 2 * self.web <= self.depth)
        yield check("the mouth chamfer leaves the web between pockets", 2 * self.mouth < self.web)


__main_part__ = HexOrganizer
