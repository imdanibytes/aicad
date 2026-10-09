"""The slide's printed rail, carriage, thumb screw and nut.

Intake (given: a carriage that travels at least 150mm along a printed rail and is clamped by a printed M10 thumb screw
into a printed nut; assumed: PETG, 0.4mm nozzle, hand loads, the rack screwed to the carriage's top).
Options: (a) a rectangular tube sleeve on a plain bar: the carriage could lift off nothing and the roof bridges 22mm;
(b) a dovetail rail on a base plate with a sleeve that hooks under its head at 45deg: no bridge, and the thumb screw
pressed on the head's top wedges the carriage against the undercut: chosen. The nut sits in a hex pocket cut up from
the carriage's channel roof, so the screw's reaction pulls it into the roof, not out of the pocket.
Printing: the rail on its base plate (the 45deg under-flare is the limit), the carriage roof down (print_direction -z:
its channel's flare is then a 45deg overhang again), the screw knob down (print_direction -z), the nut on a hex face.
Threads: aicad has none; the screw and the nut's void are twisted lofts (parts/helix.py)."""
import math

from aicad import (M3, M3_HEATSET, Bolt, Box, Datum, Extrude, Holes, Part, Sketch, hole, min_wall, mm, xyz)
from parts import dims as D
from parts.helix import helix_turns, rib_section

M10 = Bolt(name="M10", d=10 * mm, head_d=16 * mm, head_h=6.4 * mm, nut_af=17 * mm, nut_h=8 * mm, pitch=1.5 * mm,
           clearances={"close": 10.5 * mm, "normal": 11 * mm, "loose": 12 * mm})  # ISO 273 medium / ISO 4032 (hand)
P = 1.5  # M10 coarse pitch
T30 = math.tan(math.radians(30))
THREAD_TIP = 4.9  # major radius: 9.8mm, 0.2mm under nominal (a printed screw swells)
THREAD_DEPTH = 0.7
THREAD_ROOT = THREAD_TIP - THREAD_DEPTH
CREST = 0.25  # crest flat
NUT_C = 0.25  # radial clearance, nut to screw
NUT_AX = 0.15  # extra axial width of the nut's thread void


def t_screw(r):
    """Axial thickness of the screw's thread at radius r (60deg thread, 30deg flanks)."""
    return CREST + 2 * (THREAD_TIP - r) * T30


class Rail(Part):
    """A 217mm dovetail rail on a 40mm base plate, an end block bolted to the housing's front wall by two M3."""

    material = "petg"
    X0 = D.CARR_REAR0 - D.STROKE - D.CARR_LEN - 5.0

    def build(self):
        yc = D.RAIL_Y
        hb, hn, hf, hh = D.BASE_W / 2, D.NECK_W / 2, D.HEAD_W / 2, D.HEAD_W / 2
        fz0, fz1, hz = D.Z_NECK, D.Z_FLARE, D.Z_HEAD
        pts = [(yc - hb, 0), (yc + hb, 0), (yc + hb, D.FLOOR), (yc + hn, D.FLOOR), (yc + hn, fz0), (yc + hh, fz1),
               (yc + hh, hz), (yc - hh, hz), (yc - hh, fz1), (yc - hn, fz0), (yc - hn, D.FLOOR), (yc - hb, D.FLOOR)]
        self.at_start = Datum.frame(at=(self.X0 * mm, 0 * mm, 0 * mm), normal="+x")
        p = Sketch.path(start=(pts[0][0] * mm, pts[0][1] * mm))
        for u, v in pts[1:]:
            p = p.line_to((u * mm, v * mm))
        self.bar = Extrude(p.close().on(self.at_start), (D.X_FRONT - D.END_BLOCK - self.X0) * mm)
        self.port("far_end", self.bar.start)
        self.block = Box(D.END_BLOCK * mm, D.BASE_W * mm, 26 * mm).at((D.X_FRONT - D.END_BLOCK / 2) * mm, yc * mm, 0 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(y=y * mm, z=D.DOCK_Z * mm) for y in D.DOCK_YS]
                             ).through(self.block.right)

    def checks(self):
        yield min_wall()


