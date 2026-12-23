"""The mech kit's belt drives', servos' and steppers' bought-in data (G2b spec §1; the mech kit's since open core O5):
GT2 pulleys, idlers and belt; the Gates rules a belt drive is checked by; hobby servos and their horns; NEMA 17 torque
and NEMA 23 models; and the constants the sizing checks use (friction, efficiency, safety factor, limits). Every value
is a `Sourced` value (`aicad.cards`' type), a count or a `Factor` with its `Source`: `standard` (the GT2 profile's
geometry), `maker` (Gates' Light Power & Precision manual, Misumi, TowerPro, NSK, MOONS, THK, Oriental Motor, Evil Mad
Scientist) or `typical` (NopSCADlib and MCAD, vendor listings, project docs; and every value no source gives, its note
beginning "assumed:"). A size the tables lack is `bad-part`, naming the sizes they have.

The numbers come from docs/sources/research_notes/Belts and the plotter drive/ (belt_drive_practice.md,
plotter_parts_data.md, axis_sizing_checks.md) and Gears II and threads in CAD/bevel_and_pulleys.md §2, retrieved
2026-10-10.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, Sourced, sourced
from aicad.catalog import M3, M4, Bolt
from aicad import fastener
from aicad.core.sources import Factor
from aicad.core.units import N, Hz, Quantity, deg, g, m, mm, require, rpm, s, value_text
from aicad.errors import caller_source
from aicad.parts.data import _BoughtIn, _refuse, _s, _span

CM2 = (10 * mm) ** 2  # an inertia's g·cm²


# --- sources -----------------------------------------------------------------------------------------------------------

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
GATES_2MR_SOURCE = Source("Gates 2MR belt lengths", "the LP&P 2MR length table and the PowerGrip GT2 manual p. 151",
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
                                   "falls off with speed as MOONS' do; give the datasheet's motor to the mech kit")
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
    profile: str = "GT2"  # the tooth profile it meshes with (`PITCH`): "GT2" or "HTD 8M"

    @property
    def flanged(self) -> bool:
        """Flanged both sides (an automotive sprocket runs unflanged: `flange_d` None)."""
        return self.flange_d is not None

    @property
    def pitch(self) -> Quantity:
        return PITCH[self.profile] * mm

    @property
    def length(self) -> Quantity:
        if not self.flanged:
            return self.hub_l + self.face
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
# --- #31: large GT2 pulleys, for reductions (B&B Manufacturing's hubbed, unflanged Type 6; York's metric bores) ----

_IN = 25.4
_BB6 = ("https://zoro.com/static/cms/enhanced_pdf/B&B%20Manufacturing_62xx2P06xx6A3xxfilexx20211130xx1xx8cbc2c.pdf")
BB_POWERHOUSE = Source("B&B Manufacturing POWERHOUSE timing pulleys, 2mm pitch (GT2), hub and no flanges, Type 6",
                       "the spec sheets for 6 and 9mm belts: pitch and outside diameters, bore, face width, overall "
                       "length, hub diameter; 2 x 8-32 set screws at 90deg", "maker", url=_BB6,
                       note="read 2026-12-03 (#31), the maker's sheets as Zoro hosts them (the 9mm belt's: "
                            "..._62xx2P09xx6A3xx...81e70a.pdf); the hub's length is the overall length less the face "
                            "(0.375in), derived; the same diameters as Gates' 2MR-80S-06 and York's")
BB_GRUB_Z = Source("a hubbed pulley's set screws along its hub", "at the hub's middle", "typical",
                   note="assumed: B&B's sheets place the screws on the hub without a dimension")
YORK = Source("York Industries 2mm GT2 timing pulleys, Type 6, metric bores (distributor pages)", "60T 6mm bore 2 x "
              "M3; 80T 8mm bore 2 x M4; PD, OD, hub Ø, overall length 19.1, face 9.5", "typical",
              url="https://york-ind.com/buy-online/timing-belt-pulleys/2mm-gt2-pitch-metric/timing-belt-pulley-2mm-"
                  "gt2-pitch-type-6-80-grooves-for-6mm-wide-belt-8mm-bore-aluminum.html",
              note="read 2026-12-03 (#31); its 80T PD printed 51.0 (B&B's 50.93 kept, the profile's 50.93)")
#        teeth: (hub Ø in, bore in) for 6 and 9mm belts alike
_BB = {60: (1.148, 0.250), 62: (1.148, 0.250), 68: (1.185, 0.250), 72: (1.195, 0.250), 74: (1.215, 0.250),
       80: (1.500, 0.3125), 90: (1.500, 0.3125), 100: (1.500, 0.3125), 120: (1.500, 0.375)}
_BB_FACE = {6: 0.375, 9: 0.500}  # in
_BB_HUB_L = 0.375  # in: the overall length less the face, both belts


def _grub_8_32() -> Bolt:
    return fastener.screw("#8-32 SSS")


def _large(teeth: int, belt: int, bore: float, hub_d: float, hub_l: float, face: float, grub: Bolt, src: Source,
           name: str) -> PulleySpec:
    """An unflanged, hubbed large pulley (Type 6): mm, its OD the profile's pitch line 0.254 under its PD (B&B's
    OD 0.020in under its PD at every size: NopSCADlib's pitch line)."""
    pd = _pd(teeth)
    return PulleySpec(name, teeth, sourced(belt * mm, GT2_PROFILE), sourced(bore * mm, src), pd,
                      sourced((pd.value - 2 * 0.254) * mm, src), sourced(face * mm, src), None, sourced(0 * mm, src),
                      sourced(hub_d * mm, src), sourced(hub_l * mm, src), sourced(hub_l / 2 * mm, BB_GRUB_Z), grub)


