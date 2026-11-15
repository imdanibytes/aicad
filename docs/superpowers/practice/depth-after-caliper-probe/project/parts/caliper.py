"""An opposed four-piston hydraulic disc brake caliper for a mountain bike: post mount, 180mm x 2.0mm rotor,
machined 6061-T6 (the depth probe's brief, 2026-11-15).

Intake (given unless marked):
- Purpose: clamps a 180mm x 2.0mm rotor between two pads; 80 bar line pressure (given) from the lever.
- Body: two halves (inboard on the fork side, outboard) bolted across the rotor by two M6 bridge bolts (M6 assumed),
  machined from 6061-T6 plate (30mm cast plate, faced to 23mm); the rotor runs in a slot between them.
- Pistons: two per half, Ø16 (leading) and Ø18 (trailing) side by side on the band's arc, turned 6061 hard-anodised
  (assumed), each in a square-section EPDM seal (DOT fluid) in a groove in its bore (2.5mm in from the mouth).
- Fluid: a banjo M10x1 on the inboard half's top; a drilled gallery Ø3 behind the pistons in each half (from the +x
  end, plugged); a riser and a crossover Ø3 through the joint in the +x bridge column, sealed by an O-ring 4 x 1.5
  in a face gland in the inboard joint face; the outboard riser ends at the M6x1 bleed port on top (the highest point
  with the caliper's +y up, assumed); drilled entries plugged with Ø4 press-in plugs (a Koenig expander stands in).
- Pads: steel backing 1.8mm, sintered lining 2.6mm (assumed), r 75..88.5 inside the braking band r 74..89 (assumed
  for a 180mm rotor), hung on a Ø3 pad pin through both halves at r 99; they lift out through the window on top.
- Mount: post mount, two M6 through the inboard half's tabs 74mm apart (given), the tabs inboard of the rotor (z -23
  to -9), the holes at (±37, 50) from the hub (assumed: no post-mount standard card in aicad).
- Two Ø4 dowels (ISO 8734) across the joint beside the bridge bolts carry the outboard pad's drag.

Options considered:
1. Two-piece, bolted (chosen, the brief's): each half's bores machined from its joint face, the crossover sealed by an
   O-ring at the joint; cheap to machine, pistons fitted before the halves meet.
2. Monoblock: one piece, the outboard bores machined through holes in the inboard side then plugged with caps:
   stiffer, no crossover seal, but more setups and the caps add seals. Not the brief.
3. The crossover by an external hose instead of through the joint: no face gland, but a hose to snag. Rejected.

Frame (the assembly's, mm): the hub's axis is z, the rotor's mid-plane z = 0, +z outboard, the caliper at the top of
the rotor (+y radially out), x along the rotor's arc. The inboard half is z -23..0, the outboard 0..23; they meet at
z = 0 on the two bridge columns at the ends (|x| 24.5 to 44, above the rotor's slot r 91.5).

Setups (each half, from 30mm plate): 1) the joint face up (the plate's underside the datum): face, profile, the pocket
(rotor slot and pad window), the bores and their seal grooves (an internal grooving tool), the crossover, the gland,
the dowel and bridge holes, the pin hole; 2) the outer face up: face to 23, the counterbores (outboard), the tabs
(inboard), the chamfered rim; 3) the top (+y) up: the banjo or bleed and the riser; 4) the +x end up: the gallery.

What aicad checks (Caliper.checks): the passages (fluid.passages_ok: the inlet, the bleed and the four bores' backs in
one sealed chamber), the walls at 80 bar with 3 on yield and over 10^6 cycles (fluid.walls_ok), the crossover's face
gland (squeeze, fill, extrusion gap at 80 bar), the rotor's running gap to each pad, to the slot floors and to the
slot's ends (gap), no interference, the bridge bolts' engagement (screw_fits) and clamp (thread.clamp_checks), the
build order. By hand (check()): the square seals (squeeze, fill, stretch), the pistons' H8/f7 fit, the pads' cover
of the band, the clamp force and the stop it gives at 80 bar, the preload against the halves' separating force, the
joint's drag.
"""
from math import asin, atan2, cos, degrees, pi, radians, sin, sqrt

from aicad import (Assembly, build_order, buy, Chamfer, Datum, Extrude, Fillet, Holes, N, deg, gap, m, screw_fits, Length, M6, Part, Revolve, Sketch, check, hole, mm,
                   no_interference, thread)
