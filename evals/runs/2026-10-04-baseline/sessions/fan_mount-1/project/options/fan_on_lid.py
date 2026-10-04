"""Option B for the fan: the 40mm fan hung under the lid, over the board, blowing down onto it; the end wall is left as it was.

Compared with the end-wall mount in parts/fan_case.py (`aicad compare`): the lid carries the fan, so the lid's screws
come out with the fan's lead attached. Kept out of parts/, since the chosen design is the one `aicad test` builds.
"""
from aicad import USB_C, Cut, Datum, Extrude, Holes, Length, Sketch, clearance, deg, joint, mm, no_interference
from aicad.kits.electronics import Plug
from parts.fan_case import Case, ControlBoard, Fan, FanCase, Lid, four


class PlainCase(Case):
    """The case with no fan opening in its end wall."""

    wall_fan = False


class FanLid(Lid):
    """The lid with the fan's bore through the plate and the fan's four screw holes, over the board's middle."""

    fan_size: Length = 40 * mm
    fan_bore: Length = 38 * mm
    fan_pitch: Length = 32 * mm
    fan_x: Length = 17.5 * mm  # in the lid's own axes (it is turned over onto the case): the board's middle, -17.5mm

    def build(self):
        super().build()
        # a round hole in a plate that prints face down: no overhang
        self.fan_bore_cut = Extrude(Sketch.circle(self.fan_bore / 2).on(self.plate.bottom, offset=(self.fan_x, 0 * mm)),
                                    self.thickness, cut=True)
        self.fan_holes = Holes(clearance(self.bolt),
                               at=[(u + self.fan_x, v) for u, v in four(self.fan_pitch, self.fan_pitch)]
                               ).through(self.plate.bottom)
        # the fan's seat on the plate's inside face: a frame, since the notches split that face and a Holes takes none
        self.fan_plane = Datum.frame(at=(self.fan_x, 0 * mm, self.thickness), normal="+z")
        self.port("fan_screws", self.fan_holes, hardware=self.bolt)
        self.port("fan_seat", self.fan_plane, load="up")  # the fan hangs from its screws, away from the face


class FanOnLid(FanCase):
    def build(self):
        self.pcb = ControlBoard()
        self.fan = Fan()
        board_x = -self.width / 2 + self.wall + self.usb_gap + self.pcb.width / 2
        self.case = PlainCase(width=self.width, depth=self.depth, height=self.height - self.lid_t, wall=self.wall,
                              standoff=self.standoff, boss_d=self.boss_d, hole_dx=self.pcb.hole_dx,
                              hole_dy=self.pcb.hole_dy, board_x=board_x, vent_x=board_x)
        self.lid = FanLid(width=self.width, depth=self.depth, thickness=self.lid_t, wall=self.wall,
                          boss_d=self.boss_d, fan_size=self.fan.size, fan_bore=self.fan.bore,
                          fan_pitch=self.fan.pitch, fan_x=-board_x)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)
        joint(self.case.rim, self.lid.seat)
        joint(self.lid.fan_seat, self.fan.seat, turn=0 * deg)
        clear = 0.3 * mm
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear,
                         counterbore=USB_C.tip_length)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.fan, self.pcb)
        yield no_interference(self.fan, self.case)
        yield no_interference(self.lid, self.pcb)
        yield no_interference(self.lid, self.plug)


__main_part__ = FanOnLid
