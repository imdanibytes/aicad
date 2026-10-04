"""Option E for the Pi case: the same case, but each socket's pocket in the wall is pointed (a 45deg roof over the
socket's top, as housing-electronics' sensor box does) instead of running up through the rim. Kept out of parts/ so
`aicad test` does not build it; `aicad compare parts/pi_case.py --option "pointed options/pi_case_pointed.py"`
compares them."""
from aicad import Extrude, Sketch, mm
from parts.pi_case import FRONT_ROW, PI_D, PI_W, RIGHT_ROW, Case, PiCase, pointed


class PointedCase(Case):
    def pockets(self, board_top):
        z_low = board_top - 0.5 * mm
        front = self.cavity.inner(self.body.front)  # n +y, u -x, v +z
        for name, x, sw, sh, _depth, _zc in FRONT_ROW:
            xc = self.board_x - PI_W / 2 + x
            rect_h = board_top + sh + 0.5 * mm - z_low  # to just over the socket's top, then a 45deg point
            v = z_low + rect_h / 2 - (self.wall + self.height) / 2
            self.add(f"pocket_{name}", Extrude(pointed(sw + 1 * mm, rect_h).on(front, offset=(-xc, v)),
                                               self.wall - self.web, cut=True))
        right = self.cavity.inner(self.body.right)  # n -x, u -y, v +z
        for name, y, sw, sh, _depth, _zc in RIGHT_ROW:
            yc = self.board_y - PI_D / 2 + y
            rect_h = board_top + sh + 0.5 * mm - z_low
            v = z_low + rect_h / 2 - (self.wall + self.height) / 2
            self.add(f"pocket_{name}", Extrude(pointed(sw + 1 * mm, rect_h).on(right, offset=(-yc, v)),
                                               self.wall - self.web, cut=True))


class PiCasePointed(PiCase):
    def make_case(self, **kw):
        return PointedCase(**kw)


__main_part__ = PiCasePointed
