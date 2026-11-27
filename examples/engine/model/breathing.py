"""The intake's and the exhaust's checks, read from the engine's model (`parts/engine.py` yields them after the
coolant's):

- sealed and connected (`fluid.passages_ok`, the engine's every placed body, every valve shut: `model.oiling.shut`):
  the intake one chamber from the throttle body's mouth through the plenum, the runners, the gasket's windows and the
  head's ports to each of the eight intake valves (a probe in each valve's port over its seat), the exhaust one from
  each exhaust valve's port through the manifold's chambers, primaries and collector to its outlet; each apart from
  the other, the oil, the coolant and the fuel, and sealed from the air. Both open every circuit's openings, so the
  four passages checks share one reading of the chambers;
- the injectors' aim: each twin spray's line, from the injector's tip to the back of its intake valve's head, kept
  inside the head's port (its wall wetted by none of it) with a margin, and on the valve's head;
- the manifolds' joints: the intake's five M8s and the exhaust's five DIN 835 studs in the head's taps (`screw_fits`),
  each gasket's beads seated by its fasteners' clamp with a margin over the gas's push, the fasteners' stress at that
  preload under their class's proof stress, and each stud standing past its nut.

aicad has no gasket seating check for a flat (non-round) gasket (`fluid.seated` is a round seat's), so the clamp is the
bead line load's closed form here (filed in the issues list)."""
import math

from aicad import M8, N, check, m, mm, screw_fits, thread
from aicad.core.sources import Source
from aicad.kits import fluid
from model.dims import valve_line, valve_point, valves
from model.exhaust.dims import (
    FLANGE_T as EX_FLANGE_T,
)
from model.exhaust.dims import (
    GASKET_T as EX_GASKET_T,
)
from model.exhaust.dims import (
    PEAK_PULSE,
    STUD,
    STUD_END,
    STUD_TORQUE,
)
from model.exhaust.dims import (
    WINDOW as EX_WINDOW,
)
from model.head.dims import MANIFOLD_Y, PORT_BEND, PORT_D, PORT_S, RUNNER_RISE
from model.intake.dims import FLANGE_BOLT, FLANGE_TORQUE, aim, tip
from model.intake.dims import WINDOW as IN_WINDOW
from model.oiling import every, openings, shut

MIN_SPRAY = 2.0         # mm: the least clearance from a spray's line to the port's wall, inside the head
COLLAR = 11.0           # mm: an M8 hex's (AF13) mean bearing diameter on its 9mm clearance hole
PROOF_88 = 600.0        # MPa: ISO 898-1 class 8.8 proof stress (M8)
M8_STRESS_AREA = 36.6   # mm2
NUT_M = 6.8             # mm: ISO 4032 M8's height (its most)
M8_PITCH = 1.25
CLAMP_MARGIN = 1.5
BEAD_LOAD = {"intake": 20.0, "exhaust": 60.0}   # N/mm: the line load that seats a full bead
BEADS = Source("bead-sealed gaskets' seating line loads", "a full bead seats at about 20 N/mm on an elastomer-coated "
               "steel (intake) gasket, 40 to 60 N/mm on a stainless MLS (exhaust) one", "typical",
               note="from memory of the gasket makers' design guides (ElringKlinger, Victor Reinz); not fetched")
MANIFOLD_TORQUES = Source("the 1.6 litre class's manifold fastener torques", "M8 intake bolts about 20 N m, M8 "
                          "exhaust nuts about 22 N m", "typical",
                          note="from memory of the makers' manuals; a maker's figure governs")


