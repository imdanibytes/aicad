"""The mech kit's pseudo-materials (open core O5; spec §2 "Pseudo-materials"): effective densities of its bought motion
parts' envelopes (a stepper, a rolling bearing, a GT2 belt, a hobby servo), so each solid body weighs what the part
does. Family `pseudo` (`aicad.materials.pseudo`).

Its plain bearing linings (the engine, 2026-11-22: `aicad.kits.mech.plain_bearing`), real materials with their
densities and the kit's own property `bearing_pressure`, the peak specific load F / (d b) a lining stands (sourced).

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.sources import Source
from aicad.materials import DENSITY_UNIT, Material, Property, Value, Values
from aicad.materials.core import METAL
from aicad.materials.pseudo import fitted, pseudo

PROPERTIES = (
    Property("bearing_pressure", "MPa", "a plain bearing lining's allowable specific load F / (d b), its peak in "
             "service (mech.PlainBearing's specific load check)", "mech", sourced=True),
)

LININGS = Source("Plain bearing linings' fatigue strength (ISO 4381 tin and lead casting alloys, ISO 4383 multilayer "
                 "materials for thin-walled bearings)", "the peak specific load a lining stands in service: SnSb8Cu4 "
                 "(babbitt) about 15MPa, AlSn20Cu about 35MPa, CuPb24Sn4 with a lead-tin overlay (a trimetal) about "
                 "60MPa", "typical", note="from memory of the makers' tables (MAHLE, King, Glacier); the standards "
                 "give the compositions, not the loads; the shell maker's figure governs")


BARE_BORE = Source("A cast aluminium-silicon head as a plain bearing (an overhead camshaft's journals run in line-bored "
                   "A356/AlSi7Mg saddles and caps, no shells)", "the peak specific load such a bore stands under a "
                   "lightly loaded camshaft journal: about 10MPa", "typical",
                   note="from memory of the engine design texts (a camshaft's journals see 2 to 5MPa); no standard "
                        "gives it; a bare bore under a heavier load wants a shell")


def _lining(name: str, density: float, pressure: float) -> Material:
    """A plain bearing lining: its density (g/cm³, typical) and its `bearing_pressure` (MPa, `LININGS`)."""
    return Material(name, METAL, values={"density": Value(density, DENSITY_UNIT),
                                         "bearing_pressure": Value(pressure, "MPa", LININGS)})


MATERIALS = (
    # a stepper's 280g over mech.Nema(17)'s 40mm body (73.9cm³; Leison/Hanpose 17HS4401: its 34 and 48mm
    # motors read 240 and 334g against 220 and 350g)
    fitted("stepper_motor", 3.79, "fitted so mech.Nema(17, 40mm) weighs a NEMA 17-40's 280g; a NEMA 23-55's "
           "~575g from it is an estimate"),
    # typical: an LM8UU's about 14g and a 608's about 12g over their solid rings (3.03 and 2.31cm³: 14.9 and 11.3g)
    fitted("rolling_bearing", 4.9, "fitted so an LM8UU's and a 608's solid rings weigh about their typical 14g and "
           "12g: 14.9g and 11.3g"),
    # typical: a GT2 belt's 11.0 g/m (ISC's Gates 2MGT-06 weights) over its 6 x 1.38mm section (G2b)
    fitted("gt2_belt", 1.33, "a GT2 belt's 11.0 g/m over its 6 x 1.38mm bounding section"),
    # typical: an HTD 8M belt's 7.0 g/m a mm of width (Elatech's) over its 6mm-thick bounding section (the engine)
    fitted("htd_belt", 1.17, "an HTD 8M belt's 7.0 g/m a mm of width over its 6mm thick bounding section"),
    # typical: effective densities, so Servo("SG90")'s body weighs TowerPro's 9g and Servo("MG90S")'s its 13.4g
    # (its metal gears; G2b: the Servo part reads the one named for its spec)
    pseudo("servo", 1.15),
    pseudo("servo_mg90s", 1.60),
    # and the standard-size servos' (#31): DSServo's 60g over the standard case's body (30.2 and 28.6cm³)
    pseudo("servo_ds3218", 1.99),
    pseudo("servo_ds3225", 1.99),
    pseudo("servo_ds3235", 2.10),
    # plain bearing linings (typical densities: the alloys' handbook values): AlSn20Cu (ISO 4383) a bimetal's, 3.1;
    # CuPb24Sn4 (ISO 4383) under a lead-tin overlay, a trimetal's, 9.2; SnSb8Cu4 babbitt (ISO 4381), 7.4
    _lining("alsn20", 3.1, 35.0),
    _lining("cupb24sn4", 9.2, 60.0),
    _lining("snsb8cu4", 7.4, 15.0),
)
# values the kit gives another owner's material: an aluminium head's line-bored camshaft saddles run as a bare bore
VALUES = (Values("aluminium_a356", {"bearing_pressure": Value(10.0, "MPa", BARE_BORE)}),)
LINING_NAMES = frozenset({m.name for m in MATERIALS if "bearing_pressure" in m.values} | {v.material for v in VALUES})