from aicad.kits import fluid, mech
from aicad.parts import DowelPin

bar = fluid.bar

# --- layout ---------------------------------------------------------------------------------------------------------
R_ROTOR = 90.0  # 180mm rotor
ROTOR_T = 2.0
BAND = (74.0, 89.0)  # the braking band's radii (assumed: a 180mm MTB rotor's ~15mm track, 1mm lip at the edge)
R_MID = 81.5  # the pistons' centres on the band's middle
SLOT = 5.8  # each half's pocket depth from the joint face: rotor 1.0 + running gap 0.4 + lining 2.6 + backing 1.8
LINING_T, BACKING_T, RUN_GAP = 2.6, 1.8, 0.4
T = 23.0  # each half's thickness
BODY_X, BODY_TOP, BODY_R_IN = 44.0, 110.0, 68.0
SLOT_R = 91.5  # the rotor's slot: 1.5mm past its edge
WINDOW = 24.5  # the pad window over the pads, |x| < 24.5, open to the top
BORE_FLOOR = 19.0  # |z| of each bore's floor
PISTON_L = 10.0
GROOVE_Z = (8.3, 10.7)  # |z| of the square seal's groove in the bore (2.5mm in from the mouth, 2.4 wide)
GROOVE_DEPTH = 1.5  # radial, from the bore
SEAL_W, SEAL_H = 1.7, 1.8  # the square seal's free section: radial x axial
GAL_Y, GAL_Z = 84.0, 17.4  # the drilled gallery in each half, along x, behind the pistons
CROSS_X, CROSS_Y = 29.0, 98.5  # the crossover between the halves, along z, in the +x bridge column
BOLT_X, BOLT_Y = 37.0, 92.0  # the bridge bolts (M6), one per column
PIN_Y = 99.0  # the pad pin, along z at x = 0
BANJO_X, BANJO_Z = 14.0, -15.0  # the banjo port on the inboard half's top
PM_X, PM_Y = 37.0, 50.0  # post mount holes, 74mm apart (assumed position for a native 180mm post)
PM_Z = (-23.0, -9.0)  # the post-mount tabs' thickness, inboard of the rotor


def arc_y(x):
    return sqrt(R_MID ** 2 - x ** 2)


PISTONS = {"p16": (-10.5, 16.0), "p18": (11.0, 18.0)}  # name: (x, bore) (the smaller leading)
FIT_GAP = 0.0  # pistons drawn at nominal; the fit is H8/f7 metadata (fits_ok)

CROSS = fluid.Gland(fluid.oring(4 * mm, 1.5 * mm), "face", 7 * mm, pressure="internal", opens="+z")
M10x1 = thread.metric("M10x1")
M6x1 = thread.metric("M6x1")
DOWEL = "ISO 8734 4"  # hardened, m6, 4 x 12
DOWEL_Y = 103.0


def outline():
    """The halves' outline in xy: flat top and sides, the bottom an arc about the hub."""
    yb = sqrt(BODY_R_IN ** 2 - BODY_X ** 2)
    return (Sketch.path(start=(-BODY_X * mm, yb * mm))
            .line_to((-BODY_X * mm, BODY_TOP * mm)).line_to((BODY_X * mm, BODY_TOP * mm))
            .line_to((BODY_X * mm, yb * mm))
            .arc_to((-BODY_X * mm, yb * mm), center=(0 * mm, 0 * mm), ccw=True)
            .close(fillet=3 * mm))


def pocket():
    """The joint face's pocket: the rotor's slot (r < 91.5) and the pad window (|x| < 24.5) open to the top."""
    yw = sqrt(SLOT_R ** 2 - WINDOW ** 2)
    return (Sketch.path(start=(-WINDOW * mm, 130 * mm))
            .line_to((-WINDOW * mm, yw * mm))
            .arc_to((-SLOT_R * mm, 0 * mm), center=(0 * mm, 0 * mm), ccw=True)
            .line_to((SLOT_R * mm, 0 * mm))
            .arc_to((WINDOW * mm, yw * mm), center=(0 * mm, 0 * mm), ccw=True)
            .line_to((WINDOW * mm, 130 * mm))
            .close())


