"""The belt drive's and the plotter's bought-in data (G2b spec §1): GT2 pulleys, idlers and belt; the Gates rules a
belt drive is checked by; hobby servos and their horns; bumper feet (R1: rated feet with their load windows,
Sorbothane's, Newport's and RS PRO's); controller boards; NEMA 17 torque; and the constants the sizing checks use
(friction, efficiency, safety factor, limits). Every value is a `Sourced` value (`aicad.cards`' type), a count or a
`Factor` with its `Source`: `standard` (the GT2 profile's geometry), `maker` (Gates' Light Power & Precision manual,
Misumi, TowerPro, NSK, 3M, Keystone, Arduino, BTT, MKS, MOONS, THK, Oriental Motor, Evil Mad Scientist, Sorbothane,
Newport) or `typical` (NopSCADlib and MCAD, vendor listings, project docs; and every value
no source gives, its note beginning "assumed:"). A size the tables lack is `bad-part`, naming the sizes they have.

The numbers come from docs/superpowers/research/research_notes/Belts and the plotter drive/ (belt_drive_practice.md,
plotter_parts_data.md, axis_sizing_checks.md) and Gears II and threads in CAD/bevel_and_pulleys.md §2, retrieved
2026-10-10.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, Sourced, sourced
from aicad.catalog import M2_5, M3, M4, M5, M6, M8, Bolt
from aicad.core.pins import Pin
from aicad.core.power import Power
from aicad.core.units import A, N, Hz, Quantity, V, deg, g, kg, m, mm, require, rpm, s, value_text
from aicad.errors import caller_source
from aicad.parts.data import PartError, _BoughtIn, _refuse

CM2 = (10 * mm) ** 2  # an inertia's g·cm²


@dataclass(frozen=True)
class Factor:
    """A sourced plain number (an efficiency, a safety factor, a friction coefficient, a limit ratio)."""

    value: float
    source: Source


def _s(values, source: Source, unit: Quantity = mm) -> tuple:
    """`values` as `Sourced` quantities of `unit` on `source`."""
    return tuple(sourced(v * unit, source) for v in values)


def _span(v: float, lo: float, hi: float, source: Source, unit: Quantity = mm) -> Sourced:
    return sourced(v * unit, source, tolerance=(lo * unit, hi * unit))


# --- sources --------------------------------------------------------------------------------------------------------

_GATES = "https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf"


def _gates(where: str) -> Source:
    return Source("Gates Light Power & Precision Drive Design Manual", where, "maker", url=_GATES,
                  note="2MGT (PowerGrip GT3) on 2MR sprockets: 'GT3 belts must run in GT2 sprockets' (p. 14)")


GATES_T6 = _gates("p. 54, Table 6: 2MGT long-length belting (rated working tension, breaking strength, 0.1% "
                  "elongation)")
GATES_T7 = _gates("p. 65, Table 7: minimum static tension per span")
GATES_T8 = _gates("p. 65, Table 8: general static tension per span")
GATES_T9 = _gates("p. 68, Table 9: idler sizes (inside 12 grooves; flat backside 0.50in; flat inside 1.00in)")
GATES_MESH = _gates("pp. 68, 104: at least 6 teeth in mesh and 60deg of wrap on a loaded sprocket; x0.8, 0.6, 0.4 "
                    "at 5, 4, 3 teeth; 'Suggest Redesign' at 2 or fewer")
GATES_T11 = _gates("p. 72, Table 11: centre distance tolerances by belt length")
GATES_T22 = _gates("p. 78, Tables 22 and 23: flange height 1.10 min, 1.50 nominal; face over the belt +1.0 "
                   "flanged, +3.0 unflanged")
GATES_FLANGE = _gates("pp. 62-63: flange both sides on spans of 12 x the small sprocket's diameter or more")
GATES_ALIGN = Source("Gates Light Power & Precision Drive Design Manual", "p. 64: misalignment, angular and parallel "
                     "combined, at most 1/4", "typical", url=_GATES,
                     note="assumed: the unit of Gates' \"1/4\" is degrees (the PDF's glyph is ambiguous)")
GATES_2MR = Source("Gates 2MR belt lengths", "the LP&P 2MR length table and the PowerGrip GT2 manual p. 151",
                   "maker", url=_GATES)
GATES_T15 = _gates("p. 72, Table 15: 2MGT GT3 overall thickness 1.52mm")
GT2_PROFILE = Source("the GT2 2mm profile", "pitch 2mm; pitch diameter = teeth x 2mm / pi", "standard",
                     url="https://github.com/nophead/NopSCADlib/blob/master/vitamins/pulley.scad",
                     note="NopSCADlib pulley_pr; Misumi p. 1340 lists 10.19 and 12.73")
MISUMI = Source("Misumi 2GT timing pulleys", "catalogue p. 1340: P.D., O.D., A (toothed width), flange t1.0",
                "maker", url="https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1340.pdf",
                note="Gates' 2MR sprocket table agrees: 2MR-20S-06 PD 0.501in, OD 0.481in (PD - OD = 0.508mm)")
NOP_PULLEYS = Source("NopSCADlib pulleys.scad", "GT2 pulleys (hub, flange, grub screws) and idlers (OD, width, "
                     "flange)", "typical",
                     url="https://github.com/nophead/NopSCADlib/blob/master/vitamins/pulleys.scad",
                     note="a curated library measured from real parts; Adafruit #1251's 16mm flange agrees")
NOP_BELTS = Source("NopSCADlib belts.scad", "GT2x6/GT2x9: thickness 1.38, tooth 0.75, pitch line 0.254 from the "
                   "tooth base", "typical",
                   url="https://github.com/nophead/NopSCADlib/blob/master/vitamins/belts.scad",
                   note="hobby GT2; Gates' GT3 is 1.52mm thick")
TINYTRONICS = Source("TinyTronics GT2-20 idler", "20T, 3mm bore, flange 18mm, 8.5mm tall", "typical",
                     url="https://www.tinytronics.nl/en/mechanics-and-actuators/parts/pulleys/"
                         "gt2-20-pulley-20-teeth-3mm-axis-with-ball-bearing-1")
ISC_MASS = Source("ISC: Gates 240/456/1164-2MGT-06 shipping weights", "11.0 g/m on a 6mm belt", "typical",
                  url="https://www.isccompanies.com/shop/belts/timing-belts/gt-pitch/"
                      "gates-240-2mgt-06-powergrip-gt3-9400-1120",
                  note="Gates' centrifugal constant implies 6.7 g/m: the sources disagree")
MASS_ALT = Source("Gates' centrifugal constant M", "6.7 g/m (6mm), 10.2 g/m (9mm)", "typical", url=_GATES,
                  note="derived by the research from Table 7's M; the shipping weights say 11.0 g/m")
MASS_9_ASSUMED = Source("a 9mm GT2 belt's mass", "16.5 g/m", "typical",
                        note="assumed: the 6mm belt's 11.0 g/m scaled by width; no sourced 9mm mass")
SDP = Source("SDP/SI belt tensile properties", "2M PowerGrip GT2: 111N per inch of width, 'based upon ... operating "
             "speeds below 300 rpm'", "maker",
             url="https://fab.cba.mit.edu/classes/865.21/topics/mechanical_design/reference/BeltTensileProperties.pdf")
POLYTECH = Source("Polytech Design clamping plates", "'clamp a minimum of six teeth of each belt end to obtain full "
                  "belt strength'", "maker", url="https://www.polytechdesign.com/clamingp.php",
                  note="BRECOflex: at least 5")
CLAMP_PRINTED = Source("a printed tooth clamp", "8 to 10 engaged teeth; ridges half the pitch wide", "typical",
                       note="assumed: the research's inference; printed teeth are less accurate than machined plates")
HOBBY = Source("hobby GT2 closed loops (vendor listings)", "110 to 1220mm", "typical",
               url="https://vxb.com/products/gt2-closed-loop-timing-belt-2gt-6mm-synchronous-dr",
               note="TinyTronics 110, 158, 200, 280; the lists vary by vendor")
VORON = Source("Voron documentation, secondary printer tuning", "A/B belts about 110Hz on a 150mm span, 'roughly "
               "2lb'", "typical", url="https://docs.vorondesign.com/tuning/secondary_printer_tuning.html",
               note="Prusa's Core One 85 to 95Hz")
SLACK = Source("aicad's installation slack", "2mm of idler travel", "typical",
               note="assumed: Gates (pp. 66-67) says the installation allowance is 'determined experimentally'")
TOWERPRO_SG90 = Source("TowerPro SG90", "the product page's dimension table (A to F), 1.8kgf·cm at 4.8V, 0.1s/60deg, "
                       "9g; 'normal servos are operating 0-150 degrees'", "maker",
                       url="https://www.towerpro.com.tw/product/sg90-7/")
TOWERPRO_MG90S = Source("TowerPro MG90S", "the product page's dimension table, 1.8kgf·cm at 4.8V, 13.4g", "maker",
                        url="https://www.towerpro.com.tw/product/mg90s-3/")
MCAD = Source("MCAD servos.scad (towerprosg90)", "tabs 2.5 thick, holes Ø2.0 27.1 apart, the shaft 5.9 from one end",
              "typical", url="https://raw.githubusercontent.com/openscad/MCAD/master/servos.scad",
              note="a curated library; the tab's underside 15.9 there, 16 in the 2014 datasheet, 17 at TowerPro")
POLOLU = Source("Pololu's wheel for micro servos (via The Pi Hut)", "21-tooth, 4.8mm splines", "maker",
                url="https://thepihut.com/collections/new-products-maker/products/"
                    "pololu-wheel-for-micro-servo-splines-21t-4-8mm-40x7mm-white-2-pack")
MG90S_SPLINE = Source("the MG90S's spline", "21 teeth, 4.8mm: the SG90's (Pololu's wheel is listed for micro servos)",
                      "typical", url="https://thepihut.com/collections/new-products-maker/products/"
                                     "pololu-wheel-for-micro-servo-splines-21t-4-8mm-40x7mm-white-2-pack",
                      note="assumed: the search summaries and Pololu name the SG90 and 'micro servos', not the MG90S")
SG90_RANGE = Source("TowerPro SG90's range", "0 to 150deg", "maker", url="https://www.towerpro.com.tw/product/sg90-7/",
                    note="TowerPro's remark for its 'normal servos'; the 2014 SG90 datasheet gives about 180deg (90 "
                         "each way): the sources disagree")
MG90S_ASSUMED = Source("the MG90S's tabs and shaft", "the SG90's", "typical",
                       note="assumed: TowerPro gives no MG90S hole spacing or shaft offset")
RANGE_TYPICAL = Source("a TowerPro micro servo's range", "0 to 150deg", "typical",
                       note="assumed: TowerPro's remark for its 'normal servos', not an MG90S datasheet value")
HORN_ASSUMED = Source("a micro servo's horn", "arm 12mm, 4.2 wide, 1.5 thick; hub Ø7 x 4", "typical",
                      note="assumed: no sourced horn drawing (TowerPro shows its horns in a photo only); the "
                           "plotter probe's horn")
BUMPON = Source("3M Bumpon protective products (DigiKey's 3M supplier centre)", "diameter or side x height",
                "maker", url="https://www.digikey.com/en/supplier-centers/3m/bumpon-protective-products-and-rollstock")
KEYSTONE = Source("Keystone recessed bumpers", "catalogue p. 138: A, B, C, D, E", "maker",
                  url="https://www.keyelco.com/userAssets/file/K75p138.pdf")
KEYSTONE_SCREW = Source("a Keystone foot's metric screw", "#4 M3 (hole 3.2), #4 M2.5 (the 727's 2.9 hole), #6 M3, #8 M4, "
                        "#10 M5", "typical",
                        note="assumed: the research's reading of the through holes (a #4 is 2.84mm, so an M3 passes "
                             "only a 3.2 hole); #10 as M5 is a guess")
SORBOTHANE = Source("Sorbothane isolation hemisphere (PSA)", "load range per hemisphere, 50 and 70 duro; 'expect a "
                    "20 to 30% deflection when statically loaded'", "maker",
                    url="https://www.sorbothane.com/sorbothane-products/standard-industrial-products/product/"
                        "isolation-hemisphere-with-psa/",
                    note="lb converted at 0.4536kg; under the window it isolates poorly, over it it bottoms out")
NEWPORT_FOOT = Source("Newport M-SA2-FT-70 Sorbothane foot", "70 duro, M6 thread, 25.4mm tall, Ø38.1 base, 8 to 12kg "
                      "per mount", "maker", url="https://www.newport.com/p/M-SA2-FT-70")
RS_PRO_MOUNT = Source("RS PRO cylindrical anti-vibration mount 1264314", "30 x 30mm, M8, 60 Shore A, 54.56kg "
                      "compression", "typical", url="https://uk.rs-online.com/web/p/anti-vibration-mounts/1264314",
                      note="a reseller's search summary; no lower bound: so stiff a mount damps rather than isolates "
                           "at a desktop machine's load")
BUMPON_UNRATED = Source("3M Bumpon product pages", "hardness and size; 'high load-bearing capacity', no number",
                        "maker", url="https://www.3m.com/3M/en_US/p/dc/v000057377/",
                        note="3M publishes no load rating for a Bumpon")
ARDUINO = Source("Arduino Uno R3 datasheet (A000066)", "§5.4: 68.58 x 53.34, 4 x Ø3.20 holes", "maker",
                 url="https://docs.arduino.cc/resources/datasheets/A000066-datasheet.pdf",
                 note="NopSCADlib's ArduinoUno3 agrees; a CNC Shield V3 has the same footprint")
SHIELD = Source("AZ-Delivery CNC Shield V3", "'Size: 68 x 53 x 18mm'", "typical",
                url="https://www.az-delivery.de/en/products/az-delivery-cnc-shield-v3")
EBB = Source("SparkFun EiBotBoard v2.3 board file", "outline 56.896mm square; 4 x Ø3.302 STAND-OFF holes on a "
             "48.26mm square", "maker",
             url="https://raw.githubusercontent.com/sparkfun/EiBotBoard/master/Hardware/EiBotBoard-v23.brd",
             note="v2.7's PDF keeps the same ratio")
BTT = Source("BTT SKR Mini E3 V3.0 size drawing", "103.75 x 70.25; five holes", "maker",
             url="https://raw.githubusercontent.com/bigtreetech/BIGTREETECH-SKR-mini-E3/master/hardware/"
                 "BTT%20SKR%20MINI%20E3%20V3.0/Hardware/BTT%20E3%20SKR%20MINI%20V3.0_SIZE_20220301.pdf")
MKS = Source("MKS DLC32 V2.0 size drawing", "90 x 70; corner holes 82 x 62 apart", "maker",
             url="https://raw.githubusercontent.com/makerbase-mks/MKS-DLC32/main/MKS-DLC32-main/hardware/"
                 "MKS%20DLC32%20V2.0_001/MKS%20DLC32%20V2.0_001%20SIZE.pdf")
MKS_HOLES = Source("MKS DLC32 V2.0 size drawing", "corner holes 82 x 62 apart on a 90 x 70 board", "typical",
                   url="https://raw.githubusercontent.com/makerbase-mks/MKS-DLC32/main/MKS-DLC32-main/hardware/"
                       "MKS%20DLC32%20V2.0_001/MKS%20DLC32%20V2.0_001%20SIZE.pdf",
                   note="assumed: the research reads the holes 'about 4mm in from each edge'; the 82 x 62 spacing is "
                        "the drawing's")
MKS_HEIGHT = Source("MKS DLC32 listing", "'90 x 70 x 20 mm'", "typical", url="https://makerselectronics.com/?p=446077")
BOARD_HOLE = Source("an undimensioned board hole", "Ø3.2 for M3", "typical",
                    note="assumed: the BTT and MKS drawings leave the holes undimensioned (NopSCADlib uses 3.0)")
BOARD_PARTS = Source("a board's components envelope", "its height above the board", "typical",
                     note="assumed: no source gives it; measure your board")
PCB = Source("FR-4 board thickness", "1.6mm", "typical", note="the common thickness; NopSCADlib's boards are 1.6")
MOONS = Source("MOONS MS17HD series catalogue (2013)", "electrical tables and the 24V dynamic torque curves (p. 9), "
               "read by eye to 0.01N·m", "maker",
               url="https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf",
               note="24V, about 2A bipolar, full steps; the only maker curves the research could fetch")
NEMA_SPREAD = Source("NEMA 17 torque and inertia across makers", "MOONS, Trinamic QSH4218, StepperOnline "
                     "17HS19-2004S1", "typical",
                     url="https://static.mercateo.com/90/6996b3ad28464d939bc17e037ed63c99/pdf/QSH4218_eng_tds.pdf")
ORIENTAL = Source("Oriental Motor Technical Reference", "F-3 to F-5: T_M = (T_L + T_a) x S_f, eta 0.85 to 0.95, S_f "
                  "2 (RK series), inertia ratio at most 10 (RK, open loop), 30 (AlphaStep, closed loop)", "maker",
                  url="https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf")
CLOSE = Source("aicad's 'close' band", "a ratio over 90% of its limit", "typical",
               note="assumed: aicad's margin for estimated masses and a catalogue rotor inertia")
THK_FRICTION = Source("THK friction coefficient (515-1E)", "linear bushings 0.001 to 0.003; ball LM guides 0.002 to "
                      "0.003", "maker", url="https://tech.thk.com/en/products/pdf/en_b00_015.pdf")
THK_SEAL = Source("a sealed linear bushing's seal drag", "0.3N", "typical",
                  url="https://www.imssupply.com/catalog/thk/lmf13.html",
                  note="assumed: extrapolated from THK LMF13's 0.294N; no LM8UU figure was found")
PBC = Source("PBC Linear / Machine Design: the 2:1 rule", "'the generally accepted coefficient of friction of 0.25 "
             "for plain bearings'", "typical",
             url="https://www.machinedesign.com/motion-control/linear-bearings-understanding-21-ratio-and-how-"
                 "overcome-stick-slip-phenomenon",
             note="assumed: a placeholder for printed bushings; no authoritative value")
THK_388 = Source("THK linear bushing catalogue 388E", "LM 8: 265N dynamic, 402N static; not for an eccentric load",
                 "maker", url="https://www.thk.com/sites/default/files/thkcom/ja/products/new_product/"
                              "388E_LinearBushingSeries.pdf")
LMT = Source("Linear Motion Tips: racking in gantry systems", "a driven-follower gantry under about 1m between the "
             "axes", "typical",
             url="https://www.linearmotiontips.com/what-is-racking-in-gantry-systems-and-how-can-it-be-avoided-part-1/")
ETB = Source("Engineering ToolBox: beams fixed at both ends", "F·L³/192EI fixed, F·L³/48EI simply supported; steel "
             "E 200GPa", "typical",
             url="https://www.engineeringtoolbox.com/beams-fixed-both-ends-support-loads-deflection-d_809.html")
SAG_JUDGEMENT = Source("aicad's rod sag limit", "0.1mm", "typical",
                       note="assumed, a judgement: no published limit exists; a gravity-held pen absorbs 0.1 to 0.2mm")
SERVO_USE = Source("a hobby servo's usable fraction of stall", "0.5", "typical",
                   note="assumed: vendor blogs (2/3, 80%, 1.5x) that could not be tied to a page; unverified")
EMSL = Source("Evil Mad Scientist forum: servo weight limit", "pen and holder at most 45g; 'Heavier weights (or "
              "especially rubber bands) can dramatically reduce the lifetime of the pen lift motor'", "maker",
              url="https://www.evilmadscientist.com/?p=28109")
PULLOUT_SHAPE_SOURCE = Source("MOONS 2013 curve shape (24V, about 2A) assumed for this motor", "the lowest of its "
                              "three NEMA 17 curves at each speed, as a fraction of holding torque", "typical",
                              url="https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf",
                              note="assumed: a motor with no curve of its own (a declared holding torque, a NEMA 23) "
                                   "falls off with speed as MOONS' do; give the datasheet's motor to aicad.parts")
POWER_SCREW = Source("the power screw's efficiency", "eta = tan(lambda) / tan(lambda + phi'), tan(phi') = mu / "
                     "cos(alpha/2), lambda the lead angle at the pitch diameter (Shigley's Mechanical Engineering "
                     "Design, power screws)", "standard")
NUT_FRICTION = Source("a lead screw nut's friction on steel", "mu 0.15, a brass or polymer nut", "typical",
                      note="assumed: no figure in the research notes; brass and POM nuts on a steel screw run about "
                           "0.1 to 0.2, lubricated to dry")
STANDARD_G = Source("standard gravity", "9.80665 m/s²", "standard", url="https://physics.nist.gov/cgi-bin/cuu/Value?gn")

# --- GT2 pulleys ------------------------------------------------------------------------------------------------------


def _pd(teeth: int) -> Sourced:
    return sourced(teeth * 2 / math.pi * mm, GT2_PROFILE)


@dataclass(frozen=True, repr=False)
class PulleySpec(_BoughtIn):
    """A GT2 pulley (a driving sprocket): `teeth`, for a `belt` wide belt, a `bore`; its pitch diameter `pd` and tooth
    tips `od`; along its axis a hub (`hub_d` x `hub_l`, its two `grub` set screws `grub_z` from the hub's end, 90deg
    apart), a flange (`flange_d` x `flange_t`), the toothed `face`, a flange."""

    kind: ClassVar[str] = "pulley"
    aliases: ClassVar[tuple[str, ...]] = ("pulley", "gt2", "gt2 pulley", "timing pulley", "motor pulley")

    name: str
    teeth: int
    belt: Quantity
    bore: Quantity
    pd: Quantity
    od: Quantity
    face: Quantity
    flange_d: Quantity
    flange_t: Quantity
    hub_d: Quantity
    hub_l: Quantity
    grub_z: Quantity
    grub: Bolt = M3
    source: str = field(default="", compare=False)

    @property
    def length(self) -> Quantity:
        return self.hub_l + 2 * self.flange_t + self.face

    @property
    def pitch_r(self) -> Quantity:
        return self.pd / 2

    @property
    def part(self) -> str:
        return f"Pulley({self.teeth}, bore={self.bore.value:g}*mm, belt={self.belt.value:g}*mm)"

    def extra(self) -> dict:
        return {"grub": self.grub.name}


def _pulley(teeth, belt, hub_d, hub_l, flange, grub, grub_z) -> PulleySpec:
    od = {16: 9.68, 20: 12.22}[teeth]
    flange_d = _span(flange, *{16: (13, 14), 20: (16, 18)}[teeth], NOP_PULLEYS)
    return PulleySpec(f"GT2_{teeth}T_{belt}", teeth, sourced(belt * mm, GT2_PROFILE), sourced(5 * mm, NOP_PULLEYS),
                      _pd(teeth), sourced(od * mm, MISUMI), sourced((belt + 1.0) * mm, MISUMI), flange_d,
                      sourced(1.0 * mm, MISUMI), *_s((hub_d, hub_l), NOP_PULLEYS), sourced(grub_z * mm, NOP_PULLEYS),
                      grub)


PULLEY_20T = _pulley(20, 6, 16, 5.5, 16, M3, 3.25)
PULLEY_16T = _pulley(16, 6, 13, 5, 13, M3, 3.0)
PULLEY_20T_9 = _pulley(20, 9, 16, 7, 16, M4, 3.25)
PULLEY_16T_9 = _pulley(16, 9, 14, 6.5, 14, M3, 3.5)
PULLEYS = {(p.teeth, round(p.belt.value, 6)): p for p in (PULLEY_20T, PULLEY_16T, PULLEY_20T_9, PULLEY_16T_9)}


def pulley(teeth: int = 20, bore: Quantity = 5 * mm, belt: Quantity = 6 * mm) -> PulleySpec:
    """A GT2 pulley: 16 or 20 teeth, a 5mm bore, a 6 or 9mm belt."""
    source = caller_source()
    b = require(belt, "length", "Pulley belt", source).value
    d = require(bore, "length", "Pulley bore", source).value
    found = PULLEYS.get((teeth, round(b, 6))) if isinstance(teeth, int) and not isinstance(teeth, bool) else None
    if found is None:
        _refuse("Pulley", f"{teeth}T for a {b:g}mm belt", "GT2 16T and 20T pulleys for 6 and 9mm belts",
                "Pulley(spec=PulleySpec(...))")
    if abs(d - 5) > 1e-9:
        why = (" (no maker offers a 16T or 20T with an 8mm bore: the wall under its teeth would be 1.4mm; 8mm bores "
               "start at 24-28T)") if abs(d - 8) < 1e-9 else ""
        _refuse("Pulley bore", bore, "5mm bores" + why, "Pulley(spec=PulleySpec(...))")
    return found


# --- GT2 idlers -------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class IdlerSpec(_BoughtIn):
    """A GT2 idler on its own bearing: `teeth` (None: smooth), for a `belt` wide belt, a `bore`; its tooth tips (or
    its rim) `od`; the `face` between two flanges `flange_d` x `flange_t`."""

    kind: ClassVar[str] = "idler"
    aliases: ClassVar[tuple[str, ...]] = ("idler", "gt2 idler", "idler pulley", "toothed idler", "smooth idler")

    name: str
    teeth: int | None
    belt: Quantity
    bore: Quantity
    od: Quantity
    face: Quantity
    flange_d: Quantity
    flange_t: Quantity
    bores: tuple = field(default=(), compare=False)
    source: str = field(default="", compare=False)

    @property
    def toothed(self) -> bool:
        return self.teeth is not None

    @property
    def length(self) -> Quantity:
        return self.face + 2 * self.flange_t

    @property
    def part(self) -> str:
        return f"Idler({self.teeth}, bore={self.bore.value:g}*mm, belt={self.belt.value:g}*mm)"


def _idler(teeth, belt, od, face, flange, bores, listing=None) -> IdlerSpec:
    """NopSCADlib's idler; a vendor `listing` (TinyTronics) gives its bore and flange where it says them."""
    size = teeth or (20 if od > 11 else 16)  # a smooth idler is named for the toothed size it matches
    name = f"GT2_IDLER_{teeth}T_{belt}" if teeth else f"GT2_IDLER_{size}_SMOOTH_{belt}"
    on = listing or NOP_PULLEYS
    return IdlerSpec(name, teeth, sourced(belt * mm, GT2_PROFILE), sourced(bores[0] * mm, on),
                     sourced(od * mm, NOP_PULLEYS), sourced(face * mm, NOP_PULLEYS), sourced(flange * mm, on),
                     sourced(1.0 * mm, NOP_PULLEYS), bores=bores)