def _bb_name(teeth: int, belt: int, bore: float) -> str:
    return f"GT2_{teeth}T_{belt}_B{round(bore, 3):g}"


LARGE_PULLEYS = tuple(
    _large(t, belt, bore * _IN, hub * _IN, _BB_HUB_L * _IN, _BB_FACE[belt] * _IN, _grub_8_32(), BB_POWERHOUSE,
           _bb_name(t, belt, round(bore * _IN, 3)))
    for belt in (6, 9) for t, (hub, bore) in _BB.items()) + (
    _large(60, 6, 6.0, 29.2, 19.1 - 9.5, 9.5, M3, YORK, "GT2_60T_6_B6"),
    _large(80, 6, 8.0, 38.1, 19.1 - 9.5, 9.5, M4, YORK, "GT2_80T_6_B8"))
PULLEYS = {(p.teeth, round(p.belt.value, 6), round(p.bore.value, 3)): p
           for p in (PULLEY_20T, PULLEY_16T, PULLEY_20T_9, PULLEY_16T_9, *LARGE_PULLEYS)}


def pulley(teeth: int = 20, bore: Quantity = 5 * mm, belt: Quantity = 6 * mm) -> PulleySpec:
    """A GT2 pulley: 16 or 20 teeth with a 5mm bore (flanged, a motor's), or a large one for a reduction (#31: 60 to
    120 teeth, hubbed and unflanged, B&B's inch bores and York's 6mm (60T) and 8mm (80T)), for a 6 or 9mm belt. Any
    other: `gt2_pulley(...)`, made to the profile."""
    source = caller_source()
    b = require(belt, "length", "Pulley belt", source).value
    d = require(bore, "length", "Pulley bore", source).value
    ok = isinstance(teeth, int) and not isinstance(teeth, bool)
    same = [p for (t, w, _), p in PULLEYS.items() if ok and t == teeth and abs(w - b) < 1e-6]
    if not same:
        have = sorted({t for t, w, _ in PULLEYS if abs(w - b) < 1e-6}) or sorted({t for t, _, _ in PULLEYS})
        _refuse("Pulley", f"{teeth}T for a {b:g}mm belt", f"GT2 pulleys of {', '.join(map(str, have))} teeth for "
                "6 and 9mm belts", f"gt2_pulley({teeth}, belt={b:g}*mm, bore=...) made to the profile")
    found = next((p for p in same if abs(p.bore.value - d) < 1e-3), None)
    if found is None:
        bores = ", ".join(f"{p.bore.value:g}" for p in same)
        why = (" (no maker offers a 16T or 20T with an 8mm bore: the wall under its teeth would be 1.4mm; 8mm bores "
               "start at 24-28T)") if teeth in (16, 20) and abs(d - 8) < 1e-9 else ""
        _refuse("Pulley bore", bore, f"{bores}mm bores for {teeth}T{why}",
                f"gt2_pulley({teeth}, belt={b:g}*mm, bore={d:g}*mm), bored to suit")
    return found


PULLEY_MADE = Source("a GT2 pulley made to the profile (printed or machined)", "PD = teeth x 2 / pi; the tips the "
                     "pitch line (0.254mm) under it; flanged, its face the belt + 1mm (Misumi's), flanges 1.5mm over "
                     "the tips (Gates' nominal) and 1.5mm thick; a hub 2 x the bore (at least the bore + 10mm) by 8mm "
                     "with two set screws", "typical",
                     note="aicad's proportions for a pulley of your own: give hub_d, hub_l and flange_t from your "
                          "drawing")


