"""The display: a 1:8 wheelset standing on two short rails at 179mm gauge
(1435mm full size, measured between the railheads' gauge faces).

The rails sit on datums either side of the track's centre line; the
wheelset is jointed above it at the height where each coned tread touches
its railhead's crown, with the flanges inside the railheads."""
import math

from aicad import Assembly, Datum, Length, check, joint, mm, no_interference
from parts.rail import Rail
from parts.wheelset import Wheelset


class Display(Assembly):
    gauge: Length = 179 * mm

    def build(self):
        self.left_rail = Rail()
        self.right_rail = Rail()
        self.wheelset = Wheelset()
        rail, wheel = self.left_rail, self.wheelset.left_wheel
        centre = self.gauge / 2 + rail.head / 2  # each rail's centre line
        self.left_bed = Datum.frame(at=(-centre, 0 * mm, 0 * mm))
        self.right_bed = Datum.frame(at=(centre, 0 * mm, 0 * mm))
        joint(self.left_bed, self.left_rail.seat)
        joint(self.right_bed, self.right_rail.seat)
        # The tread (coned 1 in CONE) touches the crown where their slopes agree, at angle atan(1 / CONE) from
        # the crown's top, just inside the rail's centre line: find that point, then the tread's radius there.
        slope = math.atan(1 / wheel.CONE)
        inside = rail.crown * math.sin(slope)
        contact = rail.height - rail.crown * (1 - math.cos(slope))
        across = centre - inside - self.wheelset.back_to_back / 2  # the contact from the wheel's back face
        radius = wheel.tread / 2 - (across - wheel.taping_line) / wheel.CONE
        self.axle_line = Datum.frame(at=(0 * mm, 0 * mm, contact + radius), normal="-x")
        joint(self.axle_line, self.wheelset.axis)

    def checks(self):
        yield no_interference(self.wheelset, self.left_rail)
        yield no_interference(self.wheelset, self.right_rail)
        yield check("the flanges have play inside the gauge", self.wheelset.back_to_back < self.gauge)


__main_part__ = Display
