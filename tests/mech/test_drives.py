"""A ball-screw drive's checks (R1 spec §3, §7): mech.BallScrewPair in drives, which gives four results (the torque,
with the accuracy reported; speed: critical speed and DN; thrust: buckling and the stall thrust into the fixed
support and through the coupler; holding: back-driving), with the supply, an external force and a counterbalance.
The axis: an SFU1204 on a BK10 and a BF10, its nut under a 6061 table on four MGN12H, a NEMA 23 through a slit
coupler."""
import pytest

from aicad import Assembly, Box, Length, Load, N, Part, Pose, build, deg, joint, mm, s
from aicad.kits import mech
from aicad.kits.mech import BallNut, BallScrew, Carriage, Coupler, EndSupport, Nema, PillowBlock, Rail, screw_data as sd
from tests.mech.test_lead_screw import Stand
from tests.helpers import swept_in_full


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(500 * mm, 120 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Table(Part):
    process = "cnc"
    material = "aluminium_6061"
    t: Length = 12 * mm

    def build(self):
        self.slab = Box(150 * mm, 120 * mm, self.t)
        self.port("top", self.slab.top)


class Axis(Assembly):
    """A ball-screw axis along +x: a BK10 at +x, a BF10 at -x, the SFU1204 450mm between."""

    supply = 48
    motor_model = "23HS22-2804S"
    speed = 100 * mm / s
    force = None
    counter = None
    supports = True
    screw_name = "SFU1204"  # batch 7: the screw, its units (and the fixed one's placing) and the coupler's motor bore
    units = ("BK10", "BF10")
    placed = {"turn": -90 * deg}
    bore = 8 * mm

    def build(self):
        self.base = Plate()
        self.bk = EndSupport(self.units[0]).at(200 * mm, 0 * mm, 0 * mm, **self.placed)
        self.screw = BallScrew(self.screw_name, 450 * mm)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport(self.units[1])
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut(self.screw_name).at(0 * mm, 0 * mm, 22 * mm, axis="+x")
        self.table = Table().at(0 * mm, 0 * mm, 45 * mm)
        self.rails = Rail("MGN12", 450 * mm).at_each([Pose(-225 * mm, y, 0 * mm) for y in (-50 * mm, 50 * mm)])
        self.carriages = Carriage("MGN12H").at_each([Pose(x, y, 0 * mm) for x in (-40 * mm, 40 * mm)
                                                     for y in (-50 * mm, 50 * mm)])
        self.motor = Nema(23, model=self.motor_model).at(260 * mm, 0 * mm, 22 * mm, axis="-x")
        self.coupler = Coupler(6.35 * mm, self.bore, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)

    def slide(self):
        return mech.Slide(self.table, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm,
                          carried=[self.nut, self.carriages], rides=[self.rails, self.screw])

    def checks(self):
        ends = dict(supports=(self.bk, self.bf), coupler=self.coupler) if self.supports else {}
        pair = mech.BallScrewPair(self.screw, self.nut, **ends)
        force = self.force() if callable(self.force) else self.force  # a Load is made here, of this axis' table
        yield mech.drives_ok(self.motor, self.slide(), via=pair, accel=1000 * mm / s ** 2, speed=self.speed,
                          supply=self.supply, force=force, counter=self.counter)


class Up(Assembly):
    """The axis stood up: its slide along world -z (the motor lifts the table)."""

    model = "23HS22-2804S"
    counter = None

    def build(self):
        self.axis = type("A", (Axis,), {"motor_model": self.model, "counter": self.counter})().at(
            0 * mm, 0 * mm, 0 * mm, axis="+y", turn=90 * deg)


def _results(part) -> dict:
    return {c.name: c for c in build(part).checks if c.name.startswith("drives")}


@pytest.fixture(scope="module")
def flat():
    return _results(Axis())


@pytest.fixture(scope="module")
def big():
    """The axis on Oriental's 2.26N·m PKP268D28AA (batch 4, T8 M6: built once for the tests that read it)."""
    return _results(type("A", (Axis,), {"motor_model": "PKP268D28AA"})())


def test_a_screw_drive_gives_four_results(flat):
    assert list(flat) == ["drives(motor)", "drives(motor): speed", "drives(motor): thrust", "drives(motor): holding"]
    assert all(c.status == "pass" for c in flat.values()), [c.message for c in flat.values()]


def test_the_torque_at_24_and_48v(flat):
    """R1 §7: the probe's Y rapid, about 110mN·m at 1500rpm, fails on 24V (79.1mN·m) and passes on 48V (178mN·m): the curves' fractions of the 23HS22's 1.26N·m."""
    ok = flat["drives(motor)"]
    assert ok.measured.to(N * mm) == pytest.approx(107.8, abs=0.5) and ok.expected.to(N * mm) == pytest.approx(177.9,
                                                                                                                abs=0.1)
    short = _results(type("A", (Axis,), {"supply": 24})())["drives(motor)"]
    assert short.status == "fail" and short.expected.to(N * mm) == pytest.approx(79.1, abs=0.1)
    assert "or a higher supply (45V: its pull-out holds to higher speeds)" in short.message, short.message
    names = [i.name for i in ok.inputs]
    assert "J_screw" in names and "η" in names and "μ balls" in names and "supply" in names
    assert "accuracy: up to 0.05mm of play in a rolled nut" in ok.message and "lead error per 300mm (C7)" in ok.message
    assert "the blocks' seal drag typical" in ok.message and next(i for i in ok.inputs if i.name == "μ").value == 0.004


def test_the_speed_rule(flat):
    c = flat["drives(motor): speed"]
    span = next(i for i in c.inputs if i.name == "span").value.value
    assert span == pytest.approx(414.0, abs=0.5)  # BK10's bearings to BF10's, along the slide
    assert "fixed-supported" in c.message and "the DN limit 4082rpm (TBI C16" in c.message, c.message
    crit = next(i for i in c.inputs if i.name == "critical").value.value
    assert crit == pytest.approx(sd.critical_speed(sd.SFU1204.root.value, span, "fixed-supported"))
    fast = _results(type("A", (Axis,), {"speed": 300 * mm / s, "supply": 75})())["drives(motor): speed"]
    assert fast.status == "fail" and "4500rpm (300mm/s on a 4mm lead) is past the DN limit 4082rpm" in fast.message
    # batch 7 (audit I5): the fixes built from the axis: the highest speed that passes, the catalogue's coarser lead
    # that passes there (an SFU1605's 5mm lead is past its own DN limit), no ground screw aicad cannot state
    assert "slow it to 272mm/s or under (drives(..., speed=272*mm/s)), or a coarser lead: an SFU1610 (1800rpm at " \
           "300mm/s, under its DN limit 3012rpm and its critical speed; its units a BK12 and a BF12)" in fast.message, \
        fast.message
    assert "ground screw" not in fast.message and "SFU1605" not in fast.message


def test_a_standing_speed_is_measured_not_crashed():
    """Batch 7 review: the speed rule built its fixes for every result, dividing by the screw's rpm: speed=0 failed
    with "the kernel failed to measure this check (division by zero)", where it passed before."""
    c = _results(type("A", (Axis,), {"speed": 0 * mm / s})())["drives(motor): speed"]
    assert c.status == "pass" and c.message.startswith("0rpm: its critical speed"), c.message
    assert "failed to measure" not in c.message, c.message


def test_a_buckling_fail_names_a_reach_under_the_axis_and_a_larger_screw():
    """Batch 7 review: the buckling fail's fixes, untested: 10kN over buckling's 9.84kN and under the root's 10.9kN
    yield, the nut's reach that holds it (THK eq. 5 solved for L, under the axis' 300mm) and the catalogue screw."""
    import re

    c = _results(type("A", (Axis,), {"force": 10000 * N})())["drives(motor): thrust"]
    assert c.status == "fail" and "the screw buckles: a shorter stroke (the nut within 297mm of a.bk)" in c.message, \
        c.message
    reach = int(re.search(r"the nut within (\d+)mm of", c.message).group(1))
    assert reach < 300 and sd.buckling(sd.SFU1204.root.value, reach, "fixed-supported") >= 10000
    assert "or a larger screw: an SFU1605 (yield 20.6kN, buckling 35kN over 300mm; its units a BK12 and a BF12)" in \
        c.message, c.message


def test_a_root_yield_fail_names_a_larger_screw_alone():
    """Batch 7 review: past the root's yield (12kN over 116·dr² 10.9kN) a shorter stroke does not help: the reach
    buckling alone gave (271mm) still yields, a fix that changes nothing."""
    c = _results(type("A", (Axis,), {"force": 12000 * N})())["drives(motor): thrust"]
    assert c.status == "fail" and "shorter stroke" not in c.message, c.message
    assert "the root yields (THK eq. 6: no stroke holds it): a larger screw: an SFU1605 (yield 20.6kN, buckling 35kN " \
           "over 300mm; its units a BK12 and a BF12)" in c.message, c.message


def test_a_ball_screw_with_no_supports_names_them():
    c = _results(type("A", (Axis,), {"supports": False})())["drives(motor): speed"]
    assert c.status == "fail" and "supports=(self.bk, self.bf), coupler=self.coupler" in c.message, c.message


def test_the_thrust_rule_and_the_crash_case(flat, big):
    c = flat["drives(motor): thrust"]
    # the nut's farthest from the BK10 at the range's low end: 300mm (THK's fixed-supported 10, the clone's root 9.7)
    assert "buckling 9.84kN (fixed-supported, 300mm from axis.bk to the farthest nut position" in c.message, c.message
    assert "a stalled motor's 1.26N·m pushes 1.8kN into axis.bk, BK10 rated 3.1kN axial" in c.message and \
        c.warns is None
    big = big["drives(motor): thrust"]
    assert big.status == "pass" and big.warns == "stall-thrust", big.message
    assert "a stalled motor's 2.26N·m pushes 3.24kN into a.bk, BK10 rated 3.1kN axial" in big.message
    assert "the coupler slips or breaks first" in big.message


def test_a_vertical_ball_screw_back_drives_unless_held():
    """R1 §7: η2 0.90 on a 1204: the table's 10.1N back-drives it with 5.8mN·m (no credit for the nut or detent)."""
    c = _results(Up())["drives(motor): holding"]
    assert c.status == "pass" and c.warns == "backdrives", c.message
    assert "table falls when unpowered: 5.8mN·m back-drives the screw (10.1N along it, η2 0.90" in c.message
    assert "add a brake (Nema(..., brake=), or a braked model) or a counterbalance of its 10.1N weight along the " \
           "slide (drives(..., counter=10.1*N))" in c.message
    braked = _results(type("U", (Up,), {"model": "PKP268D28M-L"})())["drives(motor): holding"]
    assert braked.warns is None and "held when unpowered by u.axis.motor's brake: 2.26N·m" in braked.message
    assert next(i for i in braked.inputs if i.name == "brake").provenance == "typical"  # the holding torque, assumed
    # batch 4 (T8-I1): a counterbalance of the weight holds it; over it, it lifts the table (the next test)
    countered = _results(type("U", (Up,), {"counter": 10.1 * N})())
    assert countered["drives(motor): holding"].warns is None, countered["drives(motor): holding"].message
    assert "less a 10.1N counterbalance" in countered["drives(motor)"].message


def _f(message: str) -> float:
    """The torque rule's F (N), from its `T_L = F·r/η with F 12.5N (...)`."""
    import re

    return float(re.search(r"with F ([\d.]+)N", message).group(1))


def _weight(c) -> float:
    return next(i for i in c.inputs if i.name == "weight").value.value


def test_a_counterbalance_over_the_weight_is_a_load_the_motor_pushes_down():
    """Batch 4 (T8-I1): a 50N counterbalance on the 10.1N table leaves 39.9N the motor pushes down: the torque and the
    thrust count it (they counted none: the friction alone, x1.6), and the table rises when unpowered, warned."""
    plain, over = _results(Up()), _results(type("U", (Up,), {"counter": 50 * N})())
    w = _weight(plain["drives(motor): holding"])
    fric = _f(plain["drives(motor)"].message) - w
    torque = over["drives(motor)"]
    assert _f(torque.message) == pytest.approx(fric + 50 - w, abs=0.06), torque.message
    assert "against a 50N counterbalance: 39.9N over the weight, which the motor pushes down" in torque.message
    assert torque.measured.value > plain["drives(motor)"].measured.value
    peak = next(i for i in over["drives(motor): thrust"].inputs if i.name == "peak").value.value
    plain_peak = next(i for i in plain["drives(motor): thrust"].inputs if i.name == "peak").value.value
    assert peak == pytest.approx(plain_peak - w + (50 - w), abs=1e-6)
    held = over["drives(motor): holding"]
    assert held.status == "pass" and held.warns == "backdrives", held.message
    assert "table rises when unpowered: the counterbalance's 50N is 39.9N over its 10.1N weight along the slide" in \
        held.message, held.message
    assert "a counterbalance of its 10.1N weight along the slide (drives(..., counter=10.1*N)), or a brake" in \
        held.message
    # batch 5 (the controller's band): 15N is 4.92N over, past the guides' 2.4N friction; a brake holds it
    braked = _results(type("U", (Up,), {"counter": 15 * N, "model": "PKP268D28M-L"})())["drives(motor): holding"]
    assert braked.warns is None and "held when unpowered by u.axis.motor's brake" in braked.message, braked.message
    assert "(4.92N up along it: the counterbalance's 15N over its 10.1N weight" in braked.message


def test_a_counterbalance_holds_within_the_guides_friction_of_the_weight():
    """Batch 5 (the controller's band, overriding batch 4's equality to three figures): the four MGN12H blocks' seals
    drag 2.4N on the vertical table (μ·m·g·cosθ is 0 there), so a counterbalance from 7.69N to 12.4N holds its 10.1N
    (final review carry-over 5: its ends printed inward, 7.68N and 12.5N were each outside it);
    12N is decided by the band, not by the brake; 5N falls and 50N rises, each naming the imbalance and the band."""
    held = _results(type("U", (Up,), {"counter": 12 * N})())
    c = held["drives(motor): holding"]
    assert c.status == "pass" and c.warns is None, c.message
    assert "held when unpowered: the counterbalance's 12N is within the guides' 2.4N friction of table's 10.1N " \
           "weight along the slide (one from 7.69N to 12.4N holds it)" in c.message, c.message
    assert next(i for i in c.inputs if i.name == "guides").value.value == pytest.approx(2.4)
    assert "seal drag" in [i.name for i in c.inputs]
    assert "less a 12N counterbalance" in held["drives(motor)"].message  # the torque rule agrees: no over-balance
    under = _results(type("U", (Up,), {"counter": 5 * N})())["drives(motor): holding"]
    assert under.warns == "backdrives" and "table falls when unpowered" in under.message, under.message
    assert "the counterbalance's 5N leaves 5.08N of its 10.1N weight along the slide, more than the guides' 2.4N " \
           "friction holds" in under.message, under.message
    assert "or a counterbalance of its 10.1N weight along the slide (drives(..., counter=10.1*N)); the guides' 2.4N " \
           "friction holds it with a counterbalance from 7.69N to 12.4N" in under.message, under.message
    over = _results(type("U", (Up,), {"counter": 50 * N})())
    assert "39.9N over its 10.1N weight along the slide, more than the guides' 2.4N friction holds" in \
        over["drives(motor): holding"].message
    assert "against a 50N counterbalance: 39.9N over the weight" in over["drives(motor)"].message


def test_a_counterbalance_on_a_level_slide_is_refused():
    """Batch 5 (B4 re-review minor 1): a counterbalance acts against the weight along the slide; on a level one it
    counted as a load the motor pushes (F 52.4N for 50N) while the holding rule said "level"."""
    got = _results(type("A", (Axis,), {"counter": 50 * N})())
    assert len(got) == 4
    for c in got.values():
        assert c.status == "fail" and c.code == "bad-check-args", (c.name, c.message)
        assert "drives counter: a counterbalance acts against the weight along the slide, and table's slide is level " \
               "(no weight along it): leave counter= out" in c.message, c.message
    # holds' drive case agrees: no counterbalance counted on a level slide, and it says so
    import numpy as np

    from aicad.kernel.loads import drive_forces
    from aicad.kernel.mass import MassReader
    from aicad.profile import Profile

    peaks = []
    for counter in (None, 50 * N):
        node = build(type("A", (Axis,), {"counter": counter})()).built
        decl = next(x for x in node.part.checks() if type(x).__name__ == "Drives")
        [f] = drive_forces(node, decl, MassReader(node, Profile()), "drive")
        peaks.append((float(np.linalg.norm(f.force)), f.what))
    assert peaks[1][0] == pytest.approx(peaks[0][0]) and "counterbalance" not in peaks[0][1], peaks
    assert "(m·a + friction; its counter= not counted: the slide is level, with no weight along it to offset)" in \
        peaks[1][1], peaks


def test_a_counterbalance_of_nothing_is_not_named():
    """Batch 4 (T8 M3): counter=0*N printed "less a 0N counterbalance"."""
    c = _results(type("U", (Up,), {"counter": 0 * N})())["drives(motor)"]
    assert "counterbalance" not in c.message, c.message


def test_an_external_force_counts_along_the_slide():
    whole = _results(type("A", (Axis,), {"force": 50 * N})())["drives(motor)"]
    assert "and 50N of external force along it" in whole.message, whole.message
    loaded = _results(type("A", (Axis,), {"force": lambda self: Load(self.table.top, (30 * N, 40 * N, 0 * N))})())
    c = loaded["drives(motor)"]
    assert "and 30N of external force along it" in c.message, c.message
    assert next(i for i in c.inputs if i.name == "force").provenance == "declared"


def test_a_ball_screw_pair_is_a_train_link_as_a_lead_screw_is():
    class Trained(Axis):
        def checks(self):
            pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
            train = mech.Train([(pair, self.screw, self.slide())])
            yield mech.turns_ok(self, train)
            yield mech.drives_ok(self.motor, train, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48)

    # check levels: the certified sweep, whose message names the pose it reached
    checks = {c.name: c for c in swept_in_full(build)(Trained()).checks if not c.name.startswith("holes")}
    assert all(c.passed for c in checks.values()), [c.message for c in checks.values() if not c.passed]
    assert "screw -9000deg (table +100mm)" in checks["turns(screw, table)"].message  # 4mm a turn, the rest up
    assert checks["drives(motor)"].measured.to(N * mm) == pytest.approx(107.8, abs=0.5)


# --- beyond the brief (Task 8's implementation): what its deviations pin -------------------------------------------


def test_the_inertia_ratio_counts_the_screw_and_a_stronger_coupler_is_named(flat, big):
    """The load's inertia at the motor is the table's m·r² and the screw's own (the research's 0.36 on the probe's
    5.3kg Y); a coupler under the stalled motor's torque names the catalogue's coupler for its shafts rated over it."""
    assert "inertia ratio 0.3 (limit 10, Oriental)" in flat["drives(motor)"].message, flat["drives(motor)"].message
    big = big["drives(motor): thrust"]
    assert 'a coupler rated over it (Coupler(6.35*mm, 8*mm, kind="jaw", od=20*mm, spider="red"): 5N·m)' in \
        big.message, big.message


def test_a_ball_screw_on_one_supported_end_names_a_fixed_one():
    """A BF alone holds nothing along the screw: THK has no factor for it, so the speed rule fails naming a fixed
    unit, and the thrust rule leaves buckling to it."""
    class Floating(Axis):
        def checks(self):
            pair = mech.BallScrewPair(self.screw, self.nut, supports=self.bf, coupler=self.coupler)
            yield mech.drives_ok(self.motor, self.slide(), via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s,
                              supply=48)

    got = _results(Floating())
    speed = got["drives(motor): speed"]
    assert speed.status == "fail" and "has no fixed end: floating.bf supported" in speed.message, speed.message
    # batch 4 (T8 M2): the fix names child parts, as the no-supports one does (an inline EndSupport is in no tree)
    assert 'hold one end in a fixed unit, a child part (self.bk = EndSupport("BK10"), the SFU1204\'s fixed end), ' \
           'and give both: supports=(self.bk, self.bf)' in speed.message, speed.message
    thrust = got["drives(motor): thrust"]
    assert thrust.status == "pass" and "buckling unchecked: no fixed end" in thrust.message, thrust.message


def test_a_lead_screw_drive_gains_three_passing_results():
    """Decisions 23, 24, 27: D1's stand (a vertical Tr8x2, no supports) gives its torque first, then its speed
    (unchecked: no supports), its thrust and its holding (a Tr8x2 self-locks), all passing."""
    from aicad.kits.mech import Nema

    class Driven(Stand):
        def build(self):
            super().build()
            self.motor = Nema(17, 40 * mm).at(0 * mm, 0 * mm, -60 * mm)

        def checks(self):
            slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm), carried=[self.nut, self.bearings],
                               rides=[self.rods])
            yield mech.drives_ok(self.motor, slide, via=mech.LeadScrewPair(self.screw, self.nut),
                              accel=500 * mm / s ** 2, speed=10 * mm / s)

    got = _results(Driven())
    assert list(got) == ["drives(motor)", "drives(motor): speed", "drives(motor): thrust", "drives(motor): holding"]
    assert all(c.status == "pass" and c.warns is None for c in got.values()), [c.message for c in got.values()]
    assert "its critical speed unchecked: no supports given" in got["drives(motor): speed"].message
    assert "its support's axial rating unchecked: no supports given" in got["drives(motor): thrust"].message, \
        got["drives(motor): thrust"].message
    assert "Tr8x2 self-locks" in got["drives(motor): holding"].message


