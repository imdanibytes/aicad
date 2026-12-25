"""Fuzzing `drives` and the screw formulas (G2b spec §3, R1 spec §3): random axes, level, inclined and vertical
(the G2b belt gantry of tests/mech/test_sizing.py, the R1 SFU1204 ball-screw axis of tests/mech/test_drives.py and
the D1 Tr8x2 lead-screw stand of tests/mech/test_lead_screw.py, each stood at a random angle inside an outer
assembly), with random masses, accelerations, speeds, supplies, safety factors, friction=, force= and counter=.

The oracle is the test's own: Oriental's chain written out by hand (T = (F·r/η + m·a·r/η + J·α)·S_f, F the friction,
the weight along the slide less the counterbalance either way, the external force), the motors' pull-out read from
the catalogue figures copied here (MOONS' fractions, Novanta's N·cm by supply, 1/speed past 1200rpm to twice it), the
slide's slope from the placement's own rotation (axis="+x" turned t: the slide's +x lies along (0, cos t, sin t)),
THK's and TBI's closed forms for critical speed, DN, buckling and yield, Hiwin's efficiencies. Only the measured
masses, the screw's measured inertia and the measured span and buckling length are read from the result's inputs.

Properties: the torque equals the hand formula; it rises with mass and acceleration and does not depend on speed,
while the available torque does not rise with speed and does not fall with supply; a screw drive's four results agree
(the thrust's peak is the torque's force, the speed rule's rpm the torque's); the speed, thrust and holding rules
match their closed forms; the result is unchanged by turning the axis about the vertical or moving it, and by nesting
it; random invalid arguments are refused with an AicadError (a failed check with its code), never a built-in
exception, and a passing torque is never NaN or negative."""
import math

import pytest
from hypothesis import assume, example, given, note, settings
from hypothesis import strategies as st

from aicad import Assembly, N, build, deg, mm, s
from aicad.core.units import Quantity
from aicad.kits import mech
from aicad.kits.mech import Nema
from aicad.kits.mech import screw_data as sd
from tests.mech.test_lead_screw import Stand
from tests.mech.test_drives import Axis as BallAxis
from tests.mech.test_sizing import Axis as BeltAxis

G = 9.80665  # N/kg

# --- the catalogue figures, copied (data: the test's arithmetic on them is the oracle) ----------------------------

RPMS = (0, 300, 600, 900, 1200, 1800)
MOONS = {  # NEMA 17 body length: holding N·m, rotor g·cm², pull-out fractions at RPMS (24V)
    34: (0.32, 38, (0.73, 0.70, 0.59, 0.45, 0.34, 0.24)),
    40: (0.48, 57, (0.71, 0.69, 0.56, 0.42, 0.31, 0.22)),
    48: (0.63, 82, (0.75, 0.68, 0.49, 0.35, 0.27, 0.18)),
}
NOVANTA = {  # the curve's own motor's holding N·m, and N·cm at 300, 600, 1200rpm by supply
    "M2222": (1.02, {24: (62, 28, 8), 45: (76, 57, 18), 75: (84, 77, 50)}),
    "M2231": (1.69, {24: (74, 29, 18), 45: (106, 53, 36), 75: (135, 106, 54)}),
}
MODELS = {  # NEMA 23 model: holding N·m, rotor g·cm², its curve, its brake N·m
    "23HS22-2804S": (1.26, 260, "M2222", None),  # its drawing (2026-10-27)
    "23HS30-2804S": (1.9, 500, "M2231", None),
    "PKP268D28AA": (2.26, 494, "M2231", None),
    "PKP268D28M-L": (2.26, 640, "M2231", 2.26),
    "M-2222-3.0": (1.02, 260, "M2222", None),
    "M-2231-3.0": (1.69, 460, "M2231", None),
}
SUPPLIES = (24, 45, 75)
ETA_BELT, MU_PRINTED, SAFETY = 0.85, 0.25, 2.0
R_BELT = 20 * 2 / math.pi / 2  # a 20T GT2 pulley's pitch radius (mm)
MU_RAIL, SEAL_MGN12, BLOCKS = 0.004, 0.6, 4  # the ball axis: four MGN12H blocks
MU_BUSHING, SEAL_LM8UU, BUSHINGS = 0.003, 0.3, 2  # the lead-screw stand: two LM8UU
LEAD, DM, ROOT = 4.0, 12.25, 9.7  # SFU1204
SPEED_FACTOR = {"fixed-free": 3.4, "supported-supported": 9.7, "fixed-supported": 15.1, "fixed-fixed": 21.9}
BUCKLING_FACTOR = {"fixed-free": 1.3, "supported-supported": 5.0, "fixed-supported": 10.0, "fixed-fixed": 20.0}
BK10_AXIAL, COUPLER_RATED = 3100.0, 2.0  # N; N·m (the axis' slit coupler)


def examples(ci: int, fuzz: int | None = None) -> settings:
    """`ci` examples under the default `ci` profile; under `--hypothesis-profile=fuzz` the profile's own count, or
    `fuzz` for a property that builds an assembly per example (a belt axis about 0.15s, a ball-screw axis about 1s)."""
    hunting = settings.default.max_examples > 25
    return settings(max_examples=(fuzz or settings.default.max_examples) if hunting else ci)


def _lerp(points, x):
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (max(x, x0) - x0) / (x1 - x0)
    return points[-1][1]


