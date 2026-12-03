"""The oil circuit's checks (engine spec §2, lubrication), read from the engine's model (`parts/engine.py` yields them
after the cam belt's):

- sealed and connected (`fluid.passages_ok`, the engine's every placed body): one chamber from the strainer's mouth
  through the pickup, the gerotor, the filter and the main gallery to the crank's four pin drillings and the head's
  ten cam journal feeds (model/lubrication/dims.py has the path), sealed from the air; and apart from the coolant's
  (every circuit's openings, the coolant's, the intake's, the exhaust's and the fuel's, opened with it, every valve
  shut, so the four checks share one reading of the chambers: `model/coolant.py`, `model/breathing.py`);
- the O-ring glands at the oil's pressures (`fluid.Gland.checks`): the gallery's face gland at the relief pressure,
  the pickup's at the suction's;
- the pump's flow against the bearings' demand at hot idle and at the redline: the gerotor's displacement per crank
  turn (its kinematic flow, model/lubrication/gerotor.py) at a volumetric efficiency, against the side flow of every
  pressure-fed plain bearing on the circuit (the five mains, the four big ends, the ten cam journals) at its most
  clearance, with a margin. aicad's `mech.PlainBearing` reads a film, not its flow, so the side flow is Shigley's closed
  form for a pressure-fed bearing, computed here (filed as an aicad issue)."""
import math

from aicad import N, bar, check, mm, rpm
from aicad.core.iso286 import deviations_um
from aicad.core.sources import Source
from aicad.kits import fluid, mech
from model.block.dims import LOWER, UPPER
from model.cooling.dims import SPIGOT
from model.crank.dims import OIL_HOLE
from model.dims import (
    BORE_FIT,
    CRANK_FIT,
    CYL_X,
    IDLE,
    MAIN_X,
    OIL,
    OIL_TEMP,
    PEAK_GAS_FORCE,
    REDLINE,
    valve_line,
    valves,
)
from model.head.dims import FEED_D, SADDLES
from model.lubrication.dims import STRAINER_D
from model.lubrication.gerotor import displacement
from model.lubrication.pump import GALLERY_GLAND, PICKUP_GLAND
from model.rods.assembly import SHELL as BIG_END
from model.valvetrain.dims import JOURNAL_D, JOURNAL_FIT

SEAT_PUSH = 0.05        # mm: a shut valve pushed this far up onto its seat for the passages (its SEAT_GAP is 0.02)
INLET_SEAL = 56.0       # mm: the discs that close the openings: the air filter's hose on the throttle body's mouth,
OUTLET_SEAL = 55.0      # the downpipe's flange gasket on the collector's outlet,
FUEL_SEAL = 14.0        # the fuel line's quick connector on the rail's inlet,
PROBE_D = 4.0           # and the small discs of the probes in the valves' ports (`model/head/head_casting.py`)
RELIEF = 4.5            # bar: the pump's relief valve (gauge) - the redline's feed pressure and the gallery gland's
IDLE_FEED = 1.0         # bar: the least feed pressure at hot idle (gauge): the warning switch's 0.3 to 0.5 with margin
SUCTION = 1.0           # bar: the pickup gland's pressure difference, at most (the suction is under 1 bar)
EFFICIENCY = {"idle": 0.6, "redline": 0.85}   # the gerotor's volumetric efficiency, hot (typical: 60 to 90%)
MARGIN = 1.5            # the pump's flow over the bearings' demand
SHIGLEY = Source("Shigley's Mechanical Engineering Design, 9th ed., section 12-10", "a pressure-fed journal bearing's "
                 "side flow, Qs = pi ps r c^3 (1 + 1.5 e^2) / (3 mu l'), l' the land from the feed to the end",
                 "standard", note="eq. 12-22 for a full circumferential groove: the upper bound for a half groove or a "
                 "single hole, which feed less")
GEROTOR_EFF = Source("gerotor pump makers' figures", "volumetric efficiency 60 to 90% hot, lower at low speed (the "
                     "leak through the tips and faces over a smaller swept flow)", "typical",
                     note="from memory of the makers' catalogues (Nichols, Concentric)")
ENGINE_FEED = Source("an engine's oil pressure", "about 1 bar at hot idle, a relief at 4 to 5 bar", "typical",
                     note="from memory of the makers' manuals for the 1.6 litre class")


def openings(engine) -> tuple:
    """Every opening of the engine's circuits, shared by every `passages_ok` (the oil's, the coolant's, the intake's
    and the exhaust's: one chambers reading): the strainer's mouth, the crank's four pin drillings, the head's ten cam
    journal feeds; the pump's inlet spigot and the thermostat housing's outlet; the throttle body's mouth and a probe
    in each intake valve's port; the collector's outlet and a probe in each exhaust valve's port; the fuel rail's
    inlet. `(oil, coolant, air, gas, fuel)`."""
    oil = [fluid.opening(engine.lubrication.pickup_mouth, STRAINER_D * mm, "strainer")]
    oil += [fluid.opening(getattr(engine.crank, f"pin_oil_{i + 1}"), (OIL_HOLE + 1) * mm, f"big end {i + 1}")
            for i in range(len(CYL_X))]
    oil += [fluid.opening(getattr(engine.head, f"cam_feed_{key}_{i + 1}"), (FEED_D + 1) * mm, f"{key} cam {i + 1}")
            for key in ("in", "ex") for i in range(len(SADDLES))]
    coolant = [fluid.opening(engine.cooling.inlet, (SPIGOT[1] + 4) * mm, "coolant inlet"),
               fluid.opening(engine.cooling.outlet, (SPIGOT[1] + 4) * mm, "coolant outlet")]
    air = [fluid.opening(engine.intake.air_inlet, INLET_SEAL * mm, "air inlet")]
    air += [fluid.opening(getattr(engine.head, f"intake_valve_{j + 1}"), PROBE_D * mm, f"intake valve {j + 1}")
            for j in range(len(valves()))]
    gas = [fluid.opening(engine.exhaust.outlet, OUTLET_SEAL * mm, "exhaust outlet")]
    gas += [fluid.opening(getattr(engine.head, f"exhaust_valve_{j + 1}"), PROBE_D * mm, f"exhaust valve {j + 1}")
            for j in range(len(valves()))]
    fuel = [fluid.opening(engine.intake.fuel_inlet, FUEL_SEAL * mm, "fuel inlet")]
    return tuple(oil), tuple(coolant), tuple(air), tuple(gas), tuple(fuel)


