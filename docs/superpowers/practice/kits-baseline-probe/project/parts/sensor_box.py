"""An outdoor printed enclosure for a wireless sensor board, hung on a wall.

Intake:
- purpose: house an 80 x 60 x 1.6mm sensor board with a TO-220 LM7805 (12V to 5V at 0.4A, 2.8W) and a
  2.45GHz patch antenna that radiates out through the lid (given);
- what it carries: the board on four standoffs, the antenna board under the lid, a 12V lead in (given);
- plain or fancy: plain (assumed);
- constraints: PETG, a 0.4mm nozzle, a base and a lid, the lid's lip located inside the base wall with a
  small clearance, four screws (given); M3 heat-set inserts, stainless M3 countersunk lid screws, an M16
  cable gland for the lead, mounted on a shaded wall, 40C air (assumed: a 40C day given).

Mounted: the base's floor on the wall (three M4 screws through ears), its long axis (x) vertical, +x up,
the cable gland in the bottom (-x) end so the lead drips away; the lid faces out from the wall, so the
patch's main beam is horizontal, square to the wall (+z of the case).

Options considered:
1. a sealed box, the regulator's heat out through the walls only: the hand model gives the inside air
   about 77C on a 40C day, past PETG's ~70C HDT and the junction past 125C: rejected (the checks below
   say so with the vents set to zero: -o vent_h=0mm is not allowed, so it is a check of its own);
2. a box with a low and a high group of vent slots in the side walls, a chimney when hung (chosen);
3. a buck converter in place of the linear regulator (0.3W, no vents needed): the best fix, but the
   brief gives the linear part, so it is recorded as the recommendation only.

The antenna: a single rectangular patch on 1.6mm FR-4 (eps_r 4.4), sized by Balanis' transmission-line
model for 2.45GHz with the lid's radome shift (assumed -0.4%) taken out, on a 50 x 50mm ground board
hung 12mm under the lid from four lid standoffs, patch side to the lid.

Printing: the case floor down (its open side up, no support: the vent slots have 45deg pointed tops, the gland's
16mm hole is round in an upright wall: see the build); the lid outside face down, its countersinks opening onto
the bed, its lip and antenna posts up. Both have a 0.5mm bed chamfer. Inside corners are left sharp: nothing
loads them but the board's and antenna's weight (departure from designing-for-fdm's fillet rule).

Not modelled by aicad, done by hand in lib/physics.py and stated as check()s: the heat in the box, the patch's
resonance, beam, gain and drift, thermal growth. Not checked at all: rain through the vents (insect mesh and the
slots' sides, not a hood), a gasket under the lid (the lip only locates; the box is not sealed), UV ageing of
PETG (paint or ASA for long life), the coax and the 12V cable's routing inside."""
from aicad import (M3, M3_FLAT, M3_HEATSET, M4, Assembly, Bolt, Box, Chamfer, Cylinder, Datum, Extrude, Holes, Insert,
                   Length, Part, Shell, Sketch, Stack, build_order, buy, check, deg, gap, grid, hole, joint, min_wall, mm,
                   no_interference, screw_fits, xyz)
from aicad.parts import GLAND_M16, CableGland, GlandNut

from math import log10

from lib import physics as ph

F0 = 2.45e9  # Hz, the target (given)
C_MM_LAMBDA = ph.C0 / F0 * 1000 * mm  # the free-space wavelength, 122mm
PATCH_W, PATCH_L = ph.patch_design(F0 / (1 + ph.RADOME_SHIFT), ph.EPS_R, 1.6e-3)  # m, the lid's shift taken out


