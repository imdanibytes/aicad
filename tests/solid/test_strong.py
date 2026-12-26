"""`solid.strong_ok` read from a design: its loads from the assembly's `sims()`, its parts' highest stress against beam
theory, and the stresses it must refuse to read."""
import math
from types import SimpleNamespace

import pytest

from aicad import Assembly, Box, Datum, Holes, Hz, MPa, N, Part, Phase, Sim, build, deg, g, given, hole, limit, mm, rpm
from aicad.catalog import M8
from aicad.kits import mech, solid
from aicad.analysis.kernel.mesher import MeshRefused
from aicad.kits.solid.kernel import steady_solved, study
from aicad.kits.solid.mode_shapes import Mode
from aicad.kits.solid.steady import SolidModes
from aicad.parts import Screw
from aicad.strength import fatigue

LONG, WIDE, DEEP, LOAD = 80.0, 10.0, 12.0, 400.0
BEAM = 250 / (6 * LOAD * LONG / (WIDE * DEEP**2))  # steel's yield over the stress at the bar's root


class Arm(Part):
    """A bar held at its left end and pushed down at its right."""

    material = "steel"
    process = "cnc"

    def build(self):
        self.bar = Box(LONG * mm, WIDE * mm, DEEP * mm)
        self.port("root", self.bar.left)
        self.port("tip", self.bar.right)


class Stepped(Arm):
    """The same bar with a block on it: a sharp inside corner in its stretched side."""

    def build(self):
        super().build()
        self.block = Box(20 * mm, WIDE * mm, 10 * mm).at(-20 * mm, 0 * mm, DEEP * mm)


class Rig(Assembly):
    Arm = Arm
    margin = 1.5

    def build(self):
        self.arm = self.Arm()

    def sims(self):
        yield Sim("pushed", given(self.arm.tip, force=(0 * N, 0 * N, -LOAD * N)))

    def checks(self):
        yield solid.strong_ok(self.arm, held=[self.arm.root], margin=self.margin, name="strong")


def strong(rig):
    result = build(rig, level="heavy", only=["strong"])
    assert len(result.checks) == 1, result.diagnostics
    return result.checks[0]


def test_a_bent_bar_reads_as_beam_theory_and_is_held_to_its_yield():
    check = strong(Rig())
    assert check.passed, check.message
    assert check.measured == pytest.approx(BEAM, rel=0.05)  # read a little way off the edge that is held
    tight = type("Rig", (Rig,), {"margin": 1.05 * check.measured})
    assert strong(tight()).code == "over-stressed"


def test_a_sharp_corner_that_would_decide_it_is_not_read():
    check = strong(type("Rig", (Rig,), {"Arm": Stepped, "margin": 0.95 * BEAM})())
    assert check.code == "stress-unresolved" and "sharp inside corner" in check.message


class Shaken(Rig):
    """The bar pushed down and up by the same: its stress swings by all of it either way, about nothing."""

    endurance = 200

    def sims(self):
        yield Sim("shaken", phases=[Phase(way, given(self.arm.tip, force=(0 * N, 0 * N, by * LOAD * N)))
                                    for way, by in (("down", -1), ("up", 1))])

    def checks(self):
        yield solid.strong_ok(self.arm, held=[self.arm.root], margin=1.2, endurance=self.endurance * MPa, name="strong")


def test_a_swing_between_two_states_is_held_to_what_the_part_bears_endlessly():
    check = strong(Shaken())
    assert check.passed and check.measured == pytest.approx(BEAM * 200 / 250, rel=0.05), check.message
    check = strong(type("Rig", (Shaken,), {"endurance": 120})())
    assert check.code == "over-stressed" and "endlessly" in check.message


def test_a_finish_lowers_what_the_material_bears_endlessly():
    class Finished(Shaken):
        def checks(self):
            yield solid.strong_ok(self.arm, held=[self.arm.root], margin=1.0, surface="machined", name="strong")

    check = strong(Finished())
    bears = fatigue.fatigue_strength("steel", 1e6, surface="machined", load="bending")
    assert check.measured == pytest.approx(BEAM * bears / 250, rel=0.05), check.message


def test_a_swing_nothing_is_said_of_is_named_as_not_read():
    class Unsaid(Shaken):
        def checks(self):
            yield solid.strong_ok(self.arm, held=[self.arm.root], name="strong")

    assert any(i.name == "fatigue" and "not read" in str(i.value) for i in strong(Unsaid()).inputs)


class Post(Part):
    material = "steel"
    process = "cnc"

    def build(self):
        self.plate = Box(20 * mm, 20 * mm, 5 * mm)


class Blade(Part):
    """A bar that turns about a pin through its middle."""

    material = "steel"
    process = "cnc"

    def build(self):
        self.bar = Box(200 * mm, 20 * mm, 6 * mm)
        self.eye = Holes(hole.bore(8 * mm)).through(self.bar.top)