def available(motor, supply, speed_rpm):
    """The pull-out torque (N·m) the motor is credited at `speed_rpm` on `supply`, or None (no curve there)."""
    kind, which = motor
    if kind == 17:
        holding, _, fractions = MOONS[which]
        if (supply is not None and supply < 24 - 1e-9) or speed_rpm > RPMS[-1] + 1e-9:
            return None
        return holding * _lerp(list(zip(RPMS, fractions)), speed_rpm)
    holding, _, curve, _ = MODELS[which]
    if supply is None or supply < 24 - 1e-9:
        return None
    volts = max(v for v in SUPPLIES if v <= supply + 1e-9)
    own, readings = NOVANTA[curve]
    f300, f600, f1200 = (x / 100 / own for x in readings[volts])
    if speed_rpm <= 1200:
        return holding * _lerp([(0, f300), (300, f300), (600, f600), (1200, f1200)], speed_rpm)
    if speed_rpm <= 2400:
        return holding * f1200 * 1200 / speed_rpm
    return None


def rotor_gmm2(motor) -> float:
    kind, which = motor
    return 100.0 * (MOONS[which][1] if kind == 17 else MODELS[which][1])


def holding_of(motor) -> float:
    kind, which = motor
    return MOONS[which][0] if kind == 17 else MODELS[which][0]


def nema(motor):
    kind, which = motor
    return Nema(17, which * mm) if kind == 17 else Nema(23, model=which)


def hand_torque(*, m_g, a, load, r, eta, sf, j_gmm2):
    """Oriental's chain (N·m): (F·r/η + m·a·r/η + J·α)·S_f, α = a/r."""
    t_nmm = (load + m_g / 1000 * a / 1000) * r / eta + j_gmm2 * 1e-6 * a / r
    return t_nmm * sf / 1000


def ball_efficiencies(lead=LEAD, dm=DM, mu=0.01):
    theta = math.atan(lead / (math.pi * dm))
    beta = math.atan(mu)
    return math.tan(theta) / math.tan(theta + beta), max(math.tan(theta - beta) / math.tan(theta), 0.0)


def near(x, y, rel=1e-6, abs_=1e-9) -> bool:
    return abs(x - y) <= max(rel * max(abs(x), abs(y)), abs_)


def inp(c, name):
    found = [i for i in c.inputs if i.name == name]
    assert found, (name, [i.name for i in c.inputs], c.message)
    v = found[0].value
    return v.value if isinstance(v, Quantity) else v


def has(c, name) -> bool:
    return any(i.name == name for i in c.inputs)


def _no_internal_error(results):
    for c in results.values():
        assert "failed to measure" not in c.message, c.message


# --- the axes, stood at an angle, several drives declarations each -------------------------------------------------


def _case_kwargs(case: dict) -> dict:
    out = {"accel": case["accel"] * mm / s ** 2, "speed": case["speed"] * mm / s}
    for key, unit in (("friction", N), ("counter", N), ("force", N)):
        if case.get(key) is not None:
            out[key] = case[key] * unit
    for key in ("safety", "supply", "closed_loop"):
        if case.get(key) is not None:
            out[key] = case[key]
    return out


class BeltCases(BeltAxis):
    """The G2b gantry (a steel block `gantry_depth` deep over a 20T pulley's belt), a drives per case."""

    cases = ()

    def checks(self):
        from aicad.kits.structure import Load

        for i, c in enumerate(self.cases):
            kwargs = _case_kwargs(c)
            if c.get("load") is not None:  # a Load on the gantry, (x, y, z) in this axis' own axes
                kwargs["force"] = Load(self.gantry.clamp_b, tuple(f * N for f in c["load"]))
            yield mech.drives_ok(self.motor, self.train(), name=f"c{i}", **kwargs)


class BallCases(BallAxis):
    """The R1 SFU1204 axis (BK10, BF10, four MGN12H, a slit coupler), a drives per case: four results each."""

    cases = ()

    def checks(self):
        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        for i, c in enumerate(self.cases):
            yield mech.drives_ok(self.motor, self.slide(), via=pair, name=f"c{i}", **_case_kwargs(c))


class LeadCases(Stand):
    """The D1 Tr8x2 stand (two LM8UU), a NEMA 17 40mm under it, a drives per case."""

    cases = ()

    def build(self):
        super().build()
        self.motor = Nema(17, 40 * mm).at(0 * mm, 0 * mm, -60 * mm)

    def checks(self):
        lead = mech.LeadScrewPair(self.screw, self.nut)
        slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm), carried=[self.nut, self.bearings],
                           rides=[self.rods])
        for i, c in enumerate(self.cases):
            yield mech.drives_ok(self.motor, slide, via=lead, name=f"c{i}", **_case_kwargs(c))


def _results(root) -> dict:
    result = build(root)
    out = {c.name: c for c in result.checks}
    _no_internal_error(out)
    return out


def _stood(inner, **placement):
    class Outer(Assembly):
        def build(self):
            self.axis = inner().at(placement.get("x", 0) * mm, placement.get("y", 0) * mm,
                                   placement.get("z", 0) * mm, axis=placement.get("axis"),
                                   turn=placement.get("turn", 0) * deg)

    return Outer()


def belt_axis(t, depth, motor, cases):
    """The belt gantry stood at `t` degrees (its slide along (0, cos t, sin t)): its results by name. Its belt's
    plane normal is +x (placed the other way it reads the same since R1 batch 10 B1:
    test_belt_axis_turned_over_reads_as_flat_pinned)."""
    inner = type("B", (BeltCases,), {"cases": tuple(cases), "gantry_depth": depth * mm,
                                     "motor_part": lambda self: nema(motor)})
    return _results(_stood(inner, axis="+x", turn=t))


def ball_axis(t, model, cases):
    inner = type("S", (BallCases,), {"cases": tuple(cases), "motor_model": model})
    return _results(_stood(inner, axis="+x", turn=t))


def lead_axis(t, cases):
    """The stand tilted `t` degrees from vertical about y (its slide along (sin t, 0, cos t))."""
    inner = type("L", (LeadCases,), {"cases": tuple(cases)})
    rad = math.radians(t)
    return _results(_stood(inner, axis=(math.sin(rad), 0.0, math.cos(rad))))