class Half(Part):
    """One half of the caliper body, machined from 6061-T6 plate 23mm thick. `side` -1 the inboard (fork side,
    with the post mount tabs, the banjo inlet and the crossover's O-ring gland), +1 the outboard (with the bleed)."""

    side = -1

    def frame(self, x, y, z, normal):
        return Datum.frame(at=(x * mm, y * mm, z * mm), normal=normal)

    def build(self):
        s = self.side
        out = "+z" if s > 0 else "-z"  # out of the outer face
        inn = "-z" if s > 0 else "+z"  # out of the joint face
        self.base_at = self.frame(0, 0, 0 if s > 0 else -T, "+z")
        self.body = Extrude(outline().on(self.base_at), T * mm)
        if s < 0:  # the post mount tabs
            # each tab a round-ended slot (Ø14 ends) from its hole straight up into the body, flush with the side,
            # its inside root rounded to the cutter
            self.tab_r_at = self.frame(PM_X, PM_Y + 11, PM_Z[0], "+z")
            self.tab_l_at = self.frame(-PM_X, PM_Y + 11, PM_Z[0], "+z")
            self.tab_r = Extrude(Sketch.slot(36 * mm, 14 * mm, along="v").on(self.tab_r_at), (PM_Z[1] - PM_Z[0]) * mm)
            self.tab_l = Extrude(Sketch.slot(36 * mm, 14 * mm, along="v").on(self.tab_l_at), (PM_Z[1] - PM_Z[0]) * mm)
            self.tab_r_root = Fillet(5 * mm, edges_between=(self.tab_r.side["-u"], self.body.side[3]))
            self.tab_l_root = Fillet(5 * mm, edges_between=(self.tab_l.side["+u"], self.body.side[3]))
            self.pm_at = self.frame(0, PM_Y, PM_Z[1], "+z")
            self.pm_holes = Holes(hole.clearance(M6), at=[(-PM_X * mm, 0 * mm), (PM_X * mm, 0 * mm)]).through(
                self.pm_at)
            self.port("post_mount", self.pm_holes, hardware=M6)
        # the joint face's pocket: the rotor's slot and the pad window
        self.joint_at = self.frame(0, 0, 0, inn)
        self.pocket = Extrude(pocket().on(self.joint_at), SLOT * mm, cut=True)
        # the piston bores, from the pocket floor, and their square-seal grooves
        for name, (x, d) in PISTONS.items():
            y = arc_y(x)
            self.add(f"{name}_at", self.frame(x, y, s * SLOT, inn))
            bore = self.add(name, Holes(d * mm, depth=(BORE_FLOOR - SLOT) * mm).through(getattr(self, f"{name}_at")))
            self.fit(bore, "H8")
            self.add(f"{name}_axis", Datum.axial("+z", at=(x * mm, y * mm, 0 * mm)))
            r0, r1 = d / 2, d / 2 + GROOVE_DEPTH
            z0, z1 = sorted((s * GROOVE_Z[0], s * GROOVE_Z[1]))
            groove = Sketch.polygon(points=[(r0 * mm, z0 * mm), (r1 * mm, z0 * mm), (r1 * mm, z1 * mm),
                                            (r0 * mm, z1 * mm)])
            self.add(f"{name}_groove", Revolve(groove.on(getattr(self, f"{name}_axis")), cut=True))
        self.allow("cnc-undercut", reason="the seal grooves are cut inside the bores by an internal grooving tool "
                   "(a boring bar with a 2mm grooving insert)")
        # the gallery along x behind the pistons, drilled from the +x side, plugged there
        self.gal_at = self.frame(BODY_X, GAL_Y, s * GAL_Z, "+x")
        self.gal_plug_seat = Holes(4 * mm, depth=4 * mm).through(self.gal_at)
        self.gal_in_at = self.frame(BODY_X - 4, GAL_Y, s * GAL_Z, "+x")
        self.gallery = Holes(3 * mm, depth=(BODY_X - 4 + 13) * mm).through(self.gal_in_at)
        self.allow("cut-second-wall", reason="the drilled passages cross on purpose: the gallery is drilled through "
                   "the p18 bore on into the p16 bore, the outboard's riser across the crossover on to the gallery")
        # the crossover along z in the +x column, from the joint face to the riser
        self.cross_at = self.frame(CROSS_X, CROSS_Y, 0, inn)
        self.cross = Holes(3 * mm, depth=GAL_Z * mm).through(self.cross_at)
        # the riser: down from the top at the crossover's x to the gallery
        self.riser_at = self.frame(CROSS_X, BODY_TOP, s * GAL_Z, "+y")
        if s < 0:
            self.riser_plug_seat = Holes(4 * mm, depth=4 * mm).through(self.riser_at)
            self.riser_in_at = self.frame(CROSS_X, BODY_TOP - 4, s * GAL_Z, "+y")
            self.riser = Holes(3 * mm, depth=(BODY_TOP - 4 - GAL_Y) * mm).through(self.riser_in_at)
            # the crossover's face gland round it, in the joint face
            self.cross_axis = Datum.axial("+z", at=(CROSS_X * mm, CROSS_Y * mm, 0 * mm))
            self.cross_groove = Revolve(CROSS.section(0 * mm).on(self.cross_axis), cut=True)
            # the banjo inlet on the top, M10x1, and its feed down into the p18 bore
            self.banjo_at = self.frame(BANJO_X, BODY_TOP, BANJO_Z, "+y")
            self.banjo = Holes(hole.tapped(M10x1, thread_length=8 * mm), depth=13 * mm).through(self.banjo_at)
            self.feed_at = self.frame(BANJO_X, BODY_TOP - 13, -GAL_Z, "+y")
            self.feed = Holes(3 * mm, depth=9 * mm).through(self.feed_at)
            self.inlet_at = self.frame(BANJO_X, BODY_TOP, BANJO_Z, "+y")
            self.port("inlet", self.inlet_at, hardware=M10x1)
            # the bridge bolts' threads
            self.bolt_at = self.frame(0, BOLT_Y, 0, "+z")
            self.bridge_holes = Holes(hole.tapped(M6, thread_length=14 * mm), depth=17 * mm,
                                at=[(-BOLT_X * mm, 0 * mm), (BOLT_X * mm, 0 * mm)]).through(self.bolt_at)
            # the pad pin's blind hole
            self.pin_at = self.frame(0, PIN_Y, -SLOT, "+z")
            self.pin_hole = Holes(3 * mm, depth=8 * mm).through(self.pin_at)
        else:
            # the bleed port at the top of the riser, M6x1
            self.bleed_at = self.frame(CROSS_X, BODY_TOP, GAL_Z, "+y")
            self.bleed_hole = Holes(hole.tapped(M6x1, thread_length=6 * mm), depth=9 * mm).through(self.bleed_at)
            self.riser_low_at = self.frame(CROSS_X, BODY_TOP - 9, GAL_Z, "+y")
            self.riser = Holes(2.5 * mm, depth=(BODY_TOP - 9 - GAL_Y) * mm).through(self.riser_low_at)
            self.port("bleed", self.bleed_at, hardware=M6x1)
            # the bridge bolts, counterbored from the outer face
            self.bolt_at = self.frame(0, BOLT_Y, T, "+z")
            self.bridge_holes = Holes(hole.clearance(M6, seat="counterbore"),
                                at=[(-BOLT_X * mm, 0 * mm), (BOLT_X * mm, 0 * mm)]).through(self.bolt_at)
            # the pad pin, through
            self.pin_at = self.frame(0, PIN_Y, T, "+z")
            self.pin_hole = Holes(3 * mm).through(self.pin_at)
        self.port("bridge", self.bridge_holes, hardware=M6)
        # two dowels across the joint, beside the bridge bolts: they carry the outboard pad's drag
        self.dowel_at = self.frame(0, DOWEL_Y, 0, inn)
        self.dowels = Holes(hole.dowel(DOWEL, fit="press" if s < 0 else "slip"), depth=6.5 * mm,
                            at=[(-BOLT_X * mm, 0 * mm), (BOLT_X * mm, 0 * mm)]).through(self.dowel_at)
        # edges broken: the outer face's rim (the joint face stays sharp, it seals)
        self.edge_break = Chamfer(0.5 * mm, edges_of=self.body.end if s > 0 else self.body.start)
        self.port("slot_l", self.pocket.side[1])
        self.port("slot_r", self.pocket.side[3])
        self.port("floor", self.pocket.end)


