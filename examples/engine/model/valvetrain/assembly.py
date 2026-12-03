"""The valvetrain's sub-assemblies. Its camshafts are the engine's own children and its follower trains the head's
(`model/head/assembly.py`, each stood on its lobe at the crank's angle); the engine's `mech.CamDrive`s turn the shafts
and lift the trains at that depth (`parts/engine.py`); what stands still round them is `ValveSprings`.

- `ValveSet` (`IntakeValveSet`, `ExhaustValveSet`): one valve's follower train, all that the cam lifts: the bucket
  (its shim in its crown), the valve, the retainer and its two collets. In the drive's follower axes: its origin on
  the bucket's face where the base circle meets it, its own +z up the valve's axis toward the cam. Each collet rests
  on the valve's stem (`relate(..., "rests")`), settled in from its own side: the build order lifts it off radially.
- `ValveSprings`: the sixteen springs and stem seals, each on its valve's axis in the head (the engine's axes)."""
from aicad import Assembly, deg, mm, relate
from model.dims import valve_line, valve_point, valves
from model.valvetrain.bucket import Bucket
from model.valvetrain.collet import Collet
from model.valvetrain.dims import BUCKET_CROWN, GUIDE_PROUD, RETAINER_TOP, spring_seat_s
from model.valvetrain.exhaust_valve import ExhaustValve
from model.valvetrain.intake_valve import IntakeValve
from model.valvetrain.retainer import Retainer
from model.valvetrain.stem_seal import StemSeal
from model.valvetrain.valve_spring import ValveSpring


class ValveSet(Assembly):
    valve_class = IntakeValve

    def build(self):
        self.bucket = Bucket()
        self.valve = self.valve_class().at(0 * mm, 0 * mm, -BUCKET_CROWN * mm)
        top = -(BUCKET_CROWN + RETAINER_TOP)
        self.retainer = Retainer().at(0 * mm, 0 * mm, top * mm)
        self.collets = [Collet().at(0 * mm, 0 * mm, top * mm, turn=t * deg) for t in (0, 180)]
        # each half settled onto the stem's groove from its own side: it comes off outwards, radially (#76.1); the
        # unturned half lies on +y (its centroid's y > 0), so it settled along -y, the turned one along +y
        for collet, along in zip(self.collets, ("-y", "+y")):
            relate(collet, self.valve, "rests", along=along)
        self.port("face", self.bucket.face)


class IntakeValveSet(ValveSet):
    valve_class = IntakeValve


class ExhaustValveSet(ValveSet):
    valve_class = ExhaustValve


class ValveSprings(Assembly):
    def build(self):
        self.intake_springs, self.exhaust_springs = _row(ValveSpring, 0.0)
        self.intake_seals, self.exhaust_seals = _row(StemSeal, GUIDE_PROUD)


def _row(cls, lift: float) -> list:
    """`[intake, exhaust]`: a part of class `cls` on each valve's axis, `lift` over its spring pocket's floor."""
    out = []
    for side in (1, -1):
        _, (uy, uz) = valve_line(side)
        out.append([cls().at(*(c * mm for c in valve_point(i, k, side, spring_seat_s(side) + lift)),
                             axis=(0.0, uy, uz)) for i, k in valves()])
    return out