def test_drives_force_is_a_force_or_a_load():
    from aicad.errors import AicadError

    a = Axis().record()
    with pytest.raises(AicadError) as exc:
        mech.drives_ok(a.motor, a.slide(), via=mech.BallScrewPair(a.screw, a.nut), accel=1000 * mm / s ** 2,
                    speed=100 * mm / s, supply=48, force=(30 * N, 0 * N, 0 * N))
    assert exc.value.code == "bad-check-args" and "force=Load(self.table.top" in exc.value.message, exc.value.message


# --- batch 4 (T8 M1, M2, M5, M6): no torque data, a lead screw on supports, fixed-free, the coupler's kind ---------


def test_a_motor_with_no_torque_data_fails_its_torque_and_thrust_alone():
    """T8 M1: a NEMA 23 by its length has no torque data: the torque fails naming it; the thrust still reads
    buckling, then fails: its stall thrust is 2π·T·η1/l, which needs a holding torque; speed and holding read none."""
    got = _results(type("U", (Up,), {"model": None})())
    assert got["drives(motor)"].status == "fail" and "has no torque data" in got["drives(motor)"].message
    thrust = got["drives(motor): thrust"]
    assert thrust.status == "fail" and "peak thrust 13.5N against buckling 9.84kN" in thrust.message, thrust.message
    assert "; the stall thrust (2π·T·η1/l) cannot be read without a holding torque: u.axis.motor (NEMA23 55mm) has " \
           "no torque data in the mech kit" in thrust.message
    # batch 7 (audit m11): a NEMA 23's example values, not a NEMA 17's 0.45N·m and 57g·cm²
    assert "Nema(..., torque=1.26*N*m, inertia=300*g*cm**2)" in thrust.message and "0.45" not in thrust.message
    assert got["drives(motor): speed"].status == "pass" and got["drives(motor): holding"].warns == "backdrives"


