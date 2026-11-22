"""The exhaust: the manifold on the head's exhaust face through its gasket, on five DIN 835 M8 studs in the head's
taps with nuts, and the heat shield on four M6s. In the engine's axes. Its ports: `outlet` (the collector's mouth in
the downpipe's flange, n out of the gas: -z) and `manifold` (its studs' screw_fits into the head, in the engine's
checks)."""
from aicad import M6, Assembly, mm, screw_fits
from aicad.parts import HexBolt, HexNut
from model.dims import CYL_X
from model.exhaust.dims import (
    BOSS_Y,
    FLANGE_FRONT,
    NUT,
    SHIELD_BOLT,
    SHIELD_T,
    SHIELD_Z,
    STUD,
)
from model.exhaust.gasket import ExhaustGasket
from model.exhaust.heat_shield import HeatShield
from model.exhaust.manifold import ExhaustManifold
from model.exhaust.stud import Stud
from model.head.dims import MANIFOLD_Y, manifold_bolts


class Exhaust(Assembly):
    def build(self):
        self.gasket = ExhaustGasket()
        self.manifold = ExhaustManifold()
        self.studs = [Stud(length=STUD * mm).at(x * mm, -MANIFOLD_Y * mm, z * mm, axis="-y")
                      for x, z in manifold_bolts(-1)]
        self.nuts = [HexNut(NUT).at(x * mm, FLANGE_FRONT * mm, z * mm, axis="-y") for x, z in manifold_bolts(-1)]
        self.shield = HeatShield()
        self.shield_bolts = [HexBolt("ISO 4017 M6", length=SHIELD_BOLT * mm).at(
            x * mm, BOSS_Y * mm, (SHIELD_Z + SHIELD_T) * mm, axis="-z") for x in CYL_X]
        for part in (*self.studs, *self.shield_bolts):
            self.allow("parts-overlap", on=part, reason="a thread drawn at its major diameter in its tapped hole (the "
                       "tap drill's bore): its engagement is screw_fits'")
        for nut in self.nuts:
            self.allow("parts-overlap", on=nut, reason="the nut's thread on its stud, drawn at the stud's major "
                       "diameter in the nut's bore")
        self.port("outlet", self.manifold.outlet)
        self.port("manifold", self.manifold)

    def checks(self):
        yield screw_fits(M6, SHIELD_BOLT * mm, through=self.shield.bolt_holes, into=self.manifold.shield_taps,
                         name="heat shield's bolts in the manifold's bosses")
