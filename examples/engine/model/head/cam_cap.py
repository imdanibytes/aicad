"""A camshaft bearing cap: aluminium (EN AC-42100), cast and machined all over (its joint face, its sides, its bolt
seats and, line bored with the head, its half of the journal's bore: H7). Two M6 bolts into the saddle under it. Its
own axes: the joint face at z 0 on the cam's axis, the cap above it, the bore along x."""
from aicad import M6, Box, Datum, Extrude, Holes, Length, Part, Sketch, hole, mm

from model.head.dims import CAP_BOLT_DY, CAP_H, SADDLE_HALF
from model.valvetrain.dims import JOURNAL_D, JOURNAL_FIT


class CamCap(Part):
    process = "cast"
    material = "aluminium_a356"
    width: Length = 18 * mm

    def build(self):
        self.body = Box(self.width, 2 * SADDLE_HALF * mm, CAP_H * mm)
        self.bore_at = Datum.frame(at=(self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.bore = Extrude(Sketch.circle(JOURNAL_D / 2 * mm).on(self.bore_at), self.width, cut=True)
        self.fit(self.bore, JOURNAL_FIT[1])
        self.bolts = Holes(hole.clearance(M6), at=[(0 * mm, CAP_BOLT_DY * mm), (0 * mm, -CAP_BOLT_DY * mm)]
                           ).through(self.body.top)
        self.machined(self.body.top, self.body.bottom, self.body.side["+u"], self.body.side["-u"],
                      self.body.side["+v"], self.body.side["-v"], self.bore)