def test_a_ball_screw_held_at_one_fixed_end_is_fixed_free():
    """THK's fixed-free factors (λ2 3.4 with the 0.8, buckling's 0.25 with the 0.5) from the BK10 to the screw's far
    end: about 1950rpm and 1.33kN at the research's 300mm (Task 8 review)."""
    class Cantilever(Axis):
        def checks(self):
            pair = mech.BallScrewPair(self.screw, self.nut, supports=self.bk, coupler=self.coupler)
            yield mech.drives_ok(self.motor, self.slide(), via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s,
                              supply=48)

    got = _results(Cantilever())
    speed = got["drives(motor): speed"]
    span = next(i for i in speed.inputs if i.name == "span").value.value
    assert next(i for i in speed.inputs if i.name == "fixity").value == "fixed-free", speed.message
    assert next(i for i in speed.inputs if i.name == "critical").value.value == pytest.approx(
        sd.critical_speed(sd.SFU1204.root.value, span, "fixed-free"))
    thrust = got["drives(motor): thrust"]
    assert "(fixed-free, 300mm from cantilever.bk to the farthest nut position" in thrust.message, thrust.message
    assert next(i for i in thrust.inputs if i.name == "buckling").value.value == pytest.approx(
        sd.buckling(sd.SFU1204.root.value, 300.0, "fixed-free"), rel=1e-3)