IDLER_20T = _idler(20, 6, 12.22, 6.5, 18, (3, 4, 5), TINYTRONICS)  # its bore and flange TinyTronics'; the rest NopSCADlib's
IDLER_16T = _idler(16, 6, 9.75, 6.5, 14, (3,))
IDLER_20_SMOOTH = _idler(None, 6, 12.0, 6.5, 18, (3, 4, 5))
IDLER_16_SMOOTH = _idler(None, 6, 9.63, 6.5, 13, (3,))
IDLER_20T_9 = _idler(20, 9, 12.22, 10, 18, (5,))
IDLER_16T_9 = _idler(16, 9, 9.75, 10, 14, (3,))
IDLERS = (IDLER_20T, IDLER_16T, IDLER_20_SMOOTH, IDLER_16_SMOOTH, IDLER_20T_9, IDLER_16T_9)


def idler(teeth: int | None = 20, bore: Quantity | None = None, belt: Quantity = 6 * mm) -> IdlerSpec:
    """A GT2 idler: 20 or 16 teeth, or None (smooth, the 20T size; `teeth=16` with no teeth is not offered, use
    `IDLER_16_SMOOTH`), a 6mm belt (9mm: toothed only), its bore one the table has (default its first)."""
    source = caller_source()
    b = round(require(belt, "length", "Idler belt", source).value, 6)
    if teeth is None and b == 9:
        _refuse("Idler", f"smooth for a {b:g}mm belt", "no smooth idler for a 9mm belt (none is sourced): toothed 16T "
                "and 20T, or a stack of F695 bearings, mech.Idler([...])", "Idler(spec=IdlerSpec(...))")
    found = next((i for i in IDLERS if i.teeth == teeth and round(i.belt.value, 6) == b and
                  (teeth is not None or i is IDLER_20_SMOOTH)), None)
    if found is None:
        _refuse("Idler", f"{teeth}T for a {b:g}mm belt", "GT2 idlers 16T and 20T toothed, and smooth (the 20T size), "
                "for 6mm belts; 16T and 20T toothed for 9mm", "Idler(spec=IdlerSpec(...))")
    if bore is None:
        return found
    d = require(bore, "length", "Idler bore", source).value
    if not any(abs(d - x) < 1e-9 for x in found.bores):
        _refuse(f"Idler({teeth}) bore", bore, f"bores of {', '.join(f'{x:g}' for x in found.bores)}mm",
                "Idler(spec=IdlerSpec(...))")
    return found if abs(d - found.bore.value) < 1e-9 else dataclasses.replace(
        found, bore=sourced(d * mm, found.bore.source))