class Piston(Part):
    """A piston, turned 6061 (hard anodised), a cup open to the pad. Drawn at its nominal diameter (fit f7)."""

    d: Length = 16 * mm
    x: Length = 0 * mm
    side = -1

    def build(self):
        s = self.side
        r = self.d.value / 2
        z_face, z_back = s * SLOT, s * (SLOT + PISTON_L)
        cup_r, cup_z = r - 2.5, s * (SLOT + 6)
        pts = [(0, z_back), (r, z_back), (r, z_face), (cup_r, z_face), (cup_r, cup_z), (0, cup_z)]
        if s > 0:
            pts.reverse()
        x = self.x.value
        self.axis = Datum.axial("+z", at=(x * mm, arc_y(x) * mm, 0 * mm))
        self.body = Revolve(Sketch.polygon(points=[(a * mm, b * mm) for a, b in pts]).on(self.axis))
        self.fit(self.body, "f7")
        self.back_at = Datum.frame(at=(x * mm, arc_y(x) * mm, z_back * mm), normal="+z" if s < 0 else "-z")
        self.port("back", self.back_at)


class SquareSeal(Part):
    """The piston's square-section seal (EPDM, for DOT fluid), drawn as fitted: its inside on the piston, its
    outside on the groove's floor."""

    process = "none"
    material = "rubber"
    traits = frozenset({"seal"})
    d: Length = 16 * mm
    x: Length = 0 * mm
    side = -1

    def build(self):
        s = self.side
        r0, r1 = self.d.value / 2 - 0.05, self.d.value / 2 + GROOVE_DEPTH
        zm = s * (GROOVE_Z[0] + GROOVE_Z[1]) / 2
        z0, z1 = zm - SEAL_H / 2, zm + SEAL_H / 2
        x = self.x.value
        self.axis = Datum.axial("+z", at=(x * mm, arc_y(x) * mm, 0 * mm))
        pts = [(r0, z0), (r1, z0), (r1, z1), (r0, z1)]
        self.body = Revolve(Sketch.polygon(points=[(a * mm, b * mm) for a, b in pts]).on(self.axis))


