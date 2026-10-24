"""Probe X1: the whole router exploded by hand, one level deep (each sub-assembly as the unit it goes on as).

Router.build() copied with each direct child pulled back from its seat, against the way on that the fab pack's
build-order.md gives for the router's own section (steps 54-68). The cables are left out (fitted last); the clips come
with the part they are screwed to. The checks are off: this is only a picture.
"""
from aicad import *
from aicad.parts import Board, Clip, Foot

from lib.router_parts import BRACKET_Y, CONTROLLER, ControllerTray, FootBracket, Upright
from parts.router import (BACK_RUN, BASE_Y0, FEET, FRONT_RUN, TRAY_AT, UP_L, UP_R, X_C1, X_JOIN, X_Y, X_Z, Y_Z, Base,
                          Router, XStage, YStage)

D = {                          # world mm, against the way on (router section of build-order.md)
    "feet": (0, 0, 0),         # 54-58 along -z: the feet go down first
    "base": (0, 0, 90),        # 59 along -z: onto the feet's studs
    "y": (0, 0, 230),          # 60 along -z: onto the base, 8 x M5x16
    "x": (0, 0, 560),          # 61 along -z: the gantry (X with Z on it) stood on the base; no screw holds it yet
    "brackets_r": (110, 0, 230),  # 62-63 along -z: onto the base, against the right upright (pulled out to be seen)
    "left": (-260, 0, 560),    # 64 along +x: onto the beam's left end, 4 x M5x20
    "brackets_l": (-110, 0, 230),  # 65-66 along -z
    "tray": (0, 0, 160),       # 67 along -z
    "board": (0, 0, 230),      # 68 along -z: onto the tray's inserts
}


def at(key, x=0 * mm, y=0 * mm, z=0 * mm):
    dx, dy, dz = D[key]
    return x + dx * mm, y + dy * mm, z + dz * mm


class RouterExploded(Router):
    x_pos: Length = 150 * mm
    y_pos: Length = -150 * mm
    z_pos: Length = -40 * mm

    def build(self):
        self.base = Base().at(*at("base"))
        fx, fy, fz = D["feet"]
        self.feet = Foot("NEWPORT_M_SA2_FT_70").at_each([Pose(x + fx * mm, y + fy * mm, -12 * mm + fz * mm)
                                                         for x, y in FEET])
        self.y = YStage(pos=self.y_pos).at(*at("y", 0 * mm, 0 * mm, Y_Z), turn=90 * deg)
        self.x = XStage(z_pos=self.z_pos, pos=self.x_pos, end_mill=self.end_mill, insert=self.insert).at(
            *at("x", 0 * mm, X_Y, X_Z), axis="-y")
        self.left = Upright(x=UP_L, axis_z=X_Z, height=X_Z + 70 * mm).at(*at("left"))
        bl, br = D["brackets_l"], D["brackets_r"]
        self.brackets_l = FootBracket().at_each([Pose(UP_L + bl[0] * mm, y + bl[1] * mm, bl[2] * mm, 180 * deg)
                                                 for y in BRACKET_Y])
        self.brackets_r = FootBracket().at_each([Pose(UP_R + br[0] * mm, y + br[1] * mm, br[2] * mm)
                                                 for y in BRACKET_Y])
        self.tray = ControllerTray().at(*at("tray", *TRAY_AT, 0 * mm), turn=90 * deg)
        self.board = Board(spec=CONTROLLER)
        gap = (D["board"][2] - D["tray"][2]) * mm
        joint(self.tray.standoffs, self.board.mounting, offset=(0 * mm, 0 * mm, gap), turn=0 * deg)
        # the clips come with the part they are screwed to (build-order.md: "with drop", "with foot, x_cable_c1, ...")
        self.drop = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=205 * mm, z=285 * mm), along="z", fix="screw")
        self.foot = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_L + 30 * mm, y=140 * mm), along="y",
                         fix="screw")
        self.x_drop = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_R - X_JOIN[0], y=20 * mm), along="y",
                           fix="screw")
        self.x_corner = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_R - X_JOIN[0], y=FRONT_RUN + 45 * mm),
                             along="y", fix="screw")
        self.x_left = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-180 * mm, y=FRONT_RUN), along="x",
                           fix="screw")
        self.x_cable_c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=X_C1, y=BASE_Y0 + 5 * mm), along="x",
                               fix="screw")
        self.y_back = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=-175 * mm, y=BACK_RUN - 4.5 * mm), along="x")

    def checks(self):
        return iter(())


__main_part__ = RouterExploded
