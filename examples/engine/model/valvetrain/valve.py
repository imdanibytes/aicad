"""A poppet valve: its stem (ground, the class `stem_fit` in its guide), the collets' groove under its tip, the tulip
and its head, a 45deg seat face over a 1mm margin. Turned and ground from one bar, about its own z: the tip at z 0,
the stem down its own -z, the head's face (the combustion face, in the roof's plane when shut) at z -`length`.

The two classes (`IntakeValve`, `ExhaustValve`) differ in head, length, steel and stem class."""
from aicad import Datum, Part, Revolve, Sketch, mm
from model.dims import STEM_D
from model.valvetrain.dims import (
    COLLET_GROOVE_D,
    COLLET_L,
    RETAINER_TOP,
    SEAT_FACE,
    SEAT_MARGIN,
)

SEAT_GAP = 0.02  # mm: the head's margin and seat face drawn this far inside the insert's (radially)
STEM = 5    # the profile's segments: the stem's ground length, the combustion face
FACE = 9
SEAT = 7    # the 45deg seat face


def profile(head_d: float, throat: float, length: float):
    """The half section in (radius, z), from the tip's centre round to the face's."""
    rs, rg = STEM_D / 2, COLLET_GROOVE_D / 2
    rh, rt = head_d / 2 - SEAT_GAP, throat / 2 - SEAT_GAP  # drawn just clear of its insert (the lapped line not drawn)
    g0, g1 = -RETAINER_TOP, -(RETAINER_TOP + COLLET_L)
    seat_top = -(length - SEAT_MARGIN - SEAT_FACE)
    neck = seat_top + 18.0  # the tulip starts 18mm over the seat face's top
    return (Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((rs * mm, 0 * mm))
            .line_to((rs * mm, g0 * mm))
            .line_to((rg * mm, g0 * mm))
            .line_to((rg * mm, g1 * mm))
            .line_to((rs * mm, g1 * mm))
            .line_to((rs * mm, neck * mm))
            .spline_through([((rs + 0.25 * (rt - rs)) * mm, (neck - 12.0) * mm), (rt * mm, seat_top * mm)],
                            start_tangent=(0, -1), end_tangent=(1, -0.35))
            .line_to((rh * mm, (seat_top - SEAT_FACE) * mm))
            .line_to((rh * mm, -length * mm))
            .line_to((0 * mm, -length * mm))
            .close())


class Valve(Part):
    process = "turn"
    material = "steel"
    head_d = 30.0
    throat = 26.0
    length = 100.0
    stem_fit = "e7"

    def build(self):
        self.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.body = Revolve(profile(self.head_d, self.throat, self.length).on(self.xz))
        self.fit(self.body.side[STEM], self.stem_fit)
        self.port("tip", self.body.side[0])
        self.port("face", self.body.side[FACE])