def corners(dx, dy, x=0 * mm, y=0 * mm):
    return [(x + u, y + v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top (prints without support)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


class SensorBoard(Part):
    """The bought-in sensor board: 80 x 60 x 1.6mm FR-4, M3 holes 4mm in from each edge (assumed), the
    LM7805 standing at its +x end with a 25mm clip-on heatsink (one envelope), a 2-way 5mm screw terminal
    for the 12V lead at its -x end, its other parts under 8mm."""

    process = "none"
    material = "fr4"
    width: Length = 80 * mm
    depth: Length = 60 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 72 * mm
    hole_dy: Length = 52 * mm
    parts_h: Length = 8 * mm
    reg_h: Length = 25 * mm  # TO-220 standing (about 20mm) with its clip-on heatsink (25mm)

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.holes = Holes(hole.clearance(M3, "close"), at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        self.components = Box(44 * mm, 44 * mm, self.parts_h).on(self.board.top, offset=xyz(x=-4 * mm, y=0 * mm))
        self.regulator = Box(13 * mm, 20 * mm, self.reg_h).on(self.board.top, offset=xyz(x=29.5 * mm, y=0 * mm))
        self.terminal = Box(7.5 * mm, 10 * mm, 10 * mm).on(self.board.top, offset=xyz(x=-35 * mm, y=0 * mm))
        self.port("mount", self.holes, face=self.board.bottom, hardware=M3)
        self.port("underside", self.board.bottom, load="up")
        self.port("heatsink_top", self.regulator.top)
        self.port("heatsink_side", self.regulator.left)  # its side toward the antenna


class PatchAntenna(Part):
    """A 2.45GHz rectangular patch on a 50 x 50 x 1.6mm FR-4 ground board, the patch on its top face, a U.FL
    socket on its ground side (the probe feed); M3 holes on a 42mm square."""

    process = "none"
    material = "fr4"
    size: Length = 58 * mm  # 6h (9.6mm) of ground past the patch each side (Balanis)
    thickness: Length = 1.6 * mm
    hole_d: Length = 50 * mm

    def build(self):
        self.board = Box(self.size, self.size, self.thickness)
        # the patch: its resonant length L along y, its width W along x; copper 35um
        self.patch = Box(PATCH_W * 1000 * mm, PATCH_L * 1000 * mm, 0.035 * mm).on(self.board.top)
        self.ufl = Box(3 * mm, 3 * mm, 1.25 * mm).on(self.board.bottom, offset=xyz(x=0 * mm, y=-6 * mm))
        self.holes = Holes(hole.clearance(M3, "close"), at=corners(self.hole_d, self.hole_d)).through(self.board.bottom)
        self.port("mount", self.holes, face=self.board.top, hardware=M3)
        self.port("face", self.board.top, load="down")  # it is screwed up against the lid's standoffs
        self.port("patch_face", self.patch.top)


class Case(Part):
    """The base: an open box printed floor down, standoffs on the board's pattern, corner bosses to the rim
    for the lid, the gland's hole in the -x end, vent slots low and high in both side walls, wall ears."""

    length: Length = 108 * mm
    width: Length = 79 * mm
    height: Length = 39.1 * mm
    wall: Length = 2.5 * mm
    standoff: Length = 7 * mm
    boss_d: Length = 8 * mm
    hole_dx: Length = 72 * mm
    hole_dy: Length = 52 * mm
    board_x: Length = 4.5 * mm
    gland_z: Length = 19 * mm
    vent_n: Length = 6 * mm  # slots per group (a Length so -o can set it; read as a count)
    vent_h: Length = 12 * mm
    vent_z: Length = 20 * mm
    ear: Length = 14 * mm
    insert: Insert = M3_HEATSET

    def bosses_at(self):
        inset = self.wall + self.boss_d / 2 - 1.5 * mm
        return corners(self.length - 2 * inset, self.width - 2 * inset)

    def vent_x(self):
        """The two vent groups' centres along x: clear of the corner bosses."""
        n = int(round(self.vent_n / mm))
        half = (n - 1) * 4 * mm / 2 + 1 * mm
        x = self.length / 2 - 12 * mm - half
        return (-x, x)

    def build(self):
        self.body = Box(self.length, self.width, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, x=self.board_x))
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(self.bosses_at())
        self.board_inserts = Holes(hole.insert(self.insert)).through(self.standoffs.top)
        self.lid_inserts = Holes(hole.insert(self.insert)).through(self.bosses.top)
        # the wall ears: one at the top (+x), two at the bottom either side of the gland
        e = self.ear
        self.ears = Box(e, 16 * mm, 5 * mm).at_each([(self.length / 2 + e / 2, 0 * mm),
                                                    (-self.length / 2 - e / 2, 27 * mm),
                                                    (-self.length / 2 - e / 2, -27 * mm)])
        self.wall_screws = Holes(hole.clearance(M4), at=[xyz(x=self.length / 2 + e / 2, y=0 * mm),
                                                         xyz(x=-self.length / 2 - e / 2, y=27 * mm),
                                                         xyz(x=-self.length / 2 - e / 2, y=-27 * mm)]
                                 ).through(self.body.bottom)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.bottom)  # against the first layer's flare
        self.gland_hole = Holes(hole.panel(GLAND_M16), at=[xyz(y=0 * mm, z=self.gland_z)]).through(self.body.left)
        n = int(round(self.vent_n / mm))
        for side, face in (("front", self.body.front), ("back", self.body.back)):
            for end, x in zip(("low", "high"), self.vent_x()):
                setattr(self, f"vents_{side}_{end}", Extrude(
                    pointed(2 * mm, self.vent_h).on(face, offset=xyz(x=x, z=self.vent_z))
                    .at_each(grid(n, 1, 4 * mm, 0 * mm)), self.wall + 1 * mm, cut=True))
        self.port("board", self.board_inserts, hardware=self.insert)
        self.port("rim", self.cavity.rim)
        self.port("inside_front", self.cavity.inner(self.body.front))
        self.port("on_wall", self.body.bottom, load="+x")  # hung, +x up: the wall holds the box up along its face

    def vent_area(self):
        """One group's open area (both side walls), mm2: each slot 2mm x vent_h and its 1mm pointed top."""
        n = int(round(self.vent_n / mm))
        return 2 * n * (2 * self.vent_h / mm + 1.0)

    def checks(self):
        yield min_wall()
        yield check("the insert holes stay blind over a wall-thick floor",
                    self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall)


class Lid(Part):
    """A plate with a ring lip inside the case wall, notched round the bosses, four countersunk M3 into the
    bosses; on its inside four standoffs carry the antenna board. Printed plate (outside) down."""

    length: Length = 108 * mm
    width: Length = 79 * mm
    thickness: Length = 3.2 * mm
    wall: Length = 2.5 * mm
    gap: Length = 0.3 * mm
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm
    boss_d: Length = 8 * mm
    antenna_h: Length = 12 * mm  # the antenna standoffs: the patch's air gap to the lid
    antenna_x: Length = 12 * mm  # in the lid's axes: lands at -12mm in the case's (the lid turns over about y)
    antenna_hole: Length = 50 * mm
    screw: Bolt = M3_FLAT
    insert: Insert = M3_HEATSET

    def build(self):
        lw, lwd = self.length - 2 * (self.wall + self.gap), self.width - 2 * (self.wall + self.gap)
        inset = self.wall + self.boss_d / 2 - 1.5 * mm
        at = corners(self.length - 2 * inset, self.width - 2 * inset)
        self.plate = Box(self.length, self.width, self.thickness)
        self.lip = Box(lw, lwd, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(lw - 2 * self.lip_wall, lwd - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_depth, cut=True)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.bottom)  # against the first layer's flare (before the
        # countersinks, so their rims stay sharp)
        self.screws = Holes(hole.clearance(self.screw, seat="countersink"), at=at).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)
        self.antenna_posts = Cylinder(self.boss_d / 2, self.antenna_h).on(self.top_plane).at_each(
            corners(self.antenna_hole, self.antenna_hole, x=self.antenna_x))
        self.antenna_inserts = Holes(hole.insert(self.insert)).through(self.antenna_posts.top)
        self.port("seat", self.top_plane)
        self.port("lip_front", self.lip.front)
        self.port("antenna", self.antenna_inserts, hardware=self.insert)

    def checks(self):
        yield min_wall()


