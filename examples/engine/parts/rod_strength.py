"""One cylinder of the engine on a test rig: its crank, its rod, cap and bolts, its piston and a plain liner, to read the
stress in the connecting rod as the engine runs it.

The rod's loads are not written here. The rig says what happens to it (`sims()`): the gas at its highest over the piston
at the top of its stroke, and the redline with the valves open, when nothing but the crank holds the piston back. The
pins' forces come from the linkage, the weights as built and the speed; the rod's own inertia and its two bolts' clamp
go in with them. The other cylinders' pistons are not on the crank: they do not touch this rod.

The engine draws its rod with sharp corners where the forging die leaves radii. A stress there has no end, so the check
cannot read the rod as drawn there; here it has the die's radii (`ForgedRod`).

    aicad build examples/engine/parts/rod_strength.py --level heavy
"""
from model.crank.assembly import Crank
from model.dims import BORE, CRANK_R, CYL_X, PEAK_PRESSURE, REDLINE, ROD_LEN
from model.pistons.assembly import PistonSet
from model.rods.assembly import SHELL
from model.rods.con_rod import ConRod
from model.rods.dims import BOLT_LEN, BOLT_X, CAP_BOSS
from model.rods.rod_cap import RodCap

from aicad import (
    Assembly,
    Cylinder,
    Datum,
    Fillet,
    Holes,
    Length,
    MPa,
    N,
    Part,
    Sim,
    Phase,
    deg,
    given,
    mm,
    rpm,
)
from aicad.kits import mech, solid
from aicad.parts import Screw

FIRED_AT = 3000  # rpm: where the engine makes its peak pressure (its peak torque's speed): the inertia helps least there
ROD_BOLT = 16000  # N: what each rod bolt is tightened to pull with, by its stretch (0.68 of a class 8.8 M8's yield)
ROD_ENDURES = 280  # MPa reversed: half of 900MPa, less a shot blasted forging's skin (0.74) and its axial load (0.85)


class ForgedRod(ConRod):
    """The engine's rod with its forging's radii: `root` where the beam runs into the eyes, less in its pockets and at
    the bolts' shoulders."""

    root: Length = 4 * mm

    def build(self):
        super().build()
        self.big_root = Fillet(self.root, edges_between=(self.beam.side, self.eye.side))
        self.small_root = Fillet(self.root, edges_between=(self.beam.side, self.small_end.side))
        for name, floor in (("pocket_a", "end"), ("pocket_b", "start")):
            pocket = getattr(self, name)
            for k in range(4):
                setattr(self, f"{name}_corner_{k}", Fillet(3 * mm, edges_between=(pocket.side[k], pocket.side[(k + 1) % 4])))
            setattr(self, f"{name}_floor", Fillet(1.5 * mm, edges_of=getattr(pocket, floor)))
        self.shoulder = Fillet(2 * mm, edges_between=(self.seats.side["-u"], self.seats.side["-v"]))
        self.shoulder_b = Fillet(2 * mm, edges_between=(self.seats_b.side["+u"], self.seats_b.side["-v"]))


class ForgedRodSet(Assembly):
    """The engine's rod set (`model/rods/assembly.py`) on `Rod`."""

    Rod = ForgedRod

    def build(self):
        self.rod = self.Rod()
        self.cap = RodCap()
        self.bolts = [Screw("ISO 4017 M8", length=BOLT_LEN * mm).at(x * mm, -CAP_BOSS * mm, 0 * mm, axis="+y")
                      for x in (BOLT_X, -BOLT_X)]
        self.upper_shell = mech.BearingShell(SHELL).at(0 * mm, 0 * mm, -SHELL.width / 2)
        self.lower_shell = mech.BearingShell(SHELL).at(0 * mm, 0 * mm, -SHELL.width / 2, turn=180 * deg)


class Liner(Part):
    """The bore the piston runs in, 6mm of iron round it: the rig's ground."""

    process = "cast"
    material = "grey_iron"

    def build(self):
        self.tube = Cylinder((BORE / 2 + 6) * mm, 90 * mm).at(0 * mm, 0 * mm, 90 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 180 * mm), normal="+z")
        self.bore = Holes(BORE * mm).through(self.top)


class RodStrength(Assembly):
    Rods = ForgedRodSet

    def build(self):
        self.liner = Liner()
        self.crank = Crank()
        self.rod, self.piston = self.Rods(), PistonSet()
        self.cycle = mech.Linkage(
            self.liner,
            [mech.LinkPin("main", self.liner, (0, 0), self.crank, (0, 0)),
             mech.LinkPin("big end", self.rod, (0, 0), self.crank, (0, CRANK_R),
                          bolt=[self.rod.upper_shell, self.rod.lower_shell]),
             mech.LinkPin("gudgeon", self.piston, (0, 0), self.rod, (0, ROD_LEN), bolt=self.piston.gudgeon_pin)],
            slides=[mech.LinkSlide("bore", self.piston, (0, 0), self.liner, (0, 0), along=(0, 1))],
            drive="main", range=(0 * deg, 720 * deg), at=0 * deg, normal="+x", name="cycle",
            guess={self.rod: (0, CRANK_R, 0 * deg), self.piston: (0, CRANK_R + ROD_LEN, 0 * deg)})
        for link in (self.crank, self.rod, self.piston):
            u, v, turn = self.cycle.pose(link)
            x = -CYL_X[0] if link is self.crank else 0.0  # the crank's first throw over the rod
            link.at(x * mm, u * mm, v * mm, turn=turn * deg, axis="+x")

    def sims(self):
        yield Sim("one turn", phases=[
            Phase("firing", given(self.cycle, turn=0 * deg, speed=FIRED_AT * rpm),
                  given(self.piston.crown, pressure=PEAK_PRESSURE * MPa)),
            Phase("redline, valves open", given(self.cycle, turn=360 * deg, speed=REDLINE * rpm))])

    def checks(self):
        yield solid.strong_ok(self.rod.rod, self.rod.cap, *self.rod.bolts, moves_with=self.cycle,
                              preload=ROD_BOLT * N, margin=1.3, endurance=ROD_ENDURES * MPa)


__main_part__ = RodStrength