def gt2_pulley(teeth: int, *, bore: Quantity, belt: Quantity = 6 * mm, flanged: bool = True,
               hub_d: Quantity | None = None, hub_l: Quantity | None = None, flange_t: Quantity | None = None,
               grub: Bolt = M3, name: str | None = None) -> PulleySpec:
    """#31: a GT2 pulley of any tooth count made to the profile, printed or machined (`PULLEY_MADE`): `teeth` (10 or
    more), its `bore`, for a 6 or 9mm `belt`; flanged both sides unless `flanged=False`; its hub `hub_d` x `hub_l`
    (default 2 x the bore, at least the bore + 10mm, by 8mm; 0 for none) with two `grub` set screws. Place it as
    `Pulley(spec=gt2_pulley(120, bore=8*mm))`; a printed one is a part of your own subclassing `mech.Pulley` with its
    process and material."""
    source = caller_source()
    if not (isinstance(teeth, int) and not isinstance(teeth, bool) and teeth >= 10):
        _refuse("gt2_pulley", teeth, "10 teeth or more", "Pulley(spec=PulleySpec(...))")
    b = require(belt, "length", "gt2_pulley belt", source).value
    if not any(abs(b - w) < 1e-9 for w in (6, 9)):
        _refuse("gt2_pulley belt", belt, "6 and 9mm GT2 belts", "Pulley(spec=PulleySpec(...))")
    d = require(bore, "length", "gt2_pulley bore", source).value
    pd = _pd(teeth)
    od = pd.value - 2 * 0.254
    hd = max(2 * d, d + 10) if hub_d is None else require(hub_d, "length", "gt2_pulley hub_d", source).value
    hl = 8.0 if hub_l is None else require(hub_l, "length", "gt2_pulley hub_l", source).value
    ft = 1.5 if flange_t is None else require(flange_t, "length", "gt2_pulley flange_t", source).value
    if not 0 < d < od - 2 * 1.0:
        _refuse("gt2_pulley bore", bore, f"a bore under the tips' Ø{od:.2f}mm less a 1mm wall", "a larger pulley")
    if hl < 0 or (hl > 0 and hd <= d):
        _refuse("gt2_pulley hub", f"Ø{hd:g} x {hl:g}mm", "a hub wider than its bore (hub_l=0*mm for none)",
                "a hub of your drawing")
    def made(v):
        return sourced(v * mm, PULLEY_MADE)
    return PulleySpec(name or f"GT2_{teeth}T_{b:g}_MADE", teeth, sourced(b * mm, GT2_PROFILE), made(d), pd,
                      made(od), made(b + 1 if flanged else b + 3), made(od + 3.0) if flanged else None,
                      made(ft if flanged else 0), made(hd), made(hl), made(hl / 2 if hl > 0 else 0), grub)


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
    profile: str = "GT2"  # the belt profile it carries (`PITCH`)

    @property
    def toothed(self) -> bool:
        return self.teeth is not None

    @property
    def flanged(self) -> bool:
        return self.flange_d is not None

    @property
    def pitch(self) -> Quantity:
        return PITCH[self.profile] * mm

    @property
    def length(self) -> Quantity:
        if not self.flanged:
            return self.face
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
                "and 20T, or a stack of F695 bearings, mech.IdlerStack([...])", "Idler(spec=IdlerSpec(...))")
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
    # the profile's own rules (the GT2's are Gates LP&P's, the module's constants; HTD 8M's `htd8m_belt`)
    profile: str = "GT2"
    min_grooves: int = 12
    min_grooves_source: Source | None = field(default=None, compare=False)
    back_idler_od: Quantity | None = None   # a flat idler on its back (None: Gates Table 9's GT2 figure)
    tooth_idler_od: Quantity | None = None  # a flat idler on its teeth
    lengths: tuple = field(default=(), compare=False)  # closed lengths sold (mm; () the GT2 lists)
    lengths_source: Source | None = field(default=None, compare=False)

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
        if self.profile != "GT2":
            return f"mech.Belt([...], closed=True, width={self.width.value:g}*mm, profile={self.profile!r})"
        return f"mech.Belt([...], width={self.width.value:g}*mm)"

    @property
    def idler_ods(self) -> tuple:
        """`(back, teeth)`: the least flat idler on its back and on its teeth (Sourced)."""
        return (self.back_idler_od or BACK_IDLER_OD, self.tooth_idler_od or TOOTH_IDLER_OD)

    @property
    def stock(self) -> tuple:
        """The closed lengths sold (mm), its own or the GT2's (`stock_lengths`)."""
        return tuple(self.lengths) or stock_lengths(self.width)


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


# --- HTD 8M: the 8mm curvilinear profile (industrial drives and automotive cam belts) -----------------------------------