# --- the belt ---------------------------------------------------------------------------------------------------------

_LB = 4.44822  # N per pound-force


@dataclass(frozen=True, repr=False)
class BeltSpec(_BoughtIn):
    """A GT2 belt (2mm pitch) `width` wide: its `thickness` from tooth tips to back, `tooth_h`, the pitch line
    `pitch_offset` from the tooth base (so `pitch_height` over the tips); its stiffness `ea` (tension for unit
    strain), `mass_per_m` (and the conflicting `mass_per_m_alt`); Gates' static tension per span, minimum `t_min` and
    general `t_general`; SDP/SI's working tension `sdp_working` (a conservative note), its `breaking` strength, and
    Gates' rated working tension by the driving sprocket's grooves (`rated_for`)."""

    kind: ClassVar[str] = "belt"
    aliases: ClassVar[tuple[str, ...]] = ("belt", "gt2 belt", "timing belt", "gt2", "open belt", "closed loop")

    name: str
    width: Quantity
    pitch: Quantity
    thickness: Quantity
    tooth_h: Quantity
    pitch_offset: Quantity
    ea: Quantity
    mass_per_m: Quantity
    mass_per_m_alt: Quantity
    t_min: Quantity
    t_general: Quantity
    sdp_working: Quantity
    breaking: Quantity
    rated: tuple = field(default=(), compare=False)  # ((grooves, Sourced force), ...), Gates Table 6
    source: str = field(default="", compare=False)

    @property
    def pitch_height(self) -> Quantity:
        """The pitch line's height over the tooth tips: NopSCADlib's `belt_pitch_height`."""
        return self.tooth_h + self.pitch_offset

    def rated_for(self, grooves: int) -> Sourced:
        """Gates' rated working tension for a driving sprocket of `grooves` (the largest listed at or under it; under
        12, the 12-groove value)."""
        listed = [r for r in self.rated if r[0] <= grooves] or [self.rated[0]]
        return listed[-1][1]

    @property
    def part(self) -> str:
        return f"mech.Belt([...], width={self.width.value:g}*mm)"


def _belt(width, ea_lb, mass, mass_src, alt, t_min_lb, t_lb, rated_lb, breaking_lb) -> BeltSpec:
    rated = tuple((n, sourced(lb * _LB * N, GATES_T6)) for n, lb in rated_lb)
    return BeltSpec(f"GT2_{width}", sourced(width * mm, GT2_PROFILE), sourced(2 * mm, GT2_PROFILE),
                    *_s((1.38, 0.75, 0.254), NOP_BELTS), sourced(ea_lb * _LB / 0.001 * N, GATES_T6),
                    sourced(mass * g / m, mass_src), sourced(alt * g / m, MASS_ALT),
                    sourced(t_min_lb * _LB * N, GATES_T7), sourced(t_lb * _LB * N, GATES_T8),
                    sourced(111 * width / 25.4 * N, SDP), sourced(breaking_lb * _LB * N, GATES_T6), rated=rated)


GT2_6 = _belt(6, 3.8, 11.0, ISC_MASS, 6.7, 2.1, 10, ((12, 38), (14, 39)), 125)
GT2_9 = _belt(9, 5.7, 16.5, MASS_9_ASSUMED, 10.2, 3.2, 17,
              ((12, 62), (14, 63), (16, 64), (18, 64), (20, 65), (30, 65), (45, 63)), 190)
GT3_THICKNESS = sourced(1.52 * mm, GATES_T15)


def gt2_belt(width: Quantity = 6 * mm) -> BeltSpec:
    """The GT2 belt `width` wide: 6 or 9mm."""
    w = round(require(width, "length", "gt2_belt width", caller_source()).value, 6)
    found = {6: GT2_6, 9: GT2_9}.get(w)
    if found is None:
        _refuse("GT2 belt", width, "6 and 9mm belts", "mech.Belt(..., width=6*mm)")
    return found


# --- the Gates rules and the belt's stock -----------------------------------------------------------------------------

MIN_GROOVES, MIN_GROOVES_SOURCE = 12, GATES_T9  # a toothed sprocket or inside idler
PRINTER_PULLEYS = Source("16-20T pulleys for printers", "prefer 16 to 20 grooves", "typical",
                         note="assumed: the research's reading of printer practice; Gates' floor is 12")
MIN_GROOVES_PREFERRED = 16  # source: PRINTER_PULLEYS
BACK_IDLER_OD = sourced(12.7 * mm, GATES_T9)  # a flat idler on the belt's back
TOOTH_IDLER_OD = sourced(25.4 * mm, GATES_T9)  # a flat idler on its teeth: a 40-groove sprocket's PD
MESH_TEETH, MIN_WRAP = 6, sourced(60 * deg, GATES_MESH)
MESH_TEETH_SOURCE = GATES_MESH
_TEETH_FACTOR = {5: 0.8, 4: 0.6, 3: 0.4}
FACE_FLANGED, FACE_UNFLANGED = sourced(1.0 * mm, GATES_T22), sourced(3.0 * mm, GATES_T22)
FLANGE_H_MIN = sourced(1.10 * mm, GATES_T22)
LONG_SPAN = 12  # x the small sprocket's diameter: flange both sides
LONG_SPAN_SOURCE = GATES_FLANGE
MISALIGN = sourced(0.25 * deg, GATES_ALIGN)
CLAMP_TEETH_MIN, CLAMP_TEETH = 6, 8
CLAMP_TEETH_MIN_SOURCE, CLAMP_TEETH_SOURCE = POLYTECH, CLAMP_PRINTED
CLAMP_DEFAULT = sourced(12 * mm, POLYTECH)  # the engagement of an end that is a plain frame port: six teeth
INSTALL_SLACK = sourced(2 * mm, SLACK)
VORON_HZ, VORON_SPAN = sourced(110 * Hz, VORON), sourced(150 * mm, VORON)
GATES_2MR = (74, 76, 100, 112, 124, 126, 130, 132, 134, 136, 140, 142, 152, 158, 160, 164, 166, 168, 172, 180, 186,
             192, 200, 202, 208, 210, 212, 216, 220, 224, 232, 236, 240, 242, 250, 252, 258, 264, 278, 280, 286, 288,
             300, 318, 320, 322, 332, 346, 350, 356, 364, 370, 380, 386, 392, 400, 406, 420, 428, 430, 456, 470, 474,
             488, 502, 504, 528, 544, 552, 576, 600, 640, 660, 696, 744, 848, 1164, 1700)
HOBBY_LOOPS_SOURCE = HOBBY
HOBBY_LOOPS = (110, 112, 122, 158, 160, 200, 280, 300, 400, 610, 760, 852, 1220)
_CD_TOLERANCE = ((254, 0.20), (381, 0.23), (508, 0.25), (762, 0.30), (1016, 0.33), (1270, 0.38), (1524, 0.41))


CLAMP_LINE_SOURCE = Source("a belt clamp's line", "0.2mm of stray across its grip", "typical",
                           note="assumed: how far the belt's line through a clamp may stray from its span's over the "
                                "clamp's engagement before the belt bends at the clamp's mouth; no source gives one")
CLAMP_LINE = sourced(0.2 * mm, CLAMP_LINE_SOURCE)
STROKE_LIMIT_SOURCE = Source("Gates Light Power & Precision Drive Design Manual",
                             "Tables 6 and 7: the stretch at the minimum running tension, T_min·L/EA", "typical",
                             url=_GATES, note="derived: aicad's limit on how much an open belt's length may change "
                                              "over a stroke, the change that moves its tension by Gates' minimum "
                                              "per-span tension (ΔT = EA·ΔL/L)")


def stroke_limit(belt: "BeltSpec", length: Quantity) -> Sourced:
    """How much an open `belt` of `length` (its path and clamps) may change length over a stroke: T_min·L/EA, the
    change that moves its tension by Gates' minimum running tension (Table 7), its stiffness Table 6's (0.35mm on a
    634mm 6mm belt). `mech.belt_ok`'s spans rule and `turns`' stroke guard share it."""
    L = require(length, "length", "stroke_limit length", caller_source()).value
    return sourced(belt.t_min.value * L / belt.ea.value * mm, STROKE_LIMIT_SOURCE)


def teeth_factor(n: int) -> float:
    """Gates' teeth-in-mesh factor: 1.0 at 6 or more, 0.8, 0.6, 0.4 at 5, 4, 3; 0.0 at 2 or fewer ('Suggest
    Redesign')."""
    return 1.0 if n >= MESH_TEETH else _TEETH_FACTOR.get(n, 0.0)


def cd_tolerance(length: Quantity) -> Sourced:
    """Gates Table 11's centre-distance tolerance (±) for a closed belt of `length` (past 1524mm, 1524mm's)."""
    L = require(length, "length", "cd_tolerance length", caller_source()).value
    return sourced(next((t for top, t in _CD_TOLERANCE if L <= top), _CD_TOLERANCE[-1][1]) * mm, GATES_T11)


def stock_lengths(width: Quantity = 6 * mm) -> tuple[int, ...]:
    """The closed-loop lengths (mm) aicad snaps to: Gates 2MR (4, 6 and 9mm widths), and for a 6mm belt the hobby
    list too."""
    hobby = HOBBY_LOOPS if round(require(width, "length", "stock_lengths width", caller_source()).value, 6) == 6 else ()
    return tuple(sorted(set(GATES_2MR) | set(hobby)))


# --- servos and horns -------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class ServoSpec(_BoughtIn):
    """A micro servo: its body `body_l` x `body_w` x `case_h` (the case's top over its base), the output shaft
    `shaft_from_end` from one end on the centre line, its top `shaft_h` over the base; tabs `tabs_l` across, `tab_t`
    thick, their underside `tab_under` over the base, two `hole_d` holes `hole_pitch` apart; a `spline_teeth`
    `spline_d` spline; its `stall` torque, its `speed` (time per 60deg), `mass` and range `range_lo` to `range_hi`."""

    kind: ClassVar[str] = "servo"
    aliases: ClassVar[tuple[str, ...]] = ("servo", "micro servo", "hobby servo", "rc servo", "pen lift servo")

    name: str
    body_l: Quantity
    body_w: Quantity
    case_h: Quantity
    shaft_h: Quantity
    tabs_l: Quantity
    tab_under: Quantity
    tab_t: Quantity
    hole_d: Quantity
    hole_pitch: Quantity
    shaft_from_end: Quantity
    spline_d: Quantity
    stall: Quantity
    speed: Quantity
    mass: Quantity
    range_lo: Quantity
    range_hi: Quantity
    spline_teeth: int = 21
    source: str = field(default="", compare=False)
    volts: tuple = ()  # W3 Task 12: its supply window (low, high) in volts, plain numbers; () not stated
    stall_amps: float | None = None  # W3 Task 12: its stall current in A (assumed); fix batch 16: its lead's peak=
    run_amps: float | None = None  # W3 Task 12: its running current in A (assumed), what its lead draws
    power_source: Source | None = field(default=None, compare=False)

    @property
    def part(self) -> str:
        return f'Servo("{self.name}")'


SG90_POWER = Source("TowerPro SG90's supply and stall current", "4.8 to 6V; running 100 to 250mA, stall about 650mA", "typical",
                    note="assumed: TowerPro's product page (www.towerpro.com.tw/product/sg90-7/) and the 2014 datasheet "
                         "could not be fetched (the proxy refuses the host, 403), and the datasheet gives the 4.8V "
                         "operating point and no stall current; 4.8 to 6V, 100 to 250mA running and 650mA stalled are the resellers' common listing "
                         "(Components101, Adafruit's, recalled and not read this session); the row's run_amps is the "
                         "top of the running range, 0.25A, and its stall_amps the 0.65A")