class Carriage(Part):
    """52mm long, hooked under the rail's dovetail head (0.3mm a side, 0.6mm over the top); origin x = 0 on its rear (the
    housing end) face, it extends to -x. Its top (z = 32) carries the rack by 2 inserts at the rear; an M10 nut pocket
    and screw hole at the front take the thumb screw, pressing on the rail head's top."""

    material = "petg"
    print_direction = (0, 0, -1)
    NUT_X = -36.5  # the thumb screw's axis, from the rear face
    RACK_XS = (-12.0, -4.0)  # the rack's two screws

    def build(self):
        yc, z0, ztop = D.RAIL_Y, D.CARR_Z0, D.CARRIAGE_TOP
        w = D.HEAD_W / 2 + D.CLR + D.CARR_WALL  # half the width: 17.3
        zc = D.Z_HEAD + 0.6  # the channel's roof
        n, h = D.NECK_W / 2 + D.CLR + 0.1, D.HEAD_W / 2 + D.CLR + 0.1  # neck and head half-widths of the channel
        pts = [(yc - w, z0), (yc - n, z0), (yc - n, D.Z_NECK), (yc - h, D.Z_FLARE), (yc - h, zc), (yc + h, zc),
               (yc + h, D.Z_FLARE), (yc + n, D.Z_NECK), (yc + n, z0), (yc + w, z0), (yc + w, ztop), (yc - w, ztop)]
        self.at_start = Datum.frame(at=(-D.CARR_LEN * mm, 0 * mm, 0 * mm), normal="+x")
        p = Sketch.path(start=(pts[0][0] * mm, pts[0][1] * mm))
        for u, v in pts[1:]:
            p = p.line_to((u * mm, v * mm))
        self.body = Extrude(p.close().on(self.at_start), D.CARR_LEN * mm)
        self.port("front", self.body.start)
        # the nut's hex pocket, cut up from the roof; the screw's hole through what is left
        self.roof = Datum.frame(at=(0 * mm, 0 * mm, zc * mm), normal="-z")
        self.pocket = Extrude(Sketch.polygon(6, across_flats=17.5 * mm).on(self.roof, offset=xyz(x=self.NUT_X * mm, y=yc * mm)),
                              8.5 * mm, cut=True)
        self.screw_hole = Holes(hole.clearance(M10, "close"), at=[xyz(x=self.NUT_X * mm, y=yc * mm)]).through(self.body.side[len(pts) - 2])
        self.rack_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=x * mm, y=(D.RACK_ROOT_Y + 5) * mm) for x in self.RACK_XS]
                                  ).through(self.body.side[len(pts) - 2])
        self.allow("potential-overhang", on=self.rack_inserts,
                   reason="printed roof down, each insert hole's blind end is a 4.2mm round bridge, under the 10mm limit")

    def checks(self):
        yield min_wall()


def _screw_rib():
    return rib_section(THREAD_ROOT - 0.1, THREAD_TIP, t_screw(THREAD_ROOT - 0.1), CREST, P)


def _nut_rib():
    r_root, r_tip = THREAD_ROOT - 0.1 + NUT_C, THREAD_TIP + NUT_C
    return rib_section(r_root, r_tip, t_screw(r_root - NUT_C) + NUT_AX, t_screw(r_tip - NUT_C) + NUT_AX, P)


class ThumbScrew(Part):
    """M10 x 1.5 thumb screw: a 30mm knob with 10 grips on a 15mm threaded shank; origin z = 0 at the tip (modelled as
    it clamps, tip on the rail's head), the knob up. Printed knob down."""

    material = "petg"
    print_direction = (0, 0, -1)
    LENGTH = 15.0  # the shank's: knob underside 33mm up, 1mm over the carriage top

    def build(self):
        self.core = Extrude(Sketch.circle(THREAD_ROOT * mm), self.LENGTH * mm)
        helix_turns(self, "thread", _screw_rib, P, self.LENGTH, per_turn=6)
        for k in range(math.ceil(self.LENGTH / P - 1e-9)):
            self.allow("potential-overhang", on=getattr(self, f"thread_{k}"),
                       reason="a 60deg thread's flank is 30deg off the bed: printed knob down, the flank under the "
                              "thread is the screw's one overhang, as on any printed bolt")
        self.knob = Extrude(Sketch.circle(15 * mm).at(0 * mm, 0 * mm, self.LENGTH * mm), 12 * mm)
        grips = [(15.4 * math.cos(math.radians(36 * i)) * mm, 15.4 * math.sin(math.radians(36 * i)) * mm) for i in range(10)]
        self.grips = Extrude(Sketch.circle(3 * mm).on(self.knob.end).at_each(grips), 12 * mm, cut=True)


class Nut(Part):
    """An M10 hex nut (17mm across flats, 8mm) with its thread cut as the screw's twisted void plus clearance."""

    material = "petg"
    AF = 17.0
    H = 8.0

    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=self.AF * mm), self.H * mm)
        self.bore = Extrude(Sketch.circle((THREAD_ROOT + NUT_C) * mm).on(self.body.end), self.H * mm, cut=True)
        turns = math.ceil((self.H + P / 2) / P)  # from half a pitch under the nut to half over
        helix_turns(self, "void", _nut_rib, P, turns * P, per_turn=6, cut=True, z0=-P / 2)
        for k in range(turns):
            self.allow("potential-overhang", on=getattr(self, f"void_{k}"),
                       reason="an internal 60deg thread: its upper flanks are 30deg off the bed, as in any printed nut")


__main_part__ = Carriage
