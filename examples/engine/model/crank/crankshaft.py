"""The crankshaft: forged 42CrMo4, its journals and pins turned and ground, the oil drillings from each main to its
pin. Five mains, four pins, eight cheeks each carrying a counterweight opposite its pin, the nose (seal journal, a
keyed seat for the sprocket and the pulley) and the flywheel flange.

Built in its own axes: z along its axis (the engine's x), throw 1 and 4 toward +y, 2 and 3 toward -y."""
import math

from aicad import M10, Cylinder, Datum, Extrude, Holes, Part, Sketch, hole, mm, thread
from aicad.kits import mech
from model.crank.dims import (
    CENTRE_BOLT,
    CHEEK_PIN_R,
    CW_HALF,
    CW_R,
    FLANGE_D,
    FLANGE_END,
    FLANGE_START,
    FLYWHEEL_BOLT_PCD,
    FLYWHEEL_BOLTS,
    KEY_L,
    NOSE_D,
    NOSE_END,
    NOSE_SEAL_D,
    NOSE_SEAL_END,
    OIL_HOLE,
    PUMP_FLATS,
    REAR_JOURNAL_END,
    SEAL_D,
    SPIGOT_D,
    SPIGOT_H,
)
from model.dims import (
    CRANK_FIT,
    CRANK_R,
    CYL_X,
    GRADES,
    MAIN_D,
    MAIN_JOURNAL_L,
    MAIN_X,
    PIN_D,
    PIN_L,
    THROW,
    THRUST_JOURNAL_L,
    THRUST_MAIN,
)
from model.lubrication.dims import CAVITY_BACK, CAVITY_FRONT


def journal_length(i: int) -> float:
    """Main journal i's length between its cheeks (the thrust main's between its thrust faces)."""
    return THRUST_JOURNAL_L if i == THRUST_MAIN else MAIN_JOURNAL_L


def cheek_sketch(sign: float, z: float):
    """A cheek's outline at height z: round about its pin (toward `sign` y), the counterweight's sector opposite."""
    r, p, a = CHEEK_PIN_R, CRANK_R, math.radians(CW_HALF)

    def pt(x, y):
        return (sign * x * mm, sign * y * mm)

    cw0 = (-CW_R * math.sin(a), -CW_R * math.cos(a))
    cw1 = (CW_R * math.sin(a), -CW_R * math.cos(a))
    return (Sketch.path(start=pt(r, p))
            .arc_to(pt(-r, p), center=pt(0, p))
            .line_to(pt(*cw0))
            .arc_to(pt(*cw1), center=pt(0, 0))
            .close()
            .at(0 * mm, 0 * mm, z * mm))