class Spun(Assembly):
    rpm = 3000

    def build(self):
        self.post, self.blade = Post(), Blade().at(0 * mm, 0 * mm, 8 * mm)
        self.turning = mech.Linkage(self.post, [mech.LinkPin("eye", self.post, (0, 0), self.blade, (0, 0))], drive="eye",
                                    range=(-180 * deg, 180 * deg))

    def sims(self):
        yield Sim("spun", given(self.turning, speed=self.rpm * rpm, turn=30 * deg))

    def checks(self):
        yield solid.strong_ok(self.blade, moves_with=self.turning, margin=1.0, name="strong")


def test_a_linkages_speed_given_by_a_sim_loads_the_part_that_moves_with_it():
    slow, fast = strong(Spun()), strong(type("Rig", (Spun,), {"rpm": 6000})())
    assert slow.measured == pytest.approx(4 * fast.measured, rel=0.03), (slow.message, fast.message)
    middle = 7.85e-9 * (3000 / 60 * 2 * math.pi) ** 2 * 100 ** 2 / 2  # a plain spinning bar's pull at its middle, MPa
    assert 2.0 < 250 / slow.measured / middle < 6.0  # and the eye's own raised stress on it


def test_a_given_of_a_linkage_that_is_no_such_thing_is_refused():
    class Slid(Spun):
        def sims(self):
            yield Sim("spun", given(self.turning, speed=5 * mm))

    result = build(Slid(), only=["sim"])
    assert any("given speed" in str(d) for d in (*result.checks, *result.diagnostics)), result.diagnostics


PULL = 5000.0


class Base(Part):
    material = "steel"
    process = "cnc"

    def build(self):
        self.block = Box(24 * mm, 24 * mm, 16 * mm)
        self.port("foot", self.block.bottom)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 16 * mm), normal="+z")
        self.tap = Holes(hole.tapped(M8, thread_length=13 * mm), depth=15 * mm).through(self.top)


class Lid(Part):
    material = "steel"
    process = "cnc"

    def build(self):
        self.plate = Box(24 * mm, 24 * mm, 8 * mm).at(0 * mm, 0 * mm, 16 * mm)
        self.port("face", self.plate.top)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 24 * mm), normal="+z")
        self.hole = Holes(hole.clearance(M8)).through(self.top)


class Bolted(Assembly):
    """A lid screwed down on a block and pulled off it with less than the screw's clamp."""

    preload = 8000 * N

    def build(self):
        self.base = Base()
        self.lid = Lid()
        self.screw = Screw("ISO 4017 M8", length=20 * mm).at(0 * mm, 0 * mm, 24 * mm, axis="-z")

    def sims(self):
        yield Sim("pulled", given(self.lid.face, force=(0 * N, 0 * N, PULL * N)))

    def checks(self):
        yield solid.strong_ok(self.base, self.lid, self.screw, held=[self.base.foot], preload=self.preload,
                              margin=1.2, name="strong")


@pytest.mark.slow
def test_a_lid_pulled_with_less_than_its_screw_s_clamp_stays_down_and_the_screw_feels_a_part_of_it(monkeypatch):
    monkeypatch.setattr(study, "MESHES", 1)  # the pulls settle on any mesh; the peaks are not what is asked
    check = strong(Bolted())
    pulls = {i.name: i.value for i in check.inputs if i.name.startswith("screws' pull")}
    clamp, pulled = (float(v.removesuffix("kN")) for v in pulls.values())
    assert clamp == pytest.approx(8.0, abs=0.13)  # CLAMPED, and the tenth it is written to
    assert clamp < pulled < clamp + 0.5 * PULL / 1000  # the plates, stiffer than the screw, give up the rest
    assert check.passed, check.message


def test_screws_that_join_the_parts_need_their_clamp_said():
    result = build(type("Rig", (Bolted,), {"preload": None})(), level="heavy", only=["strong"])
    assert "preload=" in str(result.checks[0].message if result.checks else result.diagnostics)


class Strut(Arm):
    """A long thin bar pushed along its length."""

    def build(self):
        self.bar = Box(200 * mm, 12 * mm, 8 * mm)
        self.port("root", self.bar.left)
        self.port("tip", self.bar.right)


E_STEEL, STRUT_I, STRUT_A = 200000.0, 12 * 8 ** 3 / 12, 96
EULER = math.pi ** 2 * E_STEEL * STRUT_I / (4 * 200 ** 2)
NOTE = 1.87510 ** 2 / (2 * math.pi) * math.sqrt(E_STEEL * STRUT_I / (7.85e-9 * STRUT_A * 200 ** 4))