class SensorBox(Assembly):
    wall: Length = 2.5 * mm
    gland_gap: Length = 16 * mm  # the board's -x end to the inner wall: the gland's nut and the lead's bend
    far_gap: Length = 4 * mm  # its +x end to the inner wall
    side_gap: Length = 7 * mm  # its long edges to the side walls: room for the corner bosses
    standoff: Length = 7 * mm
    lid_room: Length = 4 * mm  # over the heatsink to the lid's inside
    lip_gap: Length = 0.3 * mm
    vent_h: Length = 20 * mm
    vent_n: Length = 8 * mm
    t_amb: Length = 40 * mm  # C (a Length only so -o can sweep it: read as degrees C)
    spread: Length = 0 * mm  # a hand-made exploded view: -o spread=30mm (render only; the checks assume 0)

    def build(self):
        self.pcb = SensorBoard()
        length = self.pcb.width + self.gland_gap + self.far_gap + 2 * self.wall
        width = self.pcb.depth + 2 * (self.side_gap + self.wall)
        self.levels = Stack(floor=self.wall, standoff=self.standoff, pcb=self.pcb.thickness + self.pcb.reg_h,
                            lid_room=self.lid_room)
        board_x = -length / 2 + self.wall + self.gland_gap + self.pcb.width / 2
        self.case = Case(length=length, width=width, height=self.levels.height, wall=self.wall,
                         standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
                         board_x=board_x, vent_h=self.vent_h, vent_n=self.vent_n)
        self.lid = Lid(length=length, width=width, wall=self.wall, gap=self.lip_gap)
        self.antenna = PatchAntenna()
        e = self.spread
        joint(self.case.board, self.pcb.mount, turn=0 * deg, offset=(0 * mm, 0 * mm, e))  # the regulator at +x
        joint(self.case.rim, self.lid.seat, offset=(0 * mm, 0 * mm, 3 * e))
        joint(self.lid.antenna, self.antenna.mount, turn=0 * deg, offset=(0 * mm, 0 * mm, e))
        self.gland = CableGland(wall=self.wall).at(-length / 2 - e, 0 * mm, self.case.gland_z, axis="-x")
        self.nut = GlandNut(wall=self.wall).at(-length / 2 + e / 2, 0 * mm, self.case.gland_z, axis="-x")

    # ---- the hand physics, from the model's sizes ----
    def outside_area(self):
        """m2: every outer face but the floor's back, which is on the wall."""
        l, w = self.case.length / mm / 1000, self.case.width / mm / 1000
        h = (self.case.height + self.lid.thickness) / mm / 1000
        return l * w + 2 * (l + w) * h

    def air_rise(self, vented=True):
        a = self.case.vent_area() * 1e-6 if vented else 0.0
        lo, hi = self.case.vent_x()
        return ph.box_air_rise(self.outside_area(), self.wall / mm / 1000, vent_area=a,
                               stack_h=(hi - lo) / mm / 1000, t_amb=self.t_amb / mm)

    def checks(self):
        yield check("spread is 0: the checks read the assembled pose", self.spread == 0 * mm)
        yield buy("stainless pan-head wood screw 4 x 30mm with a 6mm wall plug", 3, why="the wall ears to the wall")
        yield buy("clip-on TO-220 heatsink, 25mm tall, 15 K/W or better (e.g. Fischer SK 409 25.4)", 1,
                  why="the LM7805's heatsink: the thermal checks read 15 K/W")
        yield buy("U.FL to U.FL coax pigtail, 100mm", 1, why="the antenna's feed to the board")
        yield buy("stainless insect mesh, 1mm, cut to 30 x 25mm", 4, why="glued inside each vent group")
        yield buy("2-core 0.5mm2 round cable, 5 to 8mm OD", 2, unit="m", why="the 12V lead through the gland")
        yield build_order(self, order=[self.case, self.gland, self.nut, self.lid])
        yield self.levels.check("pcb", self.pcb)
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield no_interference(self.antenna, self.pcb)
        yield no_interference(self.antenna, self.case)
        yield no_interference(self.antenna, self.lid)
        yield no_interference(self.gland, self.case)
        yield gap(self.pcb.heatsink_side, self.antenna.patch_face, at_least=0.15 * C_MM_LAMBDA,
                  name="the heatsink 0.15 lambda (18mm) or more from the patch: it does not detune it (assumed)")
        yield no_interference(self.nut, self.pcb)
        yield no_interference(self.nut, self.case)
        yield screw_fits(M3, 8 * mm, through=self.pcb.holes, into=self.case.board_inserts)
        yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.case.lid_inserts)
        yield screw_fits(M3, 8 * mm, through=self.antenna.holes, into=self.lid.antenna_inserts)
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the case wall (typical): the lid drops in")
        yield gap(self.pcb.heatsink_top, self.lid.seat, at_least=3 * mm,
                  name="the hot heatsink 3mm or more from the lid's PETG (assumed)")
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.gland_gap, self.far_gap, self.side_gap) >= 0.5 * mm)

        # heat: the regulator in the box on a 40C day
        t_amb = self.t_amb / mm
        sealed = t_amb + self.air_rise(vented=False)
        vented = t_amb + self.air_rise(vented=True)
        yield check(f"sealed, the air would pass PETG's HDT less 10C or the LM7805's Tj 125C "
                    f"(air {sealed:.0f}C, Tj {ph.junction(sealed):.0f}C): the box needs vents",
                    sealed > ph.PETG_HDT - 10 or ph.junction(sealed) > ph.TJ_MAX)
        yield check(f"vented, the inside air {vented:.0f}C stays 10C under PETG's ~70C HDT (assumed)",
                    vented <= ph.PETG_HDT - 10)
        yield check(f"vented, the LM7805's junction {ph.junction(vented):.0f}C stays under 125C (datasheet), "
                    f"its heatsink {ph.heatsink(vented):.0f}C", ph.junction(vented) <= ph.TJ_MAX)

        # the lid's lip, warm: base and lid grow alike; the worst case is the lid 10C warmer than the base
        # (assumed: the lid faces the sky), its lip growing toward the wall
        span = (self.case.width - 2 * self.wall) / 2
        closing = ph.ALPHA_PETG * 10 * (span / mm)
        yield check(f"warm, the lip keeps 0.1mm or more (0.3mm less {closing:.3f}mm with the lid 10C warmer)",
                    self.lip_gap / mm - closing >= 0.1)
        # the board on its standoffs: PETG grows past FR-4 between the holes; the screws' play takes it
        play = 3.2 * mm - M3.d  # the board's drilled close M3 hole (ISO 273, bare)
        for name, dt in (("warm", vented - 20), ("cold, -20C", -40)):
            mis = abs(ph.ALPHA_PETG - ph.ALPHA_FR4) * dt * (self.pcb.hole_dx / mm) / 2
            yield check(f"{name}, the standoffs move {mis:.3f}mm against the board's end holes, inside the M3's "
                        f"{play / mm / 2:.2f}mm play a side", mis <= play / mm / 2)

        # the antenna
        f = ph.patch_freq(PATCH_L, PATCH_W, ph.EPS_R, 1.6e-3) * (1 + ph.RADOME_SHIFT)
        bw = ph.patch_bandwidth(PATCH_L, PATCH_W, ph.EPS_R, 1.6e-3, f)
        e_bw, h_bw = ph.patch_beamwidths(PATCH_L, PATCH_W, ph.EPS_R, 1.6e-3, f)
        d = ph.patch_directivity(PATCH_L, PATCH_W, ph.EPS_R, 1.6e-3, f)
        gain = ph.patch_gain_dbi(d, ph.EFFICIENCY)
        yield check(f"the patch ({PATCH_W * 1e3:.2f} x {PATCH_L * 1e3:.2f}mm) resonates at {f / 1e9:.4f}GHz under "
                    f"the lid, within 0.5% of 2.45GHz; VSWR-2 band {bw * f / 1e6:.0f}MHz", abs(f / F0 - 1) <= 0.005)
        yield check(f"the patch's beam, broadside (square to the wall, out through the lid): H-plane {h_bw:.0f}deg, E-plane "
                    f"{'over 180' if e_bw >= 180 else f'{e_bw:.0f}'}deg on an infinite ground (about 100deg on its 58mm board, "
                    f"typical), directivity {10 * log10(d):.1f}dBi, gain about {gain:.1f}dBi (efficiency "
                    f"{ph.EFFICIENCY:.0%} assumed)",
                    gain > 3)
        warm = ph.patch_drift(vented - 23, PATCH_W, 1.6e-3) * f
        yield check(f"warm ({vented:.0f}C), the patch moves {warm / 1e6:.1f}MHz: within a quarter of its band",
                    abs(warm) <= bw * f / 4)
        yield check("the patch's ground board 6h or more past the patch each side (Balanis' rule)",
                    (self.antenna.size / mm / 1000 - max(PATCH_W, PATCH_L)) / 2 >= 6 * 1.6e-3)


__main_part__ = SensorBox