class LeadStand(Stand):
    """D1's stand (a vertical Tr8x2 from z 12 to 112) on a NEMA 17, with `count` KFL08 flange blocks round its screw:
    one at its top, or one at each end, 100mm apart."""

    count = 1

    def build(self):
        super().build()
        self.motor = Nema(17, 40 * mm).at(0 * mm, 0 * mm, -60 * mm)
        zs = (104 * mm,) if self.count == 1 else (4 * mm, 104 * mm)
        self.blocks = PillowBlock("KFL08").at_each([Pose(0 * mm, 0 * mm, z) for z in zs])

    def checks(self):
        slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm), carried=[self.nut, self.bearings],
                           rides=[self.rods])
        pair = mech.LeadScrewPair(self.screw, self.nut, supports=tuple(self.blocks))
        yield mech.drives_ok(self.motor, slide, via=pair, accel=500 * mm / s ** 2, speed=10 * mm / s)


def test_a_lead_screw_on_one_supported_end_leaves_its_critical_speed_unchecked():
    """T8 M2: a lead screw's motor bearings usually hold its other end, which aicad does not read: one pillow block
    leaves its critical speed unchecked (a pass naming the fix), as giving no supports does; a ball screw fails."""
    c = _results(LeadStand())["drives(motor): speed"]
    assert c.status == "pass" and c.warns is None, c.message
    assert "its critical speed unchecked: lead_stand.blocks[0] supported alone, no fixed end" in c.message, c.message


def test_a_lead_screw_on_two_supported_ends_reads_its_critical_speed():
    """T8 M6: supported-supported over the blocks' 100mm, on the Tr8x2's minor diameter."""
    got = _results(type("L", (LeadStand,), {"count": 2})())
    c = got["drives(motor): speed"]
    assert c.status == "pass" and "supported-supported over 100mm" in c.message, c.message
    root = next(i for i in c.inputs if i.name == "root").value.value
    assert next(i for i in c.inputs if i.name == "critical").value.value == pytest.approx(
        sd.critical_speed(root, 100.0, "supported-supported"))
    assert "a BF, an FF or a pillow block is a supported end" in got["drives(motor): thrust"].message


def test_a_stronger_coupler_of_the_same_kind_comes_first():
    """T8 M5: a slit mount over its 1N·m is told the slit od 25 (2N·m), not the cheaper-rated jaw (1.8N·m)."""
    from aicad.kits.mech.kernel.sizing_measured import _stronger_coupler
    from aicad.kits.mech.catalogue.data import COUPLERS

    slit20 = next(c for c in COUPLERS if c.style == "slit" and c.d2.value == 8 and c.od.value == 20)
    assert _stronger_coupler(slit20, 1.5).startswith('a coupler rated over it (Coupler(6.35*mm, 8*mm, kind="slit", '
                                                    'od=25*mm): 2N·m)')
    jaw = next(c for c in COUPLERS if c.style == "jaw" and c.spider == "blue")
    assert 'kind="jaw", od=20*mm, spider="red"' in _stronger_coupler(jaw, 1.9)  # none of its kind: any over it


def test_a_drives_label_is_its_name_and_its_rule():
    """T8 M7: the label is the declaration's own (its name, else its default) and the rule."""
    a = Axis().record()
    d = mech.drives_ok(a.motor, a.slide(), via=mech.BallScrewPair(a.screw, a.nut), accel=1000 * mm / s ** 2,
                    speed=100 * mm / s, supply=48, name="y")
    assert [x.label for x in d.expanded()] == ["y", "y: speed", "y: thrust", "y: holding"]


# --- batch 4 (T8 follow-up, A1): a screw pair's supports, coupler and screw are named parts, resolved through exports


class Exported(Axis):
    """The axis exporting its motor, its slide and the pair's parts but those `hidden`; `renamed` exports the BK10
    under another name."""

    hidden = ()
    renamed = False

    def build(self):
        super().build()
        for name in ("motor", "screw", "nut", "bk", "bf", "coupler"):
            if name not in self.hidden:
                self.port("fixed_end" if name == "bk" and self.renamed else name, getattr(self, name))
        self.port("travel", self.slide())

    def checks(self):
        return ()


def _machine(hidden=(), renamed=False, inline=False) -> dict:
    class Machine(Assembly):
        def build(self):
            self.axis = type("Y", (Exported,), {"hidden": hidden, "renamed": renamed})()

        def checks(self):
            a = self.axis
            bk = EndSupport("BK10") if inline else a.fixed_end if renamed else a.bk
            pair = mech.BallScrewPair(a.screw, a.nut, supports=(bk, a.bf), coupler=a.coupler)
            yield mech.drives_ok(a.motor, a.travel, via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48)

    return _results(Machine())


@pytest.mark.parametrize("hidden, port", [(("bk",), 'add self.port("bk", self.bk) in Exported.build()'),
                                          (("coupler",), 'add self.port("coupler", self.coupler) in Exported.build()'),
                                          (("screw",), 'add self.port("screw", self.screw) in Exported.build()')])
def test_a_screw_pairs_unexported_part_is_refused_naming_its_export(hidden, port):
    got = _machine(hidden)
    assert len(got) == 4
    for c in got.values():
        assert c.status == "fail" and c.code == "encapsulation", (c.name, c.code, c.message)
        assert port in c.message and "(aicad help addressing)" in c.message, c.message


def test_a_screw_pairs_exported_parts_measure_as_the_axis_does(flat):
    got = _machine()
    assert [c.status for c in got.values()] == ["pass"] * 4, [c.message for c in got.values()]
    assert got["drives(axis.motor)"].measured.value == pytest.approx(flat["drives(motor)"].measured.value)
    assert "300mm from machine.axis.bk to the farthest nut position" in got["drives(axis.motor): thrust"].message
    renamed = _machine(renamed=True)  # the BK10 exported as fixed_end: the pair takes the port for its part
    assert [c.status for c in renamed.values()] == ["pass"] * 4, [c.message for c in renamed.values()]


def test_a_support_in_no_tree_is_refused_not_a_kernel_failure():
    """An EndSupport made in checks() is in no assembly: refused naming what a check names, never 'the kernel failed
    to measure'."""
    got = _machine(inline=True)
    for c in got.values():
        assert c.status == "fail" and c.code == "encapsulation", (c.name, c.code, c.message)
        assert "is not a part of machine: a check names its own children" in c.message, c.message


# --- batch 4 (T8 follow-up): holds' drive peak is the thrust rule's: its force= and the weight along the slide ------


def _peak_force(part, name: str) -> tuple[float, str, float]:
    """`(|the drive's force in holds|, its words, the thrust rule's peak)` of the axis named `name` (`""`: the root)."""
    import numpy as np

    from aicad.kernel.loads import drive_forces
    from aicad.kernel.mass import MassReader
    from aicad.profile import Profile

    result = build(part)
    node = result.built.children[name] if name else result.built
    decl = next(x for x in node.part.checks() if type(x).__name__ == "Drives")
    [f] = drive_forces(node, decl, MassReader(node, Profile()), "drive")
    thrust = next(c for c in result.checks if c.name.endswith(": thrust"))
    return float(np.linalg.norm(f.force)), f.what, next(i for i in thrust.inputs if i.name == "peak").value.value