class Crankshaft(Part):
    process = "turn"
    material = "steel_42crmo4"

    def build(self):
        # front to rear, each joining the last: main 1, then each throw's cheek, pin and cheek and the main behind it
        self.main_1 = self._main(0)
        for i, x in enumerate(CYL_X):
            sign = 1.0 if THROW[i] == 0 else -1.0
            f0 = MAIN_X[i] + journal_length(i) / 2
            f1 = x - PIN_L / 2
            r0 = x + PIN_L / 2
            r1 = MAIN_X[i + 1] - journal_length(i + 1) / 2
            setattr(self, f"cheek_{2 * i + 1}", Extrude(cheek_sketch(sign, f0), (f1 - f0) * mm))
            setattr(self, f"pin_{i + 1}", Cylinder(PIN_D / 2 * mm, PIN_L * mm).at(
                0 * mm, sign * CRANK_R * mm, (x - PIN_L / 2) * mm))
            setattr(self, f"cheek_{2 * i + 2}", Extrude(cheek_sketch(sign, r0), (r1 - r0) * mm))
            setattr(self, f"main_{i + 2}", self._main(i + 1))
        # the nose: the seal's journal through the front wall, then the keyed seat of the sprocket and the pulley
        m1 = MAIN_X[0] - MAIN_JOURNAL_L / 2
        # the pump's journal through the front wall, the back plate and the rotor (flatted under it), and forward of it
        # the front seal's, stepped down under the flats: the rotor slides on from the front over the seal's journal
        self.seal_journal = Cylinder(NOSE_SEAL_D / 2 * mm, (m1 - CAVITY_FRONT) * mm).at(0 * mm, 0 * mm,
                                                                                    CAVITY_FRONT * mm)
        self.front_seal_journal = Cylinder(SEAL_D / 2 * mm, (CAVITY_FRONT - NOSE_SEAL_END) * mm).at(
            0 * mm, 0 * mm, NOSE_SEAL_END * mm)
        self.nose = Cylinder(NOSE_D / 2 * mm, (NOSE_SEAL_END - NOSE_END) * mm).at(0 * mm, 0 * mm, NOSE_END * mm)
        self.fit(self.nose, "k6")  # the sprocket's and the pulley's hubs (H7) on the key: a transition
        # the oil pump's drive: two flats milled on the seal journal under the gerotor's inner rotor
        self.flats_at = Datum.frame(at=(0 * mm, 0 * mm, CAVITY_FRONT * mm), normal="-z")
        for side, name in ((1, "flat_a"), (-1, "flat_b")):
            setattr(self, name, Extrude(Sketch.rect(10 * mm, NOSE_SEAL_D * mm).on(
                self.flats_at, offset=(side * (PUMP_FLATS / 2 + 5) * mm, 0 * mm)),
                (CAVITY_BACK - CAVITY_FRONT) * mm, cut=True))
        self.key = mech.keyseat(self, "key", d=NOSE_D * mm, z0=(NOSE_END + 2) * mm, z1=(NOSE_END + 2 + KEY_L) * mm)
        self.nose_end = Datum.frame(at=(0 * mm, 0 * mm, NOSE_END * mm), normal="-z")
        self.centre_tap = Holes(hole.tapped(thread.metric(CENTRE_BOLT), thread_length=36 * mm), depth=43 * mm
                                ).through(self.nose_end)
        # main 5 runs on through the rear wall; then the flywheel flange and its spigot
        m5 = MAIN_X[-1] + MAIN_JOURNAL_L / 2
        self.rear_journal = Cylinder(MAIN_D / 2 * mm, (REAR_JOURNAL_END - m5) * mm).at(0 * mm, 0 * mm, m5 * mm)
        self.flange = Cylinder(FLANGE_D / 2 * mm, (FLANGE_END - FLANGE_START) * mm).at(0 * mm, 0 * mm, FLANGE_START * mm)
        self.spigot = Cylinder(SPIGOT_D / 2 * mm, SPIGOT_H * mm).at(0 * mm, 0 * mm, FLANGE_END * mm)
        self.flange_face = Datum.frame(at=(0 * mm, 0 * mm, FLANGE_END * mm), normal="+z")
        r = FLYWHEEL_BOLT_PCD / 2
        self.flywheel_taps = Holes(
            hole.tapped(M10), depth=(FLANGE_END - FLANGE_START) * mm,
            at=[(r * math.cos(2 * math.pi * k / FLYWHEEL_BOLTS + math.pi / 6) * mm,
                 r * math.sin(2 * math.pi * k / FLYWHEEL_BOLTS + math.pi / 6) * mm) for k in range(FLYWHEEL_BOLTS)]
        ).through(self.flange_face)
        # the oil drillings: from each pin's surface at its middle, 45deg off the line of centres on its outer side (out of
        # the firing load's way), through the pin and across its cheek to the axis of the main ahead of it, at that
        # main's middle (blind, ending in the main's cross drilling): in metal all the way
        drills = []
        for i, x in enumerate(CYL_X):
            sign = 1.0 if THROW[i] == 0 else -1.0
            main = MAIN_X[i] if i < 2 else MAIN_X[i + 1]  # cylinders 1 and 2 fed from the main in front, 3 and 4 behind
            # the mouth at 45 degrees between the pin's side and its outer crown, so it stays under the big-end shell
            a = (PIN_D / 2 * math.cos(math.pi / 4), sign * (CRANK_R + PIN_D / 2 * math.sin(math.pi / 4)), x)
            b = (0.0, 0.0, main)  # to the main's axis at its middle, where its cross drilling passes
            d = tuple(q - p for p, q in zip(a, b))
            n = math.sqrt(sum(c * c for c in d))
            out = tuple(-c / n for c in d)
            setattr(self, f"oil_at_{i + 1}", Datum.frame(at=tuple(c * mm for c in a), normal=out))
            drills.append((getattr(self, f"oil_at_{i + 1}"), n))
            self.port(f"pin_oil_{i + 1}", getattr(self, f"oil_at_{i + 1}"))
        for i, (at, depth) in enumerate(drills):
            setattr(self, f"oil_{i + 1}", Holes(OIL_HOLE * mm, depth=depth * mm).through(at))
            self.allow("cnc-hole-depth", on=getattr(self, f"oil_{i + 1}"), reason="a crank's oil drilling is "
                       "gun-drilled, pin to main in one pass: about 11 x its diameter")
            self.allow("cnc-hole-entry", on=getattr(self, f"oil_{i + 1}"), reason="it leans 46deg to its pin's "
                       "surface: drilled in a jig, through a hardened bushing that holds the drill up to the pin")
        # each feeding main cross drilled through its middle (the pin's drilling ends in it), so the drilling takes oil
        # from the upper shell's groove whichever way its pin points
        for i in (0, 1, 3, 4):
            at = Datum.frame(at=(0 * mm, -MAIN_D / 2 * mm, MAIN_X[i] * mm), normal="-y")
            setattr(self, f"cross_at_{i + 1}", at)
            setattr(self, f"cross_{i + 1}", Holes(OIL_HOLE * mm, until="all").through(at))
            self.allow("hole-edge", on=getattr(self, f"cross_{i + 1}"), reason="a main's cross drilling meets its "
                       "pin's drilling and opens on the journal both sides by design")
        # the journals and pins ground to IT4 and sorted into grades (mech.PlainBearing reads them, selects the shells);
        # fits_ok leaves each to its bearing (a round in a BearingShell, found `turns` with fit="bearing", #40)
        for i in range(len(MAIN_X)):
            self.fit(getattr(self, f"main_{i + 1}"), CRANK_FIT, grades=GRADES)
        for i in range(len(CYL_X)):
            self.fit(getattr(self, f"pin_{i + 1}"), CRANK_FIT, grades=GRADES)
        for i in range(len(CYL_X)):
            self.allow("hole-edge", on=getattr(self, f"oil_{i + 1}"), reason="an oil drilling opens on its main's and "
                       "its pin's surfaces by design")
        self.allow("turn-off-axis", reason="the pins are ground on their own centres (a crankpin grinder), "
                   "the cheeks and counterweights left as forged, the oil drillings drilled in a jig")

    def _main(self, i: int):
        """Main journal i (from 0), a cylinder on the axis."""
        length = journal_length(i)
        return Cylinder(MAIN_D / 2 * mm, length * mm).at(0 * mm, 0 * mm, (MAIN_X[i] - length / 2) * mm)