SG90 = ServoSpec("SG90", *_s((22.7, 12.2, 27, 30.3, 32.3), TOWERPRO_SG90), _span(17, 15.9, 17, TOWERPRO_SG90),
                 *_s((2.5, 2.0, 27.1, 5.9), MCAD), sourced(4.8 * mm, POLOLU),
                 sourced(0.177 * N * m, TOWERPRO_SG90), sourced(0.1 * s, TOWERPRO_SG90),
                 sourced(9 * g, TOWERPRO_SG90), *_s((0, 150), SG90_RANGE, deg),
                 volts=(4.8, 6.0), stall_amps=0.65, run_amps=0.25, power_source=SG90_POWER)
MG90S = ServoSpec("MG90S", *_s((22.8, 12.4, 28.4, 32.5, 32.1, 18.5), TOWERPRO_MG90S),
                  *_s((2.5, 2.0, 27.1, 5.9), MG90S_ASSUMED), sourced(4.8 * mm, MG90S_SPLINE),
                  sourced(0.177 * N * m, TOWERPRO_MG90S), sourced(0.1 * s, TOWERPRO_MG90S),
                  sourced(13.4 * g, TOWERPRO_MG90S), *_s((0, 150), RANGE_TYPICAL, deg))
SERVOS = {"SG90": SG90, "MG90S": MG90S}


def servo(name: str = "SG90") -> ServoSpec:
    found = SERVOS.get(name.strip().upper()) if isinstance(name, str) else None
    if found is None:
        _refuse("Servo", name, "SG90, MG90S", "Servo(spec=ServoSpec(...)) from your servo's drawing")
    return found


@dataclass(frozen=True, repr=False)
class HornSpec(_BoughtIn):
    """A micro servo's horn: `style` "single", "double" or "cross" (its arms at 0, 0/180, 0/90/180/270deg), each
    `arm` from the axis to its end, `width` wide and `thickness` thick, on a `hub_d` x `hub_h` hub. Assumed sizes."""

    kind: ClassVar[str] = "horn"
    aliases: ClassVar[tuple[str, ...]] = ("horn", "servo horn", "servo arm")

    style: str
    arm: Quantity
    width: Quantity
    thickness: Quantity
    hub_d: Quantity
    hub_h: Quantity

    @property
    def name(self) -> str:
        return f"HORN_{self.style.upper()}"

    @property
    def arms(self) -> tuple[float, ...]:
        return {"single": (0.0,), "double": (0.0, 180.0), "cross": (0.0, 90.0, 180.0, 270.0)}[self.style]

    @property
    def part(self) -> str:
        return f'ServoHorn("SG90", style="{self.style}")'


HORNS = {style: HornSpec(style, *_s((12, 4.2, 1.5, 7, 4), HORN_ASSUMED)) for style in ("single", "double", "cross")}


def horn(style: str = "single") -> HornSpec:
    if style not in HORNS:
        _refuse("ServoHorn style", style, "single, double, cross", "ServoHorn(spec=HornSpec(...))")
    return HORNS[style]


# --- feet -------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class FootSpec(_BoughtIn):
    """A bumper foot: `family` "dome", "cylinder" or "square" (a 3M Bumpon, self-adhesive: `d` across, `h` tall),
    "screw" (a Keystone recessed bumper: a `d` x `h` cylinder, a `cb_d` x `cb_depth` counterbore from its bottom for
    the head, a `hole_d` hole for its `screw`), "hemisphere" (a Sorbothane hemisphere, self-adhesive) or "stud" (a
    mount with a threaded stud up, its `screw`, into a tapped hole of the part it holds). R1: `load_min`/`load_max`
    (masses) are its load window per foot, the maker's; None where none is published (a Bumpon: `feet_ok` names
    it unrated)."""

    kind: ClassVar[str] = "foot"
    aliases: ClassVar[tuple[str, ...]] = ("foot", "feet", "bumper", "bumper foot", "bumpon", "rubber foot")

    name: str
    family: str
    d: Quantity
    h: Quantity
    cb_d: Quantity | None = None
    cb_depth: Quantity | None = None
    hole_d: Quantity | None = None
    screw: Bolt | None = None
    load_min: Quantity | None = None
    load_max: Quantity | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Foot("{self.name}")'

    @property
    def words(self) -> tuple[str, ...]:
        """Batch 8 (carry-over 20): the catalog's own words for a rated foot, as the spec and an agent name it (a
        Sorbothane hemisphere an isolator; a stud mount a rubber, vibration or levelling mount); none for a bumper."""
        return {"hemisphere": ("vibration", "isolator", "isolation", "damper", "anti-vibration"),
                "stud": ("mount", "vibration", "isolator", "isolation", "anti-vibration", "leveling", "levelling")
                }.get(self.family, ())

    def supplied(self) -> tuple:
        """F1: a stud mount's threaded stud, part of it (its `screw`'s thread, into the part it holds); a screw foot's
        screw is bought apart and is not listed."""
        from aicad.parts.data import Supplied, _spec_source

        if self.family != "stud" or self.screw is None:
            return ()
        return (Supplied(f"{self.screw.name} stud, part of the {self.name}", 1,
                         "its threaded stud, part of the mount", _spec_source(self, self.d)),)

    def span(self) -> str:
        """`"6.35kg to 13.6kg"` or `"up to 54.6kg"`: its load window per foot, without its source (`feet_ok`'s
        refusals name it so); "" when it has none."""
        if self.load_max is None:
            return ""
        lo = f"{self.load_min.value / 1000:.3g}kg to " if self.load_min is not None else "up to "
        return f"{lo}{self.load_max.value / 1000:.3g}kg"

    def window(self) -> str:
        """`"6.35kg to 13.6kg per foot (Sorbothane ...)"`, or `"no load rating (3M ...)"`."""
        if self.load_max is None:
            return f"no load rating ({self._unrated()})"
        where = getattr(self.load_max, "source", None)
        own = self.source or "your own (no source given)"
        return f"{self.span()} per foot ({where.title if where is not None else own})"

    def _unrated(self) -> str:
        """Why a foot has no load window: 3M's Bumpons have none; aicad read Keystone's catalogue for its sizes; a
        foot of your own names its maker's."""
        made = getattr(self.d, "source", None)
        if made is BUMPON:
            return BUMPON_UNRATED.note
        if made is KEYSTONE:
            return "none recorded from Keystone's catalogue, read for its sizes"
        return "none given: FootSpec(..., load_min=, load_max=), its maker's window per foot"

    def extra(self) -> dict:
        out = {"load": self.window()}
        if self.screw is not None:
            out["screw"] = (f"{self.screw.name} ({KEYSTONE_SCREW.where})" if self.family == "screw" else
                            f"{self.screw.name} stud, into a tapped hole of the part it holds")
        return out


_BUMPON = {"SJ5382": ("dome", 6.4, 1.9), "SJ5302": ("dome", 7.9, 2.2), "SJ5306": ("dome", 9.5, 3.8),
           "SJ5303": ("dome", 11.2, 5.1), "SJ5312": ("dome", 12.7, 3.6), "SJ5003": ("dome", 11.2, 5.1),
           "SJ5027": ("dome", 16.0, 7.9), "SJ5017": ("dome", 19.1, 9.7), "SJ5009": ("dome", 22.4, 10.2),
           "SJ5076": ("cylinder", 8.0, 2.8), "SJ5012": ("cylinder", 12.7, 3.6), "SJ5744": ("cylinder", 19.1, 4.1),
           "SJ5532": ("cylinder", 47.8, 16.8), "SJ5007": ("square", 10.4, 2.5), "SJ5008": ("square", 12.7, 3.0),
           "SJ5018": ("square", 12.7, 5.8), "SJ5023": ("square", 20.6, 7.6), "SJ5514": ("square", 20.6, 13.2),
           "SJ5705": ("square", 32.4, 6.4)}
BUMPONS = {name: FootSpec(name, family, *_s((d, h), BUMPON)) for name, (family, d, h) in _BUMPON.items()}
_KEYSTONE = {"720": (12.7, 6.4, 6.4, 4.7, 3.2, M3), "721": (15.9, 7.9, 6.4, 4.7, 3.2, M3),
             "722": (18.2, 11.1, 6.4, 5.5, 3.2, M3), "723": (23.8, 9.5, 9.5, 5.5, 4.7, M4),
             "724": (17.4, 6.4, 8.7, 3.2, 3.9, M3), "725": (22.2, 7.9, 10.3, 4.7, 4.7, M4),
             "726": (27.0, 11.1, 11.9, 5.9, 5.1, M5), "727": (14.3, 9.5, 5.5, 4.7, 2.9, M2_5),
             "728": (19.1, 11.1, 6.7, 6.4, 3.8, M3), "729": (23.8, 15.9, 9.1, 8.3, 4.4, M4)}
KEYSTONE_FEET = {n: FootSpec(n, "screw", *_s(v[:5], KEYSTONE), screw=v[5]) for n, v in _KEYSTONE.items()}
# R1: rated feet. Sorbothane's hemispheres (diameter in inches, height half of it) at 50 and 70 duro, lb per foot
_SORBOTHANE = {(1.5, 50): (7, 14), (1.75, 50): (12, 19), (2.0, 50): (17, 24), (2.25, 50): (31, 42),
               (2.5, 50): (45, 60), (1.5, 70): (14, 30), (1.75, 70): (15, 27), (2.0, 70): (25, 38),
               (2.25, 70): (38, 52), (2.5, 70): (60, 80)}
LB = 0.4536  # kg per lb


def _sorbothane(d_in: float, duro: int, lo_lb: float, hi_lb: float) -> FootSpec:
    d = d_in * 25.4
    return FootSpec(f"SORBOTHANE_{round(d_in * 100)}_{duro}", "hemisphere", sourced(d * mm, SORBOTHANE),
                    sourced(d / 2 * mm, SORBOTHANE), load_min=sourced(lo_lb * LB * kg, SORBOTHANE),
                    load_max=sourced(hi_lb * LB * kg, SORBOTHANE))


SORBOTHANE_FEET = {f.name: f for f in (_sorbothane(d, duro, lo, hi) for (d, duro), (lo, hi) in _SORBOTHANE.items())}
NEWPORT_M_SA2_FT_70 = FootSpec("NEWPORT_M_SA2_FT_70", "stud", *_s((38.1, 25.4), NEWPORT_FOOT), screw=M6,
                               load_min=sourced(8 * kg, NEWPORT_FOOT), load_max=sourced(12 * kg, NEWPORT_FOOT))
RS_PRO_1264314 = FootSpec("RS_PRO_1264314", "stud", *_s((30, 30), RS_PRO_MOUNT), screw=M8,
                          load_max=sourced(54.56 * kg, RS_PRO_MOUNT))
RATED_FEET = {**SORBOTHANE_FEET, NEWPORT_M_SA2_FT_70.name: NEWPORT_M_SA2_FT_70, RS_PRO_1264314.name: RS_PRO_1264314}
globals().update(SORBOTHANE_FEET)  # SORBOTHANE_150_70 ... importable by name
FEET = {**BUMPONS, **KEYSTONE_FEET, **RATED_FEET}
globals().update({name: spec for name, spec in BUMPONS.items()})  # SJ5003 ... importable by name
globals().update({f"KEYSTONE_FOOT_{n}": spec for n, spec in KEYSTONE_FEET.items()})


def foot(name: str = "SJ5003") -> FootSpec:
    """A foot by name: a 3M Bumpon ("SJ5003"), a Keystone foot ("720"), a rated foot ("SORBOTHANE_150_70", a maker's
    part number as written: "Newport M-SA2-FT-70", "RS PRO 1264314")."""
    key = (name.strip().upper().replace("-", "_").replace(" ", "_").removeprefix("KEYSTONE").strip("_ ")
           if isinstance(name, str) else None)
    if key not in FEET:
        _refuse("Foot", name, f"3M Bumpons {', '.join(BUMPONS)}, Keystone feet {', '.join(KEYSTONE_FEET)} and "
                f"rated feet {', '.join(RATED_FEET)}", "Foot(spec=FootSpec(...))")
    return FEET[key]


# --- boards -----------------------------------------------------------------------------------------------------------


def pin_source(source: Source, said: str = "") -> str:
    """W5: a pin set's `Pin.source` text from its `Source`: its kind first ("maker: ...", "typical: ..."), so a pin
    set no maker prints reads as typical wherever its source is shown; `said` adds what this pin set takes from it."""
    url = f" <{source.url}>" if source.url else ""
    note = f"; {source.note}" if source.note else ""
    return f"{source.kind}: {source.title}, {source.where}{url}{note}" + (f"; {said}" if said else "")


_FACINGS = ("+z", "+x", "-x", "+y", "-y")


