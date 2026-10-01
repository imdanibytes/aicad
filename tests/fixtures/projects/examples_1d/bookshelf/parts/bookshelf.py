"""A bookshelf: five shelves held by four square corner legs, a back panel
against racking, and a cord hole in the bottom shelf.

The legs are built up in segments between the shelves, so each shelf sits on
the four leg tops below it and the posts read as four continuous legs."""
from aicad import Box, Holes, Length, Part, check, mm


class Bookshelf(Part):
    width: Length = 800 * mm
    depth: Length = 300 * mm
    height: Length = 1600 * mm  # floor to the top of the top shelf
    shelf_thickness: Length = 18 * mm
    leg: Length = 40 * mm  # square leg section
    foot: Length = 80 * mm  # floor to the underside of the bottom shelf
    back: Length = 6 * mm  # back panel: keeps the frame from racking
    cord_hole: Length = 35 * mm  # fits a standard cable grommet
    cord_inset: Length = 30 * mm  # bottom shelf's back edge to the hole centre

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
        self.cord = Holes(self.cord_hole, at=[(0 * mm, self.depth / 2 - self.cord_inset)]).through(shelf.top)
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
        # A sheet fixed to every shelf and leg can't shear into a parallelogram,
        # which four bare corner legs would. It runs from the bottom shelf's
        # underside to the top shelf's top. (It would be plywood, as its own
        # part, once mate() takes an offset; for now it is pine, like the frame.)
        span = self.height - self.foot
        self.back_panel = Box(self.width, span, self.back).on(
            self.shelf1.back, offset=(0 * mm, span / 2 - self.shelf_thickness / 2))

    def checks(self):
        yield check("a shelf gap takes a 300mm book", self.gap() >= 300 * mm)