# --- strategies -------------------------------------------------------------------------------------------------

ANGLES = st.one_of(st.sampled_from([0.0, 90.0, -90.0, 30.0, -45.0]),
                   st.floats(-90, 90, allow_nan=False).filter(lambda t: t == 0 or abs(t) > 0.01))
MOTORS = st.one_of(st.sampled_from([(17, 34), (17, 40), (17, 48)]), st.sampled_from([(23, m) for m in MODELS]))
MODEL_NAMES = st.sampled_from(sorted(MODELS))
SUPPLY_V = st.one_of(st.sampled_from([12, 24, 36, 45, 48, 75, 90]), st.floats(1, 120))
SUPPLY = st.one_of(st.none(), st.sampled_from([12, 24, 36, 45, 48, 75, 90]),
                   st.floats(1, 120, allow_nan=False).filter(lambda v: all(abs(v - b) > 1e-6 for b in SUPPLIES)))


@st.composite
def cases(draw, *, speeds=st.floats(1, 2600), accels=st.floats(0, 20000), level=False, counter_max=30.0,
          force_max=200.0):
    """One drives declaration's arguments (plain numbers: mm/s², mm/s, N)."""
    case = {"accel": draw(accels), "speed": draw(speeds)}
    if draw(st.booleans()):
        case["friction"] = draw(st.floats(0, 20))
    if draw(st.booleans()):
        case["safety"] = draw(st.floats(1, 3))
    if draw(st.booleans()):
        case["force"] = draw(st.floats(-force_max, force_max))
    if not level and draw(st.booleans()):
        case["counter"] = draw(st.floats(0, counter_max))
    if draw(st.booleans()):
        case["closed_loop"] = True
    return case


def _up_belt(t):
    """The slide's rise per unit travel: axis="+x" puts the part's +x along (0, cos t, sin t)."""
    up = math.sin(math.radians(t))
    return 0.0 if abs(up) < 1e-9 else up


# --- the belt drive: the torque and its pull-out against the hand chain -----------------------------------------------


def _check_belt(c, case, *, up, motor, supply):
    level = up == 0.0
    counter = case.get("counter") or 0.0
    if level and counter > 0:  # batch 5: a counterbalance on a level slide is refused, naming it
        assert c.status == "fail" and "counterbalance acts against the weight" in c.message, c.message
        return None
    m_g = inp(c, "m")
    cos = math.sqrt(1 - up * up)
    fric = case["friction"] if case.get("friction") is not None else MU_PRINTED * m_g / 1000 * G * cos
    rise = abs(up) * m_g / 1000 * G
    load = fric + abs(rise - counter) + abs(case.get("force") or 0.0)
    a, v = case["accel"], case["speed"]
    sf = case.get("safety") or SAFETY
    need = hand_torque(m_g=m_g, a=a, load=load, r=R_BELT, eta=ETA_BELT, sf=sf, j_gmm2=rotor_gmm2(motor))
    speed_rpm = v / (2 * math.pi * R_BELT) * 60
    avail = available(motor, supply, speed_rpm)
    note(f"{c.name}: need {need}, avail {avail}, rpm {speed_rpm}, m {m_g}, load {load}: {c.message[:300]}")
    assert near(inp(c, "speed"), speed_rpm)
    if avail is None:
        assert c.status == "fail" and c.measured is None, c.message
        return need, None
    assert near(c.measured.value, need), (c.measured, need)
    assert near(c.expected.value, avail), (c.expected, avail)
    if need > avail * (1 + 1e-9):
        assert c.status == "fail" and "short" in c.message, c.message
    elif need < avail * (1 - 1e-9):
        pull = m_g / 1000 * a / 1000 + load
        if pull > 140:  # near or over the belt's rating (Gates: 173N): the belt rule may fail it
            return need, avail
        assert c.status == "pass", c.message
        ratio = m_g * R_BELT ** 2 / rotor_gmm2(motor)
        limit = 30.0 if case.get("closed_loop") else 10.0
        if abs(ratio - 0.9 * limit) > 1e-6:
            assert (c.warns == "inertia-ratio") == (ratio > 0.9 * limit), (ratio, c.warns)
    return need, avail


@given(t=ANGLES, depth=st.floats(5, 60), motor=MOTORS, supply=SUPPLY,
       drawn=st.lists(cases(), min_size=1, max_size=4))
@examples(12, 300)
@example(t=0.0, depth=30.6, motor=(17, 40), supply=None, drawn=[{"accel": 2000.0, "speed": 200.0, "friction": 1.2}])
def test_belt_torque_is_the_hand_chain(t, depth, motor, supply, drawn):
    """The torque need and the pull-out credited, against the hand chain, on a belt axis at any slope."""
    drawn = [dict(case, supply=supply) for case in drawn]
    got = belt_axis(t, depth, motor, drawn)
    up = _up_belt(t)
    for i, case in enumerate(drawn):
        _check_belt(got[f"c{i}"], case, up=up, motor=motor, supply=case.get("supply"))


@given(t=ANGLES, motor=MOTORS, depth=st.floats(5, 60), base=cases(level=True),
       accels=st.lists(st.floats(0, 20000), min_size=2, max_size=4, unique=True),
       speeds=st.lists(st.floats(1, 2600), min_size=2, max_size=4, unique=True))