@pytest.mark.parametrize("make, name, words", [
    (lambda: type("A", (Axis,), {"force": 50 * N})(), "", "(m·a + friction + its force= along the slide)"),
    (lambda: Up(), "axis", "(m·a + friction + the weight along it)"),
])
def test_holds_drive_peak_is_the_thrust_rules(make, name, words):
    """holds' drive case (kernel.loads.drive_forces) counted m·a and friction alone: a cutting force given to drives
    and the weight along a vertical slide (the screw lifts it) were not in the frame's short case."""
    force, what, peak = _peak_force(make(), name)
    assert force == pytest.approx(peak, rel=1e-9) and words in what, (force, peak, what)


def test_holds_drive_peak_keeps_the_weight_a_counterbalance_takes_off_the_screw():
    """Batch 7 (audit I1, replacing batch 4's equality with the thrust peak under a counterbalance): the counterbalance
    reacts on the frame through its own anchor, so the frame's short case is the uncountered peak; the screw's thrust
    still counts the counterbalance."""
    plain, _, plain_peak = _peak_force(Up(), "axis")
    force, what, peak = _peak_force(type("U", (Up,), {"counter": 50 * N})(), "axis")
    assert force == pytest.approx(plain_peak, rel=1e-9) and force == pytest.approx(plain, rel=1e-9), (force, plain)
    assert peak != pytest.approx(force) and "(m·a + friction + the weight along it; its counter= relieves the " \
        "screw, not the frame)" in what, what


def test_a_swapped_ball_screw_link_is_named():
    """Batch 4 (T8 M4): Train([(pair, self.nut, self.screw)]) on a ball screw is named as a lead screw's is."""
    from aicad.kits.mech import GearError

    a = Axis().record()
    with pytest.raises(GearError) as exc:
        mech.Train([(mech.BallScrewPair(a.screw, a.nut), a.nut, a.screw)])
    assert "a ball screw pair's screw is a and its nut b: the screw first" in exc.value.message, exc.value.message


# --- batch 6 (B5-I2): with no guide friction, or less than the weight's third figure, no counterbalance is named:
# the band is a point (or finer than any the message can name), so counter= at the printed weight never held it --------


class Bare(Axis):
    """The slide carrying the nut alone: no bearing among its parts (a printed bushing's μ, 0 on a vertical slide)."""

    friction = None

    def slide(self):
        return mech.Slide(self.table, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm, carried=[self.nut],
                          rides=[self.rails, self.screw])

    def checks(self):
        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        yield mech.drives_ok(self.motor, self.slide(), via=pair, accel=1000 * mm / s ** 2, speed=self.speed,
                          supply=self.supply, counter=self.counter, friction=self.friction)


class Guided(Bare):
    """Bare's slide with its carriages again (2.4N of seal drag on the vertical table), `friction=` given."""

    def slide(self):
        return Axis.slide(self)


class UpBare(Up):
    axis_kind = Bare
    friction = None

    def build(self):
        self.axis = type("A", (self.axis_kind,), {"counter": self.counter, "friction": self.friction})().at(
            0 * mm, 0 * mm, 0 * mm, axis="+y", turn=90 * deg)


def _holding(**attrs):
    return _results(type("U", (UpBare,), attrs)())["drives(motor): holding"]


@pytest.mark.parametrize("counter", [None, 7.17 * N])
def test_no_guide_friction_names_a_brake_not_a_counterbalance(counter):
    """The table and nut alone, 7.17N on a vertical slide with no bearing: counter=7.17*N was named, and given, it
    named itself again ("leaves 9.5e-05N ... counter=7.17*N")."""
    c = _holding(counter=counter)
    assert c.status == "pass" and c.warns == "backdrives", c.message
    assert "counter=" not in c.message and "add a brake (Nema(..., brake=), or a braked model)" in c.message, c.message
    assert "its guides give no friction along it (a printed bushing's μ·m·g·cosθ on a vertical slide), so no " \
           "counterbalance holds it short of its exact weight: give friction= the guides' drag, if they have some" \
           in c.message, c.message


def test_friction_given_as_none_says_so():
    c = _holding(axis_kind=Guided, friction=0 * N)
    assert c.warns == "backdrives" and "counter=" not in c.message, c.message
    assert "its guides give no friction along it (friction=0N, as given), so no counterbalance" in c.message, \
        c.message
    assert "printed bushing" not in c.message, c.message


def test_friction_under_the_weights_third_figure_names_no_counterbalance():
    """10.1N of weight, 0.01N of friction: the band (10.07N to 10.09N, say) is finer than a counterbalance named to
    three figures; 0.06N is not, and the counterbalance named holds it."""
    fine = _holding(axis_kind=Guided, friction=0.01 * N)
    assert fine.warns == "backdrives" and "counter=" not in fine.message, fine.message
    assert "the guides' 0.01N friction holds it only with a counterbalance within 0.01N of its weight, finer than " \
           "its 10.1N weight's three figures: give friction= the guides' drag, if they have more" in fine.message, \
        fine.message
    wide = _holding(axis_kind=Guided, friction=0.06 * N)
    assert wide.warns == "backdrives" and "(drives(..., counter=10.1*N))" in wide.message, wide.message
    held = _holding(axis_kind=Guided, friction=0.06 * N, counter=10.1 * N)
    assert held.warns is None and "held when unpowered: the counterbalance's 10.1N is within" in held.message, \
        held.message


class Chained(Axis):
    """The axis with a drag chain on its slide, its loop off the table's side."""

    def build(self):
        from aicad.kits.cnc import DragChain

        super().build()
        self.chain = DragChain("IGUS_08_20_R38", stroke=200 * mm).at(0 * mm, 150 * mm, 0 * mm)

    def slide(self):
        return mech.Slide(self.table, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm,
                          carried=[self.nut, self.carriages], rides=[self.rails, self.screw], chains=[self.chain])


def test_drives_counts_a_drag_chain_whole(flat):
    """Batch 6 (Task 10 follow-up): the loop's mass was left out of the moved mass. Counted whole at the slide's
    speed (conservative: at the stroke's end nearly all of it moves with the table), in the torque rule and in holds'
    drive case alike."""
    from aicad.kernel.mass import MassReader
    from aicad.profile import Profile

    result = build(Chained())
    loop = MassReader(result.built, Profile())(result.built.part.chain)
    plain = next(i for i in flat["drives(motor)"].inputs if i.name == "m")
    chained = next(i for c in result.checks if c.name == "drives(motor)" for i in c.inputs if i.name == "m")
    assert loop > 0 and chained.value.value == pytest.approx(plain.value.value + loop), (plain, chained, loop)
    assert "chained.chain (a drag chain counted whole at the slide's speed: at the stroke's end nearly all of it " \
           "moves)" in chained.source, chained.source
    force, _, peak = _peak_force(Chained(), "")
    assert force == pytest.approx(peak, rel=1e-9)


# --- batch 7 (the R1 audit): the pair's units fit the screw's journals, its nut its lead -----------------------------


def _pair_refusal(supports, nut=None, screw=None):
    from aicad.kits.mech import GearError

    a = Axis().record()
    units = tuple(EndSupport(n) for n in supports)
    with pytest.raises(GearError) as exc:
        mech.BallScrewPair(screw or a.screw, nut or a.nut, supports=units)
    return exc.value.message