def every(engine) -> tuple:
    """All the openings, in one order (each passages check opens them all, so they share one reading)."""
    return tuple(o for group in openings(engine) for o in group)


def shut(engine) -> dict:
    """The `moved=` every passages check shares: each valve set (valve, bucket, retainer, collets) shifted up its axis
    by its lift at the pose and SEAT_PUSH more, onto its seat (the valves are drawn SEAT_GAP clear of their inserts:
    the shut valve's face on its seat is a seal the chambers must see). So the circuits are read with every valve
    shut, whatever the crank's angle."""
    out = {}
    for side, sets, cams in ((1, engine.intake_valves, engine.intake_cams),
                             (-1, engine.exhaust_valves, engine.exhaust_cams)):
        _, (uy, uz) = valve_line(side)
        for j, train in enumerate(sets):
            s = cams.travel(j) + SEAT_PUSH
            out[train] = (0 * mm, s * uy * mm, s * uz * mm)
    return out


def oil_checks(engine):
    oil, *_ = openings(engine)
    yield fluid.passages_ok(*every(engine), joined=[tuple(o.name for o in oil)],
                            apart=[("strainer", "coolant inlet")], moved=shut(engine), name="oil circuit: sealed, the strainer to every "
                            "big end and cam journal, apart from the coolant")
    yield from GALLERY_GLAND.checks(RELIEF * bar, name="oil gallery's O-ring at the relief pressure")
    yield from PICKUP_GLAND.checks(SUCTION * bar, name="pickup's O-ring at the suction")
    yield from pump_flow()


def side_flow(r: float, c: float, land: float, feed: float, mu: float, e: float) -> float:
    """Shigley's side flow (L/min) of a pressure-fed bearing: radius `r`, radial clearance `c`, land `land` (mm),
    feed `feed` (bar), viscosity `mu` (Pa s), eccentricity ratio `e`; both lands' flow."""
    q = math.pi * (feed * 1e5) * (r / 1000) * (c / 1000) ** 3 * (1 + 1.5 * e * e) / (3 * mu * land / 1000)
    return q * 60000.0


def demand(feed: float, speed: float) -> tuple:
    """The bearings' side flow (L/min) at feed pressure `feed` (bar) and crank speed `speed` (rpm): each bearing's
    most clearance (its journal's and bore's whole classes, no grade pairing: more than any selected pair has), its
    oil at the film's temperature, the film's eccentricity at its peak load (the bottom end's PlainBearing), and the
    cams' journals at e 0.6 (lightly loaded); a breakdown for the message."""
    parts = []
    for label, shells, count in (("mains", (UPPER, LOWER), len(MAIN_X)), ("big ends", BIG_END, len(CYL_X))):
        b = mech.PlainBearing(shells, journal=CRANK_FIT, housing=BORE_FIT, load=PEAK_GAS_FORCE * N, speed=speed * rpm,
                              oil=OIL, oil_temp=OIL_TEMP)
        c = b.clearance_range[1]
        e = b.film(c).e
        parts.append((label, count * side_flow(b.d / 2, c / 2, b.land, feed, b.viscosity, e), b.viscosity, c))
    mu = parts[0][2]
    # the cam journals: JOURNAL_FIT's most clearance at JOURNAL_D (e7 in H7), each saddle's width, fed at its middle
    hole_hi = deviations_um(JOURNAL_FIT[1], JOURNAL_D)[0]
    shaft_lo = deviations_um(JOURNAL_FIT[0], JOURNAL_D)[1]
    c_cam = (hole_hi - shaft_lo) / 1000.0
    cams = sum(2 * side_flow(JOURNAL_D / 2, c_cam / 2, w / 2, feed, mu, 0.6) for _, w in SADDLES)
    parts.append(("cam journals", cams, mu, c_cam))
    return sum(q for _, q, _, _ in parts), parts


def pump_flow():
    """The gerotor's delivery against the bearings' demand at hot idle (the least feed it must hold) and at the redline
    (the relief's pressure)."""
    cc = displacement() / 1000.0
    for label, speed, feed in (("idle", IDLE, IDLE_FEED), ("redline", REDLINE, RELIEF)):
        eta = EFFICIENCY[label]
        q = cc * speed * eta / 1000.0
        need, parts = demand(feed, speed)
        text = ", ".join(f"{name} {flow:.2f}" for name, flow, _, _ in parts)
        yield check(f"oil pump flow at {label}", q >= MARGIN * need,
                    measured=f"{q:.1f}L/min: the gerotor's {cc:.2f}cc a turn at {speed:g}rpm, {eta:.0%} volumetric "
                             f"({GEROTOR_EFF.title})",
                    expected=f">= {MARGIN:g} x the bearings' {need:.2f}L/min at {feed:g} bar ({text}; each at its most "
                             f"clearance, {OIL} at {OIL_TEMP:g}C: {SHIGLEY.title}; the feed {ENGINE_FEED.title})")
