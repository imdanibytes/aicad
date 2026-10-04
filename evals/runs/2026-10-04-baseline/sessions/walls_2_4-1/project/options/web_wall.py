"""The option the 2.4mm design did not take: the socket's wall thinned from inside to a 1.2mm web (the 2mm-wall
design's way), the plug cutting the opening through the web, no counterbore. With the wall 2.4mm the socket's mouth is 1.6mm
behind the outside, past the web's 1.2mm, so it does not pass: `opening-too-small` warns and the mouth check fails.
Kept out of parts/ (it cannot build clean):
`aicad compare parts/board_enclosure.py --option "web options/web_wall.py"`."""
from aicad import USB_C, Cut, Length, joint, deg, mm
from aicad.kits.electronics import Plug
from parts.board_enclosure import BoardEnclosure, Case, Lid
from parts.logger_board import LoggerBoard


class WebWall(BoardEnclosure):
    web: Length = 1.2 * mm  # the wall left in front of the socket

    def build(self):
        self.pcb = LoggerBoard(bolt=self.bolt)
        inner_l = self.pcb.width + self.usb_gap + self.end_gap
        inner_w = self.pcb.depth + 2 * self.side_gap
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(inner_l=inner_l, inner_w=inner_w, height=board_top + self.headroom, wall=self.wall,
                         pocket=self.wall - self.web, standoff=self.standoff, boss_d=self.boss_d,
                         hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         board_x=self.usb_gap + self.pcb.width / 2 - inner_l / 2, socket_at=board_top + 3.26 * mm / 2,
                         insert=self.insert)
        self.lid = Lid(inner_l=inner_l, inner_w=inner_w, wall=self.wall, boss_d=self.boss_d, bolt=self.bolt)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)


__main_part__ = WebWall