ANGLE = degrees(asin(22.0 / R_MID))  # the pads' half-angle: 44mm of arc at the band's middle
PAD_R = (75.0, 88.5)  # the lining's radii, inside the band


def sector(r0, r1, half, ear=None):
    a = radians(half)
    p = (Sketch.path(start=(-r1 * sin(a) * mm, r1 * cos(a) * mm)))
    if ear:
        w, top = ear
        y_at = sqrt(r1 ** 2 - w ** 2)
        p = (Sketch.path(start=(-r1 * sin(a) * mm, r1 * cos(a) * mm))
             .arc_to((-w * mm, y_at * mm), center=(0 * mm, 0 * mm), ccw=False)
             .line_to((-w * mm, top * mm)).line_to((w * mm, top * mm)).line_to((w * mm, y_at * mm))
             .arc_to((r1 * sin(a) * mm, r1 * cos(a) * mm), center=(0 * mm, 0 * mm), ccw=False))
    else:
        p = p.arc_to((r1 * sin(a) * mm, r1 * cos(a) * mm), center=(0 * mm, 0 * mm), ccw=False)
    return (p.line_to((r0 * sin(a) * mm, r0 * cos(a) * mm))
            .arc_to((-r0 * sin(a) * mm, r0 * cos(a) * mm), center=(0 * mm, 0 * mm), ccw=True)
            .close())


class Backing(Part):
    """A pad's steel backing plate, 1.8mm, with the ear the pad pin hangs it on."""

    process = "none"
    material = "steel"
    side = -1

    def build(self):
        s = self.side
        z0 = s * (1.0 + RUN_GAP + LINING_T) if s > 0 else s * (1.0 + RUN_GAP + LINING_T + BACKING_T)
        self.at_ = Datum.frame(at=(0 * mm, 0 * mm, z0 * mm), normal="+z")
        self.plate = Extrude(sector(74.5, 89.0, ANGLE + 0.5, ear=(4.0, 103.0)).on(self.at_), BACKING_T * mm)
        self.ear_at = Datum.frame(at=(0 * mm, PIN_Y * mm, (z0 + BACKING_T) * mm), normal="+z")
        self.ear_hole = Holes(3.5 * mm).through(self.ear_at)


class Lining(Part):
    """A pad's friction lining, sintered (copper standing in for the sintered compound), 2.6mm."""

    process = "none"
    material = "copper"
    side = -1

    def build(self):
        s = self.side
        z0 = s * (1.0 + RUN_GAP) if s > 0 else s * (1.0 + RUN_GAP + LINING_T)
        self.at_ = Datum.frame(at=(0 * mm, 0 * mm, z0 * mm), normal="+z")
        self.lining = Extrude(sector(PAD_R[0], PAD_R[1], ANGLE).on(self.at_), LINING_T * mm)
        self.port("face", self.lining.end if s < 0 else self.lining.start)