@dataclass(frozen=True)
class BoardPort:
    """A board's electrical port (W3 Decision 21): `name` (the port's, `board.ports["x_limit"]`), `at` its connector's
    centre (x, y) from the board's lower-left corner, as `holes` are, `facing` the way a cable leaves it ("+z": a
    header plugged from above; "-x", "+x", "-y", "+y": an edge connector, its port on that edge), `socket` the
    catalogue `Socket`'s name (`aicad catalog socket`) or, where the header takes a housing itself, a `Terminal`'s
    (`HARWIN_254`; None: no catalogue socket matches it, the source says what it
    is), `power` its `Power`, `source` the `Source` its place and its figures come from. Checked at your line."""

    name: str
    at: tuple
    facing: str
    socket: str | None
    power: Power | None
    source: Source
    pins: tuple = ()  # W5: its terminals (aicad.Pin), pin 1 first, each with its source; () derives them

    def __post_init__(self):
        src = caller_source()
        if not (isinstance(self.pins, tuple) and all(isinstance(p, Pin) for p in self.pins)):
            raise PartError(f"BoardPort {self.name}: pins is its terminals, a tuple of aicad Pins in the board's "
                            f"order (pins=(Pin(\"5V\", \"+\"), Pin(\"GND\", \"-\"), Pin(\"IO36\", \"in\", "
                            f"net=\"limit\"))), or () to derive them from its power; got {value_text(self.pins)}",
                            source=src)
        if not (isinstance(self.name, str) and self.name.isidentifier() and not self.name.startswith("_")):
            raise PartError(f"BoardPort name is the port's name, a Python identifier (name=\"x_limit\"), got "
                            f"{value_text(self.name)}", source=src)
        at = self.at
        if not (isinstance(at, tuple) and len(at) == 2 and all(isinstance(v, Quantity) and v.dim == "length"
                                                               and math.isfinite(v.value) for v in at)):
            raise PartError(f"BoardPort {self.name}: at is its connector's centre (x, y) from the board's lower-left "
                            f"corner, two lengths (at=(86.3*mm, 56.6*mm)), got {value_text(at)}", source=src)
        if self.facing not in _FACINGS:
            raise PartError(f"BoardPort {self.name}: facing is the way its cable leaves, one of "
                            f"{', '.join(_FACINGS)} (facing=\"+z\" for a header plugged from above), got "
                            f"{value_text(self.facing)}", source=src)
        if self.socket is not None and not isinstance(self.socket, str):
            raise PartError(f"BoardPort {self.name}: socket is a catalogue Socket's name (socket=\"JST_XH_HEADER\": "
                            f"aicad catalog socket), or a Terminal's where the header takes that housing itself "
                            f"(socket=\"HARWIN_254\": aicad catalog terminal), or None; got {value_text(self.socket)}",
                            source=src)
        if self.power is not None and not isinstance(self.power, Power):
            raise PartError(f"BoardPort {self.name}: power is its aicad Power (Power.signal(\"in\", volts=3.3*V)), "
                            f"or None; got {value_text(self.power)}", source=src)
        if not isinstance(self.source, Source):
            raise PartError(f"BoardPort {self.name}: source is the Source of its place and figures, an "
                            f"aicad.cards.Source (source=Source(\"its pin sheet\", \"J7, 5.0 pitch\", \"maker\")), "
                            f"got {value_text(self.source)}", source=src)


# a Board's own features and ports (aicad.parts.boards.Board.build): a BoardPort may not take one, nor its frame's
BOARD_OWN = frozenset({"slab", "mounting_holes", "parts", "top_frame", "wells", "mounting", "top", "bottom", "spec"})


def _board_names() -> frozenset:
    """Every name a `Board` holds besides its ports': its own (`BOARD_OWN`), a part's reserved names and methods."""
    from aicad.core.graph import MEASURE_NAMES, PART_ATTRIBUTES
    from aicad.core.part import Part

    return BOARD_OWN | Part._reserved | MEASURE_NAMES | PART_ATTRIBUTES | {"kind", "cuts", "designation", "sku",
                                                                            "own_row", "shop_frame", "supplied_with",
                                                                            "bought_source", "not_checked"}


@dataclass(frozen=True)
class BoardFirmware:
    """W5 (spec §5): what a FluidNC config needs of a board beyond its pins' `firmware` names: `i2so`, its I2S output
    shift register's bus, `(("bck_pin", "gpio.16"), ("data_pin", "gpio.21"), ("ws_pin", "gpio.17"))` (FluidNC's
    `i2so:` block, written where any pin it names is `I2SO.n`), with its `source`; `pulled_up`, the ports whose
    input the board pulls up itself (so FluidNC's `:pu` is not wanted), with `pull_source`."""

    i2so: tuple = ()
    source: object = None
    pulled_up: tuple = ()
    pull_source: object = None


@dataclass(frozen=True, repr=False)
class BoardSpec(_BoughtIn):
    """A controller board: `length` (x) x `width` (y) x `thickness`, `holes` (x, y) from its lower-left corner, each
    `hole_d` for its `screw` (R1; None on a board of your own that names none), and a components envelope `parts_h`
    above it. W3: `ports`, its electrical ports (`BoardPort`s), where its maker publishes them (the MKS DLC32's)."""

    kind: ClassVar[str] = "board"
    aliases: ClassVar[tuple[str, ...]] = ("board", "pcb", "controller", "controller board", "circuit board")

    name: str
    length: Quantity
    width: Quantity
    thickness: Quantity
    hole_d: Quantity
    parts_h: Quantity
    holes: tuple = field(default=(), compare=False)
    own_words: tuple = field(default=(), compare=False)
    screw: Bolt | None = None  # R1: the screw its holes take (None: a spec of your own that names none)
    source: str = field(default="", compare=False)
    ports: tuple = field(default=(), compare=False)  # W3: its BoardPorts
    fluidnc: BoardFirmware | None = field(default=None, compare=False)  # W5: its i2so bus and own pull-ups

    def __post_init__(self):
        if not (isinstance(self.ports, tuple) and all(isinstance(p, BoardPort) for p in self.ports)):
            raise PartError(f"BoardSpec {self.name}: ports is a tuple of BoardPort(...), got {value_text(self.ports)}",
                            source=caller_source())
        names = [p.name for p in self.ports]
        twice = sorted({n for n in names if names.count(n) > 1} | ({"mounting", "top", "bottom"} & set(names)))
        if twice:
            raise PartError(f"BoardSpec {self.name}: port {twice[0]} is named twice (a Board has mounting, top and "
                            f"bottom of its own): rename it (name=\"{twice[0]}_2\")", source=caller_source())
        # W3 fix 5 (Task 4 review M10): a Board's own names, and the `<name>_at` frame each port is on, are one
        # namespace with its ports: a clash is refused here, at the spec's line, not at build with a namespace error
        taken = _board_names()
        for p in self.ports:
            clash = next((n for n in (p.name, f"{p.name}_at") if n in taken or (n != p.name and n in names)), None)
            if clash is not None:
                raise PartError(f"BoardSpec {self.name}: port {p.name}: a Board names {clash} itself (its "
                                f"{'frame for this port' if clash != p.name else 'own feature, port or attribute'}); "
                                f"rename the port (name=\"{p.name}_in\")", source=caller_source())
        # (Task 4 review M9) a port's connector lies on the board: 0 to its length along x, 0 to its width along y
        for p in self.ports:
            x, y = p.at[0].value, p.at[1].value
            if not (-1e-9 <= x <= self.length.value + 1e-9 and -1e-9 <= y <= self.width.value + 1e-9):
                raise PartError(f"BoardSpec {self.name}: port {p.name} at=({x:g}*mm, {y:g}*mm) is off the board "
                                f"(0 to {self.length.value:g} along x, 0 to {self.width.value:g} along y, from its "
                                f"lower-left corner): check at=", source=caller_source())
        # a mounting hole lies wholly on the board, as its ports do (a replace() of length and width alone keeps the
        # holes measured from the old board's corner: the hole-edge lint reads what this leaves)
        r = self.hole_d.value / 2
        for x, y in self.holes:
            x, y = x.value, y.value
            if not (r - 1e-9 <= x <= self.length.value - r + 1e-9 and r - 1e-9 <= y <= self.width.value - r + 1e-9):
                raise PartError(f"BoardSpec {self.name}: its Ø{self.hole_d.value:g}mm hole at ({x:g}*mm, {y:g}*mm) "
                                f"breaks out of the board (0 to {self.length.value:g} along x, 0 to "
                                f"{self.width.value:g} along y, from its lower-left corner): check holes=",
                                source=caller_source())

    @property
    def words(self) -> tuple[str, ...]:
        return self.own_words

    def extra(self) -> dict:
        out = {} if self.screw is None else {"screw": self.screw.name}
        if self.ports:
            out["ports"] = ", ".join(p.name for p in self.ports)
        return out

    @property
    def part(self) -> str:
        return f'Board("{self.name}")'

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The holes about the board's centre, for `Holes(at=)` (the board's frame: origin at its centre)."""
        return [(Quantity(round(x.value - self.length.value / 2, 9), "length"),
                 Quantity(round(y.value - self.width.value / 2, 9), "length")) for x, y in self.holes]


def _holes(points, source) -> tuple:
    return tuple((sourced(x * mm, source), sourced(y * mm, source)) for x, y in points)


_EBB_IN = 4.318  # the EBB's holes from each edge: (3.81 + 0.508)
ARDUINO_UNO = BoardSpec("arduino_uno", *_s((68.58, 53.34), ARDUINO), sourced(1.6 * mm, PCB),
                        sourced(3.2 * mm, ARDUINO), sourced(18 * mm, SHIELD),
                        holes=_holes(((13.97, 2.54), (15.24, 50.8), (66.04, 35.56), (66.04, 7.62)), ARDUINO),
                        own_words=("arduino", "uno", "cnc", "shield"), screw=M3)
EBB_SCH = Source("SparkFun EiBotBoard v2.3 schematic (EiBotBoard-v23.sch, Eagle)", "'V+ Motor Power input - center "
                 "positive. 9V to 30V DC'; the trimpot sets the 'max current through motor phases. From 46mA to 1.25A "
                 "per phase. You can push to about 1.5A per phase with lots of cooling because only 2-layer board'; "
                 "REF_RA0 2.58V = 1.35A; 'If all 4 phases at 1.2A, polyfuse will trip'; the 5V regulator IC5 for RC "
                 "servo power, 'only good for 1 or 2 servos worth of power'", "maker",
                 url="https://raw.githubusercontent.com/sparkfun/EiBotBoard/master/Hardware/EiBotBoard-v23.sch",
                 note="retrieved 2026-10-24 (GitHub raw), the text notes read from the Eagle file; v2.3 is the newest "
                      "board file in SparkFun's repository, so a shipping v2.x board's figures may differ")
EBB_BRD = Source("SparkFun EiBotBoard v2.3 board file (EiBotBoard-v23.brd, Eagle)", "the outline -0.508 to 56.388 square "
                 "(so a place here is the file's + 0.508, from the board's lower-left corner); J7 POWER_JACK_SMD at "
                 "(40.64, 3.81) R90, its body from y -1.19 to 13.61, its mouth at the -y edge (silk '9-30VDC', 'IN'); "
                 "JP9 and JP10 MOLEX-1X4 (2.54 pitch), their pads at y 50.8, x 21.59 to 29.21 (M1_OUT1B to M1_OUT2B: "
                 "silk 'MOTOR1') and 38.1 to 45.72 (M2_OUT*: 'MOTOR2'), placed MR0; JP1 1X03_LOCK (2.54 pitch) at x "
                 "8.89, its pads y 49.53 to 54.61 (pin 1 GND, 2 5V_SVO, 3 RB1: silk 'B1'), the servo row JP1 to JP4 "
                 "(B1, B0, B2, B3) along the +y edge and JP5 to JP8 (B4 to B7) down the -x edge; IC5 and IC4 "
                 "'LM317MABDT' (the schematic library's own description: '500 mA Adjustable Output Positive Voltage "
                 "Regulator', ON Semiconductor's LM317M-D)", "maker",
                 url="https://raw.githubusercontent.com/sparkfun/EiBotBoard/master/Hardware/EiBotBoard-v23.brd",
                 note="retrieved 2026-10-24 (GitHub raw), each element's place and pads read from the file's XML, the "
                      "nets from its signals; a connector's place is its pads' centre (the jack's, its element's)")
EBB_CMD = Source("EiBotBoard command reference (evil-mad/EggBot docs/ebb.html)", "'SC,1,1 Enable only the RC servo "
                 "output (RB1) for pen up/down movement'; its RPx table labels RB1 'B1' on the board", "maker",
                 url="https://raw.githubusercontent.com/evil-mad/EggBot/master/docs/ebb.html",
                 note="retrieved 2026-10-24 (GitHub raw): the pen-lift servo output is RB1, the board file's JP1")
EBB_MOTOR = Source(EBB_BRD.title, "JP9 (MOTOR1) and JP10 (MOTOR2): 4-pin 2.54mm headers along the +y edge", "maker",
                   url=EBB_BRD.url,
                   note="their places read (EBB_BRD); plugged from above (+z), assumed: the file places both MR0 (the "
                        "footprint mirrored, its silk on the bottom) while the top silk labels them MOTOR1 and MOTOR2 "
                        "too, so a through-hole header may be stuffed from either face; HARWIN_254 taken for a 2.54mm "
                        "4-pin header (assumed: the 17HS19 lead's own housing, which a 2.54 header takes)")
EBB_SERVO = Source(EBB_BRD.title, "JP1 (B1, RB1: the pen-lift servo output, EBB_CMD), a 3-pin 2.54mm header at the +y "
                   "edge", "maker", url=EBB_BRD.url,
                   note="its place read (EBB_BRD), on the top side (not mirrored), plugged from above; HARWIN_254 taken "
                        "for a 2.54mm header (assumed)")
EBB_JACK = Source(EBB_BRD.title, "J7, a power jack, at (40.64, 3.81), mouth toward -y", "maker", url=EBB_BRD.url,
                  note="its place read (EBB_BRD); the 9 to 30V window is EBB_SCH's")


EBB_PADS = Source(EBB_BRD.title, "the connectors' pads and their signals: J7 VIN0 (N$6, to the input) and GND (with "
                  "P$4); JP9 pads 1 to 4 M1_OUT1B, M1_OUT1A, M1_OUT2A, M1_OUT2B (JP10 the same, M2_*); JP1 pads 1 GND, "
                  "2 5V_SVO, 3 RB1", "maker", url=EBB_BRD.url,
                  note="retrieved 2026-10-28 (GitHub raw, W5), each element's contactrefs read from the file's "
                       "signals; the coil nets assumed: OUTxA the phase's + end, OUTxB its - end, bridge 1 phase A and "
                       "bridge 2 phase B (the A4983's two H-bridges; a winding's ends swapped only turns it the other "
                       "way). So the 17HS19's 2.54 plug, its pin 1 A+, lands A+ on pad 1, M1_OUT1B: winding A reversed")


def _ebb_pins() -> dict:
    """W5: the EiBotBoard's pins per port, pad 1 first (EBB_PADS; the jack's polarity EBB_SCH's 'center positive')."""
    jack = pin_source(EBB_PADS, "J7's VIN0 the centre pin ('V+ Motor Power input - center positive', EBB_SCH)")
    out = {"dc_in": (Pin("VIN0", "+", source=jack), Pin("GND", "-", source=jack))}
    for i in (1, 2):
        src = pin_source(EBB_PADS, f"JP{8 + i}'s pads, MOTOR{i}; the coil nets assumed (see its note)")
        out[f"motor{i}"] = tuple(Pin(f"M{i}_{pad}", "coil", net=net, source=src)
                                 for pad, net in (("OUT1B", "A-"), ("OUT1A", "A+"), ("OUT2A", "B+"), ("OUT2B", "B-")))
    servo = pin_source(EBB_PADS, "JP1's GND and 5V_SVO: the servo's supply")
    pulse = pin_source(EBB_PADS, "JP1's pad 3, RB1: the pen-lift servo's pulse ('SC,1,1 Enable only the RC servo "
                                 "output (RB1)', EBB_CMD), a PWM output; its high level unpublished")
    out["servo"] = (Pin("GND", "-", source=servo), Pin("5V_SVO", "+", source=servo),
                    Pin("RB1", "out", net="pwm", firmware="RB1", source=pulse))
    return out


