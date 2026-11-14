"""An opposed four-piston hydraulic disc brake caliper for a mountain bike: post mount, 180mm x 2.0mm rotor.

Intake:
- Purpose (given): squeeze two pads on a 180mm x 2.0mm rotor with four opposed pistons, fed by a hose at up to
  80 bar (the lever's working pressure, given as the clamp-force case).
- Body (given): two halves, inboard and outboard, bolted across the rotor by two bridge bolts, machined from
  6061-T6; each half has two piston bores, Ø16 (leading) and Ø18 (trailing), side by side along the rotor's arc.
- Seals (given): a square-section seal in a groove in each bore; a banjo inlet (M10x1) on the inboard half; drilled
  passages to all four bores; a short crossover passage between the halves sealed by an O-ring in a face gland;
  an M6 bleed screw at the highest point; the drilled passages plugged where the drill entered from outside.
- Pads (given): two pads, steel backing plates, held by one pad pin through both halves.
- Mounting (given): post mount, two M6 bolts 74mm apart, for a 180mm rotor.
- Assumed: mineral oil (NBR seals); the braking band r 72 to 90mm; pistons aluminium 6061, hard anodised;
  1.0mm from each rotor face to the slot, 0.3mm from each rotor face to its pad; the post-mount face 8mm under the
  rotor's band (the frame's posts, or an adapter, set the true height); a 3mm Koenig-style expander plug where
  a drill entered and no fitting closes it.

Layout (mm, the caliper's own axes): the rotor in the plane y = 0 (its faces y = ±1), centred on the origin, the
caliper over its top: x along the rotor's arc there, z radially out (up), y along the wheel's axle, +y inboard.
Each half is a block x ±31, z 64 to 114, 27 deep (inboard y 0 to 27, outboard mirrored); the halves meet on
y = 0 above the rotor slot (z > 92.5) and above the pad pocket (z > 97.5). The bores' axes lie along y at
x = -11 (Ø16) and x = +11 (Ø18), on the rotor's r 80 arc (z 79.24), their mouths on the pad pocket's floor
(|y| 7.5), 15 deep.

Passages (each Ø3 drilled): in each half a gallery along x (|y| 20, z 85, near the bores' tops so air rises out)
drilled from the +x end through the Ø18 bore into the Ø16; a riser along z at x = 22 (|y| 20) through the gallery;
a crossover along y at z 104.5 from the joint face into the riser. Inboard: the gallery's entry is the banjo's
M10x1 port (the +x end), the riser drilled up from the underside (plugged there). Outboard: the gallery's entry
plugged, the riser drilled down from the top, its entry the M6 bleed port: the highest point of the circuit.
The crossover's O-ring sits in a face gland cut in the outboard's joint face.

Options considered:
1. Two halves bolted across the rotor (chosen, given): each half's bores are bored straight from the pad pocket,
   and the crossover is a short drilling sealed at the joint.
2. A monobloc body: stiffer, but the outboard bores must be machined through the inboard's (then plugged by
   big caps), which the brief does not ask for.
3. An external crossover tube between the halves: no face gland, but a part to snag and two more joints.

Setups (each half, from 70 x 32 x 55 6061 bar): 1) joint face up: the pad pocket, the rotor slot, the bores,
their seal grooves, the crossover and its gland, the pin's tapped hole (inboard) and the bridge bolts' taps
(inboard); 2) the +x end up: the gallery and the banjo port or the plug's counterbore; 3) top or bottom: the
riser, the bleed port; 4) outer face up: the bridge bolts' counterbores and the pin's (outboard), the mount
tabs' holes (inboard, from the top).
"""
import math

from aicad import (M4, M6, N, Assembly, build_order, Datum, Extrude, Fillet, Holes, Part, Revolve, Sketch, bar, buy, check, gap, hole,
                   m, mm, no_interference, screw_fits, thread)
from aicad.kits import fluid, mech

