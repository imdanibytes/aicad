"""The impeller: a printed wheel (hub disc, 12 backward-curved blades, the hub on the motor's D-shaft) and a
printed front shroud glued onto the blades' tops.

Intake
- purpose: the rotor of a small fume extractor's centrifugal blower (given)
- 120mm across, 12 to 16 backward-curved blades, a hub disc and a front shroud with a round eye (given)
- PETG on a 250 x 250mm bed (given); 0.4mm nozzle, 1.2mm min wall (project)
- the hub takes a 5mm shaft with a flat, held by a set screw (given): an M3 set screw in a heat-set insert (assumed)
- 4000rpm, the 42BLF01's rated speed (assumed)

Options
- one piece (blades between the discs): the shroud would print as a 60mm-wide ceiling over the blades, needing
  supports in every passage that cannot be cleaned out; rejected.
- two pieces, the wheel printed disc down and the shroud printed flat, glued, the blades' tops in 1mm locating
  grooves: chosen (the usual way small printed impellers are made).
- blade: a single circular arc (Eck's construction from the inlet and outlet angles, 30 and 35deg to the tangent)
  over a log spiral or an airfoil: the arc is the conventional sheet-metal blade, one tangent-continuous face.
"""
from aicad import Cylinder, Datum, Extrude, Holes, Part, Pose, Sketch, deg, hole, max_overhang, min_wall, mm
from aicad.catalog import M3, M3_HEATSET, Shaft
from aicad.parts import set_screw

from lib import geom as g
from lib import sketches

DISC_T = 2.5 * mm          # the hub disc
BLADE_H = 16 * mm          # the blades' span between the discs (b2/D2 0.13)
GROOVE = 1 * mm            # the blades run this far into the shroud's grooves
SHROUD_T = 2.5 * mm
EYE_R = 31 * mm            # the shroud's eye
BOSS_R = 11 * mm
BOSS_H = 14.5 * mm         # above the disc (past the shaft's tip, so the insert keeps a wall above it)
SET_Z = 12 * mm            # the set screw's axis above the disc's back: on the shaft's flat (z 11 to 26 from the
                           # motor's face), high in the eye so a ball-end key reaches it over the shroud

# the 42BLF01's shaft: 5mm, 4.5mm across its flat (aicad catalog 42blf01)
D5 = Shaft("D5_FLAT", 5 * mm, source="42BLF01 listing: Ø5 shaft, 0.5mm flat", flat=4.5 * mm)


class Wheel(Part):
    """The hub disc, its boss and the 12 blades; origin the disc's back face on the axis, +z toward the eye."""

    def build(self):
        self.disc = Cylinder(g.R2 * mm, DISC_T)
        self.boss = Cylinder(BOSS_R, BOSS_H).on(self.disc.top)
        self.blades = Extrude(sketches.blade().on(self.disc.top).at_each(
            [Pose(0 * mm, 0 * mm, turn=i * 360 / g.BLADES * deg) for i in range(g.BLADES)]), BLADE_H + GROOVE)
        self.bore = Holes(hole.bore(D5, fit="snug", flat="+y")).through(self.boss.top)
        # two M3 set screws in heat-set inserts, opposite each other: +y on the shaft's flat, -y on its round, so the
        # brass of the inserts and screws (which aicad's mass leaves out) balances itself
        self.set_frame = Datum.frame(at=(0 * mm, BOSS_R, SET_Z), normal="+y")
        self.set_insert = Holes(hole.insert(M3_HEATSET)).through(self.set_frame)
        # on from the insert's floor to the bore, so an M3x8 set screw reaches the flat (r 2.0)
        self.set_floor = Datum.frame(at=(0 * mm, BOSS_R - 6.7 * mm, SET_Z), normal="+y")
        self.set_hole = Holes(hole.clearance(M3)).through(self.set_floor)
        self.port("set", self.set_frame, hardware=set_screw(M3))
        self.set2_frame = Datum.frame(at=(0 * mm, -BOSS_R, SET_Z), normal="-y")
        self.set2_insert = Holes(hole.insert(M3_HEATSET)).through(self.set2_frame)
        self.set2_floor = Datum.frame(at=(0 * mm, -(BOSS_R - 6.7 * mm), SET_Z), normal="-y")
        self.set2_hole = Holes(hole.clearance(M3)).through(self.set2_floor)
        self.port("set2", self.set2_frame, hardware=set_screw(M3))
        self.allow("hole-edge", on=self.bore, reason="the bore meets the set screws' holes by design (their way in)")
        self.allow("hole-edge", on=self.set2_hole, reason="the set screw's hole opens into the bore by design")
        self.port("tip", self.disc.side)
        self.port("back", self.disc.bottom)

    def checks(self):
        yield min_wall()
        yield max_overhang()


class Shroud(Part):
    """The front shroud: a flat ring from the eye to the tips, the blades' tops in 1mm grooves on its back;
    origin its back face on the axis. Printed front face down (its grooves open upward)."""

    print_direction = (0, 0, -1)

    def build(self):
        self.ring = Cylinder(g.R2 * mm, SHROUD_T)
        self.eye = Extrude(Sketch.circle(EYE_R).on(self.ring.top, offset=(0 * mm, 0 * mm)), SHROUD_T, cut=True)
        self.groove_level = Datum.offset(self.origin, GROOVE)
        self.grooves = Extrude(sketches.blade(grow=0.15, r_in=g.R1 - 0.5, r_out=g.R2 + 1.0).on(self.groove_level).at_each(
            [Pose(0 * mm, 0 * mm, turn=i * 360 / g.BLADES * deg) for i in range(g.BLADES)]), GROOVE, cut=True)
        self.port("tip", self.ring.side)
        self.port("front", self.ring.top)

    def checks(self):
        yield min_wall()
        yield max_overhang()

__main_part__ = None  # built and checked inside parts/blower.py