PITCH = {"GT2": 2.0, "HTD 8M": 8.0}  # mm: each profile's pitch
HTD_PROFILE = Source("the HTD 8M profile", "pitch 8mm; pitch diameter = teeth x 8mm / pi; outside diameter = the pitch "
                     "diameter less twice the PLD, 0.686mm", "standard",
                     url="https://th.c.misumi-ec.com/book/THA_EconomySeries_e-catalog2025/files/basic-html/page708.html",
                     note="the PLD Misumi's H8M table's")
MISUMI_H8M = Source("Misumi Economy Series timing belts, H8M (HTD 8M)", "catalogue 2025 pp. 708-709: pitch 8, H 6, h "
                    "3.38, PLD 0.686mm; widths 20, 25, 30, 40, 50, 85mm; closed lengths 288 to 5120mm by 8mm teeth",
                    "maker", url="https://th.c.misumi-ec.com/book/THA_EconomySeries_e-catalog2025/files/basic-html/"
                                 "page708.html",
                    note="read 2026-11-22; H read as the belt's thickness and h as its tooth's height (the page's "
                         "figure is not in its text)")
SDP_HTD = Source("SDP/SI belt tensile properties", "8M PowerGrip HTD per inch of width: recommended working tension "
                 "178lb (792N), minimum ultimate strength 5400lb (24000N, 'not appropriate for use in belt drive "
                 "design'), average tensile modulus 70,000 lb/in/in", "maker",
                 url="https://fab.cba.mit.edu/classes/865.21/topics/mechanical_design/reference/BeltTensileProperties.pdf")
ELATECH_H8M = Source("Elatech HTD 8M timing belts (Tyma)", "mass 0.14kg/m at 20mm, 0.21kg/m at 30mm; z_min 18; idlers "
                     "d_min 50mm on the teeth, 120mm on the back", "typical",
                     url="https://www.tyma.eu/pdf/elatech-htd-8m-timing-belts.pdf",
                     note="a polyurethane belt's figures, read for a rubber (HNBR) automotive cam belt")
HTD_TENSION = Source("an automotive cam belt's installed span tension", "about 400N general, 200N least, on a 20 to "
                     "30mm 8mm-pitch belt", "typical",
                     note="assumed: the makers set it with a gauge or by an automatic tensioner's mark; no source read "
                          "gives a figure in newtons")
H8M_LENGTHS = (
    288, 320, 336, 344, 352, 368, 376, 384, 400, 408, 416, 424, 440, 448, 456, 472, 480, 488, 496, 512, 520, 536, 544,
    552, 560, 568, 576, 584, 592, 600, 608, 624, 632, 640, 656, 664, 672, 680, 688, 696, 712, 720, 728, 736, 744, 760,
    768, 776, 784, 792, 800, 808, 816, 824, 832, 840, 848, 856, 864, 872, 880, 888, 896, 912, 920, 928, 936, 944, 952,
    960, 968, 976, 984, 992, 1000, 1008, 1016, 1024, 1032, 1040, 1048, 1056, 1064, 1072, 1080, 1088, 1096, 1104, 1112,
    1120, 1128, 1136, 1144, 1152, 1160, 1168, 1176, 1184, 1192, 1200, 1208, 1216, 1224, 1232, 1240, 1248, 1256, 1264,
    1272, 1280, 1288, 1296, 1304, 1312, 1320, 1328, 1336, 1344, 1360, 1368, 1384, 1392, 1400, 1408, 1416, 1424, 1432,
    1440, 1448, 1456, 1464, 1480, 1512, 1520, 1528, 1536, 1552, 1560, 1576, 1584, 1600, 1608, 1624, 1640, 1648, 1656,
    1680, 1696, 1704, 1720, 1728, 1760, 1768, 1776, 1784, 1792, 1800, 1824, 1840, 1848, 1856, 1872, 1880, 1888, 1896,
    1904, 1912, 1920, 1936, 1944, 1952, 1960, 2000, 2008, 2016, 2032, 2048, 2056, 2080, 2096, 2104, 2120, 2160, 2176,
    2184, 2200, 2208, 2224, 2240, 2248, 2256, 2272, 2304, 2320, 2352, 2392, 2400)  # MISUMI_H8M, to 2400mm
H8M_WIDTHS = (20, 25, 30, 40, 50, 85)  # mm, MISUMI_H8M
H8M_PLD = 0.686  # mm: the pitch line over the belt's land (and a sprocket's tips under its pitch circle)
_PER_INCH = 1 / 25.4


