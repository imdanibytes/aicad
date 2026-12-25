"""holds through exports (A1 spec §4): the help's tower on its base, the tower inside a sub-assembly that exports it,
the base at the machine's level: the path, its joint across the two levels, the load on an exported part's port and
the support read as the flat stand's; an unexported path part is refused naming the port to add."""
import sys
import types

import pytest

from aicad import Assembly, N, build, mm
from aicad.kits.structure import Load, Support, holds_ok
from aicad.profile import Profile
from aicad.kits.structure.structure_help import STRUCTURE_EXAMPLE

PETG = Profile(process="fdm", material="petg")


@pytest.fixture(scope="module")
def example():
    module = types.ModuleType("a1_tower")
    exec(compile(STRUCTURE_EXAMPLE, "a1_tower.py", "exec"), module.__dict__)
    sys.modules["a1_tower"] = module
    yield module
    del sys.modules["a1_tower"]


def _holds(result):
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    return c


def test_holds_across_two_levels_reads_as_the_flat_stand(example):
    class Mast(Assembly):
        def build(self):
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)
            self.port("tower", self.tower)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Mast()

        def checks(self):
            yield holds_ok(self.mast.tower, self.base, loads=Load(self.mast.tower.top, (-10 * N, 0 * N, 0 * N),
                                                                 kind="short"),
                        supports=Support(self.base.end, "fixed"), deflection=3 * mm)

    flat, nested = _holds(build(example.Stand(), PETG)), _holds(build(Site(), PETG))
    assert nested.status == flat.status == "pass", (nested.message, flat.message)
    assert nested.name == "holds(mast.tower, base)"
    assert nested.measured.value == pytest.approx(flat.measured.value, rel=1e-9)
    assert nested.message.replace("mast.tower", "tower") == flat.message, (nested.message, flat.message)


def test_an_unexported_path_part_is_refused_naming_the_port(example):
    class Quiet(Assembly):
        def build(self):
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Quiet()

        def checks(self):
            yield holds_ok(self.mast.tower, self.base, loads=Load(self.base.end, (0 * N, 0 * N, -1 * N)),
                        supports=Support(self.base.end, "fixed"))

    c = _holds(build(Site(), PETG))
    assert c.status == "fail" and c.code == "encapsulation"
    assert 'add self.port("tower", self.tower) in Quiet.build()' in c.message, c.message


# --- the A1 batch's F2 (the Task 7 review's I1-I4): a part port by another name or re-exported, a direct-child
# sub-assembly on the path or as a support, belts named by path, and the loads export-checked ------------------------


def _stand(example, check):
    """The help's stand with `check(self)` as its holds."""
    return type("Stand", (example.Stand,), {"checks": lambda self: (yield check(self))})()


def _push(port):
    return Load(port, (-10 * N, 0 * N, 0 * N), kind="short")


@pytest.fixture(scope="module")
def flat(example):
    return _holds(build(example.Stand(), PETG))


def test_a_part_port_by_another_name_or_re_exported_is_a_path_part(example, flat):
    class Renamed(Assembly):
        def build(self):
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)
            self.port("t", self.tower)

    class Wrap(Assembly):  # two levels: the tower re-exported a level up
        def build(self):
            self.mast = Renamed()
            self.port("tower", self.mast.t)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Renamed()

        def checks(self):
            yield holds_ok(self.mast.t, self.base, loads=_push(self.mast.t.top),
                        supports=Support(self.base.end, "fixed"), deflection=3 * mm)

    class Deep(Assembly):
        def build(self):
            self.base = example.Base()
            self.wrap = Wrap()

        def checks(self):
            yield holds_ok(self.wrap.tower, self.base, loads=_push(self.wrap.tower.top),
                        supports=Support(self.base.end, "fixed"), deflection=3 * mm)

    for cls, path in ((Site, "mast.tower"), (Deep, "wrap.mast.tower")):
        c = _holds(build(cls(), PETG))
        assert c.status == "pass" and c.name == f"holds({path}, base)", (c.name, c.message)
        assert c.measured.value == pytest.approx(flat.measured.value, rel=1e-9)
        assert c.message.replace(path, "tower") == flat.message, c.message


def test_a_support_on_a_part_port_holds_the_path_as_on_the_part(example):
    class Renamed(Assembly):
        def build(self):
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)
            self.port("t", self.tower)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Renamed()

        def checks(self):
            yield holds_ok(self.base, loads=Load(self.base.end, (0 * N, 0 * N, -10 * N), kind="short"),
                        supports=Support(self.mast.t, "fixed"))

    flat = _holds(build(_stand(example, lambda s: holds_ok(
        s.base, loads=Load(s.base.end, (0 * N, 0 * N, -10 * N), kind="short"), supports=Support(s.tower, "fixed"))),
        PETG))
    c = _holds(build(Site(), PETG))
    assert flat.status == "pass", flat.message
    assert c.status == "pass" and c.measured.value == pytest.approx(flat.measured.value, rel=1e-9), c.message
    assert c.message.replace("mast.tower", "tower") == flat.message, (c.message, flat.message)


