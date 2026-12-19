"""The top end's checks, read from the engine's model (`parts/engine.py` yields them after the bottom end's): the
compression ratio, each valve's clearance to its piston and to its neighbour across the chamber over the whole
four-stroke cycle, the cam drives at the redline, the head bolts' clamp against the firing pressure, and the cycle
swept with both cam drives and all else tied to the crank as one motion (`turns(cycle)`; `--skip turns` leaves it
out).

The valves' motion is the model's: each piston's crown from the cycle's solved travel (`lk.travel`), each valve's
lift from its cam drive (`cams.travel`, the lobe's lift less the lash, at the cam's turn its tie gives the crank's:
`cams.tie.value(c)`), at every crank angle sampled. The shapes they
are measured on are the dims the parts are built from: the valve's face (a flat disc in the roof's plane when shut,
`model/valvetrain/valve.py`) and the flat crown (`model/pistons`). aicad has no solid's volume inside checks() (#45),
so the chamber's volume is the pent roof's closed form, the one `ChamberSpace` is built to: `tests/examples/test_engine.py`
measures that solid (`aicad measure "volume(...)"`) against it."""
import math

from aicad import M10, N, check, m, mm, rpm, screw_fits, thread
from aicad.core.sources import Source
from aicad.kits import mech
from model.dims import (
    BORE,
    CHAMBER_R,
    COMP_H,
    COMPRESSION_RATIO,
    CYL_X,
    DECK_Z,
    EXHAUST_HEAD_D,
    GASKET_BORE,
    GASKET_T,
    INTAKE_HEAD_D,
    OIL,
    OIL_TEMP,
    PEAK_PRESSURE,
    REDLINE,
    ROOF_H,
    VALVE_ANGLE,
    valve_line,
    valve_x,
    valves,
)
from model.head.dims import HEAD_BOLT, SADDLES
from model.valvetrain.dims import (
    CAM_CLEARANCE,
    EXHAUST_CURVE,
    INTAKE_CURVE,
    JOURNAL_D,
    SPRING,
    SPRING_INSTALLED,
)
from model.valvetrain.valve import SEAT_GAP

CR_TOL = 0.2
MIN_PISTON = 1.0        # mm: the least valve-to-piston clearance asked (a 1mm margin over the cold lash's growth)
MIN_VALVE = 1.0         # mm: the least intake-to-exhaust clearance across the chamber, in the overlap
NEAR_TDC = 30.0         # crank deg either side of each TDC sampled every 2deg; elsewhere every 10deg
HEAD_TORQUE = 70.0      # N m: the head bolts' final torque (M10 10.9, oiled; assumed, the maker's angle step not drawn)
HEAD_COLLAR = 15.5      # mm: the hex head's mean bearing diameter (16 across flats on a 10.5 clearance hole)
BOLT_PROOF = 830.0      # MPa: ISO 898-1 class 10.9
M10_STRESS_AREA = 58.0  # mm2
CLAMP_MARGIN = 1.5
GASKET_SOURCE = Source("VDI 2230 Part 1 (2015)", "the clamp of a joint against its working load, margin 1.5 against "
                       "gaping", "standard", note="aicad's reading: a cylinder's fire ring held by the bolts it "
                       "shares, against the peak pressure over the fire ring's bore")


def sampled() -> list:
    """The crank angles sampled over the cycle (0 to 720): every 2deg within NEAR_TDC of each TDC (0, 180, ... 720
    for some cylinder), every 10deg elsewhere."""
    out = set(range(0, 720, 10))
    for tdc in range(0, 721, 180):
        out.update(a % 720 for a in range(int(tdc - NEAR_TDC), int(tdc + NEAR_TDC) + 1, 2))
    return sorted(out)


def _disc(side: int, cyl: int, k: int, lift: float) -> tuple:
    """A valve's face as a disc `(centre, normal, radius)` (engine axes, mm), at `lift` off its seat."""
    (y0, z0), (uy, uz) = valve_line(side)
    d = INTAKE_HEAD_D if side > 0 else EXHAUST_HEAD_D
    return (valve_x(cyl, k), y0 - lift * uy, z0 - lift * uz), (0.0, uy, uz), d / 2 - SEAT_GAP


def _lowest(disc) -> float:
    """The disc's lowest z."""
    (_, _, z), (_, ny, _), r = disc
    return z - r * abs(ny)  # the unit normal (0, ny, nz): the rim dips r·|ny| below the centre