def htd8m_belt(width: Quantity = 25 * mm) -> BeltSpec:
    """The HTD 8M belt `width` wide (20, 25, 30, 40, 50 or 85mm: Misumi's H8M): its section (6mm thick, 3.38mm teeth,
    the pitch line 0.686mm over the land), SDP/SI's per-inch figures scaled to its width (stiffness, working tension,
    breaking), Elatech's mass (0.007kg/m a mm of width) and least sprocket and idlers, and the closed lengths sold."""
    w = round(require(width, "length", "htd8m_belt width", caller_source()).value, 6)
    if w not in H8M_WIDTHS:
        _refuse("HTD 8M belt", width, f"{', '.join(map(str, H8M_WIDTHS))}mm belts (Misumi H8M)",
                "mech.Belt(..., width=25*mm, profile=\"HTD 8M\")")
    k = w * _PER_INCH
    working = sourced(792 * k * N, SDP_HTD)
    return BeltSpec(f"HTD8M_{w:g}", sourced(w * mm, MISUMI_H8M), sourced(8 * mm, HTD_PROFILE),
                    *_s((6.0, 3.38, H8M_PLD), MISUMI_H8M), sourced(70000 * _LB * k * N, SDP_HTD),
                    sourced(7.0 * w * g / m, ELATECH_H8M), sourced(7.0 * w * g / m, ELATECH_H8M),
                    sourced(200 * w / 25 * N, HTD_TENSION), sourced(400 * w / 25 * N, HTD_TENSION), working,
                    sourced(24000 * k * N, SDP_HTD), rated=((18, working),), profile="HTD 8M", min_grooves=18,
                    min_grooves_source=ELATECH_H8M, back_idler_od=sourced(120 * mm, ELATECH_H8M),
                    tooth_idler_od=sourced(50 * mm, ELATECH_H8M), lengths=H8M_LENGTHS, lengths_source=MISUMI_H8M)


HTD8M_25 = htd8m_belt(25 * mm)
HTD8M_20 = htd8m_belt(20 * mm)


def belt_spec(profile: str = "GT2", width: Quantity = 6 * mm) -> BeltSpec:
    """The belt of `profile` ("GT2" or "HTD 8M") `width` wide."""
    if profile == "GT2":
        return gt2_belt(width)
    if profile == "HTD 8M":
        return htd8m_belt(width)
    _refuse("belt profile", profile, "\"GT2\" and \"HTD 8M\" belts", "mech.Belt(..., profile=\"GT2\")")


def htd8m_pulley(teeth: int, *, belt: Quantity = 25 * mm, bore: Quantity = 20 * mm, face: Quantity | None = None,
                 flange_d: Quantity | None = None, hub_d: Quantity | None = None, hub_l: Quantity = 0 * mm,
                 name: str | None = None) -> PulleySpec:
    """An HTD 8M sprocket of `teeth` (18 or more, Elatech's z_min) for a `belt` wide belt: its pitch diameter
    teeth x 8 / pi and its tips the PLD twice under it (`HTD_PROFILE`), its `face` the belt + 3mm unflanged (+1mm
    with `flange_d`, Gates Table 23's allowances), a `bore`, a hub `hub_d` x `hub_l` (0: none). A sprocket's maker
    draws the rest: a part of your own subclasses `mech.Pulley` with this spec (`Pulley(spec=...)`)."""
    source = caller_source()
    if not (isinstance(teeth, int) and not isinstance(teeth, bool) and teeth >= 18):
        _refuse("HTD 8M sprocket", teeth, "18 teeth or more (Elatech's z_min)", "Pulley(spec=PulleySpec(...))")
    b = require(belt, "length", "htd8m_pulley belt", source)
    htd8m_belt(b)
    pd = teeth * 8 / math.pi
    extra = FACE_FLANGED if flange_d is not None else FACE_UNFLANGED
    face = sourced(b.value * mm + extra.value * mm, extra.source) if face is None else \
        require(face, "length", "htd8m_pulley face", source)
    fd = None if flange_d is None else require(flange_d, "length", "htd8m_pulley flange_d", source)
    bore = require(bore, "length", "htd8m_pulley bore", source)
    hub_d = (2 * bore) if hub_d is None else require(hub_d, "length", "htd8m_pulley hub_d", source)
    return PulleySpec(name or f"HTD8M_{teeth}T_{b.value:g}", teeth, sourced(b.value * mm, MISUMI_H8M), bore,
                      sourced(pd * mm, HTD_PROFILE), sourced((pd - 2 * H8M_PLD) * mm, HTD_PROFILE), face, fd,
                      2 * mm if fd is not None else 0 * mm, hub_d, require(hub_l, "length", "htd8m_pulley hub_l",
                                                                            source), 0 * mm, profile="HTD 8M")