def _ebb_ports() -> tuple:
    """The EiBotBoard's ports where its v2.3 board file puts them (EBB_BRD): each place the file's + 0.508 (its outline
    starts at -0.508), from the board's lower-left corner."""
    motor = ("an A4983 chopper driver's motor output: the trimpot sets the phase current from 46mA to 1.25A (the "
             "schematic's note), so a motor wound for more runs at most at 1.25A (EiBotBoard v2.3 schematic)")
    pins = _ebb_pins()
    return tuple(dataclasses.replace(p, pins=pins.get(p.name, ())) for p in (
        BoardPort("dc_in", (41.148 * mm, 4.318 * mm), "-y", None,
                  Power.into((9 * V, 30 * V), feeds=("motor1", "motor2", "servo"),
                             share={"motor1": 0.67, "motor2": 0.67, "servo": 1.0}, basis="assumed",
                             source="EiBotBoard v2.3 schematic: V+ 9V to 30V DC, centre positive; each motor output's "
                                    "share 0.67, assumed: Gecko's ceiling of a chopper driver's draw as a share of "
                                    "its motor's phase current (the A4983s' draw is not published); the servo "
                                    "output's 1.0: IC5 is a linear regulator (an LM317M), which passes its load's "
                                    "current whole"),
                  EBB_JACK),
        BoardPort("motor1", (25.908 * mm, 51.308 * mm), "+z", "HARWIN_254",
                  Power.out(None, 1.25 * A, set_by="motor", source=motor, basis="maker"), EBB_MOTOR),
        BoardPort("motor2", (42.418 * mm, 51.308 * mm), "+z", "HARWIN_254",
                  Power.out(None, 1.25 * A, set_by="motor", source=motor, basis="maker"), EBB_MOTOR),
        BoardPort("servo", (9.398 * mm, 52.578 * mm), "+z", "HARWIN_254",
                  Power.out(5 * V, 0.5 * A, source="IC5, an LM317M (500mA), the board's 5V RC servo regulator "
                            "(EiBotBoard v2.3 board file and schematic); the schematic's note: 'only good for 1 or 2 "
                            "servos worth of power'"), EBB_SERVO),
    ))


EIBOTBOARD = BoardSpec("eibotboard", *_s((56.896, 56.896), EBB), sourced(1.6 * mm, PCB), sourced(3.302 * mm, EBB),
                       sourced(10 * mm, BOARD_PARTS),
                       holes=_holes(((_EBB_IN, _EBB_IN), (56.896 - _EBB_IN, _EBB_IN), (_EBB_IN, 56.896 - _EBB_IN),
                                     (56.896 - _EBB_IN, 56.896 - _EBB_IN)), EBB),
                       own_words=("ebb", "eibotboard", "axidraw"), screw=M3, ports=_ebb_ports())
SKR_MINI_E3_V3 = BoardSpec("skr_mini_e3_v3", *_s((103.75, 70.25), BTT), sourced(1.6 * mm, PCB),
                           sourced(3.2 * mm, BOARD_HOLE), sourced(15 * mm, BOARD_PARTS),
                           holes=_holes(((23.39, 67.03), (85.55, 67.23), (5.53, 32.05), (37.34, 29.41),
                                         (101.22, 2.56)), BTT), own_words=("skr", "btt", "bigtreetech"), screw=M3)

# --- W3 Task 4: the MKS DLC32's electrical ports ------------------------------------------------------------------

_MKS_DIR = ("https://raw.githubusercontent.com/makerbase-mks/MKS-DLC32/main/MKS-DLC32-main/hardware/"
            "MKS%20DLC32%20V2.1_003/MKS%20DLC32%20V2.1_003%20")
MKS_PIN = Source("MKS DLC32 V2.1_003 pin sheet (KiCad PCB plot, rev V2.1_002, 2021-11-20)", "the connectors' places and "
                 "pins: power DC12V/24V (J1); limit headers X-, Y-, Z-, Probe (J9 to J12), each 5V/GND/IO; SPINDLE "
                 "(J7) IO32 and 12/24V; S-TTL-V (J18) IO32, GND, 12/24V; E S D G (enable, step, dir, ground) under "
                 "each driver socket", "maker", url=_MKS_DIR + "PIN.pdf",
                 note="retrieved 2026-10-23 (GitHub raw); positions read off the drawing to scale (rendered at 600dpi, "
                      "each pad's centroid: 23.61px/mm; the corner holes read (3.94, 66.03) and (85.98, 66.03) "
                      "against the drawing's (4, 66), (86, 66)), to about 0.1mm; pitch 2.54 on the headers, 5.0 on J7")
MKS_SCH = Source("MKS DLC32 V2.1_003 schematic (sheets POWER, ENDSTOP, MOSFET, ESP32)", "J1 a DC-007B barrel jack "
                 "through fuse F1 to the +12V rail; J9 to J12 3-pin (+5V, GND, signal), each signal through a series "
                 "resistor to a node pulled up to +3V3 with a capacitor to GND; J7 'EG301-5.0-2P', pin 2 the +12V rail, "
                 "pin 1 switched to GND by MOSFET Q1 from LC-0 (IO32 shifted to 5V by an SN74LVC1T45): a PWM output, "
                 "no 0-10V; J18 pin 3 LC-0 itself (5V PWM); the step and dir signals from a shift register (U3) at "
                 "+5V; J6 and J13 'XH2.54-2P'", "maker", url=_MKS_DIR + "SCH.pdf",
                 note="retrieved 2026-10-23 (GitHub raw), rendered and read by eye; resistor and capacitor values not "
                      "legible; the limit headers' family is not printed")
MKS_README = Source("makerbase MKS-DLC32 README", "input 'DC 12V or 24V'", "maker",
                    url="https://github.com/makerbase-mks/MKS-DLC32",
                    note="the research's read (power.md section 7); the board's own draw is not published")
MKS_HEADER = Source(MKS_SCH.title, "J6 and J13 are XH2.54-2P; the limit headers' and J18's family is not printed",
                    "typical", url=MKS_SCH.url,
                    note="assumed: J9 to J12 and J18 are the board's XH2.54 family (shrouded, 2.54 pitch, as J6 and J13), "
                         "taken as JST_XH_HEADER (2.5mm): an XH2.54 clone takes a JST XH housing")
MKS_J7 = Source(MKS_SCH.title, "J7 EG301-5.0-2P: a 5.0mm 2-pole PCB screw block", "typical", url=MKS_SCH.url,
                note="assumed: EG301 is KF301's form at the same 5.0mm pitch, so KF301_508's figures stand for it (its "
                     "own rating not read); the wire entry toward the board's near (-x) edge, as the silkscreen draws "
                     "the block at that edge")
MKS_JACK = Source(MKS_SCH.title, "J1 DC-007B barrel jack, its mouth at the board's lower edge (-y)", "maker",
                  url=MKS_SCH.url, note="no catalogue socket: a DC-007B takes a 5.5mm barrel plug")
_LIMIT_IN = dict(volts=3.3 * V, supply=5 * V, form="logic")
MKS_LABELS = Source(MKS_PIN.title, "the silkscreen's labels: X-, Y-, Z-, Probe each '5V GND IO36' (IO35, IO34, IO22); "
                    "SPINDLE 'IO32' over '12/24V'; TTL (S-TTL-V, J18) 'IO32 GND 12/24V'; 'E S D G' under each "
                    "driver socket; POWER DC12V/24V (J1)", "maker", url=MKS_PIN.url,
                    note="read 2026-10-28 (W5) off the sheet rendered at 200dpi. J18's pin numbers are the "
                         "schematic's (MKS_SCH: pin 3 LC-0, IO32's 5V PWM), so its pin 1 is 12/24V and pin 2 GND, "
                         "the sheet printing them right to left")
FLUIDNC_DLC32 = Source("FluidNC wiki, MKS DLC32 (a contributed K40 laser config, 2022-12-27, for hardware V2.1)",
                       "i2so: bck gpio.16, data gpio.21, ws gpio.17; shared_stepper_disable_pin I2SO.0; X step I2SO.1 "
                       "dir I2SO.2 limit gpio.36; Y step I2SO.5 dir I2SO.6 limit gpio.35; Z step I2SO.3 dir I2SO.4 "
                       "limit gpio.34; probe gpio.22; spindle PWM output_pin gpio.32", "typical",
                       url="http://wiki.fluidnc.com/en/hardware/3rd-party/MKS_DLC32",
                       note="retrieved 2026-10-28 (W5): a third-party contributed config whose page warns of incorrect "
                            "third-party edits, so typical, not the maker's; the limit and probe pins agree with the "
                            "maker's silkscreen (MKS_LABELS: IO36, IO35, IO34, IO22) and gpio.32 with its schematic's "
                            "IO32; the I2SO numbers are the config's alone (FluidNC's GitHub sources were not "
                            "reached to cross-check)")
MKS_DRIVE = {"x": ("I2SO.1", "I2SO.2"), "y": ("I2SO.5", "I2SO.6"), "z": ("I2SO.3", "I2SO.4")}  # FLUIDNC_DLC32
MKS_LIMIT_IO = {"x_limit": ("IO36", "gpio.36"), "y_limit": ("IO35", "gpio.35"), "z_limit": ("IO34", "gpio.34"),
                "probe": ("IO22", "gpio.22")}


def _mks_pins() -> dict:
    """W5: the MKS DLC32's pins per port, pin 1 first: names and levels its pin sheet's and schematic's (MKS_LABELS,
    MKS_SCH), firmware names FluidNC's contributed config's (FLUIDNC_DLC32, typical). A limit input's level is its
    window (0, 3.3V): the node is pulled up to +3V3 through a series resistor (MKS_SCH, ENDSTOP), so an input that
    reads 0 to 3.3V; the ESP32's own thresholds not read. The step header's 5V: U3 at +5V (MKS_SCH)."""
    fw = f"; its firmware name typical ({FLUIDNC_DLC32.title})"
    out = {}
    for port, (io, gpio) in MKS_LIMIT_IO.items():
        src = pin_source(MKS_LABELS, "5V, GND and the input; its window 0 to 3.3V, the pull-up to +3V3 (MKS_SCH, "
                                     "ENDSTOP)")
        out[port] = (Pin("5V", "+", source=src), Pin("GND", "-", source=src),
                     Pin(io, "in", net="probe" if port == "probe" else "limit", level=(0 * V, 3.3 * V),
                         firmware=gpio, source=src + fw))
    for axis, (step, direction) in MKS_DRIVE.items():
        src = pin_source(MKS_LABELS, "E S D G: enable, step, dir and ground; 5V logic, U3 at +5V (MKS_SCH)")
        out[f"{axis}_step"] = (Pin("E", "out", net="enable", level=5 * V, firmware="I2SO.0", source=src + fw +
                                   ": the shared stepper disable"),
                               Pin("S", "out", net="step", level=5 * V, firmware=step, source=src + fw),
                               Pin("D", "out", net="dir", level=5 * V, firmware=direction, source=src + fw),
                               Pin("G", "-", source=src))
    j7 = pin_source(MKS_SCH, "J7 pin 1 IO32 (the silkscreen's 'IO32': the spindle's return, switched to GND by Q1 from "
                             "IO32, an open-drain PWM output with no level of its own), pin 2 12/24V (the +12V rail)")
    out["spindle"] = (Pin("IO32", "out", net="pwm", firmware="gpio.32", source=j7 + fw),
                      Pin("12/24V", "+", source=j7))
    j18 = pin_source(MKS_LABELS, "J18 pin 1 12/24V, pin 2 GND, pin 3 IO32 (LC-0, IO32's PWM shifted to 5V, MKS_SCH)")
    out["spindle_ttl"] = (Pin("12/24V", "+", source=j18), Pin("GND", "-", source=j18),
                          Pin("IO32", "out", net="pwm", level=5 * V, firmware="gpio.32", source=j18 + fw))
    jack = pin_source(MKS_JACK, "J1's centre pin + (assumed: centre positive, the DC-007B's usual wiring; the "
                                "schematic's pin to F1 not read against the jack's drawing), its sleeve GND")
    out["dc_in"] = (Pin("+", "+", source=jack), Pin("GND", "-", source=jack))
    return out