def _point_disc(p, disc) -> float:
    """The distance from point p to a disc."""
    c, n, r = disc
    v = [a - b for a, b in zip(p, c)]
    h = sum(a * b for a, b in zip(v, n))
    rho = math.sqrt(max(sum(a * a for a in v) - h * h, 0.0))
    return math.hypot(h, max(rho - r, 0.0))


def _rim(disc, samples: int = 180) -> list:
    c, n, r = disc
    e1 = (1.0, 0.0, 0.0)  # both discs' normals lie in the y-z plane: x and n x x span each disc
    e2 = (n[1] * e1[2] - n[2] * e1[1], n[2] * e1[0] - n[0] * e1[2], n[0] * e1[1] - n[1] * e1[0])
    return [tuple(c[i] + r * (math.cos(t) * e1[i] + math.sin(t) * e2[i]) for i in range(3))
            for t in (2 * math.pi * j / samples for j in range(samples))]


def _disc_gap(a, b) -> float:
    """The least distance between two discs that don't cross (one's rim to the other, either way)."""
    return min(min(_point_disc(p, b) for p in _rim(a)), min(_point_disc(p, a) for p in _rim(b)))


def top_end_checks(engine):
    lk = engine.cycle
    drives = {1: engine.intake_cams, -1: engine.exhaust_cams}
    yield from compression_ratio(lk)
    yield from valve_clearances(lk, drives)
    speed = REDLINE * rpm
    for cams in drives.values():
        yield from cams.checks(speed)
    yield from head_bolts(engine)
    yield from cam_journals(engine)
    # the four strokes and both cam drives swept as one motion of the crank over 720deg, with all that is tied to it
    # (the gerotor's outer rotor, the water pump, the cam pulleys on their shafts), every pair of their parts kept
    # apart: the rods, pistons and counterweights, each valve train against the pistons, the head and the other
    # drive's valves (each cam at its own timing, none left where it is built); the belt riding its wheels and each
    # valve spring re-solved between the head and its lifted retainer, swept against all but what they sit on
    yield mech.turns_ok(engine, [lk, engine.intake_cams, engine.exhaust_cams])


def cam_journals(engine):
    """Each camshaft journal (e7) in its bare line-bored bore in the aluminium head (H7, no shells: the A356 casting is
    the bearing), at the springs' load: the two valves of one cylinder held at full lift on the lobes either side of
    a saddle (the most a journal carries; the pulley's belt pull at the front one is left out), at the cam's half of
    the redline."""
    lift = max(INTAKE_CURVE.lift_max.value, EXHAUST_CURVE.lift_max.value)
    load = 2 * SPRING.force((SPRING_INSTALLED - lift) * mm).value
    for side, shaft in ((1, engine.intake_cam), (-1, engine.exhaust_cam)):
        key = "in" if side > 0 else "ex"
        for i, (_, w) in enumerate(SADDLES):
            yield from mech.PlainBearing(
                None, d=JOURNAL_D * mm, width=w * mm, journal=(shaft, getattr(shaft, f"journal_{i}")),
                housing=(engine.head.casting, getattr(engine.head.casting, f"cam_bore_{key}_{i + 1}")),
                load=load * N, speed=REDLINE / 2 * rpm, oil=OIL, oil_temp=OIL_TEMP, clearance=CAM_CLEARANCE,
                name=f"{'intake' if side > 0 else 'exhaust'} cam journal {i + 1}").checks()


def compression_ratio(lk):
    """(swept + clearance) / clearance, the swept volume from cylinder 1's solved stroke, the clearance the pent roof
    over the gasket's bore, the gasket's compressed bore and the crown's drop under the deck at TDC."""
    travel = [lk.travel("bore 1", a) for a in range(360)]
    stroke = max(travel) - min(travel)
    swept = math.pi / 4 * BORE ** 2 * stroke / 1000.0
    roof = ROOF_H * CHAMBER_R ** 2 * (math.pi - 4.0 / 3.0) / 1000.0
    gasket = math.pi / 4 * GASKET_BORE ** 2 * GASKET_T / 1000.0
    tdc = max(travel) + COMP_H
    deck = math.pi / 4 * BORE ** 2 * (DECK_Z - tdc) / 1000.0
    clearance = roof + gasket + deck
    cr = (swept + clearance) / clearance
    yield check("compression ratio", abs(cr - COMPRESSION_RATIO) <= CR_TOL,
                expected=f"{COMPRESSION_RATIO:g}:1 within {CR_TOL:g} (change VALVE_ANGLE, the roof's ridge, or "
                         f"CROWN_DROP in model/dims.py)",
                measured=f"{cr:.2f}:1 = ({swept:.1f} + {clearance:.2f}) / {clearance:.2f}cc: the pent roof {roof:.2f}cc "
                         f"(R {CHAMBER_R:g}, ridge {ROOF_H:.2f}mm at {VALVE_ANGLE:g}deg), the gasket's bore {gasket:.2f}cc, "
                         f"the crown {DECK_Z - tdc:.2f}mm under the deck {deck:.2f}cc (flat crown, valves flush, the "
                         f"plug's thread and the ring crevice not counted)")