def htd8m_idler(od: Quantity, *, belt: Quantity = 25 * mm, bore: Quantity = 10 * mm, face: Quantity | None = None,
                name: str | None = None) -> IdlerSpec:
    """A smooth roller of diameter `od` on its own bearing for an HTD 8M belt `belt` wide (unflanged: its face the
    belt + 3mm, Gates Table 23's allowance): a tensioner's or an idler's. `belt_ok`'s idlers rule holds it to
    Elatech's least diameters (50mm on the teeth, 120mm on the back)."""
    source = caller_source()
    b = require(belt, "length", "htd8m_idler belt", source)
    htd8m_belt(b)
    od = require(od, "length", "htd8m_idler od", source)
    face = sourced(b.value * mm + FACE_UNFLANGED.value * mm, FACE_UNFLANGED.source) if face is None else \
        require(face, "length", "htd8m_idler face", source)
    bore = require(bore, "length", "htd8m_idler bore", source)
    return IdlerSpec(name or f"HTD8M_IDLER_{od.value:g}_{b.value:g}", None, sourced(b.value * mm, MISUMI_H8M), bore,
                     od, face, None, 0 * mm, bores=(bore.value,), profile="HTD 8M")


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
    volts: tuple = ()  # its supply window (low, high) in volts, plain numbers; () not stated
    stall_amps: float | None = None  # its stall current in A (assumed); its lead's peak=
    run_amps: float | None = None  # its running current in A (assumed), what its lead draws
    power_source: Source | None = field(default=None, compare=False)
    hole_across: Quantity | None = None  # a standard servo's two holes in each tab, this far apart across; None: one
    screw: str = "M2"  # the tab screw (aicad.catalog's bolt name): a micro servo's M2, a standard one's M3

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
# standard-size servos (#31): DSServo's 20 to 35kg·cm class, its ratings from its sheets at 5V; DSServo's drawings
# are images and its STEP model could not be fetched, so the case's mounting is the standard case's, typical
_KGCM = 0.0980665  # N·m per kgf·cm
DS3218_SHEET = Source("DSServo DS3218 (MG)", "40 x 20 x 40.5mm, 60g; 18kg·cm and 0.16s/60deg at 5V, 21.5kg·cm and "
                      "0.14s/60deg at 6.8V; stall 1.8A at 5V, 2.6A at 6.8V; 4.8 to 6.8V; 180 or 270deg", "typical",
                      url="https://aifitlab.com/collections/dsservo-motor/products/dsservo-ds3218-mg-servo-motor",
                      note="read 2026-12-03 from a store that sells DSServo's line (its maker-ness unverified); druav.com "
                           "gives 19kg·cm at 5V, the rest alike: the 18 kept, the lower")
DS3225_SHEET = Source("DSServo DS3225 (MG) datasheet", "40 x 20 x 40.5mm, 60g; 24.5kg·cm, 0.16s/60deg and stall 2.1A at "
                      "5V; 28kg·cm, 0.14s/60deg, 2.9A at 6.8V; 4.8 to 6.8V", "maker",
                      url="https://cdn.shopify.com/s/files/1/0331/9994/7908/files/DS3225datasheet.pdf",
                      note="read 2026-12-03; a second copy of the maker's sheet (bzbuas.com/wp-content/uploads/2023/02/"
                           "DS3225.pdf) gives 21 and 24.5kg·cm, 0.15 and 0.13s, 1.9 and 2.3A: an older revision, its "
                           "24.5 at 6.8V the name's; this row reads the first, the newer, and says so")
DS3235_SHEET = Source("DSServo DS3235 datasheet", "40 x 20 x 38.5mm, 60g, 25T spline; 29kg·cm, 0.13s/60deg, stall "
                      "1.9A at 5V (32 at 6V, 35 at 7.4V); 5 to 7.4V", "maker",
                      url="https://hajim.rochester.edu/me/sites/kelley/me240/DS3235-270_datasheet.pdf",
                      note="read 2026-12-03, the maker's sheet hosted by the University of Rochester")
STANDARD_CASE = Source("a standard-size servo's case", "tabs 53.4 across, 2.5 thick, their underside 27 over the base; "
                       "4 x Ø3.2 holes 48.4 apart along and 10.2 across; the shaft 10 from its end; its boss 3.6 tall; "
                       "a 25-tooth 5.9mm spline", "typical",
                       url="https://hitecrcd.co.jp/material/spec_sheet/servo/35645.pdf",
                       note="assumed: DSServo's drawings are images only. The span 53.4, the pitch 48.4, the 10.2 "
                            "across and the 27 are numbers on Hitec's HS-645MG and HS-5645MG drawings with no labels "
                            "in their text (this reading of them is aicad's); the boss is that drawing's 37.8 less its "
                            "34.2; Ø3.2 for an M3 (Pololu's bracket for standard servos takes #4 or M3); the tab's "
                            "2.5 and the shaft's 10 a standard servo's usual, no source; the spline Feetech's FS5103B "
                            "sheet's 25T/5.9mm (DSServo's own DS3235 sheet: 25T). Measure yours: slot the holes")


