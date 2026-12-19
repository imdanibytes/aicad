"""A knob with a D-shaft bore: a revolved body with grip ribs, a D bore at the
shaft's size with a press fit, and a pointer mark.

Intake (given = from the task, assumed = my choice):
- purpose: a control knob that presses onto a 1/4 in D-shaft (a potentiometer
  or a rotary switch) and is turned by hand, its pointer showing the position
  (given: "a knob with a D-shaft bore"; the use is assumed);
- sizes (given): the knob 40mm across and 22mm tall; the shaft 6.35mm (1/4 in)
  across, 5.8mm across its flat; the shaft goes 14mm into the knob;
- what it carries: a hand's twist, a few N.m at most; no axial load (assumed);
- plain or fancy: plain, one printed part, no screws; the press fit holds it
  (assumed);
- constraints: FDM, PLA (given), 0.4mm nozzle (assumed): a stiff indoor part,
  which a knob is.

The standard (working-to-a-standard): a 1/4 in D-shaft, the maker's own
sizes, which the user gave: 6.35mm diameter, 5.8mm across the flat (named
constants below, source: the task; the maker's drawing is to be checked). The
bore takes both from them, each with the project's press allowance on the
side that grips: `fit(d, "press")` (the shaft less 0.1mm) for the diameter and
for the flat, so the knob presses on. aicad has no press-fit check: the
interference is a `check()` below.

Options considered:
1. a revolved body printed base down, ribs on the barrel, the blind D bore
   cut up from the base with its 6.25mm roof an allowed bridge (chosen): the
   base on the bed is flat and large, the ribs stand upright, the top edge
   is a round (a top edge may be rounded), and the pointer is a groove in the
   top face;
2. the same knob printed face down (`print_direction [0, 0, -1]`): the bore
   opens upward with no bridge, but the pointer groove in the top face would
   be the bridge, the round at the bed would curl, and the ribs would start
   on the bed with their feet to chamfer;
3. a knob with a grub screw on the D's flat: holds a worn shaft, but needs a
   boss, a screw and an insert (a printed thread strips): more than the
   plain press fit the task asks for.
Chosen: 1, as the designing-for-fdm skill's example (`examples/knob`) does.

Printing (designing-for-fdm): base on the bed, the layers stack along +z, the
knob's twist runs round the layers (their plane), the ribs stand upright. The
bore's roof is a flat 6.25mm bridge (under the typical 10mm), allowed on the
bore alone with its span in the reason; a 0.5mm chamfer round the base, which
also runs round the ribs' feet and the bore's mouth (a lead-in for the
shaft). The grip ribs stand 1mm proud of the 19mm barrel, so the knob is 40mm
across at its ribs, as the task says."""
import math

from aicad import Chamfer, Datum, Extrude, Length, Part, Revolve, Sketch, check, fit, min_wall, mm, polar

# the D-shaft, 1/4 in (the task gives these; a maker's drawing repeats them: check yours)
SHAFT_D = 6.35 * mm  # the shaft's diameter (1/4 in)
SHAFT_FLAT = 5.8 * mm  # the size across its flat
SHAFT_INSERT = 14 * mm  # how far the shaft goes into the knob


class Knob(Part):
    across: Length = 40 * mm  # the knob across its ribs (given)
    height: Length = 22 * mm  # (given)
    rib: Length = 1 * mm  # how far each rib stands proud of the barrel
    rib_width: Length = 1.2 * mm  # a rib round the barrel: min_wall
    top_round: Length = 3 * mm  # the radius of the top edge's round
    pointer_len: Length = 9 * mm
    pointer_width: Length = 1.5 * mm
    pointer_depth: Length = 0.8 * mm
    RIBS = 24

    def build(self):
        r = self.across / 2 - self.rib  # the barrel
        h, c = self.height, self.top_round
        self.axial = Datum.axial("+z")  # n -y, u +x (the radius), v +z (the axis)
        section = (Sketch.path().line_to((r, 0 * mm)).line_to((r, h - c))
                   .arc_to((r - c, h), center=(r - c, h - c), key="round")  # a quarter circle about its centre
                   .line_to((0 * mm, h)).close())  # segments: 0 the bottom, 1 the barrel, round, 3 the top, 4 the axis
        self.body = Revolve(section.on(self.axial))
        # each rib's rect is 2 x the rib's proud-ness radially (u, turned to face out by polar), centred on the barrel's
        # surface so it stands `rib` proud; the ribs stop where the round starts
        self.ribs = Extrude(Sketch.rect(2 * self.rib, self.rib_width).at_each(polar(self.RIBS, r)), h - c)
        # the D bore, cut up into the base (the bed): the shaft plus the press allowance on both sizes
        bore = Sketch.d_shape(fit(SHAFT_D, "press"), fit(SHAFT_FLAT, "press"))  # keys: arc, flat
        self.bore = Extrude(bore.on(self.body.side[0]), SHAFT_INSERT, cut=True)
        # its roof is a flat bridge across the D (about 6.25mm, under the typical 10mm): allowed on the bore alone
        self.allow("potential-overhang", on=self.bore, reason="the blind bore's flat roof is a 6.25mm bridge, "
                   "under the typical 10mm")
        # the pointer: a groove in the top face, from 5mm off the axis outward, along +x
        self.pointer = Extrude(Sketch.rect(self.pointer_len, self.pointer_width).on(
            self.body.side[3], offset=(5 * mm + self.pointer_len / 2, 0 * mm)), self.pointer_depth, cut=True)
        # the base's edge, last, so it runs round the ribs' feet too, against the first layer's flare; it also
        # chamfers the bore's mouth, a lead-in for the shaft
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.side[0])

    def checks(self):
        yield min_wall()
        bore_d, bore_flat = fit(SHAFT_D, "press"), fit(SHAFT_FLAT, "press")
        yield check("press fit: the bore is 0.05 to 0.15mm under the shaft across the round and across the flat "
                    "(typical for PLA; aicad has no press-fit check)",
                    0.05 * mm <= SHAFT_D - bore_d <= 0.15 * mm and 0.05 * mm <= SHAFT_FLAT - bore_flat <= 0.15 * mm)
        yield check("the bore stays blind: 5mm or more of roof over the shaft's 14mm (given)",
                    self.height - SHAFT_INSERT >= 5 * mm)
        yield check("the wall round the bore is 5mm or more (typical for a press fit that grips)",
                    (self.across - 2 * self.rib) / 2 - SHAFT_D / 2 >= 5 * mm)
        yield check("the bore's flat roof, across the D, bridges 10mm or less (typical)", SHAFT_D <= 10 * mm)
        yield check("the pointer's groove stays 1.2mm or more clear of the top's edge and under half the roof",
                    self.across / 2 - self.rib - self.top_round - (5 * mm + self.pointer_len) >= 1.2 * mm
                    and self.pointer_depth < (self.height - SHAFT_INSERT) / 2)
        yield check("the ribs are min_wall wide and 1mm proud, every one clear of its neighbour",
                    self.rib_width >= 1.2 * mm and 2 * math.pi * (self.across / 2 - self.rib) / self.RIBS
                    > self.rib_width + 2 * mm)


__main_part__ = Knob
