"""Option 2 of the wall hook: the same J with a straight arm and a square elbow,
kept out of parts/ so that `aicad test` builds only the chosen design."""
from aicad import Sketch, mm

from parts.wall_hook import WallHook


class StraightHook(WallHook):
    def outline(self):
        reach = self.plate + self.seat_len + self.tip
        top = self.arm + self.tip_rise
        return (
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((reach, 0 * mm), key="foot")
            .line_to((reach, top), key="tip_outer").fillet(1.5 * mm)
            .line_to((reach - self.tip, top), key="tip_top").fillet(1.5 * mm)
            .line_to((reach - self.tip, self.arm), key="tip_inside").fillet(self.lip_corner)
            .line_to((self.plate, self.arm), key="seat").fillet(self.corner)
            .line_to((self.plate, self.height), key="front")
            .line_to((0 * mm, self.height), key="head")
            .close(key="back"))

    def tip_thick(self):
        return self.arm


__main_part__ = StraightHook