@examples(8, 100)
def test_belt_torque_rises_with_acceleration_and_not_with_speed(t, motor, depth, base, accels, speeds):
    """More acceleration needs strictly more torque; more speed needs the same torque and is credited no more."""
    supply = 48 if motor[0] == 23 else None
    accels, speeds = sorted(accels), sorted(speeds)
    drawn = ([dict(base, accel=a, supply=supply) for a in accels] +
             [dict(base, speed=v, supply=supply) for v in speeds])
    got = belt_axis(t, depth, motor, drawn)
    k = len(accels)
    by_accel = [got[f"c{i}"] for i in range(k)]
    by_speed = [got[f"c{i}"] for i in range(k, len(drawn))]
    if by_accel[0].measured is not None:
        needs = [c.measured.value for c in by_accel]
        assert all(x <= y and (y > x or b - a < 1e-6) for x, y, a, b in zip(needs, needs[1:], accels, accels[1:])), \
            needs  # strictly more past float resolution
    credited = [c.expected.value if c.expected is not None else -math.inf for c in by_speed]
    assert all(x >= y - 1e-12 for x, y in zip(credited, credited[1:])), credited
    needs = [c.measured.value for c in by_speed if c.measured is not None]
    assert all(near(x, needs[0]) for x in needs), needs
    statuses = [c.status for c in by_speed]  # a slower case passes when a faster one does
    assert all(not (s1 == "fail" and s2 == "pass") for s1, s2 in zip(statuses, statuses[1:])), statuses


@given(t=ANGLES, motor=MOTORS, depths=st.lists(st.floats(5, 60), min_size=2, max_size=2, unique=True),
       base=cases(level=True, accels=st.floats(1, 20000)))
@examples(6, 150)
def test_belt_torque_rises_with_mass(t, motor, depths, base):
    """A heavier gantry (a deeper steel block) is a heavier measured mass and needs strictly more torque."""
    lo, hi = sorted(depths)
    assume(hi - lo > 0.01)
    supply = 48 if motor[0] == 23 else None
    light = belt_axis(t, lo, motor, [dict(base, supply=supply)])["c0"]
    heavy = belt_axis(t, hi, motor, [dict(base, supply=supply)])["c0"]
    assert inp(light, "m") < inp(heavy, "m")
    if light.measured is not None:
        assert light.measured.value < heavy.measured.value, (light.message, heavy.message)
        assert near(light.expected.value, heavy.expected.value)


@given(motor=st.sampled_from([(23, m) for m in MODELS]), speed=st.floats(1, 2600),
       supplies=st.lists(SUPPLY_V, min_size=2, max_size=5, unique=True))
@examples(8, 200)
def test_belt_available_torque_never_falls_with_supply(motor, speed, supplies):
    """A NEMA 23's credited pull-out is non-decreasing in its driver's supply (none under 24V)."""
    supplies = sorted(supplies)
    drawn = [{"accel": 1000.0, "speed": speed, "friction": 1.0, "supply": v} for v in supplies]
    got = belt_axis(0.0, 20.0, motor, drawn)
    credited = [got[f"c{i}"].expected.value if got[f"c{i}"].expected is not None else -math.inf
                for i in range(len(drawn))]
    assert all(x <= y + 1e-12 for x, y in zip(credited, credited[1:])), list(zip(supplies, credited))


@given(t=ANGLES.filter(lambda t: t != 0), base=cases(level=True), force=st.floats(0, 200))
@examples(5, 150)
def test_belt_force_counts_by_its_size(t, base, force):
    """force= is an external force's size along the slide: +F and -F need the same torque, more than none."""
    drawn = [dict(base, force=force), dict(base, force=-force), dict(base, force=None)]
    got = belt_axis(t, 20.0, (17, 48), drawn)
    plus, minus, none = (got[f"c{i}"] for i in range(3))
    if plus.measured is None:
        return
    assert near(plus.measured.value, minus.measured.value)
    assert plus.measured.value >= none.measured.value * (1 - 1e-12)


@given(turn=st.floats(-180, 180), x=st.floats(-500, 500), y=st.floats(-500, 500), z=st.floats(-500, 500),
       motor=MOTORS, drawn=st.lists(cases(level=True), min_size=1, max_size=3))
@examples(5, 150)
def test_belt_result_is_unchanged_by_turning_about_the_vertical_or_moving(turn, x, y, z, motor, drawn):
    """Flat-vs-placed twins: the bare axis and the axis nested, turned about +z and moved read the same."""
    drawn = [dict(case, supply=48 if motor[0] == 23 else None) for case in drawn]
    inner = type("B", (BeltCases,), {"cases": tuple(drawn), "motor_part": lambda self: nema(motor)})
    flat = _results(inner())
    placed = _results(_stood(inner, x=x, y=y, z=z, axis="+z", turn=turn))
    for name, c in flat.items():
        d = placed[name]
        assert c.status == d.status and c.warns == d.warns, (c.message, d.message)
        for a, b in ((c.measured, d.measured), (c.expected, d.expected)):
            assert (a is None) == (b is None)
            if a is not None:
                assert near(a.value, b.value, rel=1e-9), (a, b)


@pytest.mark.parametrize("turn", [3.0, 4.0, -2.0])
def test_belt_axis_turned_over_reads_as_flat_pinned(turn):
    """B1 (R1 batch 10): tests/mech/test_sizing.py's Axis placed .at(0, 0, 0, axis="-x", turn=3*deg) passes drives as
    the bare axis does (its senses were read in world axes: the path solved crossed, bad-belt)."""
    inner = type("B", (BeltCases,), {"cases": ({"accel": 2000.0, "speed": 200.0, "friction": 1.2},)})
    c = _results(_stood(inner, axis="-x", turn=turn))["c0"]
    assert c.status == "pass" and c.code is None, c.message


@given(t=ANGLES, base=cases(level=True),
       load=st.tuples(st.floats(-100, 100), st.floats(-100, 100), st.floats(-100, 100)))