def breathing_checks(engine):
    air, gas = openings(engine)[2:4]
    every_one, moved = every(engine), shut(engine)
    yield fluid.passages_ok(*every_one, joined=[tuple(o.name for o in air)],
                            apart=[("air inlet", "exhaust outlet"), ("air inlet", "strainer"),
                                   ("air inlet", "coolant inlet"), ("air inlet", "fuel inlet")], moved=moved,
                            name="intake: sealed, the throttle's mouth through the plenum and the runners to every "
                                 "intake valve, apart from the exhaust, the oil, the coolant and the fuel")
    yield fluid.passages_ok(*every_one, joined=[tuple(o.name for o in gas)],
                            apart=[("exhaust outlet", "strainer"), ("exhaust outlet", "coolant inlet"),
                                   ("exhaust outlet", "fuel inlet")], moved=moved,
                            name="exhaust: sealed, every exhaust valve through the manifold to the collector's "
                                 "outlet, apart from the oil, the coolant and the fuel")
    yield from injector_aim()
    yield from manifold_joints(engine)


# --- the injectors' aim ----------------------------------------------------------------------------------------------
def _port_spine(cyl: int, k: int, samples: int = 60) -> list:
    """The head's intake port k of cylinder `cyl` as points along its centreline (engine axes): up the valve's axis
    from the seat to PORT_S, round the bend (PORT_BEND) and out along the runner's rise to the face, as the head's
    casting sweeps it (`model/head/head_casting.py`)."""
    _, (uy, uz) = valve_line(1)
    a = math.radians(RUNNER_RISE)
    d = (0.0, math.cos(a), math.sin(a))
    u = (0.0, uy, uz)
    corner = valve_point(cyl, k, 1, PORT_S)
    turn = math.acos(max(-1.0, min(1.0, u[1] * d[1] + u[2] * d[2])))
    t = PORT_BEND * math.tan(turn / 2)
    p1 = tuple(c - t * w for c, w in zip(corner, u))
    p2 = tuple(c + t * w for c, w in zip(corner, d))
    pts = [tuple(s + (e - s) * i / samples for s, e in zip(valve_point(cyl, k, 1, 0.0), p1)) for i in range(samples)]
    # the bend: an arc in the y-z plane from p1 (along u) to p2 (along d)
    n = (0.0, -u[2], u[1]) if (-u[2] * d[1] + u[1] * d[2]) > 0 else (0.0, u[2], -u[1])
    c = tuple(p + PORT_BEND * w for p, w in zip(p1, n))
    a0 = math.atan2(p1[2] - c[2], p1[1] - c[1])
    a1 = math.atan2(p2[2] - c[2], p2[1] - c[1])
    if a1 - a0 > math.pi:
        a1 -= 2 * math.pi
    elif a0 - a1 > math.pi:
        a1 += 2 * math.pi
    pts += [(c[0], c[1] + PORT_BEND * math.cos(a0 + (a1 - a0) * i / samples),
             c[2] + PORT_BEND * math.sin(a0 + (a1 - a0) * i / samples)) for i in range(samples + 1)]
    reach = (MANIFOLD_Y + 5.0 - p2[1]) / d[1]
    pts += [tuple(p + reach * w * i / samples for p, w in zip(p2, d)) for i in range(1, samples + 1)]
    return pts


def spray_clearance(cyl: int, k: int, samples: int = 200) -> tuple:
    """The least clearance (mm) from spray k's line (the tip to its aim) to the port's wall, over the stretch inside
    the head (y <= the face's), and the point where it is least."""
    spine = _port_spine(cyl, k)
    r = PORT_D["intake"] / 2
    t, a = tip(cyl), aim(cyl, k)
    worst = (math.inf, None)
    for i in range(samples + 1):
        p = tuple(s + (e - s) * i / samples for s, e in zip(t, a))
        if p[1] > MANIFOLD_Y:
            continue
        gap = r - min(math.dist(p, q) for q in spine)
        if gap < worst[0]:
            worst = (gap, p)
    return worst