def valve_clearances(lk, drives):
    """Each valve's face to its piston's crown, and each intake's to the exhaust across from it, at every sampled
    crank angle; the least of each, with the angle."""
    worst_piston = {1: (math.inf, None, None), -1: (math.inf, None, None)}
    worst_valve = (math.inf, None, None)
    order = valves()
    for c in sampled():
        crowns = [lk.travel(f"bore {i + 1}", c) + COMP_H for i in range(len(CYL_X))]
        discs = {}
        for side, cams in drives.items():
            for j, (i, k) in enumerate(order):
                t = cams.travel(j, cams.tie.value(c))
                disc = _disc(side, i, k, t)
                discs[side, j] = disc
                # the face's lowest point stands over the crown (inside its radius in plan): the gap is its height
                gap = _lowest(disc) - crowns[i]
                if gap < worst_piston[side][0]:
                    worst_piston[side] = (gap, c, f"cylinder {i + 1} valve {k + 1} at {t:.2f}mm lift")
        for j, (i, k) in enumerate(order):
            ti, te = (drives[s].travel(j, drives[s].tie.value(c)) for s in (1, -1))
            if ti > 0 and te > 0:  # the overlap: both open
                gap = _disc_gap(discs[1, j], discs[-1, j])
                if gap < worst_valve[0]:
                    worst_valve = (gap, c, f"cylinder {i + 1} pair {k + 1}, intake {ti:.2f}mm, exhaust {te:.2f}mm")
    for side, label in ((1, "intake"), (-1, "exhaust")):
        gap, c, where = worst_piston[side]
        yield check(f"{label} valve to piston", gap >= MIN_PISTON, measured=f"{gap:.2f}mm at crank {c}deg ({where})",
                    expected=f">= {MIN_PISTON:g}mm over the 720deg cycle ({len(sampled())} crank angles: every 2deg "
                             f"within {NEAR_TDC:g}deg of TDC, 10deg elsewhere)")
    gap, c, where = worst_valve
    yield check("intake to exhaust valve in the overlap", gap >= MIN_VALVE,
                measured=f"{gap:.2f}mm at crank {c}deg ({where})" if c is not None else "no overlap",
                expected=f">= {MIN_VALVE:g}mm while both are open")


def head_bolts(engine):
    """The head bolts in the block's tapped holes (screw_fits), and their clamp: an inner cylinder's fire ring is held
    by two bolts' worth (four bolts each shared with the next cylinder), against the peak pressure over the fire
    ring's bore with VDI 2230's margin; each bolt's stress at that preload within its class's proof stress."""
    yield screw_fits(M10, HEAD_BOLT * mm, through=engine.head.casting.bolt_holes,
                     into=engine.block.casting.head_taps, name="head bolts in the deck")
    preload = thread.clamp_force(thread.metric("M10"), torque=HEAD_TORQUE * N * m, collar=HEAD_COLLAR * mm).value
    clamp = 2 * preload
    lift = PEAK_PRESSURE * math.pi / 4 * GASKET_BORE ** 2
    need = CLAMP_MARGIN * lift
    yield check("head bolts' clamp on a fire ring", clamp >= need,
                measured=f"{clamp / 1000:.1f}kN (2 x {preload / 1000:.1f}kN at {HEAD_TORQUE:g}N m)",
                expected=f">= {need / 1000:.1f}kN ({CLAMP_MARGIN:g} x {PEAK_PRESSURE:g}MPa over the fire ring's "
                         f"Ø{GASKET_BORE:g}, {lift / 1000:.1f}kN; {GASKET_SOURCE.title})")
    stress = preload / M10_STRESS_AREA
    yield check("head bolt stress at preload", stress <= BOLT_PROOF, measured=f"{stress:.0f}MPa",
                expected=f"<= {BOLT_PROOF:g}MPa (ISO 898-1 class 10.9 proof stress)")
