"""The bottom end's checks, read from the engine's model (`parts/engine.py` yields them): the displacement and the
deck stack, the plain bearings and the end float, the fits, and the strength of the rods, the gudgeon
pins and the main caps' bolts at peak cylinder pressure."""
import math

from aicad import N, Tolerance, check, gap, m, mm, rpm, thread
from aicad.core.sources import Source
from aicad.kits import mech
from aicad.structure.data import strut_load
from model.block.dims import LOWER, UPPER
from model.dims import (
    BORE,
    BULKHEAD_W,
    COMP_H,
    CRANK_R,
    CROWN_DROP,
    CYL_X,
    DECK_Z,
    GPIN_D,
    GPIN_ID,
    MAIN_X,
    OIL,
    OIL_TEMP,
    PEAK_GAS_FORCE,
    PEAK_PRESSURE,
    REDLINE,
    ROD_LEN,
    ROD_W,
    STROKE,
    THRUST_JOURNAL_L,
)
from model.pistons.dims import BOSS_IN, PISTON_D, SKIRT_WALL
from model.rods.assembly import SHELL as BIG_END
from model.rods.dims import BEAM_ROOT, BEAM_TIP, FLANGE, WEB

LISTED_CC = 1587.0          # the engine's class: 78.5 x 82 x 4 (spec §2)
# strengths (typical; the steel maker's certificate governs)
EN10083 = Source("EN 10083-3, steels for quenching and tempering: 42CrMo4 +QT", "Rp0.2 650MPa at 40 to 100mm "
                 "ruling section, E 210GPa", "standard", note="from memory of the standard's table 7")
EN10084 = Source("EN 10084, case-hardening steels: 16MnCr5", "the core's Rp0.2 about 590MPa hardened at 30mm, the case "
                 "58 to 62 HRC", "typical", note="from memory; a pin maker's figure governs")
VDI2230 = Source("VDI 2230 Part 1 (2015), systematic calculation of high duty bolted joints",
                 "the clamp of a joint against its working load, the slip and gaping margin 1.5 on the working load",
                 "standard", note="aicad's reading: two cap bolts' preload against the peak main load times 1.5")
ROD_YIELD, ROD_E = 650.0, 210000.0
PIN_YIELD = 590.0
CAP_TORQUE = 60.0           # N m: the cap bolts' tightening torque (M10 10.9, oiled; assumed)
CAP_BOLT_PROOF = 830.0      # MPa: ISO 898-1 property class 10.9's proof stress
M10_STRESS_AREA = 58.0      # mm2 (ISO 898-1)


def bottom_end_checks(engine):
    lk = engine.cycle
    block, crank = engine.block, engine.crank
    # --- geometry: the displacement from the bores and each piston's solved travel; the deck height stack ---------
    strokes = []
    for i in range(len(CYL_X)):
        travel = [lk.travel(f"bore {i + 1}", a) for a in range(721)]
        strokes.append(max(travel) - min(travel))
    swept = sum(math.pi / 4 * BORE ** 2 * s for s in strokes) / 1000.0
    yield check("displacement", abs(swept - LISTED_CC) / LISTED_CC <= 0.005, measured=f"{swept:.1f}cc",
                expected=f"{LISTED_CC:g}cc within 0.5% (the strokes solved: "
                         f"{', '.join(f'{s:.3f}' for s in strokes)}mm)")
    yield check("stroke", all(abs(s - STROKE) < 1e-3 for s in strokes), measured=f"{max(strokes):.3f}mm",
                expected=f"{STROKE:g}mm (twice the crank's throw)")
    # cylinder 1 at TDC where the engine is built at crank 0: the pin's height solved, and the crown measured
    tdc = lk.travel("bore 1", 0)
    stack = tdc + COMP_H + CROWN_DROP
    yield check("deck height stack", abs(stack - DECK_Z) < 1e-6 and abs(tdc - (CRANK_R + ROD_LEN)) < 1e-6,
                measured=f"{tdc:.3f} + {COMP_H:g} + {CROWN_DROP:g} = {stack:.3f}mm",
                expected=f"the deck at {DECK_Z:g}mm (crank radius {CRANK_R:g} + rod {ROD_LEN:g} + compression "
                         f"height {COMP_H:g} + the crown's drop)")
    if abs(engine.crank_angle.value % 360) < 1e-9:
        for i in (0, 3):  # 1 and 4 at TDC at crank 0 (and 360)
            yield gap(engine.cylinders[i].crown, block.deck, at_least=(CROWN_DROP - 0.05) * mm,
                      at_most=(CROWN_DROP + 0.05) * mm, name=f"piston {i + 1}'s crown at TDC under the deck")
    # --- motion: the four strokes are swept with the cam drives timed to the crank, one sweep (model/top_end.py) ---
    yield mech.fits_ok(engine)  # the floating pins in the rods' small ends (h5 in F7)
    # --- bearings ----------------------------------------------------------------------------------------------
    # each journal's and bore's class and grades read from the parts (h4 and H4 in three grades), the shells' wall
    # grade chosen for each pair of grades; the mains' crush read again hot (the grey iron saddle round a steel back)
    speed = REDLINE * rpm
    shaft = crank.crankshaft
    for i in range(len(MAIN_X)):
        yield from mech.PlainBearing(
            (UPPER, LOWER), journal=(shaft, getattr(shaft, f"main_{i + 1}")),
            housing=(block.casting, block.casting.main_bore), load=PEAK_GAS_FORCE * N, speed=speed, oil=OIL,
            oil_temp=OIL_TEMP, min_film=MIN_FILM, hot=OIL_TEMP, name=f"main {i + 1}").checks()
    for i, cylinder in enumerate(engine.cylinders):
        rod = cylinder.rod.rod
        yield from mech.PlainBearing(
            BIG_END, journal=(shaft, getattr(shaft, f"pin_{i + 1}")), housing=(rod, rod.big_end),
            load=PEAK_GAS_FORCE * N, speed=speed, oil=OIL, oil_temp=OIL_TEMP, min_film=MIN_FILM,
            name=f"big end {i + 1}").checks()  # a steel rod round a steel back: no crush lost hot
    yield from mech.EndFloat((THRUST_JOURNAL_L * mm, Tolerance(0.03 * mm, 0 * mm)),
                             [(BULKHEAD_W * mm, Tolerance(0.02 * mm, -0.02 * mm)), block.thrust_front,
                              block.thrust_rear], name="crank end float").checks()
    # --- strength at peak cylinder pressure -------------------------------------------------------------------
    yield from rod_buckling()
    yield from gudgeon_pin()
    yield from cap_bolts()