@examples(5, 150)
def test_a_load_counts_its_component_along_the_slide(t, base, load):
    """force=Load(port, (x, y, z)) in the declaring axis' own axes counts |x| (its slide is +x), however the axis is
    stood: the same result as force=|x|*N."""
    base = {k: v for k, v in base.items() if k != "force"}
    drawn = [dict(base, load=load), dict(base, force=abs(load[0]))]
    got = belt_axis(t, 20.0, (17, 48), drawn)
    if not any(load):  # a Load of nothing is refused where it is made
        assert "c0" not in got and got["checks"].code == "bad-load", list(got)
        return
    a, b = got["c0"], got["c1"]
    assert a.status == b.status, (a.message, b.message)
    for x, y in ((a.measured, b.measured), (a.expected, b.expected)):
        assert (x is None) == (y is None)
        if x is not None:
            assert near(x.value, y.value, rel=1e-6, abs_=1e-9), (a.message, b.message)


# --- the ball screw: four results that agree, each against its closed form -------------------------------------------


def _check_ball(got, i, case, *, up, model):
    torque, speed, thrust, holding = (got[f"c{i}{tail}"] for tail in ("", ": speed", ": thrust", ": holding"))
    motor = (23, model)
    counter = case.get("counter") or 0.0
    if up == 0.0 and counter > 0:
        for c in (torque, speed, thrust, holding):
            assert c.status == "fail" and "counterbalance acts against the weight" in c.message, c.message
        return
    m_g = inp(torque, "m")
    cos = math.sqrt(1 - up * up)
    fric = (case["friction"] if case.get("friction") is not None else
            MU_RAIL * m_g / 1000 * G * cos + BLOCKS * SEAL_MGN12)
    weight = abs(up) * m_g / 1000 * G
    external = abs(case.get("force") or 0.0)
    load = fric + abs(weight - counter) + external
    a, v = case["accel"], case["speed"]
    sf = case.get("safety") or SAFETY
    eta1, eta2 = ball_efficiencies()
    r = LEAD / (2 * math.pi)
    j_screw = inp(torque, "J_screw") * 100  # g·cm² to g·mm²: the screw part's measured m·d²/8
    rotor = rotor_gmm2(motor)
    need = hand_torque(m_g=m_g, a=a, load=load, r=r, eta=eta1, sf=sf, j_gmm2=rotor + j_screw)
    n = v * 60 / LEAD
    avail = available(motor, case.get("supply"), n)
    note(f"c{i}: need {need} avail {avail} n {n} load {load} m {m_g}; {torque.message[:200]}")
    # the torque
    assert near(inp(torque, "η"), eta1) and near(inp(torque, "speed"), n)
    if avail is None:
        assert torque.status == "fail" and torque.measured is None, torque.message
    else:
        assert near(torque.measured.value, need) and near(torque.expected.value, avail), (torque.measured, need)
        if need > avail * (1 + 1e-9):
            assert torque.status == "fail", torque.message
        elif need < avail * (1 - 1e-9):
            assert torque.status == "pass", torque.message
            ratio = (m_g * r * r + j_screw) / rotor
            limit = 30.0 if case.get("closed_loop") else 10.0
            assert (torque.warns == "inertia-ratio") == (ratio > 0.9 * limit)
    # speed: THK eq. 7 over the measured span, TBI's DN
    span = inp(speed, "span")
    assert inp(speed, "fixity") == "fixed-supported"
    crit = SPEED_FACTOR["fixed-supported"] * ROOT / span ** 2 * 1e7
    dn = 50000 / DM
    assert near(inp(speed, "critical"), crit) and near(inp(speed, "DN"), dn) and near(speed.measured.value, n)
    assert near(speed.expected.value, min(crit, dn))
    if abs(n - min(crit, dn)) > 1e-6:
        assert (speed.status == "fail") == (n > min(crit, dn)), speed.message
    # thrust: the peak is the torque's own force; THK eq. 5 and 6
    peak = m_g / 1000 * a / 1000 + load
    assert near(inp(thrust, "peak"), peak)
    if avail is not None:  # the same force, recovered from the torque: (T/S_f - J·α)·η/r
        from_torque = (torque.measured.value * 1000 / sf - (rotor + j_screw) * 1e-6 * a / r) * eta1 / r
        assert near(from_torque, inp(thrust, "peak"), rel=1e-6, abs_=1e-6)
    length = inp(thrust, "buckling length")
    p_buckle = BUCKLING_FACTOR["fixed-supported"] * ROOT ** 4 / length ** 2 * 1e4
    p_yield = 116 * ROOT ** 2
    assert near(inp(thrust, "buckling"), p_buckle) and near(inp(thrust, "yield"), p_yield)
    cap = min(p_buckle, p_yield)
    if peak > cap * (1 + 1e-9):
        assert thrust.status == "fail" and near(thrust.expected.value, cap), thrust.message
    elif peak < cap * (1 - 1e-9):
        assert thrust.status == "pass", thrust.message
        held = holding_of(motor)
        stall = 2 * math.pi * held * 1000 * eta1 / LEAD
        assert near(inp(thrust, "stall thrust"), stall)
        assert (thrust.warns == "stall-thrust") == (stall > BK10_AXIAL or held > COUPLER_RATED), thrust.message
    # holding: the weight along it, the guides' friction, the counterbalance, the brake
    if up == 0.0:
        assert holding.status == "pass" and holding.warns is None and "level" in holding.message, holding.message
        return
    assert near(inp(holding, "weight"), weight) and near(inp(holding, "guides"), fric)
    under, over = weight - counter, counter - weight
    if abs(abs(under) - fric) < 1e-9 * max(1.0, fric):
        return  # on the band's edge: either reading is right
    assert holding.status == "pass", holding.message
    if under <= fric and over <= fric:
        assert holding.warns is None and "held when unpowered" in holding.message, holding.message
        return
    rises = not (under > fric and under >= over)
    net = over if rises else under
    t_bd = net * LEAD / 1000 * eta2 / (2 * math.pi)
    assert near(holding.measured.value, t_bd), (holding.measured, t_bd)
    brake = MODELS[model][3]
    if brake is not None and brake >= 2 * t_bd * (1 + 1e-9):
        assert holding.warns is None and "held when unpowered by" in holding.message, holding.message
    elif brake is None or brake < 2 * t_bd * (1 - 1e-9):
        assert holding.warns == "backdrives" and ("rises" if rises else "falls") in holding.message, holding.message


