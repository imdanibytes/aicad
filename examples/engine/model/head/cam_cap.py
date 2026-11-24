"""A camshaft bearing cap: aluminium (EN AC-42100), cast and machined all over (its joint face, its sides, its bolt
seats and, line bored with the head, its half of the journal's bore: H7). Two M6 bolts into the saddle under it. Its
own axes: the joint face at z 0 on the cam's axis, the cap above it, the bore along x. A front cap (`nose` over 0)
runs on through the head's front wall: its nose fills the wall's slot over the shaft to the cam cover's face (`rise`
over the cap), holding the bore's top half where the shaft passes out to its pulley, so the shaft lifts out with the
caps off."""
from aicad import M6, Box, Datum, Extrude, Holes, Length, Part, Sketch, hole, mm
from model.head.dims import CAP_BOLT_DY, CAP_H, SADDLE_HALF
from model.valvetrain.dims import JOURNAL_D, JOURNAL_FIT


class CamCap(Part):
    process = "cast"
    material = "aluminium_a356"
    width: Length = 18 * mm
    nose: Length = 0 * mm  # how far it runs on ahead (-x) of its saddle, through the front wall
    rise: Length = 0 * mm  # how far its nose stands over the cap's top (up to the cam cover's face)

    def build(self):
        self.body = Box(self.width, 2 * SADDLE_HALF * mm, CAP_H * mm)
        if self.nose.value > 0:
            self.front = Box(self.nose, 2 * SADDLE_HALF * mm, CAP_H * mm + self.rise).at(
                -(self.width + self.nose) / 2, 0 * mm, 0 * mm)
        self.bore_at = Datum.frame(at=(self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.bore = Extrude(Sketch.circle(JOURNAL_D / 2 * mm).on(self.bore_at), self.width + self.nose, cut=True)
        self.fit(self.bore, JOURNAL_FIT[1])
        self.bolts = Holes(hole.clearance(M6), at=[(0 * mm, CAP_BOLT_DY * mm), (0 * mm, -CAP_BOLT_DY * mm)]
                           ).through(self.body.top)
        faces = [self.body.top, self.body.bottom, self.body.side["+u"], self.body.side["-u"], self.body.side["+v"],
                 self.body.side["-v"], self.bore]
        if self.nose.value > 0:  # the nose's faces against the wall's slot and under the cover's gasket
            faces += [self.front.top, self.front.bottom, self.front.side["-u"], self.front.side["+u"],
                      self.front.side["+v"], self.front.side["-v"]]
        self.machined(*faces)