def test_a_direct_child_sub_assembly_on_the_path_stands_for_its_parts(example, flat):
    class Mast(Assembly):
        def build(self):
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)
            self.port("tower", self.tower)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Mast()

        def checks(self):
            yield holds_ok(self.mast, self.base, loads=_push(self.mast.tower.top),
                        supports=Support(self.base.end, "fixed"), deflection=3 * mm)

    c = _holds(build(Site(), PETG))
    assert c.status == "pass" and c.name == "holds(mast, base)", c.message
    assert c.measured.value == pytest.approx(flat.measured.value, rel=1e-9)
    assert c.message.replace("mast.tower", "tower") == flat.message, c.message


def test_a_direct_child_sub_assembly_as_a_support_holds_where_its_parts_join(example):
    class Plinth(Assembly):
        def build(self):
            self.base = example.Base()

    class Site(Assembly):
        def build(self):
            self.plinth = Plinth()
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)

        def checks(self):
            yield holds_ok(self.tower, loads=_push(self.tower.top), supports=Support(self.plinth, "fixed"))

    flat = _holds(build(_stand(example, lambda s: holds_ok(s.tower, loads=_push(s.tower.top),
                                                        supports=Support(s.base, "fixed"))), PETG))
    c = _holds(build(Site(), PETG))
    assert flat.status == "pass", flat.message
    assert c.status == "pass" and c.measured.value == pytest.approx(flat.measured.value, rel=1e-9), c.message
    assert c.message.replace("plinth.base", "base") == flat.message, (c.message, flat.message)


def test_a_load_on_an_unexported_part_is_refused_naming_the_port(example):
    class Quiet(Assembly):
        def build(self):
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Quiet()

        def checks(self):
            yield holds_ok(self.base, loads=Load(self.mast.tower.top, (0 * N, 0 * N, -50 * N)),
                        supports=Support(self.base.end, "fixed"))

    c = _holds(build(Site(), PETG))
    assert c.status == "fail" and c.code == "encapsulation", c.message
    assert 'add self.port("tower", self.tower) in Quiet.build()' in c.message, c.message


def test_a_belt_in_loads_is_export_checked_and_may_come_through_its_port(example):
    from tests.mech.test_belt_motion import Axis

    class Band(Axis):
        def build(self):
            super().build()
            self.port("band", self.belt)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.quiet = Axis().at(0 * mm, 200 * mm, 0 * mm)
            self.axis = Band().at(0 * mm, 400 * mm, 0 * mm)

        def checks(self):
            yield holds_ok(self.base, loads=self.quiet.belt, supports=Support(self.base.end, "fixed"), name="quiet")
            yield holds_ok(self.base, loads=self.axis.band, supports=Support(self.base.end, "fixed"), name="band")

    checks = {c.name: c for c in build(Site(), PETG).checks}
    quiet, band = checks["quiet"], checks["band"]
    assert quiet.status == "fail" and quiet.code == "encapsulation", quiet.message
    assert 'add self.port("belt", self.belt) in Axis.build()' in quiet.message, quiet.message
    # R1 batch 9: through its port the belt is accepted (no encapsulation); its pulls never reach base, which failed
    # to pass "nothing to hold"
    assert band.status == "fail" and band.code == "bad-load", band.message
    assert band.message.startswith("no load reaches the path: "), band.message


@pytest.fixture(scope="module")
def two_axes():
    """examples/plotter_axis's axis placed twice, each exporting its holds' parts and its belt: each copy's holds, at
    the machine, names its belt by its path."""
    from pathlib import Path

    from aicad.project import load_part_class

    PlotterAxis = load_part_class("parts/axis.py:PlotterAxis",
                                  root=Path(__file__).parents[2] / "examples" / "plotter_axis")

    class Exported(PlotterAxis):
        def build(self):
            super().build()
            for name in ("bridge", "rods", "mount", "base", "belt"):
                self.port(name, getattr(self, name))

        def checks(self):
            return iter(())

    class Machine(Assembly):
        def build(self):
            self.x = Exported()
            self.y = Exported().at(0 * mm, 300 * mm, 0 * mm)

        def checks(self):
            for a in (self.x, self.y):
                yield holds_ok(a.bridge, a.rods, a.mount, loads=a.belt, supports=Support(a.base))

    flat = [c for c in build(PlotterAxis(), PETG).checks if c.name.startswith("holds")]
    return flat[0], [c for c in build(Machine(), PETG).checks if c.name.startswith("holds")]