def _mks_ports() -> tuple:
    lim = "a limit input: 5V on the header, the signal pulled up to 3.3V (MKS DLC32 schematic, ENDSTOP)"
    step = "an external driver's enable, step and dir at 5V logic (MKS DLC32 schematic, U3 at +5V)"
    pins = _mks_pins()
    return tuple(dataclasses.replace(p, pins=pins.get(p.name, ())) for p in (
        BoardPort("dc_in", (20.16 * mm, 4.4 * mm), "-y", "DC_JACK_55_21",
                  Power.into((12 * V, 24 * V), source="MKS DLC32 README: DC 12V or 24V; its draw is not published"),
                  MKS_JACK),
        BoardPort("x_limit", (86.34 * mm, 56.58 * mm), "+z", "JST_XH_HEADER", Power.signal("in", source=lim, **_LIMIT_IN),
                  MKS_HEADER),
        BoardPort("y_limit", (79.98 * mm, 56.58 * mm), "+z", "JST_XH_HEADER", Power.signal("in", source=lim, **_LIMIT_IN),
                  MKS_HEADER),
        BoardPort("z_limit", (73.59 * mm, 56.58 * mm), "+z", "JST_XH_HEADER", Power.signal("in", source=lim, **_LIMIT_IN),
                  MKS_HEADER),
        BoardPort("probe", (67.24 * mm, 56.58 * mm), "+z", "JST_XH_HEADER",
                  Power.signal("in", source="the probe input: as a limit input, with clamp diodes (ENDSTOP)",
                               **_LIMIT_IN), MKS_HEADER),
        BoardPort("spindle", (6.08 * mm, 33.88 * mm), "-x", "KF301_508",
                  Power.signal("out", form="pwm", source="J7: the +12V rail (the board's 12 or 24V input) switched "
                               "low-side by MOSFET Q1 from IO32: PWM only, no 0-10V (MKS DLC32 schematic, MOSFET)"),
                  MKS_J7),
        BoardPort("spindle_ttl", (76.28 * mm, 64.89 * mm), "+z", "JST_XH_HEADER",
                  Power.signal("out", form="pwm", volts=5 * V,
                               source="J18 pin 3: IO32's PWM shifted to 5V (MKS DLC32 schematic, MOSFET)"),
                  MKS_HEADER),
        BoardPort("x_step", (16.14 * mm, 39.51 * mm), "+z", None,
                  Power.signal("out", form="logic", volts=5 * V, source=step), MKS_PIN),
        BoardPort("y_step", (32.24 * mm, 39.51 * mm), "+z", None,
                  Power.signal("out", form="logic", volts=5 * V, source=step), MKS_PIN),
        BoardPort("z_step", (48.33 * mm, 39.51 * mm), "+z", None,
                  Power.signal("out", form="logic", volts=5 * V, source=step), MKS_PIN),
    ))


MKS_DLC32 = BoardSpec("mks_dlc32", *_s((90, 70), MKS), sourced(1.6 * mm, PCB), sourced(3.2 * mm, BOARD_HOLE),
                      sourced(20 * mm, MKS_HEIGHT), holes=_holes(((4, 4), (86, 4), (4, 66), (86, 66)), MKS_HOLES),
                      own_words=("mks", "dlc32", "grbl"), screw=M3, ports=_mks_ports(),
                      fluidnc=BoardFirmware(
                          i2so=(("bck_pin", "gpio.16"), ("data_pin", "gpio.21"), ("ws_pin", "gpio.17")),
                          source=FLUIDNC_DLC32, pulled_up=("x_limit", "y_limit", "z_limit", "probe"),
                          pull_source=MKS_SCH))
BOARDS = {b.name: b for b in (ARDUINO_UNO, EIBOTBOARD, SKR_MINI_E3_V3, MKS_DLC32)}


def board(name: str) -> BoardSpec:
    key = name.strip().lower() if isinstance(name, str) else None
    if key not in BOARDS:
        _refuse("Board", name, ", ".join(BOARDS), "Board(spec=BoardSpec(...)) from your board's drawing")
    return BOARDS[key]


# --- NEMA 17 torque ---------------------------------------------------------------------------------------------------

_RPMS = (0, 300, 600, 900, 1200, 1800)


@dataclass(frozen=True)
class MotorTorque:
    """A stepper's torque data: `holding` torque, `rotor` inertia, its winding (`current` A, `resistance` ohm,
    `inductance` mH: plain numbers), and `pullout`, ((rpm, fraction of holding), ...) at 24V and about 2A; `source`
    the curve's. R1: `curves`, ((volts, ((rpm, fraction), ...)), ...) a NEMA 23's pull-out by supply (Novanta's, read
    by eye to about ±10%; a model with no curve of its own takes its closest electrical twin's, `twin`), past the
    last speed falling as 1/speed (Gecko) to twice it."""

    holding: Quantity
    rotor: Quantity
    current: float | None
    resistance: float | None
    inductance: float | None
    pullout: tuple | None
    source: Source | None = None
    curves: tuple = ()  # R1: ((volts, ((rpm, fraction), ...)), ...), lowest supply first
    twin: str = ""  # R1: the model whose curves these are, when not its own
    current_source: Source | None = None  # W3 fix 5: the winding current's Source (the row's), where not the curve's

    def pullout_at(self, rpm_value: float) -> float | None:
        """The fraction of holding torque at `rpm_value`, linear between the table's speeds; None past its last."""
        return None if self.pullout is None else _pullout_at(self.pullout, rpm_value)

    def supplies(self) -> tuple:
        """The supplies (V) it has a curve for (R1: NEMA 23's 24, 45, 75; a NEMA 17's MOONS 24)."""
        return tuple(v for v, _ in self.curves) if self.curves else ((24.0,) if self.pullout else ())

    def at_supply(self, rpm_value: float, supply: float | None) -> tuple[float | None, float | None, bool]:
        """`(fraction, the curve's volts, past its last speed)` at `rpm_value` on a `supply` (V): the curve of the
        highest supply at or under it (torque rises with voltage: the conservative one); None when the motor has no
        curve at or under it (or it needs a supply and none is given), or past twice the curve's last speed."""
        _rpm_ok(rpm_value)
        if not self.curves:
            if self.pullout is None or (supply is not None and supply < 24.0 - 1e-9):
                return None, None, False
            return self.pullout_at(rpm_value), 24.0, False
        if supply is None:
            return None, None, False
        under = [(v, pts) for v, pts in self.curves if v <= supply + 1e-9]
        if not under:
            return None, None, False
        volts, points = under[-1]
        last = points[-1][0]
        if rpm_value <= last + 1e-9:
            return _pullout_at(points, rpm_value), volts, False
        if rpm_value > ROLL_OFF.value * last + 1e-9:
            return None, volts, True
        return points[-1][1] * last / rpm_value, volts, True

    def available(self, speed: Quantity) -> Quantity | None:
        """The pull-out torque at `speed` (an angular speed), or None past the table."""
        fraction = self.pullout_at(require(speed, "angular speed", "pull-out speed").to(rpm))
        return None if fraction is None else self.holding * fraction


def _rpm_ok(rpm_value: float) -> None:
    """Refuse a speed that is no motor speed (R1 batch 10 B3): a negative rpm read the 0rpm fraction, a NaN the last."""
    if not (isinstance(rpm_value, (int, float)) and math.isfinite(rpm_value) and rpm_value >= 0):
        from aicad.core.graph import ModelError

        raise ModelError(f"a motor's pull-out is read at a finite speed of 0rpm or more, got {value_text(rpm_value)}rpm"
                         f": give drives a speed of 0 or more (speed=200*mm/s)", code="bad-check-args",
                         source=caller_source())


def _pullout_at(points, rpm_value: float) -> float | None:
    """The fraction at `rpm_value` on ((rpm, fraction), ...), linear between them; None past the last. A negative
    or non-finite `rpm_value` is refused (`bad-check-args`)."""
    _rpm_ok(rpm_value)
    if rpm_value > points[-1][0] + 1e-9:
        return None
    for (r0, f0), (r1, f1) in zip(points, points[1:]):
        if rpm_value <= r1 + 1e-9:
            return f0 + (f1 - f0) * (max(rpm_value, r0) - r0) / (r1 - r0)
    return points[-1][1]


def _motor(length, holding, spread, current, ohm, mh, rotor, rotor_spread, fractions) -> MotorTorque:
    return MotorTorque(sourced(holding * N * m, MOONS, tolerance=(spread[0] * N * m, spread[1] * N * m)),
                       sourced(rotor * g * CM2, MOONS, tolerance=(rotor_spread[0] * g * CM2,
                                                                  rotor_spread[1] * g * CM2)),
                       current, ohm, mh, tuple(zip(_RPMS, fractions)), MOONS, current_source=MOONS)


MOTOR_TORQUE = {
    (17, 34): _motor(34, 0.32, (0.26, 0.34), 1.5, 1.7, 2.9, 38, (35, 38), (0.73, 0.70, 0.59, 0.45, 0.34, 0.24)),
    (17, 40): _motor(40, 0.48, (0.35, 0.50), 2.0, 1.04, 2.2, 57, (54, 57), (0.71, 0.69, 0.56, 0.42, 0.31, 0.22)),
    (17, 48): _motor(48, 0.63, (0.49, 0.67), 2.0, 1.3, 2.9, 82, (68, 82), (0.75, 0.68, 0.49, 0.35, 0.27, 0.18)),
}
# a motor with no curve of its own: the lowest of MOONS' three fractions at each speed (0.18 at 1800rpm)
PULLOUT_SHAPE = tuple((r, min(t.pullout[i][1] for t in MOTOR_TORQUE.values())) for i, r in enumerate(_RPMS))


def pullout_shape_at(rpm_value: float) -> float | None:
    """The fraction of holding torque a motor with no curve of its own is credited at `rpm_value` (`PULLOUT_SHAPE`,
    linear between its speeds; None past 1800rpm)."""
    return _pullout_at(PULLOUT_SHAPE, rpm_value)


def motor_torque(size: int, length: Quantity) -> MotorTorque | None:
    """NEMA `size`'s torque data at body `length`, or None (only NEMA 17 at 34, 40 and 48mm have it; a NEMA 23's
    comes with its model, `nema23_model`)."""
    return MOTOR_TORQUE.get((size, round(length.value)))


# --- NEMA 23 by model and supply (R1 spec §2) ----------------------------------------------------------------------

_NOVANTA = "https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/Nema23_motors_2022.pdf"
NOVANTA_23 = Source("Novanta IMS NEMA 23 motors (2022)", "electrical tables; p. 3 speed-torque curves at 24, 45 and "
                    "75V, read by eye at 300, 600 and 1200rpm, about ±10%", "maker", url=_NOVANTA,
                    note="the drive conditions are not stated on the sheet; the M-2222-3.0 at 24V, 300rpm is 62N·cm "
                         "(88oz-in, the R1 fact-check's adjudicated reading of a 600dpi render: the curve reaches 68 "
                         "only near 245rpm)")
GECKO = Source("Geckodrive, step motor basics", "above the corner speed, torque falls roughly as 1/speed; doubling "
               "the supply doubles the corner speed", "maker",
               url="https://www.forum.linuxcnc.org/media/kunena/attachments/28339/Step_motor_basics.pdf",
               note="R1: a curve read to 1200rpm is carried as 1/speed to twice that, then refused")
STEPPERONLINE = Source("StepperOnline 23HS22-2804S and 23HS30-2804S (resellers' and the maker's titles)",
                       "56mm, 1.2 or 1.26N·m, 2.8A, 2.5mH; 76.5mm, 1.9 or 2.0N·m, 2.8A, 4.36mH, 500g·cm² (a search "
                       "summary of its datasheet)", "typical",
                       url="https://ozrobotics.com/shop/nema-23-bipolar-1-8deg-1-26nm-and-2-8a-with-4-wires/",
                       note="the lower holding torque of the two listings is the value; omc-stepperonline.com was "
                            "blocked")
STEPPERONLINE_23HS22 = Source("StepperOnline 23HS22-2804S drawing (oyostepper.com's copy, its sister store's)",
                              "2.80A per phase, 0.90Ω ±10%, 2.50mH, 1.26N·m holding; four UL 1007 AWG 22 leads, "
                              "500 ± 10mm", "maker",
                              url="https://www.oyostepper.com/images/upload/File/23HS22-2804S.pdf",
                              note="read 2026-10-27 (fetched on theaiserver: omc-stepperonline.com refused it); its "
                                   "length and shaft were not read, so they keep STEPPERONLINE's row. Was 1.2N·m, the "
                                   "lower of two resellers' listings")
# batch 7 (audit m5): the AA's figures are the research's reading of Proax's listing (frame_motors_chains.md:189)
ORIENTAL_PKP_AA = Source("Oriental Motor PKP268D28AA (Proax's listing)", "76mm (2.99in), 2.26N·m (320oz-in), 2.8A, "
                         "1.23Ω, 4.4mH, 494g·cm² (2.70oz-in²)", "maker",
                         url="https://proax.ca/en/product/2232589/oripkp268d28aa")
ORIENTAL_PKP = Source("Oriental Motor PKP268D28M-L", "with its power-off brake 112.5mm long, 2.26N·m, 2.8A, 4.4mH, "
                      "640g·cm²", "maker",
                      url="https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/38/"
                          "PKP268D28M_2D00_L_2D00_StepperMotor.pdf")
ROTOR_23_TYPICAL = Source("a 54 to 56mm NEMA 23's rotor inertia", "260g·cm² (Novanta M-2222-3.0)", "typical",
                          url=_NOVANTA, note="assumed: the 23HS22-2804S's was not found")