def _standard(name, height, stall, speed, volts, stall_amps, sheet):
    """A standard-size servo: its sheet's height (to the spline's top), torque, speed and supply over the standard
    case."""
    c = STANDARD_CASE
    return ServoSpec(name, *_s((40, 20), sheet), sourced((height - 3.6) * mm, c), sourced(height * mm, sheet),
                     sourced(53.4 * mm, c), sourced(27 * mm, c, tolerance=(25 * mm, 28.5 * mm)),
                     *_s((2.5, 3.2, 48.4, 10, 5.9), c), sourced(stall * _KGCM * N * m, sheet),
                     sourced(speed * s, sheet), sourced(60 * g, sheet), *_s((0, 180), sheet, deg),
                     spline_teeth=25, volts=volts, stall_amps=stall_amps, power_source=sheet,
                     hole_across=sourced(10.2 * mm, c), screw="M3")


DS3218 = _standard("DS3218", 40.5, 18, 0.16, (4.8, 6.8), 1.8, DS3218_SHEET)
DS3225 = _standard("DS3225", 40.5, 24.5, 0.16, (4.8, 6.8), 2.1, DS3225_SHEET)
DS3235 = _standard("DS3235", 38.5, 29, 0.13, (5.0, 7.4), 1.9, DS3235_SHEET)
SERVOS = {"SG90": SG90, "MG90S": MG90S, "DS3218": DS3218, "DS3225": DS3225, "DS3235": DS3235}


def servo(name: str = "SG90") -> ServoSpec:
    """A hobby servo's spec by model (case ignored), as `Servo(name)` reads it: `servo("SG90")`."""
    found = SERVOS.get(name.strip().upper()) if isinstance(name, str) else None
    if found is None:
        _refuse("Servo", name, ", ".join(SERVOS), "Servo(spec=ServoSpec(...)) from your servo's drawing")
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
    """A servo horn's spec by style (single, double or cross), as `ServoHorn(style)` reads it."""
    if style not in HORNS:
        _refuse("ServoHorn style", style, "single, double, cross", "ServoHorn(spec=HornSpec(...))")
    return HORNS[style]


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
    current_source: Source | None = None  # the winding current's Source (the row's), where not the curve's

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
    """Refuse a speed that is no motor speed: a negative rpm read the 0rpm fraction, a NaN the last."""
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


MOONS_BP = Source("MOONS MS17HD series catalogue (2013)", "p. 8: MS17HDBP4200, 62.8mm (the series' 60mm class), 2A, "
                  "0.83N·m, 1.49 ohm, 3.8mH; the 62.8mm group's rotor 123g·cm²", "maker",
                  url="https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf",
                  note="read 2026-12-03 (#31); its p. 10 curves are an image no fetch could read: the motor takes "
                       "PULLOUT_SHAPE, the lowest of the three shorter motors' curves, as a fraction of its holding "
                       "torque")
NEMA_60_SPREAD = Source("a 60mm NEMA 17's holding torque across makers", "StepperOnline 17HE24-2104S 0.60N·m, "
                        "17HS24-2104S 0.76N·m (its title says 65N·cm), MOONS MS17HDBP 0.82 to 0.88N·m", "maker",
                        url="https://www.omc-stepperonline.com/e-series-nema-17-stepper-motor-1-8deg-60ncm-84-97oz-in"
                            "-2-1a-42x42x60mm-4-wires-17he24-2104s", note="read 2026-12-03 (#31)")
# #31: the 60mm (MOONS' 62.8mm) motor, its holding torque the makers' spread, its curve the shape above
MOTOR_TORQUE[(17, 60)] = MotorTorque(sourced(0.83 * N * m, MOONS_BP, tolerance=(0.60 * N * m, 0.88 * N * m)),
                                     sourced(123 * g * CM2, MOONS_BP), 2.0, 1.49, 3.8, PULLOUT_SHAPE,
                                     PULLOUT_SHAPE_SOURCE, current_source=MOONS_BP)


def pullout_shape_at(rpm_value: float) -> float | None:
    """The fraction of holding torque a motor with no curve of its own is credited at `rpm_value` (`PULLOUT_SHAPE`,
    linear between its speeds; None past 1800rpm)."""
    return _pullout_at(PULLOUT_SHAPE, rpm_value)


