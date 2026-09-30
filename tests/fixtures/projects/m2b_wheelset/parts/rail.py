"""A short section of 60E1 flat-bottom rail at 1:8: 21.5mm tall, a 9mm
head, an 18.75mm foot.

The section is one mirrored half-profile, drawn from the middle of the foot
round to the middle of the crown: the foot with its toe radius and sloped
top, the web with its root fillets, the head with its sloped underside,
its side and its corner radius, and the crown (R300 full size). Extruded
along the track, the section's key names each face (`body.side[crown]`)."""
import math

from aicad import Datum, Extrude, Length, Part, Sketch, check, mm


class Rail(Part):
    length: Length = 50 * mm
    height: Length = 21.5 * mm
    head: Length = 9 * mm  # head width, gauge face to gauge face
    foot: Length = 18.75 * mm
    web: Length = 2.06 * mm
    crown: Length = 37.5 * mm  # crown radius

    def build(self):
        h, hw, fw, ww = self.height, self.head / 2, self.foot / 2, self.web / 2
        # u across the rail, v up; the rail runs along -n from y = length/2
        self.section = Datum.frame(at=(0 * mm, self.length / 2, 0 * mm), normal="-y")
        crown_drop = self.crown * (1 - math.cos(math.asin(hw / self.crown)))  # the crown's fall at the gauge face
        profile = (Sketch.path(start=(0 * mm, 0 * mm))
                   .line_to((fw, 0 * mm), key="base")
                   .line_to((fw, 1.45 * mm), key="toe").fillet(0.5 * mm)
                   .line_to((ww, 3.6 * mm), key="foot_top").fillet(1.5 * mm)
                   .line_to((ww, 14.3 * mm), key="web").fillet(1 * mm)
                   .line_to((hw, 15.3 * mm), key="under_head").fillet(0.4 * mm)
                   .line_to((hw, h - crown_drop), key="gauge").fillet(1.6 * mm)
                   .arc_to((0 * mm, h), radius=self.crown, key="crown")
                   .mirror("v"))
        self.body = Extrude(profile.on(self.section), self.length)
        self.port("seat", self.body.side["base"])  # the underside of the foot, on the sleeper
        self.port("gauge", self.body.side["gauge"])  # the head's +u side: laid facing the track's centre

    def checks(self):
        yield check("the head overhangs the web", self.web < self.head)
