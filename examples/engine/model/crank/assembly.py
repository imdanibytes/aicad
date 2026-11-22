"""The crank: the crankshaft with its nose's key, sprocket and pulley, the oil pump's inner rotor on its flats, and the flywheel bolted to its flange. One rigid
body, the linkage's crank (`parts/engine.py`): built in its own axes (z along the crank's axis, the engine's x), turned
onto the engine's x where it is placed. Its main bearing shells and thrust washers stay with the block (they don't
turn with it)."""

from aicad import M10, Assembly, joint, mm, screw_fits
from aicad.kits import mech
from aicad.parts import HexBolt
from model.crank.crank_pulley import CrankPulley
from model.crank.crank_sprocket import CrankSprocket
from model.crank.crankshaft import Crankshaft
from model.crank.dims import (
    FLANGE_END,
    FLYWHEEL_T,
    KEY_L,
    NOSE_D,
    NOSE_SEAL_END,
    PULLEY_HUB,
    SPROCKET_W,
)
from model.crank.flywheel import Flywheel, bolt_circle
from model.lubrication.pump import InnerRotor

FLYWHEEL_BOLT = 35.0  # ISO 4017 M10 x 35: through the 24mm flywheel, 11mm into the 14mm flange


class Crank(Assembly):
    def build(self):
        self.crankshaft = Crankshaft()
        self.key = mech.Key(d=NOSE_D * mm, length=KEY_L * mm)
        joint(self.crankshaft.key_seat, self.key.seat, flip=True)
        self.sprocket = CrankSprocket().at(0 * mm, 0 * mm, (NOSE_SEAL_END - SPROCKET_W) * mm)
        self.pump_rotor = InnerRotor()  # the oil pump's inner rotor on the seal journal's flats
        self.pulley = CrankPulley().at(0 * mm, 0 * mm, (NOSE_SEAL_END - SPROCKET_W - PULLEY_HUB) * mm)
        for i in range(4):  # the pins' oil drillings' mouths: the engine's oil check's openings (model/oiling.py)
            self.port(f"pin_oil_{i + 1}", getattr(self.crankshaft, f"pin_oil_{i + 1}"))
        self.flywheel = Flywheel().at(0 * mm, 0 * mm, FLANGE_END * mm)
        face = FLANGE_END + FLYWHEEL_T
        self.flywheel_bolts = [HexBolt("ISO 4017 M10", length=FLYWHEEL_BOLT * mm).at(x, y, face * mm, axis="-z")
                               for x, y in bolt_circle()]
        for bolt in self.flywheel_bolts:
            self.allow("parts-overlap", on=bolt, reason="a bolt drawn at its major diameter in the flange's tapped hole "
                       "(the tap drill's bore): its engagement is screw_fits'")

    def checks(self):
        yield screw_fits(M10, FLYWHEEL_BOLT * mm, through=self.flywheel.bolts, into=self.crankshaft.flywheel_taps)
        yield mech.fits_ok(self)  # the sprocket's and the pulley's hubs on the keyed nose