class Rotor(Part):
    """The 180mm x 2.0mm rotor's outer ring (bought; the spokes and the hub flange left out)."""

    process = "none"
    material = "steel"

    def build(self):
        self.at_ = Datum.frame(at=(0 * mm, 0 * mm, -ROTOR_T / 2 * mm), normal="+z")
        self.ring = Extrude(Sketch.circle(R_ROTOR * mm).on(self.at_), ROTOR_T * mm)
        self.hub = Extrude(Sketch.circle(60 * mm).on(self.ring.start), ROTOR_T * mm, cut=True)
        self.port("inner_face", self.ring.start)
        self.port("outer_face", self.ring.end)
        self.port("rim", self.ring.side)


class Plug(Part):
    """A Ø4 x 4 press-in plug (a Koenig expander, steel, stands in) closing a drilled passage's entry, flush with
    the face it enters: drawn from (x, y, z) on that face 4mm in along `inward`."""

    process = "none"
    material = "steel"
    x: Length = 0 * mm
    y: Length = 0 * mm
    z: Length = 0 * mm
    inward = "-x"

    def build(self):
        self.at_ = Datum.frame(at=(self.x, self.y, self.z), normal=self.inward)
        self.body = Extrude(Sketch.circle(2 * mm).on(self.at_), 4 * mm)


class PadPin(Part):
    """The pad pin: Ø3 stainless, through the outboard half and both pads' ears into the inboard half's blind hole,
    a head on the outboard face (held by an R-clip, bought)."""

    process = "none"
    material = "stainless_316"

    def build(self):
        self.at_ = Datum.frame(at=(0 * mm, PIN_Y * mm, (-SLOT - 8) * mm), normal="+z")
        self.shank = Extrude(Sketch.circle(1.5 * mm).on(self.at_), (T + SLOT + 8) * mm)
        self.head = Extrude(Sketch.circle(2.5 * mm).on(self.shank.end), 1.5 * mm)


class Inboard(Half):
    side = -1


class Outboard(Half):
    side = 1


class PistonIn(Piston):
    side = -1


class PistonOut(Piston):
    side = 1


class SealIn(SquareSeal):
    side = -1


class SealOut(SquareSeal):
    side = 1


class BackingIn(Backing):
    side = -1


class BackingOut(Backing):
    side = 1


class LiningIn(Lining):
    side = -1


class LiningOut(Lining):
    side = 1


class PlugX(Plug):
    inward = "-x"


class PlugY(Plug):
    inward = "-y"


