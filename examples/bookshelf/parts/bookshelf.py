"""A bookshelf: five shelves held by four square corner legs.

The legs are built up in segments between the shelves, so each shelf sits on
the four leg tops below it and the posts read as four continuous legs."""
from aicad import Box, Length, Part, check, mm


class Bookshelf(Part):
    width: Length = 800 * mm
    depth: Length = 300 * mm
    height: Length = 1600 * mm  # floor to the top of the top shelf
    shelf_thickness: Length = 18 * mm
    leg: Length = 40 * mm  # square leg section
    foot: Length = 80 * mm  # floor to the underside of the bottom shelf

    SHELVES = 5

    def gap(self) -> Length:
        """Clear height between one shelf's top and the next shelf's underside."""
        n = self.SHELVES
        return (self.height - self.foot - n * self.shelf_thickness) / (n - 1)

    def corners(self) -> list[tuple[Length, Length]]:
        u, v = self.width / 2 - self.leg / 2, self.depth / 2 - self.leg / 2
        return [(-u, -v), (u, -v), (u, v), (-u, v)]

    def build(self):
        shelf = Box(self.width, self.depth, self.shelf_thickness)
        self.shelf1 = shelf
        for c, at in enumerate(self.corners(), start=1):
            setattr(self, f"foot{c}", Box(self.leg, self.leg, self.foot).on(shelf.bottom, offset=at))
        for s in range(2, self.SHELVES + 1):
            posts = [Box(self.leg, self.leg, self.gap()).on(shelf.top, offset=at) for at in self.corners()]
            for c, post in enumerate(posts, start=1):
                setattr(self, f"leg{c}_{s - 1}", post)
            # the next shelf rests on the first post; offset from its centre to the shelf centre
            u, v = self.corners()[0]
            shelf = Box(self.width, self.depth, self.shelf_thickness).on(posts[0].top, offset=(-u, -v))
            setattr(self, f"shelf{s}", shelf)

    def checks(self):
        yield check("a shelf gap takes a 300mm book", self.gap() >= 300 * mm)