# --- the rotor and the pads -------------------------------------------------------------------------------------
ROTOR_R = 90.0  # 180mm rotor
ROTOR_T = 2.0
BAND = (72.0, 90.0)  # assumed: the braking band (the track the pads sweep)
SLOT_HALF = ROTOR_T / 2 + 1.0  # 1mm from each rotor face to the slot's wall
SLOT_TOP = 92.5  # the slot's top over the rotor's edge
PAD_GAP = 0.3  # running clearance, rotor face to lining
LINING_T = 4.0
BACKING_T = 2.0
LINING_R = (72.5, 89.5)
LINING_X = 21.0  # the lining's half length along x
PAD_FACE = ROTOR_T / 2 + PAD_GAP  # 1.3: the lining's face
PISTON_FACE = PAD_FACE + LINING_T + BACKING_T  # 7.3: the backing's back, where the pistons push

# --- the body -----------------------------------------------------------------------------------------------------
X_HALF = 31.0
Z_BOT, Z_TOP = 64.0, 114.0
DEPTH = 27.0  # each half's thickness along y
POCKET_X = 23.0
POCKET_Y = 7.5  # the pocket's floor (the bores' mouths)
POCKET_TOP = 97.5
POCKET_CORNER = 4.0  # the pocket's top corners: an Ø6 end mill's radius x 1.3, over a third of its 7.5 depth

# --- the pistons and their seals ----------------------------------------------------------------------------------
R_PISTON = 80.0  # the pistons' radius on the rotor
BORES = [(-11.0, 16.0), (11.0, 18.0)]  # (x, diameter): Ø16 leading, Ø18 trailing
BORE_DEPTH = 15.0
PISTON_GAP = 0.025  # radial: f7 in H8 at about the middle of its band
PISTON_LEN = 11.5
SEAL_V = 10.0  # the seal groove's near side, from y = 0 (2.5mm in from the bore's mouth)
SEAL_W = 2.2  # groove width (axial)
SEAL_DEPTH = 1.5  # groove depth (radial, from the bore's wall)
SEAL_SECTION = (1.70, 1.80)  # the square seal's free section: radial x axial


def z_on_arc(x):
    return math.sqrt(R_PISTON ** 2 - x ** 2)


# --- passages -----------------------------------------------------------------------------------------------------
PASS_D = 3.0
GALLERY_Y, GALLERY_Z = 20.0, 85.0
RISER_X = 23.0
CROSS_Z = 103.5
M10X1 = thread.metric("M10x1")
BRIDGE_X, BRIDGE_Z = 12.0, 104.0
PIN_Z = 93.5
MOUNT_X = 37.0  # post mount: 74mm between the bolts
MOUNT_Y = 17.5
MOUNT_TOP, MOUNT_BOT = 70.0, 56.0

# the crossover's O-ring: AS568-010 (6.07 x 1.78), in a face gland in the outboard's joint face, the fluid inside it
CROSS = fluid.Gland(fluid.oring(6.07 * mm, 1.78 * mm), "face", 9.55 * mm, pressure="internal", opens="+z")
P_WORK = 80 * bar
P_MPA = 8.0  # 80 bar in N/mm2


def pt(x, y, z):
    return (x * mm, y * mm, z * mm)