def injector_aim():
    worst, where = math.inf, None
    for cyl, k in valves():
        gap, p = spray_clearance(cyl, k)
        if gap < worst:
            worst, where = gap, (cyl, k, p)
    cyl, k, p = where
    yield check("injectors' sprays clear of the intake ports' walls", worst >= MIN_SPRAY,
                measured=f"{worst:.2f}mm (cylinder {cyl + 1}'s spray {k + 1}, at y {p[1]:.1f} z {p[2]:.1f})",
                expected=f">= {MIN_SPRAY:g}mm from each spray's line (the tip to the back of its valve's head) to "
                         f"the port's Ø{PORT_D['intake']:g} wall, inside the head: no fuel wets the wall")
    # each spray ends on its valve's back: the aim is on the valve's axis, under the head's rim
    t0, a0, a1 = tip(0), aim(0, 0), aim(0, 1)
    v0 = [q - p for p, q in zip(t0, a0)]
    v1 = [q - p for p, q in zip(t0, a1)]
    cos = sum(x * y for x, y in zip(v0, v1)) / (math.hypot(*v0) * math.hypot(*v1))
    angle = math.degrees(math.acos(cos))
    yield check("injectors' twin sprays' angle", 10.0 <= angle <= 30.0, measured=f"{angle:.1f}deg between the two",
                expected="10 to 30deg (a twin spray port injector's sprays for a four valve head: the class's "
                         "targeting, from memory of Bosch's EV14 spray options)")


# --- the manifolds' joints -------------------------------------------------------------------------------------------
def _slot_perimeter(w: float, h: float) -> float:
    return 2 * (w - h) + math.pi * h


def _slot_area(w: float, h: float) -> float:
    return (w - h) * h + math.pi * h * h / 4


def manifold_joints(engine):
    head = engine.head.casting
    yield screw_fits(M8, FLANGE_BOLT * mm, through=engine.intake.manifold.bolt_holes, into=head.manifold_taps_in,
                     name="intake manifold's bolts in the head")
    # a stud read as a bolt whose head is its nut: the flange and the gasket, then its metal end in the tap
    grip = EX_FLANGE_T + EX_GASKET_T
    yield screw_fits(M8, (grip + STUD_END) * mm, through=engine.exhaust.manifold.stud_holes,
                     into=head.manifold_taps_ex, name="exhaust manifold's studs in the head (each read as a bolt "
                                                      "whose head is its nut)")
    past = STUD - grip - NUT_M
    yield check("exhaust studs past their nuts", past >= M8_PITCH,
                measured=f"{past:.1f}mm (the stud's {STUD:g} past the face, less the flange and gasket's {grip:g} and "
                         f"the nut's {NUT_M:g})", expected=f">= one pitch ({M8_PITCH:g}mm): the nut's every thread full")
    spec = thread.metric("M8")
    for key, window, torque, pressure in (("intake", IN_WINDOW, FLANGE_TORQUE, 0.0),
                                          ("exhaust", EX_WINDOW, STUD_TORQUE, PEAK_PULSE)):
        preload = thread.clamp_force(spec, torque=torque * N * m, collar=COLLAR * mm).value
        clamp = 5 * preload
        bead = 4 * _slot_perimeter(*window)
        push = pressure * 0.1 * 4 * _slot_area(*window)
        need = BEAD_LOAD[key] * bead + CLAMP_MARGIN * push
        yield check(f"{key} manifold gasket's clamp", clamp >= need,
                    measured=f"{clamp / 1000:.1f}kN (5 x {preload / 1000:.2f}kN at {torque:g}N m: "
                             f"{MANIFOLD_TORQUES.title})",
                    expected=f">= {need / 1000:.1f}kN: the beads round the four windows ({bead:.0f}mm at "
                             f"{BEAD_LOAD[key]:g}N/mm, {BEADS.title}) and {CLAMP_MARGIN:g} x the gas's {pressure:g} bar "
                             f"over the windows ({push / 1000:.2f}kN)")
        stress = preload / M8_STRESS_AREA
        yield check(f"{key} manifold fasteners' stress at preload", stress <= PROOF_88, measured=f"{stress:.0f}MPa",
                    expected=f"<= {PROOF_88:g}MPa (ISO 898-1 class 8.8 proof stress)")
