"""holds() on small models (E1 Task 7, spec §3, §9.1, §9.2): a cantilever's tip within 1% of PL³/3EI + PL/κGA, a
stubby block outside the beam model, a tab across its layers failing where the same tab in them passes, a
mechanism named, the deflection limit, the bounds; a changed service_temp measured again, not replayed."""
import pytest

from aicad import Assembly, Box, Datum, N, Part, build, mm
from aicad.profile import Profile
from aicad.structure import Load, Support, holds

SOLID = Profile(process="fdm", material="petg", infill=1.0)  # no infill reduction: the textbook section
E, G = 1500.0, 1500.0 / 2.6


class Bar(Part):
    """A PETG bar along x (100 x 10 x 10 unless a subclass says), printed flat; ports at its ends."""

    process = "fdm"
    material = "petg"
    length, width, thickness = 100, 10, 10

    def build(self):
        self.body = Box(self.length * mm, self.width * mm, self.thickness * mm)
        mid = self.thickness / 2 * mm
        self.root_frame = Datum.frame(at=(-self.length / 2 * mm, 0 * mm, mid), normal="-x")
        self.tip_frame = Datum.frame(at=(self.length / 2 * mm, 0 * mm, mid), normal="+x")
        self.port("root", self.root_frame)
        self.port("tip", self.tip_frame)


def _check(assembly, profile=SOLID):
    result = build(assembly, profile)
    [found] = [c for c in result.checks if c.name.startswith("holds")]
    return found


class Cantilever(Assembly):
    load = 2.0

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -self.load * N), kind="short"),
                    supports=Support(self.bar.root, "fixed"))


def test_a_cantilevers_tip_is_pl3_over_3ei_plus_shear_within_1_percent():
    c = _check(Cantilever())
    I, A = 10 * 10 ** 3 / 12, 100.0
    expected = 2 * 100 ** 3 / (3 * E * I) + 2 * 100 / (5 / 6 * G * A)
    assert c.passed and c.measured.value == pytest.approx(expected, rel=0.01)
    assert "moves its loads" in c.message


class Stubby(Assembly):
    def build(self):
        self.block = type("Block", (Bar,), {"length": 15})()

    def checks(self):
        yield holds(self.block, loads=Load(self.block.tip, (0 * N, 0 * N, -10 * N), kind="short"),
                    supports=Support(self.block.root, "fixed"))


def test_a_stubby_block_is_not_a_beam():
    c = _check(Stubby())
    assert c.passed and c.warns == "needs-fea"
    assert "not a beam" in c.message and "needs FEA" in c.message and "block" in c.message


def _tab(across):
    class Tab(Bar):
        length, width, thickness = 40, 14, 6
        print_direction = across

    class Holder(Assembly):
        def build(self):
            self.tab = type("Tab14", (Tab,), {})()

        def checks(self):
            yield holds(self.tab, loads=Load(self.tab.tip, (0 * N, 0 * N, -30 * N), kind="short"),
                        supports=Support(self.tab.root, "fixed"))

    return Holder()


def test_a_tab_across_its_layers_fails_where_the_same_tab_in_them_passes():
    flat = _check(_tab((0, 0, 1)))  # printed flat: its bending stress runs along the layers
    upright = _check(_tab((1, 0, 0)))  # printed on its end: across them
    assert flat.passed, flat.message
    assert not upright.passed and "across the layers" in upright.message and "tab" in upright.message


class Loose(Assembly):
    """Two bars end to end, only touching: the second held by nothing across."""

    def build(self):
        self.a = Bar()
        self.b = Bar().at(100 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield holds(self.a, self.b, loads=Load(self.b.tip, (0 * N, 5 * N, 0 * N), kind="short"),
                    supports=Support(self.a.root, "fixed"))


def test_a_mechanism_is_named():
    c = _check(Loose())
    assert not c.passed and c.code == "structure-unsolved"
    assert "b is free to move along y" in c.message


def test_the_deflection_limit():
    class Limited(Cantilever):
        def checks(self):
            yield holds(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -2 * N), kind="short"),
                        supports=Support(self.bar.root, "fixed"), deflection=0.1 * mm)

    c = _check(Limited())
    assert not c.passed and "over 0.1mm" in c.message


class Column(Assembly):
    """The bar pushed endwise at its tip, held fixed at its root: a fixed-free strut (K 2.1)."""

    push = 150.0

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds(self.bar, loads=Load(self.bar.tip, (-self.push * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.bar.root, "fixed"))


def test_a_strut_buckles_by_euler():
    # π²·1500·833/(2.1·100)² = 280N; / 2.5 (short) = 112N
    c = _check(Column())
    assert not c.passed and "bar buckles" in c.message and "K 2.1" in c.message and "MechaniCalc" in c.message
    light = _check(type("Light", (Column,), {"push": 50.0})())
    assert light.passed, light.message


class Stepped(Bar):
    """A bar 10mm thick for 50mm, then 4mm thick for 50mm: a step in its section at the middle."""

    def build(self):
        self.thick = Box(50 * mm, 10 * mm, 10 * mm).at(-25 * mm, 0 * mm, 0 * mm)
        self.thin = Box(50 * mm, 10 * mm, 4 * mm).at(25 * mm, 0 * mm, 0 * mm)
        self.root_frame = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
        self.tip_frame = Datum.frame(at=(50 * mm, 0 * mm, 2 * mm), normal="+x")
        self.port("root", self.root_frame)
        self.port("tip", self.tip_frame)


def test_a_step_is_an_unrecognised_notch():
    class Holder(Assembly):
        def build(self):
            self.bar = Stepped()

        def checks(self):
            yield holds(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -0.2 * N), kind="short"),
                        supports=Support(self.bar.root, "fixed"))

    c = _check(Holder())
    assert c.passed and c.warns == "needs-fea" and "steps x" in c.message and "fillet" in c.message


RIG = '''
from aicad import Assembly, Box, Datum, N, Part, mm
from aicad.structure import Load, Support, holds


class Bar(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(100 * mm, 10 * mm, 10 * mm)
        self.root_frame = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
        self.tip_frame = Datum.frame(at=(50 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("root", self.root_frame)
        self.port("tip", self.tip_frame)


class Rig(Assembly):
    service_temp = TEMP  # the bar inherits it

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -2 * N), kind="short"),
                    supports=Support(self.bar.root, "fixed"))
'''


def test_a_changed_service_temp_checks_holds_again(tmp_path, monkeypatch):
    """The cached verdicts (`aicad.verdicts`) are keyed by the root's key, whose class state holds every class's
    `service_temp`: an ancestor's change misses, so holds is measured again at the new temperature (E1 Task 1's
    review: `service_temp` keyed where holds reads it)."""
    import aicad.kernel.structure as structure
    from aicad.cache import BuildCache
    from aicad.project import build_file

    ran, real = [], structure.measure_holds
    monkeypatch.setattr(structure, "measure_holds", lambda *a, **k: ran.append(1) or real(*a, **k))
    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text("")
    cache = BuildCache(None)

    def run(temp):
        (tmp_path / "parts" / "rig.py").write_text(RIG.replace("TEMP", temp))
        result = build_file("parts/rig.py:Rig", root=tmp_path, cache=cache)
        [c] = [c for c in result.checks if c.name.startswith("holds")]
        return c

    room = run("None")
    assert room.passed and room.warns is None and len(ran) == 1
    assert run("None").warns is None and len(ran) == 1  # a full hit: its verdicts replayed, holds not measured
    hot = run("55")
    assert len(ran) == 2 and hot.passed and hot.warns == "printed-near-heat" and "55°C" in hot.message