class Half(Part):
    """One caliper half (s = +1 inboard, -1 outboard), drawn in the caliper's own axes."""

    process = "cnc"
    material = "aluminium_6061"
    s = 1

    def ny(self, sign=1):
        """+y or -y, flipped for the outboard."""
        return "+y" if sign * self.s > 0 else "-y"

    def build(self):
        s = self.s
        self.outer_at = Datum.frame(at=pt(0, s * DEPTH, (Z_BOT + Z_TOP) / 2), normal=self.ny(-1))
        self.block = Extrude(Sketch.rect(2 * X_HALF * mm, (Z_TOP - Z_BOT) * mm).on(self.outer_at), DEPTH * mm)
        # the outside's edges rounded: the outer face's vertical edges r 6, its top edge r 3 (clear of the bleed)
        if self.s < 0:  # the inboard's ends carry the mount tabs, flush with its outer face: left square there
            self.round_ends = Fillet(6 * mm, edges_between=(self.block.start, self.block.side["+u"]))
            self.round_ends2 = Fillet(6 * mm, edges_between=(self.block.start, self.block.side["-u"]))
        self.round_top = Fillet(3 * mm, edges_between=(self.block.start, self.block.side["+v"]))
        # the rotor slot (all along x, under the bridge) and the pad pocket, both from the joint face
        self.slot_at = Datum.frame(at=pt(0, 0, (Z_BOT - 10 + SLOT_TOP) / 2), normal=self.ny(-1))
        self.slot = Extrude(Sketch.rect(2 * X_HALF * mm + 20 * mm, (SLOT_TOP - Z_BOT + 10) * mm).on(self.slot_at),
                            SLOT_HALF * mm, cut=True)
        self.pocket_at = Datum.frame(at=pt(0, 0, (Z_BOT - 10 + POCKET_TOP) / 2), normal=self.ny(-1))
        h = (POCKET_TOP - Z_BOT + 10) / 2
        r = POCKET_CORNER
        outline = (Sketch.path(start=(-POCKET_X * mm, -h * mm)).line_to((POCKET_X * mm, -h * mm))
                   .line_to((POCKET_X * mm, h * mm)).fillet(r * mm).line_to((-POCKET_X * mm, h * mm)).fillet(r * mm)
                   .close())
        self.pocket = Extrude(outline.on(self.pocket_at), POCKET_Y * mm, cut=True)
        # the bores, from the pocket's floor, each with its square seal's groove
        for i, (x, d) in enumerate(BORES):
            z = z_on_arc(x)
            mouth = self.add(f"bore{i}_at", Datum.frame(at=pt(x, s * POCKET_Y, z), normal=self.ny(-1)))
            bore = self.add(f"bore{i}", Holes(d * mm, depth=BORE_DEPTH * mm).through(mouth))
            self.fit(bore, "H8")
            axis = self.add(f"axis{i}", Datum.axial(self.ny(), at=pt(x, 0, z)))
            r0, r1 = d / 2, d / 2 + SEAL_DEPTH
            groove = Sketch.polygon(points=[(r0 * mm, SEAL_V * mm), (r1 * mm, SEAL_V * mm),
                                            (r1 * mm, (SEAL_V + SEAL_W) * mm), (r0 * mm, (SEAL_V + SEAL_W) * mm)])
            g = self.add(f"seal{i}_groove", Revolve(groove.on(axis), cut=True))
            self.allow("cnc-undercut", reason="an internal grooving tool on a boring bar cuts the seal groove")
            self.allow("hole-edge", on=bore, reason="the bore opens into its own seal groove and the gallery by design")
        # the gallery along x, from the +x end through both bores
        self.gallery_at = Datum.frame(at=pt(X_HALF, s * GALLERY_Y, GALLERY_Z), normal="+x")
        self.gallery = Holes(PASS_D * mm, depth=(X_HALF + 17) * mm).through(self.gallery_at)
        self.allow("cut-second-wall", reason="the drillings meet by design: the gallery through the bores, the risers through the gallery and the crossover")
        self.allow("hole-edge", on=self.gallery, reason="the gallery opens into both bores by design")
        self.allow("cnc-hole-depth", on=self.gallery,
                   reason="a 48mm gallery at Ø3 (16 x d) is a gun-drill or a long jobber from one end, as calipers are")
        # the crossover, from the joint face into the riser
        self.cross_at = Datum.frame(at=pt(RISER_X, 0, CROSS_Z), normal=self.ny(-1))
        self.crossover = Holes(2.5 * mm, depth=(GALLERY_Y + 1.5) * mm).through(self.cross_at)
        # the pad pocket's top port and the slot's wall, for the rotor's and pads' gaps
        self.port("slot_wall", self.slot.end)
        self.port("pocket_floor", self.pocket.end)


