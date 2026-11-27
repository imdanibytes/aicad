"""The case: stainless sheet metal, the chassis, the side panels, the top cover, the fascia, the back panel, four feet,
the drip tray and its grate. Parts are placed in the machine's axes."""
from aicad import Assembly, mm
from aicad.kits import mech

from model.case.back_panel import BackPanel
from model.case.chassis import Chassis
from model.case.dims import FOOT_X, FOOT_Y, TRAY_FRONT, TRAY_LEN, TRAY_PULL
from model.case.drip_grate import DripGrate
from model.case.drip_tray import DripTray
from model.case.foot import Foot
from model.case.front_fascia import FrontFascia
from model.case.side_panel import SidePanel
from model.case.top_cover import TopCover
from model.dims import BASE_TOP, FOOT_H, HALF_W, SHEET, SIDE_LIP, TOP_Z, TRAY_H


class Case(Assembly):
    def build(self):
        self.chassis = Chassis().at(0 * mm, 0 * mm, FOOT_H * mm)
        self.side_left = SidePanel().at((-HALF_W + SHEET / 2) * mm, 0 * mm, (FOOT_H + SIDE_LIP) * mm)
        self.side_right = SidePanel().at((HALF_W - SHEET / 2) * mm, 0 * mm, (FOOT_H + SIDE_LIP) * mm)
        self.top_cover = TopCover().at(0 * mm, 0 * mm, (TOP_Z - SHEET) * mm)
        self.front_fascia = FrontFascia()
        self.back_panel = BackPanel()
        self.feet = [Foot().at(x * mm, y * mm, 0 * mm) for x in (-FOOT_X, FOOT_X) for y in (-FOOT_Y, FOOT_Y)]
        self.drip_tray = DripTray().at(0 * mm, (TRAY_FRONT + TRAY_LEN / 2) * mm, BASE_TOP * mm)
        self.drip_grate = DripGrate().at(0 * mm, (TRAY_FRONT + TRAY_LEN / 2) * mm, (BASE_TOP + TRAY_H) * mm)
        self.port("left_outer", self.chassis.left_outer)
        self.port("right_outer", self.chassis.right_outer)
        self.port("back_outer", self.back_panel.outer)
        self.port("grate_top", self.drip_grate.top)
        # the drip tray slides out of the front on the chassis, its grate on it
        self.tray_slide = mech.Slide(self.drip_tray, along="-y", range=(0 * mm, TRAY_PULL * mm), carried=[self.drip_grate],
                                     rides=[self.chassis])
        self.port("tray_travel", self.tray_slide)
