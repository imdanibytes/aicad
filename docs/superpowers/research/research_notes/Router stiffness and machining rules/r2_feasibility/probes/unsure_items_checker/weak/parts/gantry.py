"""R2 feasibility (unsure item 2), the cheap half: can today's aicad mount an MGN12 rail on a Misumi HFS5-4040 with
R1's T-nuts, and join a 4040 beam to two upright plates with one HBLFSN5 bracket at each end? A gantry alone: the
beam along x between two 15mm 6061 uprights, its front face (y -20) carrying one MGN12 over its upper slot (z +10) on
an HNTT5-3 under each rail hole, two MGN12H on it, an HBLFSN5 under each end of the beam (leg a on the beam's bottom
slot, leg b on the upright's inner face, an M5 tap there).

    aicad build parts/gantry.py --checks

The holds case's deflection=0.01mm is there to make it print the rigid-bound deflection (0.115mm at the load's port,
the 4040's catalog section, the brackets and nuts rigid blocks): it fails on purpose. Without it the case passes with
fixity-decides (each bracket is one M5 a leg: pinned, the beam turns about it).
"""
from aicad import *
from aicad import hole
from aicad.parts import MGN12, Bracket, Extrusion, Rail, TNut

L_IN, R_IN = -235 * mm, 230 * mm      # the uprights' inner faces: the beam between them
RAIL_L = 450 * mm
RAIL_X0 = -RAIL_L / 2
RAIL_Z = 10 * mm                      # over the front face's upper slot (slot_nx1)
LEG = 10 * mm                         # an HBLFSN5's hole from its corner's outside face (its hole_at)


class Upright(Part):
    """A 15 x 160 x 200 6061 plate, its inner face at `x_in` facing `side` (+1: +x), an M5 tap for a bracket's leg b."""

    process = "cnc"
    material = "aluminium_6061"
    x_in: Length = L_IN
    side = 1

    def build(self):
        self.body = Box(15 * mm, 160 * mm, 200 * mm).at(self.x_in - self.side * 7.5 * mm, 0 * mm, -180 * mm)
        self.inner = Datum.frame(at=(self.x_in, 0 * mm, 0 * mm), normal="+x" if self.side > 0 else "-x")
        self.taps = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=-10 * mm, z=-20 * mm - LEG)]).through(self.inner)
        self.foot_frame = Datum.frame(at=(self.x_in - self.side * 7.5 * mm, 0 * mm, -180 * mm), normal="-z")
        self.port("foot", self.foot_frame)


class UprightR(Upright):
    side = -1


class Gantry(Assembly):
    tip_h: Length = 150 * mm    # the holds case: 30N across the beam (+y) at a tip this far under the beam's axis

    def build(self):
        self.beam = Extrusion("HFS5-4040", length=R_IN - L_IN).at(L_IN, 0 * mm, 0 * mm, axis="+x")
        self.up_l = Upright(x_in=L_IN)
        self.up_r = UprightR(x_in=R_IN)
        # the rail on the front face, standing toward -y, its holes over the upper slot
        self.rail = Rail("MGN12", RAIL_L).at(RAIL_X0, -20 * mm, RAIL_Z, axis="-y")
        xs = [RAIL_X0 + h for h in MGN12.holes(RAIL_L)]
        # a slot port's v is the beam's own +z (global +x here), its origin mid-length (x -2.5)
        self.rail_nuts = TNut("HNTT5-3").on(self.beam.slot_nx1).at_each(
            [Pose(0 * mm, x + 2.5 * mm, 0 * mm) for x in xs])
        # one bracket under each end: leg a on the bottom slot (y -10; the slot's u is -x), leg b on the upright
        self.br_l = Bracket("HBLFSN5")
        joint(self.beam.slot_ny0, self.br_l.face_a, offset=(0 * mm, L_IN + LEG + 2.5 * mm, 0 * mm), turn=90 * deg)
        self.br_r = Bracket("HBLFSN5")
        joint(self.beam.slot_ny0, self.br_r.face_a, offset=(0 * mm, R_IN - LEG + 2.5 * mm, 0 * mm), turn=-90 * deg)
        self.nut_l = TNut("HNTT5-5").on(self.beam.slot_ny0, offset=(0 * mm, L_IN + LEG + 2.5 * mm))
        self.nut_r = TNut("HNTT5-5").on(self.beam.slot_ny0, offset=(0 * mm, R_IN - LEG + 2.5 * mm))

    def checks(self):
        yield screw_fits(M3, 8 * mm, through=self.rail.holes, into=self.rail_nuts)
        yield reach(self.rail.holes)
        for br, nut, up in ((self.br_l, self.nut_l, self.up_l), (self.br_r, self.nut_r, self.up_r)):
            yield screw_fits(M5, 10 * mm, through=br.holes_a, into=nut.thread)
            yield screw_fits(M5, 10 * mm, through=br.holes_b, into=up.taps)
            yield reach(br.holes_a)
            yield reach(br.holes_b)
        for other in (self.rail_nuts, self.nut_l, self.nut_r, self.br_l, self.br_r, self.rail, self.up_l, self.up_r):
            yield no_interference(self.beam, other)
        # the tip's 30N pushing the beam back (+y) at the rail, its lever tip_h under the beam: a torque about x
        load = Load(self.beam.slot_nx1, (0 * N, 30 * N, 0 * N), moment=(-30 * N * self.tip_h, 0 * N * m, 0 * N * m))
        yield holds(self.up_l, self.br_l, self.nut_l, self.beam, self.nut_r, self.br_r, self.up_r, loads=[load],
                    supports=[Support(self.up_l.foot, "fixed"), Support(self.up_r.foot, "fixed")], deflection=0.01 * mm)


__main_part__ = Gantry