@given(t=ANGLES, model=MODEL_NAMES, supply=SUPPLY,
       drawn=st.lists(cases(speeds=st.floats(0, 1500), force_max=12000.0), min_size=1, max_size=4))
@examples(4, 120)
@example(t=90.0, model="23HS22-2804S", supply=48,
         drawn=[{"accel": 1000.0, "speed": 100.0}, {"accel": 1000.0, "speed": 100.0, "counter": 10.1}])
def test_ball_screw_results_are_their_closed_forms_and_agree(t, model, supply, drawn):
    """A ball-screw axis at any slope: the torque, speed, thrust and holding results each match their closed form,
    and the thrust's peak is the torque's own force."""
    drawn = [dict(case, supply=supply) for case in drawn]
    got = ball_axis(t, model, drawn)
    up = _up_belt(t)
    for i, case in enumerate(drawn):
        _check_ball(got, i, case, up=up, model=model)


@given(t=ANGLES, model=MODEL_NAMES, base=cases(level=True, speeds=st.floats(0, 1500)),
       speeds=st.lists(st.floats(0, 1500), min_size=2, max_size=4, unique=True))
@examples(3, 60)
def test_ball_screw_speed_rule_is_monotonic_in_speed(t, model, base, speeds):
    """A slower screw passes its speed rule when a faster one does; the torque and thrust do not change with speed."""
    speeds = sorted(speeds)
    drawn = [dict(base, speed=v, supply=48) for v in speeds]
    got = ball_axis(t, model, drawn)
    statuses = [got[f"c{i}: speed"].status for i in range(len(drawn))]
    assert all(not (s1 == "fail" and s2 == "pass") for s1, s2 in zip(statuses, statuses[1:])), statuses
    peaks = [inp(got[f"c{i}: thrust"], "peak") for i in range(len(drawn))]
    assert all(near(p, peaks[0]) for p in peaks), peaks


# --- the lead screw ----------------------------------------------------------------------------------------------


@given(t=st.one_of(st.sampled_from([0.0, 90.0, 45.0]), st.floats(0, 90)),
       drawn=st.lists(cases(speeds=st.floats(1, 80), accels=st.floats(0, 5000), counter_max=2.0,
                            force_max=50.0), min_size=1, max_size=4))
@examples(8, 200)
def test_lead_screw_torque_is_the_hand_chain(t, drawn):
    """The Tr8x2 stand tilted from vertical: η = tan λ / tan(λ + φ'), the bushings' friction, the screw's inertia."""
    got = lead_axis(t, drawn)
    up = math.cos(math.radians(t))
    up = 0.0 if abs(up) < 1e-9 else up
    lam = math.atan(2 / (math.pi * 7))
    eta = math.tan(lam) / math.tan(lam + math.atan(0.15 / math.cos(math.radians(15))))
    r = 2 / (2 * math.pi)
    for i, case in enumerate(drawn):
        torque, holding = got[f"c{i}"], got[f"c{i}: holding"]
        counter = case.get("counter") or 0.0
        if up == 0.0 and counter > 0:
            assert torque.status == "fail" and "counterbalance" in torque.message
            continue
        m_g = inp(torque, "m")
        cos = math.sqrt(1 - up * up)
        fric = (case["friction"] if case.get("friction") is not None else
                MU_BUSHING * m_g / 1000 * G * cos + BUSHINGS * SEAL_LM8UU)
        load = fric + abs(abs(up) * m_g / 1000 * G - counter) + abs(case.get("force") or 0.0)
        sf = case.get("safety") or SAFETY
        j = rotor_gmm2((17, 40)) + inp(torque, "J_screw") * 100
        need = hand_torque(m_g=m_g, a=case["accel"], load=load, r=r, eta=eta, sf=sf, j_gmm2=j)
        n = case["speed"] * 60 / 2
        avail = available((17, 40), None, n)
        assert near(inp(torque, "η"), eta)
        if avail is None:
            assert torque.status == "fail" and torque.measured is None
        else:
            assert near(torque.measured.value, need) and near(torque.expected.value, avail), (torque.message, need)
        if up != 0.0:  # Tr8x2 on a 0.15 nut: λ 5.2deg under φ' 8.8deg, it self-locks
            assert holding.status == "pass" and holding.warns is None and "self-locks" in holding.message


# --- invalid arguments: an AicadError, never a built-in one; no passing nonsense --------------------------------------

JUNK = st.one_of(
    st.none(), st.booleans(), st.integers(-10, 10), st.floats(allow_nan=True, allow_infinity=True),
    st.text(max_size=5), st.just([1, 2]), st.just(object()),
    st.builds(lambda x, u: x * u, st.floats(allow_nan=True, allow_infinity=True),
              st.sampled_from([mm, N, mm / s, mm / s ** 2, deg])),
)


@given(arg=st.sampled_from(["accel", "speed", "safety", "supply", "friction", "counter", "force"]), junk=JUNK)
@examples(15, 400)
def test_junk_arguments_are_refused_with_an_aicad_error(arg, junk):
    """Any value for one argument: build never raises; a result is either measured or a failed check with a code."""
    kwargs = {"accel": 1000 * mm / s ** 2, "speed": 100 * mm / s, arg: junk}

    class Junk(BeltAxis):
        def checks(self):
            yield mech.drives_ok(self.motor, self.train(), name="c0", **kwargs)

    result = build(Junk())
    got = {c.name: c for c in result.checks}
    _no_internal_error(got)
    assert "c0" in got or got["checks"].code not in (None, "user-code-error"), [(c.name, c.code) for c in got.values()]
    assert not [d for d in result.diagnostics if d.level == "error"], result.diagnostics