@pytest.mark.parametrize("supports, words", [
    # audit I3: a BK12 takes a 12mm journal: an SFU1204's fixed end is a 10mm one (its stall check passed on it)
    (("BK12", "BF10"), ["a BK12 (a 12mm journal)", "fixed end is machined for a 10mm journal: EndSupport(\"BK10\") or "
                        "EndSupport(\"FK10\")", "a BK12 takes an SFU1605 or an SFU1610"]),
    (("BK10", "BF12"), ["a BF12 (a 10mm journal)", "floating end is machined for an 8mm journal: "
                        "EndSupport(\"BF10\") or EndSupport(\"FF10\")"]),
    # a BK on the BF journal built fixed-fixed: an SFU1204 has one fixed end
    (("BK10", "BK10"), ["are both fixed units", "one fixed end (for a BK10) and one floating end (for a BF10)",
                        "EndSupport(\"BF10\")"]),
    # audit I4: two floating units hold nothing along it (on a catalogue screw, one sits on the fixed journal)
    (("BF10", "BF10"), ["are both floating units", "hold nothing along the screw", "EndSupport(\"BK10\")"]),
])
def test_a_ball_screws_units_fit_its_journals(supports, words):
    message = _pair_refusal(supports)
    for word in words:
        assert word in message, message


def test_a_floating_unit_on_a_fixed_free_screw_is_refused():
    plain = sd.ball_screw("SFU1204", floating=None)
    message = _pair_refusal(("BK10", "BF10"), screw=plain)
    assert "the SFU1204's far end is a plain thread (floating=None)" in message and "the fixed unit alone" in message, message


def test_a_nut_for_another_lead_is_refused():
    """Audit I8: an SFU1605 nut is 16mm, as an SFU1610's is: the pair was accepted, drawn and sized with the wrong
    nut."""
    from aicad.kits.mech import GearError

    for screw, nut in (("SFU1610", "SFU1605"), ("SFU1605", "SFU1610")):
        with pytest.raises(GearError) as exc:
            mech.BallScrewPair(sd.ball_screw(screw), sd.ball_nut(nut))
        assert f"the {nut} nut is for an {nut} screw, the screw is {screw}" in exc.value.message, exc.value.message
        assert f'BallNut("{screw}")' in exc.value.message, exc.value.message


def test_the_catalogue_pairs_are_accepted():
    for name in sd.BALL_SCREWS:
        spec = sd.ball_screw(name)
        mech.BallScrewPair(spec, sd.ball_nut(spec.nut))


# --- batch 7 (audit I10, I11, m13): a drives Load's port, a pair's nut and an exported Train's parts, through exports


def _loaded(hidden=()) -> dict:
    """The Exported axis inside a Machine, driven against a 30N Load on its table's top (the table exported unless
    hidden)."""
    class Tabled(Exported):
        def build(self):
            super().build()
            if "table" not in self.hidden:
                self.port("table", self.table)

    class Machine(Assembly):
        def build(self):
            self.axis = type("Y", (Tabled,), {"hidden": hidden})()

        def checks(self):
            a = self.axis
            pair = mech.BallScrewPair(a.screw, a.nut, supports=(a.bk, a.bf), coupler=a.coupler)
            yield mech.drives_ok(a.motor, a.travel, via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48,
                              force=Load(a.table.top, (30 * N, 0 * N, 0 * N)))

    return _results(Machine())


def test_a_drives_load_on_a_hidden_part_is_refused():
    """Audit I10: holds refused the Load on an unexported table; drives measured it as if exported."""
    got = _loaded(hidden=("table",))
    assert len(got) == 4
    for c in got.values():
        assert c.status == "fail" and c.code == "encapsulation", (c.name, c.code, c.message)
        assert 'add self.port("table", self.table) in' in c.message, c.message


def test_a_drives_load_on_an_exported_part_measures_as_the_axis_does():
    got = _loaded()
    flat = _results(type("A", (Axis,), {"force": lambda self: Load(self.table.top, (30 * N, 0 * N, 0 * N))})())
    assert [c.status for c in got.values()] == ["pass"] * 4, [c.message for c in got.values()]
    assert got["drives(axis.motor)"].measured.value == pytest.approx(flat["drives(motor)"].measured.value)
    assert "and 30N of external force along it" in got["drives(axis.motor)"].message


def test_a_pairs_hidden_nut_is_refused_as_its_screw_is():
    """Audit m13: a hidden screw was refused, a hidden nut accepted."""
    got = _machine(("nut",))
    for c in got.values():
        assert c.status == "fail" and c.code == "encapsulation", (c.name, c.code, c.message)
        assert 'add self.port("nut", self.nut) in Exported.build()' in c.message, c.message


class TrainAxis(Axis):
    """The axis exporting its drive as a Train and its motor, nothing else of the pair (its screw, units and coupler
    hidden)."""

    def build(self):
        super().build()
        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        self.drive = mech.Train([(pair, self.screw, self.slide())])
        self.port("drive", self.drive)
        self.port("motor", self.motor)

    def checks(self):
        return ()


def test_an_exported_trains_pair_parts_come_with_it(flat):
    """Audit I11: drives(self.axis.motor, self.axis.drive) refused the Train's own screw, units and coupler."""
    class Machine(Assembly):
        def build(self):
            self.axis = TrainAxis()

        def checks(self):
            yield mech.drives_ok(self.axis.motor, self.axis.drive, accel=1000 * mm / s ** 2, speed=100 * mm / s,
                              supply=48)

    got = _results(Machine())
    assert [c.status for c in got.values()] == ["pass"] * 4, [c.message for c in got.values()]
    assert got["drives(axis.motor)"].measured.value == pytest.approx(flat["drives(motor)"].measured.value)
    assert "300mm from machine.axis.bk to the farthest nut position" in got["drives(axis.motor): thrust"].message


def _along_own_x(self):
    return Load(self.table.top, (30 * N, 0 * N, 0 * N))  # along the axis' own +x: its slide


@pytest.mark.parametrize("place", [dict(turn=90 * deg), dict(axis="+y", turn=90 * deg)])
def test_a_loads_xyz_is_in_its_assemblys_axes_wherever_it_is_placed(place):
    """Audit I2: the slide's direction was placed into the root's axes, the Load's (x, y, z) taken raw: turned, the
    cut along the stage's own +x read 0N; stood up, none at all. Both read 30N, in the torque rule and in holds'
    drive case alike."""
    class Placed(Assembly):
        def build(self):
            self.axis = type("A", (Axis,), {"force": _along_own_x})().at(0 * mm, 0 * mm, 0 * mm, **place)

    got = _results(Placed())
    c = got["drives(motor)"]
    assert "and 30N of external force along it" in c.message, c.message
    assert next(i for i in c.inputs if i.name == "force").value.value == pytest.approx(30)
    force, what, peak = _peak_force(Placed(), "axis")
    assert force == pytest.approx(peak, rel=1e-9) and "its force= along the slide" in what, (force, peak, what)


# --- batch 7 (audit I3 to I7, m11): the fixes built from the axis; two floating units; a screw square to its slide ---


def test_the_stall_fix_names_a_screw_and_unit_that_take_it(big):
    """Audit I3: "a larger support unit" fits no catalogue screw (an SFU1204 takes a BK10 or FK10 alone): name the
    driver current limit, a smaller motor, or a larger screw whose own unit takes its stall thrust."""
    c = big["drives(motor): thrust"]
    assert "a driver current limit (allow(\"stall-thrust\", reason=...)), a smaller motor, or a larger screw and its " \
           "unit: an SFU1605 on a BK12 (2.57kN at stall against its 3.25kN)" in c.message, c.message
    assert "a larger support unit" not in c.message


class TwoFloating(Axis):
    """The axis held by two BF10s, its screw a spec of your own naming no ends (so the journal check cannot read it)."""

    def build(self):
        super().build()
        self.bf2 = EndSupport("BF10").at(150 * mm, 0 * mm, 0 * mm, turn=-90 * deg)

    def checks(self):
        import dataclasses

        own = dataclasses.replace(sd.SFU1204, name="MY1204", fixed="", floating="")
        pair = mech.BallScrewPair(own, self.nut, supports=(self.bf2, self.bf), coupler=self.coupler)
        yield mech.drives_ok(self.motor, self.slide(), via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48)