def test_two_copies_name_their_belts_by_path(two_axes):
    flat, copies = two_axes
    assert "belt's tension" in flat.message, flat.message
    for c, at in zip(copies, ("x", "y")):
        assert c.status == flat.status, c.message
        assert f"{at}.belt's tension" in c.message, c.message
        assert any(i.name.startswith(f"{at}.belt slack") for i in c.inputs) or not any(
            "slack" in i.name for i in flat.inputs)
        assert c.measured.value == pytest.approx(flat.measured.value, rel=1e-6)
        names = [i.name for i in c.inputs]
        assert names and all(f"{'y' if at == 'x' else 'x'}." not in n for n in names), names


def test_a_load_on_a_sub_assemblys_own_port_lands_on_its_unit_there(example, flat):
    from aicad import Datum

    class Mast(Assembly):  # its own frame port where the tower's top is: the load on the tower, as flat
        def build(self):
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)
            self.tip = Datum.frame(at=(50 * mm, 0 * mm, 90 * mm), normal="+x")
            self.port("top", self.tip)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Mast()

        def checks(self):
            yield holds_ok(self.mast, self.base, loads=_push(self.mast.top), supports=Support(self.base.end, "fixed"),
                        deflection=3 * mm)

    c = _holds(build(Site(), PETG))
    assert c.status == "pass" and c.measured.value == pytest.approx(flat.measured.value, rel=1e-9), c.message


def test_a_forwarded_port_lands_on_its_own_part_not_a_neighbour_touching_it(example, flat):
    """A1 final fixes (carry-over 12): a load (and a support) on a port forwarded up from the tower lands on the
    tower, the part the port is declared on, though a cap touching the tower's face at the port, listed first, is as
    near to it."""
    from aicad import Box, Part

    class Cap(Part):
        process = "fdm"
        material = "petg"

        def build(self):
            self.block = Box(10 * mm, 20 * mm, 12 * mm).at(15 * mm, 0 * mm, 74 * mm)  # x 10 to 20: on the column's +x

    class Capped(Assembly):
        def build(self):
            self.cap = Cap().at(40 * mm, 0 * mm, 10 * mm)
            self.tower = example.Tower().at(40 * mm, 0 * mm, 10 * mm)
            self.port("tower", self.tower)
            self.port("top", self.tower.top)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Capped()

        def checks(self):
            yield holds_ok(self.mast.tower, self.base, loads=_push(self.mast.top),
                        supports=Support(self.base.end, "fixed"), deflection=3 * mm, name="load")
            yield holds_ok(self.base, loads=_push(self.base.end), supports=Support(self.mast.top, "fixed"),
                        name="support")

    from aicad.kernel.loads import user_force
    from aicad.kernel.units import view

    result = build(Site(), PETG)
    checks = {c.name: c for c in result.checks}
    c = checks["load"]
    assert c.status == "pass" and c.measured.value == pytest.approx(flat.measured.value, rel=1e-9), c.message
    assert "its part mast.cap is not on the path" not in checks["support"].message, checks["support"].message
    site = result.built.part
    assert user_force(view(result.built), _push(site.mast.top), "push").part == "mast.tower"


def test_a_turned_sub_assembly_reads_as_the_flat_stand(example, flat):
    from aicad import deg

    class Turned(Assembly):  # turned 90deg, its tower turned back inside: the tower where the flat stand's stands
        def build(self):
            self.tower = example.Tower().at(0 * mm, -40 * mm, 10 * mm, turn=-90 * deg)
            self.port("tower", self.tower)

    class Site(Assembly):
        def build(self):
            self.base = example.Base()
            self.mast = Turned().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield holds_ok(self.mast.tower, self.base, loads=_push(self.mast.tower.top),
                        supports=Support(self.base.end, "fixed"), deflection=3 * mm)

    c = _holds(build(Site(), PETG))
    assert c.status == flat.status, c.message
    assert c.measured.value == pytest.approx(flat.measured.value, rel=1e-5), c.message


def test_ties_within_float_noise_keep_their_order():
    """The Task 7 review's minor 4: a turned twin's figures agree to about 1e-6, so its message must not pick another
    joint or bound on the noise: the most-turned order and the worst reading keep the first of equals."""
    from types import SimpleNamespace

    import numpy as np

    from aicad.kits.structure.kernel.structure_readings import _more, _turned

    u = np.zeros((6, 6))
    u[3, 5], u[5, 5] = 0.01, 0.01 * (1 + 1e-8)  # two joints turned alike, the second by a hair more
    model = SimpleNamespace(members={}, joints=[SimpleNamespace(nodes=(2, 3), name="tile_c–arm_r"),
                                                SimpleNamespace(nodes=(4, 5), name="xmount–arm_r")])
    assert [w for _, w in _turned(model, None, SimpleNamespace(u=u))] == ["the joint tile_c–arm_r",
                                                                          "the joint xmount–arm_r"]
    assert not _more(1.55 * (1 + 1e-8), 1.55) and _more(1.56, 1.55)