class Caliper(Assembly):
    """The caliper on its rotor (the rotor drawn as its outer ring only)."""

    def build(self):
        self.inboard = Inboard()
        self.outboard = Outboard()
        for name, (x, d) in PISTONS.items():
            for P, S, tag in ((PistonIn, SealIn, "i"), (PistonOut, SealOut, "o")):
                self.add(f"{name}{tag}", P(d=d * mm, x=x * mm))
                self.add(f"{name}{tag}_seal", S(d=d * mm, x=x * mm))
        self.backing_i, self.backing_o = BackingIn(), BackingOut()
        self.lining_i, self.lining_o = LiningIn(), LiningOut()
        self.rotor = Rotor()
        self.cross_ring = fluid.ORing(CROSS, 0 * mm).at(CROSS_X * mm, CROSS_Y * mm, 0 * mm)
        self.pin = PadPin()
        self.dowel_l = DowelPin(DOWEL, length=12 * mm).at(-BOLT_X * mm, DOWEL_Y * mm, -6 * mm)
        self.dowel_r = DowelPin(DOWEL, length=12 * mm).at(BOLT_X * mm, DOWEL_Y * mm, -6 * mm)
        # each half is built up on the bench (its seals, its pistons; the dowels and the crossover ring in the
        # inboard), then the halves are bolted together over them
        for name in PISTONS:
            for tag, half in (("i", self.inboard), ("o", self.outboard)):
                self.ride(getattr(self, f"{name}{tag}_seal"), on=half)
                self.ride(getattr(self, f"{name}{tag}"), on=half)
        for rider in (self.cross_ring, self.dowel_l, self.dowel_r):
            self.ride(rider, on=self.inboard)
        self.plug_gal_i = PlugX(x=BODY_X * mm, y=GAL_Y * mm, z=-GAL_Z * mm)
        self.plug_gal_o = PlugX(x=BODY_X * mm, y=GAL_Y * mm, z=GAL_Z * mm)
        self.plug_riser_i = PlugY(x=CROSS_X * mm, y=BODY_TOP * mm, z=-GAL_Z * mm)

    def checks(self):
        inlet = fluid.opening(self.inboard.inlet, 16 * mm)  # the banjo's crush washer
        bleed = fluid.opening(self.outboard.bleed, 9 * mm)  # the bleed screw's seat
        backs = [fluid.opening(getattr(self, f"{n}{t}").back, 6 * mm, name=f"{n}{t}") for n in PISTONS for t in "io"]
        yield fluid.passages_ok(inlet, bleed, *backs)
        yield fluid.walls_ok(inlet, bleed, pressure=PRESSURE * bar, safety=3)
        yield fluid.walls_ok(inlet, bleed, pressure=PRESSURE * bar, cycles=1e6)
        yield from CROSS.checks(PRESSURE * bar, name="crossover O-ring")
        yield from seal_checks()
        yield from fit_checks()
        # the rotor in its slot and between the pads
        yield gap(self.rotor.inner_face, self.lining_i.face, at_least=0.3 * mm, name="rotor to inboard pad")
        yield gap(self.rotor.outer_face, self.lining_o.face, at_least=0.3 * mm, name="rotor to outboard pad")
        yield gap(self.rotor.inner_face, self.inboard.floor, at_least=3 * mm, name="rotor to inboard slot floor")
        yield gap(self.rotor.outer_face, self.outboard.floor, at_least=3 * mm, name="rotor to outboard slot floor")
        for h in ("inboard", "outboard"):
            for k in ("slot_l", "slot_r"):
                yield gap(self.rotor.rim, getattr(getattr(self, h), k), at_least=1 * mm, name=f"rotor rim to {h} {k}")
        yield from pad_cover_checks()
        yield from clamp_checks()
        yield screw_fits(M6, 30 * mm, through=self.outboard.bridge_holes, into=self.inboard.bridge_holes,
                         torque=BOLT_TORQUE * N * m, name="bridge bolts M6x30")
        for a, b in (("inboard", "outboard"), ("rotor", "inboard"), ("rotor", "outboard"), ("rotor", "lining_i"),
                     ("rotor", "lining_o"), ("pin", "backing_i"), ("pin", "backing_o"), ("lining_i", "inboard"),
                     ("backing_i", "inboard"), ("backing_o", "outboard"), ("dowel_l", "inboard"),
                     ("dowel_r", "outboard")):
            yield no_interference(getattr(self, a), getattr(self, b))
        yield build_order(self)
        yield buy("banjo bolt M10x1 x 20, steel, with two Cu crush washers 10 x 14", 1, why="the hose's banjo")
        yield buy("bleed screw M6x1, steel, cone seat, with dust cap", 1, why="the bleed port")
        yield buy("bridge bolt ISO 4762 M6x30 8.8, zinc flake", 2, why="the halves' bridge bolts, 7N·m")
        yield buy("post mount bolt ISO 4762 M6x20 8.8", 2, why="caliper to the fork's posts")
        yield buy("R-clip for a Ø3 pin", 1, why="holds the pad pin")
        yield buy("DOT 5.1 brake fluid", 1, unit="bottle", why="the system's fluid (EPDM seals)")


PRESSURE = 80.0  # bar: the brief's working pressure
HEAD_MEAN = (10 + 6.4) / 2  # the M6 socket head's bearing ring's mean diameter, on its counterbore's floor
BOLT_TORQUE = 7.0  # N·m on the M6 bridge bolts, steel 8.8 into the inboard half's thread (assumed; no sourced table)
MU_PAD = 0.45  # sintered pads on steel, typical
GAP_MAX = (0.027 + 0.034) / 2  # radial: H8 on 16mm is 0/+27um, f7 -16/-34um; the largest gap, half the diametral
SEAL_ID = {16.0: 15.6, 18.0: 17.55}  # the square seals' free inside diameters (stretched onto the pistons)
GROOVE_W = GROOVE_Z[1] - GROOVE_Z[0]


def fit_checks():
    """The pistons in their bores, H8/f7 (by hand: mech.fits_ok pairs each piston with its seal too)."""
    for name, (_, d) in PISTONS.items():
        lo, hi = 0.016, 0.027 + 0.034  # mm diametral: H8 0/+27um, f7 -16/-34um (ISO 286, 10-18 and 18-30 alike)
        yield check(f"{name} piston fit H8/f7: clearance 0.016-0.061mm", 0.010 <= lo and hi <= 0.080,
                    measured=f"{lo:.3f}..{hi:.3f}mm", expected="0.010..0.080mm (a brake piston slides freely)")