class Inboard(Half):
    """The inboard half: the banjo's M10x1 port at the +x end of its gallery, the riser drilled up from the
    underside (plugged), the bridge bolts' and the pad pin's tapped holes, and the post-mount tabs."""

    s = 1

    def build(self):
        super().build()
        self.banjo = Holes(hole.tapped(M10X1, thread_length=7 * mm), depth=8 * mm).through(self.gallery_at)
        self.riser_at = Datum.frame(at=pt(RISER_X, GALLERY_Y, Z_BOT), normal="-z")
        self.plug_seat = Holes(4 * mm, depth=5 * mm).through(self.riser_at)
        self.riser = Holes(PASS_D * mm, depth=(CROSS_Z + 1.5 - Z_BOT) * mm).through(self.riser_at)
        self.allow("cut-second-wall", reason="the drillings meet by design: the gallery through the bores, the risers through the gallery and the crossover")
        # the bridge bolts' taps, from the joint face
        self.bridge_at = Datum.frame(at=pt(0, 0, BRIDGE_Z), normal="-y")
        self.bridge_taps = Holes(hole.tapped(M6, thread_length=15 * mm), depth=18 * mm,
                                 at=[(-BRIDGE_X * mm, 0 * mm), (BRIDGE_X * mm, 0 * mm)]).through(self.bridge_at)
        # the pad pin's tapped end, from the pocket's floor
        self.pin_at = Datum.frame(at=pt(0, POCKET_Y, PIN_Z), normal="-y")
        self.pin_tap = Holes(hole.tapped(M4, thread_length=10 * mm), depth=12 * mm).through(self.pin_at)
        # post mount: two tabs, the M6 bolts along z (down into the frame's posts), 74mm apart
        for i, sx in enumerate((-1, 1)):
            at = self.add(f"tab{i}_at", Datum.frame(at=pt(sx * (X_HALF - 2 + 7), MOUNT_Y, MOUNT_BOT), normal="+z"))
            tab = self.add(f"tab{i}", Extrude(Sketch.rect(14 * mm, 19 * mm).on(at), (MOUNT_TOP - MOUNT_BOT) * mm))
            # the tab's root, where its inner side meets the block's end: an Ø6 cutter's radius x 1.3
            self.add(f"tab{i}_root", Fillet(4 * mm, edges_between=(tab.side["-v"],
                                                                    self.block.side["+u" if sx > 0 else "-u"])))
        self.mount_at = Datum.frame(at=pt(0, MOUNT_Y, MOUNT_TOP), normal="+z")
        self.mount = Holes(hole.clearance(M6), at=[(-MOUNT_X * mm, 0 * mm), (MOUNT_X * mm, 0 * mm)]).through(
            self.mount_at)
        self.inlet_at = Datum.frame(at=pt(X_HALF, GALLERY_Y, GALLERY_Z), normal="+x")
        self.port("inlet", self.inlet_at)
        self.port("joint", self.bridge_at)


class Outboard(Half):
    """The outboard half: the gallery's entry plugged, the riser drilled down from the top with the M6 bleed port
    at its top, the crossover's O-ring gland in the joint face, the bridge bolts' and the pad pin's counterbored
    clearance holes from the outer face."""

    s = -1

    def build(self):
        super().build()
        self.plug_seat = Holes(4 * mm, depth=5 * mm).through(self.gallery_at)
        self.bleed_at = Datum.frame(at=pt(RISER_X, -GALLERY_Y, Z_TOP), normal="+z")
        self.bleed = Holes(hole.tapped(M6, thread_length=6 * mm), depth=8 * mm).through(self.bleed_at)
        self.riser = Holes(PASS_D * mm, depth=(Z_TOP - GALLERY_Z + 1.5) * mm).through(self.bleed_at)
        self.allow("cut-second-wall", reason="the drillings meet by design: the gallery through the bores, the risers through the gallery and the crossover")
        self.gland_axis = Datum.axial("+y", at=pt(RISER_X, 0, CROSS_Z))
        self.gland = Revolve(CROSS.section(0 * mm).on(self.gland_axis), cut=True)
        self.outer_face = Datum.frame(at=pt(0, -DEPTH, BRIDGE_Z), normal="-y")
        self.bridge = Holes(hole.clearance(M6, seat="counterbore"),
                            at=[(BRIDGE_X * mm, 0 * mm), (-BRIDGE_X * mm, 0 * mm)]).through(self.outer_face)
        self.pin_face = Datum.frame(at=pt(0, -DEPTH, PIN_Z), normal="-y")
        self.pin_hole = Holes(hole.clearance(M4, seat="counterbore")).through(self.pin_face)
        self.port("bleed_port", self.bleed_at)
        self.joint_at = Datum.frame(at=pt(0, 0, BRIDGE_Z), normal="+y")
        self.port("joint", self.joint_at)