def test_a_ball_screw_on_two_floating_units_has_no_fixed_end():
    """Audit I4: two BFs passed as supported-supported (critical speed and buckling), though neither holds the screw
    along its axis; a lead screw's pillow blocks still read supported-supported (its own test above)."""
    got = _results(TwoFloating())
    speed = got["drives(motor): speed"]
    assert speed.status == "fail" and "MY1204 has no fixed end: two_floating.bf2 supported, two_floating.bf " \
           "supported" in speed.message, speed.message
    assert 'self.bk = EndSupport("BK10")' in speed.message and "supports=(self.bk, self.bf)" in speed.message
    thrust = got["drives(motor): thrust"]
    assert thrust.status == "pass" and "buckling unchecked: no fixed end" in thrust.message, thrust.message


def test_an_sfu1610_at_speed_is_told_the_speed_that_passes_not_itself():
    """Audit I5: an SFU1610 (the catalogue's coarsest lead) past its DN limit was told "a coarser lead (an SFU1610)";
    past its motor's curve the same."""
    got = _results(type("A", (Axis,), {"screw_name": "SFU1610", "units": ("BK12", "BF12"), "bore": 10 * mm,
                                       "speed": 600 * mm / s})())
    speed = got["drives(motor): speed"]
    assert speed.status == "fail" and "3600rpm (600mm/s on a 10mm lead) is past the DN limit 3012rpm" in \
        speed.message, speed.message
    assert "slow it to 502mm/s or under (drives(..., speed=502*mm/s))" in speed.message, speed.message
    torque = got["drives(motor)"]
    assert torque.status == "fail" and "slow it to 400mm/s or under" in torque.message, torque.message
    for c in (speed, torque):
        assert "an SFU1610" not in c.message and "ground screw" not in c.message, c.message
    slowed = _results(type("A", (Axis,), {"screw_name": "SFU1610", "units": ("BK12", "BF12"), "bore": 10 * mm,
                                          "speed": 400 * mm / s})())
    assert "DN limit" in slowed["drives(motor): speed"].message and slowed["drives(motor): speed"].passed


def test_the_critical_speed_fixes_are_the_axis_own():
    """Audit I5: a fixed-fixed mounting was offered to a fixed-fixed axis (and to a ball screw, which has one fixed
    end): the span that passes is named, fixed-fixed only for a lead screw not already so."""
    from aicad.kits.mech.kernel.sizing_measured import _critical_fixes

    lead = mech.LeadScrewPair(LeadStand().record().screw)
    assert "fixed-fixed" not in _critical_fixes(lead, "fixed-fixed", 9.0, 600.0, 3000.0)
    assert "a fixed unit at each end (fixed-fixed)" in _critical_fixes(lead, "fixed-supported", 9.0, 600.0, 3000.0)
    ball = mech.BallScrewPair(Axis().record().screw)
    fixes = _critical_fixes(ball, "fixed-supported", 9.7, 600.0, 5000.0)
    assert "fixed-fixed" not in fixes and "supports under 541mm apart" in fixes, fixes
    assert 'a floating unit at its far end (EndSupport("BF10"): fixed-supported)' in \
        _critical_fixes(ball, "fixed-free", 9.7, 600.0, 5000.0)


class Flanged(Axis):
    """The axis on an FK10 and an FF10."""

    units = ("FK10", "FF10")


def test_a_screw_square_to_its_slide_is_refused_naming_the_unit_to_turn():
    """Audit I7: an FK10 placed as the BK10 was (its bore along its +z, the BK10's along its +y) stood the screw up:
    the span along the slide was 0 (the speed rule divided by it) and buckling passed on the wrong length."""
    got = _results(Flanged())
    for name in ("drives(motor): speed", "drives(motor): thrust"):
        c = got[name]
        assert c.status == "fail" and c.code == "bad-check-args", (name, c.message)
        assert "flanged.screw runs along z, its slide along x: flanged.bk (an FK10, its bore along its own +z) " \
               "holds it: place it with its bore along the slide, EndSupport(\"FK10\").at(..., axis=\"+x\")" in \
            c.message, c.message
    fixed = _results(type("F", (Flanged,), {"placed": {"axis": "+x"}})())
    assert [c.status for c in fixed.values()] == ["pass"] * 4, [c.message for c in fixed.values()]
    assert "fixed-supported" in fixed["drives(motor): speed"].message


# --- batch 7 (B6 minors): a drag chain in the moved mass alone; the held band; a counterbalance over the stroke -----


class BareChained(Bare):
    """Bare's slide (a printed bushing's μ 0.25, so a chain's weight on the guides would show) with Chained's chain."""

    def build(self):
        from aicad.kits.cnc import DragChain

        super().build()

        self.chain = DragChain("IGUS_08_20_R38", stroke=200 * mm).at(0 * mm, 150 * mm, 0 * mm)

    def slide(self):
        return mech.Slide(self.table, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm, carried=[self.nut],
                          rides=[self.rails, self.screw], chains=[self.chain])


def test_a_drag_chain_is_not_in_the_guides_friction():
    """B6 re-review: the chain rests on its own run, not on the guides: the level axis' F (its friction, μ 0.25 of
    the carried weight) is the chainless axis', its moved mass more by the chain's."""
    plain, chained = (_results(make())["drives(motor)"] for make in (Bare, BareChained))
    assert _f(chained.message) == pytest.approx(_f(plain.message)), (plain.message, chained.message)
    m = [next(i for i in c.inputs if i.name == "m").value.value for c in (plain, chained)]
    assert m[1] > m[0] + 10, m


def test_a_counterbalance_within_a_hairs_friction_names_no_band():
    """B6 re-review: "one from 10.1N to 10.1N holds it" when the friction is under the weight's third figure."""
    w = _weight(_holding(axis_kind=Guided, friction=0.01 * N))
    c = _holding(axis_kind=Guided, friction=0.01 * N, counter=w * N)
    assert c.warns is None and "held when unpowered: the counterbalance's 10.1N is within the guides' 0.01N friction " \
        "of table's 10.1N weight along the slide (only one within 0.01N of it holds it)" in c.message, c.message
    assert "from 10.1N to 10.1N" not in c.message


class UpChained(Up):
    def build(self):
        self.axis = type("A", (Chained,), {"counter": self.counter})().at(0 * mm, 0 * mm, 0 * mm, axis="+y",
                                                                          turn=90 * deg)


def test_a_vertical_slides_chain_share_changes_over_the_stroke():
    """B6 re-review: the whole chain's weight named as counter= over-balanced the slide by the chain's weight at the
    stroke's end where little of it hangs on the carriage: the weight along it is a range, the counterbalance named
    holds over all of it, and one that holds at one end only is told so."""
    c = _results(UpChained())["drives(motor): holding"]
    assert c.warns == "backdrives" and "over the stroke, as its drag chain's share changes" in c.message, c.message
    import re

    named = float(re.search(r"counter=([\d.]+)\*N", c.message).group(1))
    held = _results(type("U", (UpChained,), {"counter": named * N})())["drives(motor): holding"]
    assert held.warns is None and held.message.startswith("held when unpowered"), held.message


class Ends(Assembly):
    """The fixed unit alone, in its own sub-assembly, exported (and its shoulder) for the stage to join and vouch."""

    def build(self):
        self.bk = EndSupport("BK10").at(200 * mm, 0 * mm, 0 * mm, turn=-90 * deg)
        self.port("bk", self.bk)
        self.port("shoulder", self.bk.shoulder)


class EndsStage(Assembly):
    """The test axis with its BK10 in a child `Ends`, exporting its drive as a Train and its motor."""

    def build(self):
        self.base = Plate()
        self.ends = Ends()
        self.screw = BallScrew("SFU1204", 450 * mm)
        joint(self.ends.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204").at(0 * mm, 0 * mm, 22 * mm, axis="+x")
        self.table = Table().at(0 * mm, 0 * mm, 45 * mm)
        self.rails = Rail("MGN12", 450 * mm).at_each([Pose(-225 * mm, y, 0 * mm) for y in (-50 * mm, 50 * mm)])
        self.carriages = Carriage("MGN12H").at_each([Pose(x, y, 0 * mm) for x in (-40 * mm, 40 * mm)
                                                     for y in (-50 * mm, 50 * mm)])
        self.motor = Nema(23, model="23HS22-2804S").at(260 * mm, 0 * mm, 22 * mm, axis="-x")
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)
        slide = mech.Slide(self.table, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm,
                           carried=[self.nut, self.carriages], rides=[self.rails, self.screw])
        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.ends.bk, self.bf), coupler=self.coupler)
        self.drive = mech.Train([(pair, self.screw, slide)])
        self.port("drive", self.drive)
        self.port("motor", self.motor)