def piston_area():
    return sum(pi * d ** 2 / 4 for _, d in PISTONS.values())  # mm², one side


def seal_checks():
    """The square seals, by hand: aicad's glands are O-rings and X-rings only. Squeeze 8-20% (an O-ring's dynamic
    10-20% widened a little for a square section), fill at most 85%, stretch at most 5%."""
    for name, (_, d) in PISTONS.items():
        squeeze = (SEAL_W - (GROOVE_DEPTH + GAP_MAX)) / SEAL_W
        fill = (SEAL_W * SEAL_H) / ((GROOVE_DEPTH + GAP_MAX) * GROOVE_W)
        stretch = (d - SEAL_ID[d]) / SEAL_ID[d]
        yield check(f"{name} square seal squeeze 8-20%", 0.08 <= squeeze <= 0.20, measured=f"{squeeze:.1%}")
        yield check(f"{name} square seal groove fill <= 85%", fill <= 0.85, measured=f"{fill:.1%}")
        yield check(f"{name} square seal stretch <= 5%", 0 <= stretch <= 0.05, measured=f"{stretch:.1%}")


def pad_cover_checks():
    """The linings inside the braking band (no lip worn into the rotor's edge) and covering most of it."""
    inside = BAND[0] <= PAD_R[0] and PAD_R[1] <= BAND[1]
    cover = (PAD_R[1] - PAD_R[0]) / (BAND[1] - BAND[0])
    yield check("pad linings inside the braking band", inside, measured=f"r {PAD_R[0]}..{PAD_R[1]}",
                expected=f"within r {BAND[0]}..{BAND[1]}")
    yield check("pad linings cover >= 85% of the band's width", cover >= 0.85, measured=f"{cover:.0%}")
    mid = (BAND[0] + BAND[1]) / 2
    yield check("pistons centred on the band (within 0.5mm)", abs(R_MID - mid) <= 0.5, measured=f"r {R_MID}",
                expected=f"r {mid}")


def clamp_checks():
    """The pistons' clamp at 80 bar, the brake torque and stop it gives, and the bridge bolts that hold the halves."""
    clamp = PRESSURE * 0.1 * piston_area()  # N: 1 bar = 0.1 N/mm²
    torque = 2 * MU_PAD * clamp * R_MID / 1000  # N·m, both pads at the band's middle
    # a 100kg rider and bike, 29in wheel (0.37m), 70% on the front in a hard stop
    decel = torque / 0.37 / (0.7 * 100 * 9.81)
    yield check("clamp force at 80 bar >= 3.5kN", clamp >= 3500, measured=f"{clamp:.0f}N per pad")
    yield check("front stop at 80 bar >= 0.8g", decel >= 0.8, measured=f"{decel:.2f}g ({torque:.0f}N·m)")
    seal_area = pi * CROSS.seal_d.value ** 2 / 4
    apart = clamp + PRESSURE * 0.1 * seal_area  # the pistons push the halves apart, and the crossover's ring
    preload = thread.clamp_force(thread.metric("M6"), torque=BOLT_TORQUE * N * m, collar=HEAD_MEAN * mm).value
    yield check("bridge bolts' preload >= 1.5 x the halves' separating force", 2 * preload >= 1.5 * apart,
                measured=f"2 x {preload:.0f}N vs {apart:.0f}N")
    drag = MU_PAD * clamp  # the outboard pad's drag, carried across the joint
    friction = 0.15 * (2 * preload - apart)
    # past the joint's friction, the two Ø4 dowels in bearing on 6.5mm of 6061 each side (yield / 2)
    dowels = 2 * 4 * 6.5 * 276 / 2
    yield check("the joint carries the outboard pad's drag (friction, then the dowels in bearing)",
                friction + dowels >= 2 * drag, measured=f"{friction:.0f}N + {dowels:.0f}N vs 2 x {drag:.0f}N")
    yield from thread.clamp_checks(thread.metric("M6"), torque=BOLT_TORQUE * N * m, rated=apart / 2 * N,
                                   engaged=13 * mm, collar=HEAD_MEAN * mm, screw="steel_4130",
                                   nut="aluminium_6061", name="bridge bolt")


__main_part__ = Caliper