def _finite_nonneg(x):
    return isinstance(x, (int, float)) and math.isfinite(x) and x >= 0


NONSENSE = st.one_of(
    st.fixed_dictionaries({"accel": st.sampled_from([math.nan, -1.0, -2000.0, -math.inf, math.inf])}),
    st.fixed_dictionaries({"friction": st.sampled_from([math.nan, -1.0, -5.0, math.inf])}),
    st.fixed_dictionaries({"speed": st.sampled_from([math.nan, -200.0, -1.0, math.inf])}),
    st.fixed_dictionaries({"force": st.sampled_from([math.nan, math.inf, -math.inf])}),
)


def _nonsense_passes(bad):
    case = {"accel": 1000.0, "speed": 200.0, "friction": 1.2}
    case.update(bad)
    kwargs = _case_kwargs(case)

    class Odd(BeltAxis):
        def checks(self):
            yield mech.drives_ok(self.motor, self.train(), name="c0", **kwargs)

    c = {c.name: c for c in build(Odd()).checks}.get("c0")
    return c


def _sane(c, bad) -> bool:
    """A passing torque is a finite, non-negative need from finite, non-negative arguments, credited at the speed's
    size."""
    if c is None or c.status != "pass":
        return True
    if not _finite_nonneg(c.measured.value) or any(math.isnan(v) for v in bad.values()):
        return False
    if "speed" in bad:  # the same as at +|v|: the pull-out curve is read at the speed's size
        twin = _nonsense_passes({"speed": abs(bad["speed"])})
        return twin is None or twin.expected is None or near(c.expected.value, twin.expected.value)
    return True


@pytest.mark.parametrize("bad", [{"accel": math.nan}, {"accel": -2000.0}, {"accel": -math.inf}, {"friction": math.nan},
                                 {"friction": -5.0}, {"speed": -200.0}, {"speed": math.nan}, {"force": math.nan}])
def test_nonsense_never_passes_pinned(bad):
    """B3 (R1 batch 10): each was a pass ('nothing asked', 'at nanrpm', 'at -3000rpm'); now refused at the line."""
    assert _sane(_nonsense_passes(bad), bad)


@given(bad=NONSENSE)
@examples(6, 50)
def test_nonsense_is_refused_or_fails(bad):
    """A NaN, negative or infinite accel=, friction=, speed= or force= never gives a passing torque (B3, R1 batch 10:
    each is refused at the user's line)."""
    assert _sane(_nonsense_passes(bad), bad)


# --- the screw formulas (screw_data): pure, many examples --------------------------------------------------------

FIXITIES = sorted(SPEED_FACTOR)
POS = st.floats(0.5, 100)
LENGTHS = st.floats(10, 3000)


@given(root=POS, span=LENGTHS, fixity=st.sampled_from(FIXITIES), k=st.floats(1.01, 10))
@examples(200)
def test_critical_speed_is_thk_eq_7(root, span, fixity, k):
    n = sd.critical_speed(root, span, fixity)
    assert near(n, SPEED_FACTOR[fixity] * root / span ** 2 * 1e7)
    assert near(sd.critical_speed(root * k, span, fixity), k * n)  # linear in the root
    assert near(sd.critical_speed(root, span * k, fixity), n / k ** 2)  # inverse square in the span
    order = [sd.critical_speed(root, span, f) for f in ("fixed-free", "supported-supported", "fixed-supported",
                                                        "fixed-fixed")]
    assert order == sorted(order)


@given(root=POS, length=LENGTHS, fixity=st.sampled_from(FIXITIES), k=st.floats(1.01, 10))
@examples(200)
def test_buckling_and_yield_are_thk_eq_5_and_6(root, length, fixity, k):
    p = sd.buckling(root, length, fixity)
    assert near(p, BUCKLING_FACTOR[fixity] * root ** 4 / length ** 2 * 1e4)
    assert near(sd.buckling(root * k, length, fixity), p * k ** 4)
    assert near(sd.buckling(root, length * k, fixity), p / k ** 2)
    assert near(sd.screw_yield(root), 116 * root ** 2) and near(sd.screw_yield(root * k), sd.screw_yield(root) * k * k)
    order = [sd.buckling(root, length, f) for f in ("fixed-free", "supported-supported", "fixed-supported",
                                                    "fixed-fixed")]
    assert order == sorted(order)


@given(dm=POS, k=st.floats(1.01, 10))
@examples(100)
def test_dn_speed_is_tbi_c16(dm, k):
    assert near(sd.dn_speed(dm) * dm, 50000) and near(sd.dn_speed(dm * k), sd.dn_speed(dm) / k)


@given(lead=st.floats(0.5, 40), dm=st.floats(4, 60), mu=st.floats(0, 0.1))
@examples(300)
def test_ball_screw_efficiencies_are_hiwins(lead, dm, mu):
    eta1, eta2, theta = sd.efficiencies(lead, dm, mu)
    th = math.atan(lead / (math.pi * dm))
    assert near(theta, math.degrees(th))
    assert near(eta1, math.tan(th) / math.tan(th + math.atan(mu)))
    assert near(eta2, max(math.tan(th - math.atan(mu)) / math.tan(th), 0.0), abs_=1e-12)
    assert 0 < eta1 <= 1 + 1e-12 and 0 <= eta2 <= 1 + 1e-12
    if th < math.pi / 4:  # a screw's lead angle: back-driving is the less efficient way
        assert eta2 <= eta1 + 1e-12
    if mu > 1e-4 and math.atan(lead * 1.01 / (math.pi * dm)) < math.pi / 4 - math.atan(mu) / 2:  # under the optimum
        assert sd.efficiencies(lead * 1.01, dm, mu)[0] > eta1