class Pushed(Assembly):
    least_hz, least_factor = 0.9 * NOTE, 0.9 * EULER / 1000

    def build(self):
        self.strut = Strut()
        limit(self, "first_mode", at_least=self.least_hz * Hz)
        limit(self, "buckling_factor", at_least=self.least_factor)

    def sims(self):
        for load in (1000, 2000):
            yield Sim(f"{load}N", given(self.strut.tip, force=(-load * N, 0 * N, 0 * N)))

    def checks(self):
        yield solid.modes(self.strut, held=[self.strut.root], name="rings")
        yield solid.buckling(self.strut, held=[self.strut.root], name="buckles")


def test_a_struts_first_note_and_buckling_load_are_limits_a_design_states():
    result = build(Pushed(), level="heavy")
    got = {c.name: c for c in result.checks}
    assert got["rings"].measured == pytest.approx(NOTE, rel=0.02), got
    assert got["buckles in '1000N'"].measured == pytest.approx(EULER / 1000, rel=0.02), got
    assert got["buckles in '2000N'"].measured == pytest.approx(EULER / 2000, rel=0.02), got
    broken = {c.name for c in result.checks if not c.passed}
    assert broken == {n for n in got if "buckling_factor" in n and "2000N" in n}, [(c.name, c.message) for c in result.checks]


class Half(Part):
    """Half the length of the bar `Arm` draws."""

    material, process = "steel", "cnc"

    def build(self):
        self.bar = Box(LONG / 2 * mm, WIDE * mm, DEEP * mm)
        self.port("root", self.bar.left)
        self.port("tip", self.bar.right)


class Glued(Assembly):
    """The bar in two halves, end to end."""

    apart = 0.0

    def build(self):
        self.near = Half().at(-LONG / 4 * mm, 0 * mm, 0 * mm)
        self.far = Half().at((LONG / 4 + self.apart) * mm, 0 * mm, 0 * mm)

    def sims(self):
        yield Sim("pushed", given(self.far.tip, force=(0 * N, 0 * N, -LOAD * N)))

    def checks(self):
        yield solid.strong_ok(self.near, self.far, held=[self.near.root], as_one=[(self.near, self.far)], margin=1.5,
                              name="strong")


def test_parts_said_to_be_one_carry_as_the_whole_bar_does():
    check = strong(Glued())
    assert check.passed, check.message
    assert check.measured == pytest.approx(BEAM, rel=0.05)


def test_parts_said_to_be_one_that_do_not_touch_are_refused():
    check = strong(type("Glued", (Glued,), {"apart": 1.0})())
    assert check.code == "not-solved" and "touches none" in check.message


class Rung(Rig):
    """The bar's first mode."""

    def sims(self):
        return ()

    def checks(self):
        yield solid.modes(self.arm, held=[self.arm.root], name="strong")


LIGHT = 3.516 / (2 * math.pi) * WIDE / LONG**2 * math.sqrt(210000 / 12 / 7.85e-9)  # a cantilever's, its thinner way


def test_a_part_rings_with_the_weight_it_says_it_has():
    laden = type("Laden", (Arm,), {"weighs": 4 * LONG * WIDE * DEEP * 7.85e-3 * g})
    heavy = strong(type("Rung", (Rung,), {"Arm": laden})()).measured
    light = strong(Rung()).measured
    assert light == pytest.approx(LIGHT, rel=0.05)
    assert heavy == pytest.approx(light / 2, rel=0.01)


@pytest.mark.parametrize("figures, solved, read", [
    ([100.0, 99.0], 2, (100.0, 99.0)),  # two in a row agree: no finer mesh is solved (#345)
    ([120.0, 104.0, 100.0, 99.5], 4, (100.0, 99.5)),
    ([MeshRefused("too coarse"), 100.0, 99.0], 3, (100.0, 99.0)),
    ([100.0, 90.0, MeshRefused("too fine")], 3, (100.0, 90.0)),
    ([100.0, 90.0, 80.0, 70.0], 4, (80.0, 70.0))])  # never settled: the band says so
def test_a_first_mode_is_solved_on_finer_meshes_until_two_agree(monkeypatch, figures, solved, read):
    left, gripped = iter(figures), []

    def on_a_mesh(*_, before):
        got, ends = next(left), before is None
        gripped.append((got, ends))
        if isinstance(got, Exception):
            raise got
        return [Mode(got, reach=(0.5, 2.0) if ends else (1.0, 1.0))]

    monkeypatch.setattr(steady_solved, "_on_a_mesh", on_a_mesh)
    decl = object.__new__(SolidModes)
    object.__setattr__(decl, "name", "rings")
    asked = SimpleNamespace(bolted=(), bodies=(), held=())
    (((coarse, fine, _, reach, *_),), *_), _ = steady_solved._figures(SimpleNamespace(part=SimpleNamespace(path="rig")), decl, asked, None, [])
    assert (coarse, fine) == read and len(list(left)) == len(figures) - solved
    # how far its bolts' grip moves it is asked until a mesh has solved, and no more
    assert reach == (0.5, 2.0) and [got for got, ends in gripped if ends and not isinstance(got, Exception)] == \
        [next(f for f in figures if not isinstance(f, Exception))]