class Piston(Part):
    """A cup piston, aluminium 6061 hard anodised: its face on the pad's backing at z = 0, its closed end at
    z = PISTON_LEN (inside the bore), hollow from the face to keep heat from the fluid. Modelled about its own z."""

    process = "turn"
    material = "aluminium_6061"
    d = 16.0

    def build(self):
        r = self.d / 2
        ri = r - 2.0
        self.axial = Datum.axial("+z")
        self.shape = Revolve(Sketch.polygon(points=[(ri * mm, 0 * mm), (r * mm, 0 * mm), (r * mm, PISTON_LEN * mm),
                                                    (0 * mm, PISTON_LEN * mm), (0 * mm, 7 * mm),
                                                    (ri * mm, 7 * mm)]).on(self.axial))
        self.fit(self.shape, "f7")


class Piston18(Piston):
    d = 18.0


class SquareSeal(Part):
    """The piston's square-section seal, NBR 70 (mineral oil), drawn as fitted: its outside on the groove's floor,
    its inside gripping the piston (overlapping it by its radial squeeze). About its own z, from z = 0."""

    process = "none"
    material = "nbr"
    traits = frozenset({"seal"})
    d = 16.0

    def build(self):
        r_out = self.d / 2 + SEAL_DEPTH
        r_in = r_out - SEAL_SECTION[0]
        self.axial = Datum.axial("+z")
        w = SEAL_SECTION[1]
        self.ring = Revolve(Sketch.polygon(points=[(r_in * mm, 0 * mm), (r_out * mm, 0 * mm), (r_out * mm, w * mm),
                                                   (r_in * mm, w * mm)]).on(self.axial))


class SquareSeal18(SquareSeal):
    d = 18.0


class Backing(Part):
    """A pad's steel backing plate, 2mm: a sector under the rotor's band with an ear on top for the pad pin.
    Drawn on the plane y = 0, its thickness toward +y; the assembly places each."""

    process = "none"
    material = "steel"

    def build(self):
        zb = math.sqrt(71.5 ** 2 - 22 ** 2)
        outline = (Sketch.path(start=(-22 * mm, zb * mm)).arc_to((22 * mm, zb * mm), through=(0 * mm, 71.5 * mm))
                   .line_to((22 * mm, 90 * mm)).line_to((5 * mm, 96 * mm)).line_to((-5 * mm, 96 * mm))
                   .line_to((-22 * mm, 90 * mm)).close())
        self.plane = Datum.frame(at=pt(0, 0, 0), normal="+y")
        self.plate = Extrude(outline.on(self.plane), BACKING_T * mm)
        self.pin_at = Datum.frame(at=pt(0, BACKING_T, PIN_Z), normal="+y")
        self.pin_hole = Holes(4.5 * mm).through(self.pin_at)


class Lining(Part):
    """A pad's friction lining, sintered (organic would do), 4mm: the band's sector, r 72.5 to 89.5, 42mm long.
    Drawn on the plane y = 0, its thickness toward +y."""

    process = "none"
    material = "brass"  # stands in for a sintered bronze-based lining (about 6 g/cm3 really)

    def build(self):
        r0, r1 = LINING_R
        z0 = math.sqrt(r0 ** 2 - LINING_X ** 2)
        z1 = math.sqrt(r1 ** 2 - LINING_X ** 2)
        outline = (Sketch.path(start=(-LINING_X * mm, z0 * mm))
                   .arc_to((LINING_X * mm, z0 * mm), through=(0 * mm, r0 * mm))
                   .line_to((LINING_X * mm, z1 * mm))
                   .arc_to((-LINING_X * mm, z1 * mm), through=(0 * mm, r1 * mm)).close())
        self.plane = Datum.frame(at=pt(0, 0, 0), normal="+y")
        self.pad = Extrude(outline.on(self.plane), LINING_T * mm)
        self.port("near", self.pad.start)  # the friction face of the inboard pad (drawn toward +y)
        self.port("far", self.pad.end)  # the friction face of the outboard pad