@given(lead=st.floats(0.5, 40), d2=st.floats(4, 60), flank=st.sampled_from([15.0, 14.5, 30.0]),
       mu=st.floats(0.01, 0.3))
@examples(300)
def test_lead_screw_efficiency_is_the_power_screws(lead, d2, flank, mu):
    from aicad.kits.mech import drive_data as dd

    eta, lam = dd.screw_efficiency(lead, d2, flank, mu)
    lr = math.atan(lead / (math.pi * d2))
    phi = math.atan(mu / math.cos(math.radians(flank)))
    assert near(lam, math.degrees(lr)) and near(eta, math.tan(lr) / math.tan(lr + phi))
    assert 0 < eta < 1
    assert dd.screw_efficiency(lead, d2, flank, mu * 1.1)[0] < eta  # more friction, less efficiency


@given(holding=st.floats(0.05, 10), lead=st.floats(0.5, 40), dm=st.floats(4, 60), force=st.floats(0.1, 1e5))
@examples(300)
def test_stall_thrust_and_backdrive_round_trip(holding, lead, dm, force):
    """2π·T·η1/l and F·l·η2/(2π) agree with each other and with the torque a force needs through the same screw."""
    eta1, eta2, _ = sd.efficiencies(lead, dm)
    thrust = sd.stall_thrust(holding, lead, eta1)
    assert near(thrust, 2 * math.pi * holding * 1000 * eta1 / lead)
    # the torque a force F needs through the lead (F·l/(2π·η1)) drives exactly F
    t_need = force * lead / 1000 / (2 * math.pi * eta1)
    assert near(sd.stall_thrust(t_need, lead, eta1), force)
    assert near(sd.backdrive_torque(force, lead, eta2), force * lead / 1000 * eta2 / (2 * math.pi), abs_=1e-15)
    assert sd.backdrive_torque(force, lead, eta2) <= t_need * eta1 * eta2 / eta1 + 1e-12  # back-driving costs η2


ENDS = st.lists(st.sampled_from(["fixed", "supported", None]), min_size=0, max_size=3)


@given(ends=ENDS, data=st.data())
@examples(100)
def test_fixity_ignores_order_and_names_a_factor(ends, data):
    f = sd.fixity(tuple(ends))
    shuffled = data.draw(st.permutations(ends))
    assert sd.fixity(tuple(shuffled)) == f
    assert f in (*SPEED_FACTOR, "free")
    kinds = sorted(e for e in ends if e)
    expect = {("fixed", "supported"): "fixed-supported", ("fixed", "fixed"): "fixed-fixed",
              ("supported", "supported"): "supported-supported", ("fixed",): "fixed-free"}.get(tuple(kinds), "free")
    assert f == expect


@given(fixity=st.one_of(st.just("free"), st.text(max_size=8), st.none(), st.integers(), st.just(["fixed"])))
@examples(60)
def test_a_fixity_with_no_factor_is_an_aicad_error(fixity):
    from aicad.errors import AicadError

    assume(not (isinstance(fixity, str) and fixity in SPEED_FACTOR))
    for fn in (lambda: sd.critical_speed(9.7, 300, fixity), lambda: sd.buckling(9.7, 300, fixity)):
        with pytest.raises(AicadError):
            fn()


# --- the motors' pull-out (drive_data): pure ---------------------------------------------------------------------


@given(model=MODEL_NAMES, rpm=st.floats(0, 3000), supplies=st.lists(st.floats(1, 120), min_size=2, max_size=5))
@examples(200)
def test_pull_out_never_falls_with_supply_and_matches_novanta(model, rpm, supplies):
    from aicad.kits.mech import drive_data as dd

    torque = dd.nema23_model(model).torque
    prev = -math.inf
    for v in sorted(supplies):
        assume(all(abs(v - b) > 1e-6 for b in SUPPLIES))
        fraction, _, _ = torque.at_supply(rpm, v)
        mine = available((23, model), v, rpm)
        if mine is None:
            assert fraction is None
            got = -math.inf
        else:
            assert fraction is not None and near(fraction * torque.holding.value, mine), (v, rpm, fraction, mine)
            got = mine
        assert got >= prev - 1e-12
        prev = got


@given(model=MODEL_NAMES, supply=st.sampled_from([24, 45, 48, 75, 100]),
       rpms=st.lists(st.floats(0, 3000), min_size=2, max_size=6))
@examples(200)
def test_pull_out_never_rises_with_speed(model, supply, rpms):
    from aicad.kits.mech import drive_data as dd

    torque = dd.nema23_model(model).torque
    got = [torque.at_supply(r, supply)[0] for r in sorted(rpms)]
    vals = [-math.inf if f is None else f for f in got]
    assert all(x >= y - 1e-12 for x, y in zip(vals, vals[1:])), list(zip(sorted(rpms), got))


@given(rise=st.floats(1, 500), spread=st.floats(0, 100), fric=st.floats(0, 20), lo=st.floats(0, 600),
       wide=st.floats(0, 100))
@examples(200, 5000)
def test_fuzz_a_counter_range_holds_only_where_both_ends_do(rise, spread, fric, lo, wide):
    """Fab gaps 2026-11-07: `_balance` of a gas spring's (least, most): one value twice reads as that value alone;
    held only where both ends are held; widening the most never turns an unheld balance held."""
    from types import SimpleNamespace

    from aicad.kits.mech.kernel.sizing_measured import _balance

    axis = SimpleNamespace(rise=rise, rise_lo=max(rise - spread, 0.0), fric=fric)
    assert _balance(axis, lo, lo) == _balance(axis, lo)
    hi = lo + wide
    both = _balance(axis, lo, hi)
    if both == "held":
        assert _balance(axis, lo) == "held" and _balance(axis, hi) == "held"
    if _balance(axis, lo, lo) != "held":
        assert both != "held"
