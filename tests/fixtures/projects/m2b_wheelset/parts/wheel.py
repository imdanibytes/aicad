"""A 1:8 wheel, 115mm across the tread, revolved from its half-profile.

The profile is drawn on a plane through the axle axis, radius out along u
and the axle along v, from the bore at the back face: the hub, the web,
the rim, and the tread and flange contour (a flange 3.5mm deep with a
rounded tip and a throat radius, and a tread coned 1:20, measured at the
taping line 8.75mm from the back face). The back face, the flange's side,
faces the other wheel. A thin web with six lightening holes saves resin."""
from aicad import Datum, Extrude, Length, Part, Revolve, Sketch, check, mm, polar


class Wheel(Part):
    tread: Length = 115 * mm  # diameter at the taping line
    width: Length = 16.9 * mm  # back face to outer face
    flange_depth: Length = 3.5 * mm  # below the tread, at the taping line
    taping_line: Length = 8.75 * mm  # from the back face
    bore: Length = 24 * mm
    hub: Length = 36 * mm
    rim: Length = 5 * mm  # radial, under the tread
    web: Length = 5 * mm

    CONE = 20  # the tread falls 1 in 20 outward

    def build(self):
        rt, w = self.tread / 2, self.width
        tip = rt + self.flange_depth
        throat = 3.2 * mm  # where the flange face meets the tread, from the back face

        def tread_at(z):
            return rt - (z - self.taping_line) / self.CONE

        rim, hub, bore = rt - self.rim, self.hub / 2, self.bore / 2
        web0 = (w - self.web) / 2
        self.axial = Datum.frame(normal="-y")  # u radial (+x), v along the axle (+z): the back face at z = 0
        profile = (Sketch.path(start=(bore, 0 * mm))
                   .line_to((hub, 0 * mm), key="hub_back").fillet(0.5 * mm)
                   .line_to((hub, web0)).fillet(2 * mm)
                   .line_to((rim, web0), key="web_back").fillet(2 * mm)
                   .line_to((rim, 0 * mm)).fillet(0.5 * mm)
                   .line_to((tip, 0 * mm), key="back").fillet(0.5 * mm)
                   .line_to((tip, 1.8 * mm), key="flange_tip").fillet(1 * mm)
                   .line_to((tread_at(throat), throat), key="flange").fillet(1.9 * mm)
                   .line_to((tread_at(w), w), key="tread").fillet(0.6 * mm)
                   .line_to((rim, w), key="face").fillet(0.5 * mm)
                   .line_to((rim, w - web0)).fillet(2 * mm)
                   .line_to((hub, w - web0), key="web_front").fillet(2 * mm)
                   .line_to((hub, w)).fillet(0.5 * mm)
                   .line_to((bore, w), key="hub_front")
                   .line_to((bore, 0 * mm), key="bore")
                   .close())
        self.body = Revolve(profile.on(self.axial))
        pitch = (hub + rim) / 2
        self.lightening = Extrude(Sketch.circle(5 * mm).on(self.body.side["web_front"]).at_each(polar(6, pitch)),
                                  cut=True)
        self.port("back", self.body.side["hub_back"])  # the hub's inner face, square to the axle
        self.port("flange", self.body.side["flange"])  # the flange's running face, toward the tread

    def checks(self):
        yield check("the flange stands proud of the tread", self.flange_depth > 0 * mm)
        yield check("the web is inside the wheel's width", self.web < self.width)