MIN_FILM = 0.0015 * mm  # an engine bearing's least film at its peak load (Trumpler's steady-load rule asks 0.007mm;
# engine shells run to 1 to 2um at peak firing, from memory of the makers' guides: MAHLE, King)


def rod_buckling():
    """The rod's I-beam at its middle as a strut pinned at the gudgeon pin and the big end, its weaker axis (out of
    the crank's plane, where it is free to bow between the pin's float and the big end's), Johnson's parabola below
    the transition (`aicad.structure.data.strut_load`), at the peak gas force."""
    w = BEAM_ROOT + BEAM_TIP          # the beam's width across x at its middle (both halves)
    pocket_w = w - 2 * FLANGE
    pocket_d = (ROD_W - WEB) / 2
    area = w * ROD_W - 2 * pocket_w * pocket_d
    i_in = (ROD_W * w ** 3 - 2 * pocket_d * pocket_w ** 3) / 12          # bending in the crank's plane
    arm = WEB / 2 + pocket_d / 2
    i_out = w * ROD_W ** 3 / 12 - 2 * (pocket_w * pocket_d ** 3 / 12 + pocket_w * pocket_d * arm ** 2)
    i_min = min(i_in, i_out)
    p = strut_load(ROD_E, i_min, area, ROD_LEN, 1.0, ROD_YIELD)
    n = p / PEAK_GAS_FORCE
    yield check("rod buckling at peak pressure", n >= 3.0, measured=f"{p / 1000:.1f}kN, safety {n:.2f}",
                expected=f">= 3 x {PEAK_GAS_FORCE / 1000:.1f}kN ({PEAK_PRESSURE:g}MPa on the {BORE:g}mm bore; the "
                         f"beam {area:.0f}mm2, I {i_min:.0f}mm4, 131mm pinned, 42CrMo4 Rp0.2 650MPa: {EN10083.title})")


def gudgeon_pin():
    """The floating pin as a beam on its bosses (each boss's middle a support) under the small end's load spread over
    its width: M = F/4 (s - b/2); and its shear at the bosses' inner faces (a thick tube's peak shear, 4/3 of the
    mean, both faces), at the peak gas force."""
    f = PEAK_GAS_FORCE
    boss_out = PISTON_D / 2 - SKIRT_WALL
    s = BOSS_IN + boss_out          # the bosses' middles apart: 2 x (BOSS_IN + boss_out) / 2
    b = ROD_W
    moment = f / 4 * (s - b / 2)
    z = math.pi * (GPIN_D ** 4 - GPIN_ID ** 4) / (32 * GPIN_D)
    sigma = moment / z
    allow = 0.75 * PIN_YIELD
    yield check("gudgeon pin bending at peak pressure", sigma <= allow, measured=f"{sigma:.0f}MPa",
                expected=f"<= {allow:.0f}MPa (0.75 x the 16MnCr5 core's Rp0.2 {PIN_YIELD:g}MPa, {EN10084.title}; "
                         f"the bosses {s:.1f}mm apart, the small end {b:g}mm wide, M {moment / 1000:.0f}N m)")
    area = math.pi / 4 * (GPIN_D ** 2 - GPIN_ID ** 2)
    tau = 4 / 3 * f / (2 * area)
    allow_t = 0.577 * PIN_YIELD / 1.5
    yield check("gudgeon pin shear at peak pressure", tau <= allow_t, measured=f"{tau:.0f}MPa",
                expected=f"<= {allow_t:.0f}MPa (von Mises' shear yield / 1.5)")


def cap_bolts():
    """Each main cap's two M10 10.9 bolts at their tightening torque (`thread.clamp_force`, the head's bearing face
    13.5mm mean at the thread's friction) against the peak main load (the whole rod load on one main, conservative)
    with VDI 2230's margin; and each bolt's stress at that preload within the class's proof stress."""
    spec = thread.metric("M10")
    preload = thread.clamp_force(spec, torque=CAP_TORQUE * N * m, collar=13.5 * mm)
    f = preload.value if hasattr(preload, "value") else float(preload)
    clamp = 2 * f
    need = 1.5 * PEAK_GAS_FORCE
    yield check("main cap bolts' clamp against the peak main load", clamp >= need,
                measured=f"{clamp / 1000:.1f}kN (2 x {f / 1000:.1f}kN at {CAP_TORQUE:g}N m)",
                expected=f">= {need / 1000:.1f}kN (1.5 x {PEAK_GAS_FORCE / 1000:.1f}kN, {VDI2230.title})")
    stress = f / M10_STRESS_AREA
    yield check("main cap bolt stress at preload", stress <= CAP_BOLT_PROOF, measured=f"{stress:.0f}MPa",
                expected=f"<= {CAP_BOLT_PROOF:g}MPa (ISO 898-1 class 10.9 proof stress)")