def motor_torque(size: int, length: Quantity) -> MotorTorque | None:
    """NEMA `size`'s torque data at body `length`, or None (only NEMA 17 at 34, 40, 48 and 60mm have it; a NEMA
    23's comes with its model, `nema23_model`)."""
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
# (audit m5): the AA's figures are the research's reading of Proax's listing (frame_motors_chains.md:189)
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
    lead: str = ""  # W1: its stock lead's catalogue name (aicad.cables.catalogue), "" for none published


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
    """A NEMA 23 stepper's model by name (case ignored), as `Nema(23, model=...)` reads it."""
    found = NEMA23_MODELS.get(name.strip().upper()) if isinstance(name, str) else None
    if found is None:
        _refuse("Nema(23) model", name, "NEMA 23 models " + ", ".join(NEMA23_MODELS),
                "Nema(23, torque=1.26*N*m, inertia=260*g*cm**2) from your datasheet (it then takes the lower of "
                "Novanta's two curves: give drives(..., supply=))")
    return found


# --- sizing constants -------------------------------------------------------------------------------------------------

ETA = Factor(0.85, ORIENTAL)  # a belt or rack drive's efficiency, 0.85 to 0.95: the conservative end
SAFETY = Factor(2.0, ORIENTAL)  # S_f for an open-loop stepper (RK series)
# (Decision 36): a stepper's torque at a phase current under its rating, in proportion to it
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

PULLEY_ITEMS = (PULLEY_20T, PULLEY_16T, PULLEY_20T_9, PULLEY_16T_9, *LARGE_PULLEYS)
ITEMS = [*PULLEY_ITEMS, *IDLERS, GT2_6, GT2_9, HTD8M_20, HTD8M_25, *SERVOS.values(), *HORNS.values()]

__all__ = [
    "DS3218", "DS3218_SHEET", "DS3225", "DS3225_SHEET", "DS3235", "DS3235_SHEET", "STANDARD_CASE",
    "BACK_IDLER_OD", "BeltSpec", "HTD8M_20", "HTD8M_25", "H8M_LENGTHS", "H8M_WIDTHS", "PITCH", "belt_spec",
    "htd8m_belt", "htd8m_idler", "htd8m_pulley", "CLAMP_DEFAULT", "CLAMP_TEETH",
    "CLAMP_TEETH_MIN", "ETA", "FACE_FLANGED", "FACE_UNFLANGED", "FLANGE_H_MIN",
    "G", "GATES_2MR", "GT2_6", "GT2_9", "HOBBY_LOOPS", "HORNS", "HornSpec", "IDLERS",
    "IDLER_16T", "IDLER_16T_9", "IDLER_16_SMOOTH", "IDLER_20T", "IDLER_20T_9", "IDLER_20_SMOOTH", "INERTIA_CLOSE",
    "INERTIA_CLOSED", "INERTIA_OPEN", "INSTALL_SLACK", "IdlerSpec", "LM8UU_DYNAMIC", "LONG_SPAN",
    "MESH_TEETH", "MG90S", "MIN_GROOVES", "MIN_GROOVES_PREFERRED", "MIN_WRAP", "MISALIGN", 
    "NEMA23_MODELS", "NEMA23_SHAPE", "Nema23Model", "nema23_model", "M2222_CURVES", "M2231_CURVES", "ROLL_OFF",
    "SUPPLY_PER_ROOT_MH", "useful_supply",
    "MOTOR_TORQUE", "MU_BALL_BUSHING", "MU_NUT", "MU_PRINTED", "MU_RAIL", "RAIL_SEAL", "RAIL_SEAL_SOURCE",
    "MotorTorque", "PEN_MAX", "PULLEY_16T",
    "PULLEY_16T_9", "PULLEY_20T", "PULLEY_20T_9", "PULLEYS", "LARGE_PULLEYS", "gt2_pulley", "PULLEY_MADE",
    "PULLOUT_SHAPE", "PulleySpec", "RACK_SPAN", "SAFETY", "SAG_LIMIT",
    "SEAL_DRAG", "SERVOS", "SERVO_FRACTION", "SG90", "ServoSpec", "TOOTH_IDLER_OD", "VORON_HZ",
    "VORON_SPAN", "cd_tolerance", "gt2_belt", "horn", "idler", "motor_torque", "pulley",
    "pullout_shape_at", "screw_efficiency", "servo",
    "stock_lengths", "teeth_factor", "CLAMP_TEETH_MIN_SOURCE", "CLAMP_TEETH_SOURCE", "HOBBY_LOOPS_SOURCE",
    "LONG_SPAN_SOURCE", "MESH_TEETH_SOURCE", "PRINTER_PULLEYS", 
    
]