def test_a_train_whose_unit_sits_in_an_exported_child_is_exported(flat):
    """Batch 7 review: the I11 fix put the pair's parts in the export gate's list, so a Train whose BK10 sits in an
    exported child was refused at export ("which moves machine.axis.ends.bk") and the whole build with it."""
    class Machine(Assembly):
        def build(self):
            self.axis = EndsStage()

        def checks(self):
            yield mech.drives_ok(self.axis.motor, self.axis.drive, accel=1000 * mm / s ** 2, speed=100 * mm / s,
                              supply=48)

    result = build(Machine())
    assert result.ok, [(d.code, d.message) for d in result.diagnostics]
    got = {c.name: c for c in result.checks if c.name.startswith("drives")}
    assert [c.status for c in got.values()] == ["pass"] * 4, [c.message for c in got.values()]
    assert got["drives(axis.motor)"].measured.value == pytest.approx(flat["drives(motor)"].measured.value)


# --- R1 final review (batch 8): a drives Load on a sibling sub-assembly's part; the torque fix's lead advice ---


def test_a_drives_load_on_a_siblings_part_measures_as_on_the_slides_own():
    """Final review M5: the router's pattern, one cutting Load on the cutter's tip (in router.x.z) used for Y's drives
    declared at router level: the Load was resolved in the slide's sub-assembly, and all four results failed "not part
    of outer.a", speed and holding too, which never read it."""
    class Outer(Assembly):
        def build(self):
            self.a = Exported()
            self.tool = Table().at(0 * mm, 300 * mm, 0 * mm)

        def checks(self):
            a = self.a
            pair = mech.BallScrewPair(a.screw, a.nut, supports=(a.bk, a.bf), coupler=a.coupler)
            yield mech.drives_ok(a.motor, a.travel, via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48,
                              force=Load(self.tool.top, (30 * N, 0 * N, 0 * N)))

    got = _results(Outer())
    own = _results(type("A", (Axis,), {"force": lambda self: Load(self.table.top, (30 * N, 0 * N, 0 * N))})())
    assert [c.status for c in got.values()] == ["pass"] * 4, [c.message for c in got.values()]
    assert got["drives(a.motor)"].measured.value == pytest.approx(own["drives(motor)"].measured.value)
    assert "and 30N of external force along it" in got["drives(a.motor)"].message


def test_a_rotor_bound_short_torque_names_a_coarser_lead_that_passes():
    """Final review M6: at 24V the test axis' J_rotor·α is 51.5 of its 53.9N·mm a unit of S_f; the fix said "a finer
    lead", which turns the rotor faster and fails by more (and the SFU1204 is the catalogue's finest). It names the
    catalogue's coarser screw that passes, and that screw does."""
    short = _results(type("A", (Axis,), {"supply": 24})())["drives(motor)"]
    assert short.status == "fail" and "a finer lead" not in short.message, short.message
    assert ("a longer motor, less acceleration or a coarser lead (J·α is most of the torque: a coarser lead turns the "
            "rotor slower): an SFU1610 (600rpm at 100mm/s") in short.message, short.message
    assert "x4.8; its units a BK12 and a BF12)" in short.message and "SFU1605" not in short.message, short.message
    named = _results(type("A", (Axis,), {"supply": 24, "screw_name": "SFU1610", "units": ("BK12", "BF12"),
                                         "bore": 10 * mm})())["drives(motor)"]
    assert named.status == "pass" and named.measured.to(N * mm) == pytest.approx(71.5, abs=0.5), named.message


def test_a_force_bound_short_torque_past_the_curves_corner_names_a_coarser_lead():
    """Final review (batch 8 minor): _short named "a finer lead" whenever F·l/(2πη) outweighed J·α. At 24V and
    100mm/s the SFU1204 turns 1500rpm, past the curve's corner (read as 1/speed): a finer lead turns it faster and
    loses more torque than the lead saves (the margin falls), so a coarser lead is named, and why."""
    short = _results(type("A", (Axis,), {"supply": 24, "force": 150 * N})())["drives(motor)"]
    assert short.status == "fail" and "a longer motor, a finer lead" not in short.message, short.message
    assert ("a longer motor, less acceleration or a coarser lead (past the pull-out curve's corner at 1500rpm: a finer lead turns the motor faster, where "
            "it loses more torque than the lead saves)") in short.message, short.message
    slow = _results(type("A", (Axis,), {"supply": 48, "speed": 20 * mm / s, "force": 1500 * N})())["drives(motor)"]
    assert slow.status == "fail" and "a longer motor, a finer lead" in slow.message, slow.message
    assert "coarser" not in slow.message, slow.message


def test_a_counterbalance_at_either_printed_end_of_the_band_holds():
    """Final review carry-over 5: the band's printed ends rounded outward (12.48N printed 12.5N), so a counterbalance
    at a printed figure fell or rose. They round inward: each printed end holds."""
    import re

    c = _results(type("U", (Up,), {"counter": 10 * N})())["drives(motor): holding"]
    lo, hi = (float(v) for v in re.search(r"one from ([\d.]+)N to ([\d.]+)N holds it", c.message).groups())
    for end in (lo, hi):
        held = _results(type("U", (Up,), {"counter": end * N})())["drives(motor): holding"]
        assert held.warns is None and held.message.startswith("held when unpowered"), (end, held.message)


def test_a_screw_pairs_supports_take_a_part_pattern_as_slide_takes_one():
    """Final review carry-over 6: supports= refused a PartPattern (self.blocks = PillowBlock(...).at_each(...)) where
    Slide expands one; it is its instances. A value that is no part, pattern, list or tuple names tuple(...)."""
    from aicad.kits.mech import GearError

    stand = type("L", (LeadStand,), {"count": 2})().record()
    pair = mech.LeadScrewPair(stand.screw, stand.nut, supports=stand.blocks)
    assert pair.supports == tuple(stand.blocks.instances)
    with pytest.raises(GearError) as exc:
        mech.LeadScrewPair(stand.screw, stand.nut, supports=(b for b in stand.blocks.instances))
    assert "supports=(self.bk, self.bf), or tuple(...) of them" in exc.value.message, exc.value.message


def test_a_gas_spring_s_rise_over_the_stroke_is_read_at_both_ends():
    """Fab gaps 2026-11-07: `counter=(least, most)`, a gas spring's F1 extended to F2 compressed. One within the
    guides' friction of the weight at its least but over it at its most lifts the table at that end, warned; a
    single value reads as before."""
    one = _results(type("U", (Up,), {"counter": (10.1 * N, 10.1 * N)})())["drives(motor): holding"]
    assert one.warns is None, one.message
    ranged = _results(type("U", (Up,), {"counter": (10.1 * N, 13.1 * N)})())
    c = ranged["drives(motor): holding"]
    assert c.warns == "backdrives" and "rises when unpowered: the counterbalance's 13.1N (its 10.1N to 13.1N over " \
        "the stroke" in c.message, c.message
    assert {i.name for i in c.inputs} >= {"counter", "counter most"}
    assert "against a 10.1N to 13.1N counterbalance" in ranged["drives(motor)"].message


@pytest.mark.parametrize("bad", [(10 * N,), (12 * N, 10 * N), (10 * N, float("inf") * N), (1 * N, 2 * N, 3 * N)])
def test_a_counter_range_is_two_forces_least_first(bad):
    from aicad.errors import AicadError

    a = Axis().record()
    with pytest.raises(AicadError) as exc:
        mech.drives_ok(a.motor, a.slide(), via=mech.BallScrewPair(a.screw, a.nut), accel=1000 * mm / s ** 2,
                    speed=100 * mm / s, supply=48, counter=bad)
    assert exc.value.code == "bad-check-args" and "counter" in exc.value.message, exc.value.message
