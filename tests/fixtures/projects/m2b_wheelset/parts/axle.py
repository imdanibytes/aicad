"""A 1:8 axle, turned: a body between the wheels, a wheel seat each side
(the wheels press on over the journals), and a journal at each end for the
axleboxes. Revolved from a mirrored half-profile; it prints standing on
one end, 220mm tall, inside the Saturn 2's 250mm."""
from aicad import Datum, Length, Part, Revolve, Sketch, check, mm


class Axle(Part):
    back_to_back: Length = 170 * mm  # wheel back face to wheel back face
    seat_length: Length = 16.9 * mm  # a wheel's width
    seat: Length = 24 * mm
    body: Length = 22 * mm
    journal: Length = 16 * mm
    journal_length: Length = 8 * mm

    def build(self):
        inner = self.back_to_back / 2  # where each seat starts, from the middle
        outer = inner + self.seat_length
        end = outer + self.journal_length
        self.axial = Datum.frame(normal="-y")  # u radial (+x), v along the axle (+z), from its middle
        half = (Sketch.path(start=(self.body / 2, 0 * mm))
                .line_to((self.body / 2, inner), key="body")
                .line_to((self.seat / 2, inner), key="shoulder")
                .line_to((self.seat / 2, outer), key="seat")
                .line_to((self.journal / 2, outer), key="collar").fillet(0.5 * mm)
                .line_to((self.journal / 2, end), key="journal")
                .line_to((0 * mm, end), key="end")
                .line_to((0 * mm, 0 * mm))
                .mirror("u"))
        self.shaft = Revolve(half.on(self.axial))
        self.port("axis", self.origin)  # the axle's middle, n along it
        # each wheel's back face lands here, facing inward along the axle
        self.left_seat = Datum.frame(at=(0 * mm, 0 * mm, -inner), normal="-z")
        self.right_seat = Datum.frame(at=(0 * mm, 0 * mm, inner), normal="+z")
        self.port("left", self.left_seat)
        self.port("right", self.right_seat)

    def checks(self):
        yield check("the seat stands proud of the body", self.seat > self.body)
        yield check("a wheel passes over the journal", self.journal < self.seat)