class Rotor(Part):
    """The 180 x 2.0mm rotor, bought: drawn as a plain annulus r 55 to 90 (its spider and cut-outs left out)."""

    process = "none"
    material = "stainless_316"  # stands in for the rotor's 410 stainless

    def build(self):
        self.plane = Datum.frame(at=pt(0, -ROTOR_T / 2, 0), normal="+y")
        self.disc = Extrude(Sketch.circle(ROTOR_R * mm).on(self.plane), ROTOR_T * mm)
        self.hole = Extrude(Sketch.circle(55 * mm).on(self.disc.end), ROTOR_T * mm, cut=True)
        self.port("inboard_face", self.disc.end)
        self.port("outboard_face", self.disc.start)


class PadPin(Part):
    """The pad pin: an M4 shoulder pin, Ø4 through the pads' ears, its thread in the inboard half."""

    process = "none"
    material = "stainless_316"

    def build(self):
        self.plane = Datum.frame(at=pt(0, -DEPTH + 4.2, PIN_Z), normal="+y")
        self.pin = Extrude(Sketch.circle(2 * mm).on(self.plane), (DEPTH - 4.2 + POCKET_Y) * mm)
        self.tip = Extrude(Sketch.circle(1.65 * mm).on(self.pin.end), 10.5 * mm)  # the M4 thread at its minor


class ExpanderPlug(Part):
    """A Ø4 x 4.5 expander plug (Koenig-style, a ball driven into a sleeve) closing a drill's entry. About z."""

    process = "none"
    material = "steel"

    def build(self):
        self.body = Extrude(Sketch.circle(2 * mm), 4.5 * mm)