TWIN = Source("a NEMA 23 with no curve of its own", "its closest electrical twin's Novanta curve, as a fraction of "
              "its holding torque", "typical", url=_NOVANTA,
              note="assumed: the 23HS22 (2.5mH) takes the M-2222-3.0's (2.6mH), the 76mm motors the M-2231-3.0's "
                   "(R1 research); scaled by holding torque, so the 23HS22 is credited 1.24x the M-2222's torque at "
                   "speed and the PKP268 1.34x the M-2231's: the optimistic end, as pull-out at speed follows the "
                   "winding and the supply more than the holding torque")
BRAKE_TYPICAL = Source("a stepper's power-off brake", "its static torque taken as the motor's holding torque",
                       "typical", note="assumed: the research read the PKP268D28M-L's length and inertia, not its "
                                       "brake's torque; give Nema(..., brake=) from your datasheet")
NEMA23_SHAPE_SOURCE = Source("a NEMA 23 with no model", "the lower of Novanta's two curves at each speed and supply, "
                             "as a fraction of holding", "typical", url=_NOVANTA,
                             note="assumed: a declared holding torque with no curve of its own")
ROLL_OFF_ASSUMED = Source("how far a pull-out curve is carried past its last reading", "as 1/speed (Gecko) to "
                          "twice its last speed, then refused", "typical", url=GECKO.url,
                          note="assumed: Gecko gives the 1/speed shape above the corner speed, not where it ends; "
                               "twice the last reading is a judgement")
ROLL_OFF = Factor(2.0, ROLL_OFF_ASSUMED)  # a curve is carried past its last speed (1/speed) to this times it
GECKO_SUPPLY = Source("Geckodrive G203V manual", "'32 * (√mH inductance) = Power Supply Voltage'", "maker",
                      url="https://logosfoundation.org/instrum_gwr/bug/datasheets/G203V_Motor_Drive.pdf",
                      note="a rule of thumb: the supply past which a winding gains little (R1 research: 23HS22 about "
                           "51V, 23HS30 and PKP268 about 67V)")
SUPPLY_PER_ROOT_MH = Factor(32.0, GECKO_SUPPLY)


def useful_supply(inductance: float | None) -> float | None:
    """The highest supply (V) a winding of `inductance` (mH) makes use of, Gecko's 32·√L; None when unknown."""
    return None if inductance is None or not inductance > 0 else SUPPLY_PER_ROOT_MH.value * math.sqrt(inductance)


def _curve(f300, f600, f1200) -> tuple:
    """A Novanta curve as fractions: flat below 300rpm (no reading under it), linear between readings."""
    return ((0, f300), (300, f300), (600, f600), (1200, f1200))


def _novanta(holding, readings) -> tuple:
    """`readings` {volts: (N·cm at 300, 600, 1200rpm)} as fractions of `holding` (N·m)."""
    return tuple((float(v), _curve(*(r / 100 / holding for r in pts))) for v, pts in sorted(readings.items()))


M2222_CURVES = _novanta(1.02, {24: (62, 28, 8), 45: (76, 57, 18), 75: (84, 77, 50)})
M2231_CURVES = _novanta(1.69, {24: (74, 29, 18), 45: (106, 53, 36), 75: (135, 106, 54)})
NEMA23_SHAPE = tuple((v, tuple((r, min(fa, fb)) for (r, fa), (_, fb) in zip(a, b)))
                     for (v, a), (_, b) in zip(M2222_CURVES, M2231_CURVES))


@dataclass(frozen=True)
class Nema23Model:
    """A NEMA 23 catalogue motor (R1): `length` its body's, `shaft`, its `torque` (holding, rotor, winding and its
    pull-out curves by supply), `brake` its power-off brake's static torque (None: none)."""

    name: str
    length: Quantity
    shaft: Quantity
    torque: MotorTorque
    brake: Quantity | None = None
    lead: str = ""  # W1: its stock lead's catalogue name (aicad.parts.cable_data), "" for none published


def _model(name, length, shaft, holding, amps, ohm, mh, rotor, src, rotor_src, curves, twin="", brake=False, lead="",
           electrical=None):
    curve_src = NOVANTA_23 if not twin else TWIN
    electrical = electrical or src  # the winding's and the holding torque's source, where it is not the body's
    torque = MotorTorque(sourced(holding * N * m, electrical), sourced(rotor * g * CM2, rotor_src), amps, ohm, mh,
                         None, curve_src, curves=curves, twin=twin, current_source=electrical)
    return Nema23Model(name, sourced(length * mm, src), sourced(shaft * mm, src), torque,
                       sourced(holding * N * m, BRAKE_TYPICAL) if brake else None, lead)


NEMA23_MODELS = {m.name: m for m in (
    _model("23HS22-2804S", 56, 6.35, 1.26, 2.8, 0.9, 2.5, 260, STEPPERONLINE, ROTOR_23_TYPICAL, M2222_CURVES,
           "M-2222-3.0", lead="LEAD_23HS22", electrical=STEPPERONLINE_23HS22),
    _model("23HS30-2804S", 76.5, 6.35, 1.9, 2.8, 1.17, 4.36, 500, STEPPERONLINE, STEPPERONLINE, M2231_CURVES,
           "M-2231-3.0", lead="LEAD_23HS22"),
    _model("PKP268D28AA", 76, 8, 2.26, 2.8, 1.23, 4.4, 494, ORIENTAL_PKP_AA, ORIENTAL_PKP_AA, M2231_CURVES,
           "M-2231-3.0"),
    _model("PKP268D28M-L", 112.5, 8, 2.26, 2.8, 1.23, 4.4, 640, ORIENTAL_PKP, ORIENTAL_PKP, M2231_CURVES,
           "M-2231-3.0", brake=True),
    _model("M-2222-3.0", 54, 6.35, 1.02, 3.0, 0.85, 2.6, 260, NOVANTA_23, NOVANTA_23, M2222_CURVES),
    _model("M-2231-3.0", 76, 6.35, 1.69, 3.0, 0.95, 3.36, 460, NOVANTA_23, NOVANTA_23, M2231_CURVES),
)}


def nema23_model(name: str) -> Nema23Model:
    found = NEMA23_MODELS.get(name.strip().upper()) if isinstance(name, str) else None
    if found is None:
        _refuse("Nema(23) model", name, "NEMA 23 models " + ", ".join(NEMA23_MODELS),
                "Nema(23, torque=1.26*N*m, inertia=260*g*cm**2) from your datasheet (it then takes the lower of "
                "Novanta's two curves: give drives(..., supply=))")
    return found


# --- sizing constants -------------------------------------------------------------------------------------------------

ETA = Factor(0.85, ORIENTAL)  # a belt or rack drive's efficiency, 0.85 to 0.95: the conservative end
SAFETY = Factor(2.0, ORIENTAL)  # S_f for an open-loop stepper (RK series)
# W3 fix batch 15 (Decision 36): a stepper's torque at a phase current under its rating, in proportion to it
CURRENT_TORQUE = Source("Jones, Stepping Motor Physics (University of Iowa)", "a stepper's torque is 'directly "
                        "proportional to the currents' in the absence of saturation", "typical",
                        url="https://homepage.cs.uiowa.edu/~jones/step/physics.html",
                        note="read by the R3 research (research_notes/Router stiffness R3/longmill_and_vwheels.md), "
                             "not re-read in W3 (the host refused this session's fetch); assumed: applied to the "
                             "holding torque and the pull-out curve alike under the rating, an approximation: past "
                             "the curve's corner a lower current loses less (the corner speed rises as V/(I·L)), so "
                             "scaling the whole curve is the conservative reading")
INERTIA_OPEN, INERTIA_CLOSED = Factor(10.0, ORIENTAL), Factor(30.0, ORIENTAL)
INERTIA_CLOSE = Factor(0.9, CLOSE)  # warn over 90% of the limit
MU_BALL_BUSHING = Factor(0.003, THK_FRICTION)  # 0.001 to 0.003: the conservative end
MU_RAIL = Factor(0.004, Source("HIWIN linear guideways (2024)", "§2.6.1: F = μ·W + S; 'In general, the friction "
                                 "coefficient is about 0.004, depending on the series'", "maker",
                                 url="https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf",
                                 note="R1: THK gives 0.002 to 0.003; HIWIN's is the conservative one"))
RAIL_SEAL_SOURCE = Source("a miniature guide block's seal resistance", "size 9 0.2N, 12 0.59N, 15 1.18N per block (BSQ "
                          "AM series, the unit inferred); HG 2.0N (THK HSR15 UU, a reseller snippet)", "typical",
                          url="https://pibsales.com/wp-content/uploads/2024/03/BBSQ_Minature-Guide-1.pdf",
                          note="assumed: no HIWIN figure; below 10% of C the seals and grease make most of the drag")
RAIL_SEAL = {"MGN9": sourced(0.2 * N, RAIL_SEAL_SOURCE), "MGN12": sourced(0.6 * N, RAIL_SEAL_SOURCE),
             "MGN15": sourced(1.2 * N, RAIL_SEAL_SOURCE), "HGR15": sourced(2.0 * N, RAIL_SEAL_SOURCE),
             "HGR20": sourced(2.0 * N, RAIL_SEAL_SOURCE)}
MU_PRINTED = Factor(0.25, PBC)
SEAL_DRAG = sourced(0.3 * N, THK_SEAL)  # per sealed linear bushing
LM8UU_DYNAMIC = sourced(265 * N, THK_388)
RACK_SPAN = sourced(1000 * mm, LMT)
E_STEEL = sourced(Quantity(200_000, "stress"), ETB)
SAG_LIMIT = sourced(0.1 * mm, SAG_JUDGEMENT)
SERVO_FRACTION = Factor(0.5, SERVO_USE)
MU_NUT = Factor(0.15, NUT_FRICTION)  # a lead screw's brass or polymer nut


def screw_efficiency(lead: float, pitch_d: float, flank_deg: float, mu: float) -> tuple[float, float]:
    """`(eta, lead angle in degrees)` of a power screw driving its load (`POWER_SCREW`): `lead` and `pitch_d` in mm,
    `flank_deg` half the thread angle (15 for a trapezoidal thread)."""
    lam = math.atan(lead / (math.pi * pitch_d))
    phi = math.atan(mu / math.cos(math.radians(flank_deg)))
    return math.tan(lam) / math.tan(lam + phi), math.degrees(lam)
PEN_MAX = sourced(45 * g, EMSL)
G = sourced(9806.65 * mm / s ** 2, STANDARD_G)

PULLEY_ITEMS = (PULLEY_20T, PULLEY_16T, PULLEY_20T_9, PULLEY_16T_9)
ITEMS = [*PULLEY_ITEMS, *IDLERS, GT2_6, GT2_9, SG90, MG90S, *HORNS.values(), *FEET.values(), *BOARDS.values()]

__all__ = [
    "ARDUINO_UNO", "BACK_IDLER_OD", "BOARDS", "BoardPort", "BUMPONS", "BeltSpec", "BoardSpec", "CLAMP_DEFAULT", "CLAMP_TEETH",
    "CLAMP_TEETH_MIN", "E_STEEL", "EIBOTBOARD", "ETA", "FACE_FLANGED", "FACE_UNFLANGED", "FEET", "FLANGE_H_MIN",
    "Factor", "FootSpec", "G", "GATES_2MR", "GT2_6", "GT2_9", "HOBBY_LOOPS", "HORNS", "HornSpec", "IDLERS",
    "IDLER_16T", "IDLER_16T_9", "IDLER_16_SMOOTH", "IDLER_20T", "IDLER_20T_9", "IDLER_20_SMOOTH", "INERTIA_CLOSE",
    "INERTIA_CLOSED", "INERTIA_OPEN", "INSTALL_SLACK", "IdlerSpec", "KEYSTONE_FEET", "LM8UU_DYNAMIC", "LONG_SPAN",
    "MESH_TEETH", "MG90S", "MIN_GROOVES", "MIN_GROOVES_PREFERRED", "MIN_WRAP", "MISALIGN", "MKS_DLC32",
    "NEMA23_MODELS", "NEMA23_SHAPE", "Nema23Model", "nema23_model", "M2222_CURVES", "M2231_CURVES", "ROLL_OFF",
    "SUPPLY_PER_ROOT_MH", "useful_supply",
    "MOTOR_TORQUE", "MU_BALL_BUSHING", "MU_NUT", "MU_PRINTED", "MU_RAIL", "RAIL_SEAL", "RAIL_SEAL_SOURCE",
    "MotorTorque", "PEN_MAX", "PULLEY_16T",
    "PULLEY_16T_9", "PULLEY_20T", "PULLEY_20T_9", "PULLEYS",
    "PULLOUT_SHAPE", "PulleySpec", "RACK_SPAN", "SAFETY", "SAG_LIMIT",
    "SEAL_DRAG", "SERVOS", "SERVO_FRACTION", "SG90", "SKR_MINI_E3_V3", "ServoSpec", "TOOTH_IDLER_OD", "VORON_HZ",
    "VORON_SPAN", "board", "cd_tolerance", "foot", "gt2_belt", "horn", "idler", "motor_torque", "pulley",
    "pullout_shape_at", "screw_efficiency", "servo",
    "stock_lengths", "teeth_factor", "CLAMP_TEETH_MIN_SOURCE", "CLAMP_TEETH_SOURCE", "HOBBY_LOOPS_SOURCE",
    "LONG_SPAN_SOURCE", "MESH_TEETH_SOURCE", "PRINTER_PULLEYS", *BUMPONS, *(f"KEYSTONE_FOOT_{n}" for n in KEYSTONE_FEET),
    "RATED_FEET", "SORBOTHANE_FEET", *SORBOTHANE_FEET, "NEWPORT_M_SA2_FT_70", "RS_PRO_1264314",
]
