"""A connecting rod: the rod, its cap, two rod bolts and the two big-end shells. One class placed four times; each is
the linkage's coupler (`parts/engine.py`), placed turned onto the engine's x (its own z along the crank pin)."""
from aicad import M8, Assembly, Tolerance, deg, mm, screw_fits
from aicad.kits import mech
from aicad.parts import Screw
from model.dims import GRADES, PIN_D, PIN_SHELL_W, PIN_WALL
from model.rods.con_rod import ConRod
from model.rods.dims import BOLT_LEN, BOLT_X, CAP_BOSS
from model.rods.rod_cap import RodCap

# the big end's shells: trimetal (CuPb24Sn4 under a lead-tin overlay), plain (fed from the crank pin's drilling), their
# walls 0.011 to 0.013 under nominal in three grades, one chosen for each pin and big-end grade (mech.PlainBearing)
SHELL = mech.BearingShellSpec(PIN_D * mm, PIN_SHELL_W * mm, PIN_WALL * mm,
                              wall_tol=Tolerance(-0.011 * mm, -0.013 * mm), wall_grades=GRADES,
                              crush=0.035 * mm, lining="cupb24sn4")


class RodSet(Assembly):
    def build(self):
        self.rod = ConRod()
        self.cap = RodCap()
        # the bolts up through the cap into the rod's shoulders: their heads under the cap, reached from the sump
        # with the piston on the rod (bolts down through the shoulders would be under the piston)
        self.bolts = [Screw("ISO 4017 M8", length=BOLT_LEN * mm).at(x * mm, -CAP_BOSS * mm, 0 * mm, axis="+y")
                      for x in (BOLT_X, -BOLT_X)]
        for bolt in self.bolts:
            self.allow("parts-overlap", on=bolt, with_=self.rod, reason="a bolt drawn at its major diameter in the "
                       "rod's tapped hole (the tap drill's bore): its engagement is screw_fits'")
        self.upper_shell = mech.BearingShell(SHELL).at(0 * mm, 0 * mm, -PIN_SHELL_W / 2 * mm)
        self.lower_shell = mech.BearingShell(SHELL).at(0 * mm, 0 * mm, -PIN_SHELL_W / 2 * mm, turn=180 * deg)

    def checks(self):
        yield screw_fits(M8, BOLT_LEN * mm, through=self.cap.bolt_holes, into=self.rod.taps)