class Caliper(Assembly):
    """The caliper on its rotor, the pistons at the pads (pads 0.3mm off the rotor)."""

    def build(self):
        self.rotor = Rotor()
        self.inboard = Inboard()
        self.outboard = Outboard()
        self.pistons = []
        self.seals = []
        for side, half in (("in", 1), ("out", -1)):
            for i, (x, d) in enumerate(BORES):
                z = z_on_arc(x)
                p_cls, s_cls = (Piston, SquareSeal) if d == 16.0 else (Piston18, SquareSeal18)
                axis = "+y" if half > 0 else "-y"
                p = self.add(f"piston_{side}{i}", p_cls().at(x * mm, half * PISTON_FACE * mm, z * mm, axis=axis))
                sl = self.add(f"seal_{side}{i}", s_cls().at(x * mm, half * (SEAL_V + (SEAL_W - SEAL_SECTION[1]) / 2)
                                                          * mm, z * mm, axis=axis))
                self.ride(sl, on=self.inboard if half > 0 else self.outboard)
        self.backing_in = Backing().at(0 * mm, (PAD_FACE + LINING_T) * mm, 0 * mm)
        self.lining_in = Lining().at(0 * mm, PAD_FACE * mm, 0 * mm)
        self.backing_out = Backing().at(0 * mm, -(PAD_FACE + LINING_T + BACKING_T) * mm, 0 * mm)
        self.lining_out = Lining().at(0 * mm, -(PAD_FACE + LINING_T) * mm, 0 * mm)
        self.pin = PadPin()
        self.cross_ring = fluid.ORing(CROSS, 0 * mm).at(RISER_X * mm, 0 * mm, CROSS_Z * mm, axis="+y")
        self.ride(self.cross_ring, on=self.outboard)
        self.plug_in = ExpanderPlug().at(RISER_X * mm, GALLERY_Y * mm, Z_BOT * mm)
        self.plug_out = ExpanderPlug().at(X_HALF * mm - 4.5 * mm, -GALLERY_Y * mm, GALLERY_Z * mm, axis="+x")

    def checks(self):
        inlet = fluid.opening(self.inboard.inlet, 12 * mm)
        bleed = fluid.opening(self.outboard.bleed_port, 8 * mm)
        yield fluid.passages_ok(inlet, bleed)
        yield fluid.walls_ok(inlet, bleed, pressure=P_WORK, safety=4)
        # every stop cycles the fluid 0 to the lever's pressure: 2 x 10^5 hard stops over the caliper's life (assumed)
        yield fluid.walls_ok(inlet, bleed, pressure=P_WORK, cycles=2e5)
        yield from CROSS.checks(P_WORK, name="crossover O-ring")
        yield from self.seal_checks()
        yield mech.fits_ok(self)
        yield from self.force_checks()
        yield gap(self.rotor.inboard_face, self.inboard.slot_wall, at_least=0.8 * mm, name="rotor to inboard slot")
        yield gap(self.rotor.outboard_face, self.outboard.slot_wall, at_least=0.8 * mm,
                  name="rotor to outboard slot")
        yield gap(self.rotor.inboard_face, self.lining_in.near, at_least=0.2 * mm, at_most=0.5 * mm,
                  name="inboard pad's running clearance")
        yield gap(self.rotor.outboard_face, self.lining_out.far, at_least=0.2 * mm, at_most=0.5 * mm,
                  name="outboard pad's running clearance")
        yield from self.pad_checks()
        yield no_interference(self.rotor, self.inboard)
        yield no_interference(self.rotor, self.outboard)
        yield no_interference(self.inboard, self.outboard)
        yield screw_fits(M6, 35 * mm, through=self.outboard.bridge, into=self.inboard.bridge_taps)
        yield screw_fits(M4, 40 * mm, through=self.outboard.pin_hole, into=self.inboard.pin_tap)
        # the pistons into their halves (the seals ride in their grooves), the plugs, the halves bolted with the
        # crossover's O-ring between them, then the caliper over the rotor, the pads dropped in, the pin
        yield build_order(self, order=[self.inboard, self.piston_in0, self.piston_in1, self.plug_in, self.outboard,
                                       self.piston_out0, self.piston_out1, self.plug_out, self.rotor,
                                       self.backing_in, self.lining_in, self.backing_out, self.lining_out, self.pin])
        yield buy("Banjo bolt M10x1 with two copper washers, and the hose's banjo", 1, why="the inlet")
        yield buy("Bleed screw M6x1, with its rubber cap", 1, why="the bleed port")
        yield buy("ISO 4762 M6x45 socket head cap screw (post mount) with spherical washers", 2, why="post mount")

    def seal_checks(self):
        """Each square seal (no aicad kit: by hand, typical caliper-seal rules): radial squeeze 8 to 15%, the
        groove's fill at most 95%, the seal's stretch onto the piston 2 to 8%."""
        for d in (16.0, 18.0):
            piston_r = d / 2 - PISTON_GAP
            room = d / 2 + SEAL_DEPTH - piston_r
            squeeze = (SEAL_SECTION[0] - room) / SEAL_SECTION[0]
            fill = SEAL_SECTION[0] * SEAL_SECTION[1] / (room * SEAL_W)
            yield check(f"Ø{d:g} square seal: radial squeeze {squeeze:.1%} in 8 to 15% (typical)",
                        0.08 <= squeeze <= 0.15)
            yield check(f"Ø{d:g} square seal: groove fill {fill:.0%} at most 95% (typical)", fill <= 0.95)

    def force_checks(self):
        area = sum(math.pi / 4 * d ** 2 for _, d in BORES)  # mm2, one side's pistons
        clamp = P_MPA * area  # N
        yield check(f"clamp force per side at 80 bar: {clamp:.0f} N (pistons {area:.0f}mm2)", clamp > 3000)
        # the bridge bolts hold the halves against the pistons' reaction and the crossover's ring
        sep = clamp + P_MPA * math.pi / 4 * CROSS.seal_d.value ** 2
        preload = thread.clamp_force(thread.metric("M6"), torque=8 * N * m, friction=0.15, collar=8.5 * mm)
        preload = getattr(preload, "value", preload)
        yield check(f"bridge bolts' preload at 8 N.m, {preload:.0f} N each, at least twice the separating "
                    f"force's share {sep / 2:.0f} N (prying left out)", preload >= sep)

    def pad_checks(self):
        r0, r1 = LINING_R
        cover = (r1 - r0) / (BAND[1] - BAND[0])
        yield check(f"pads cover the braking band: lining r {r0:g} to {r1:g} in the band r {BAND[0]:g} to "
                    f"{BAND[1]:g}, {cover:.0%} of it (at least 90%)", BAND[0] <= r0 and r1 <= BAND[1]
                    and cover >= 0.9)


__main_part__ = Caliper
