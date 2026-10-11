"""holds through exports (A1 spec §4): the help's tower on its base, the tower inside a sub-assembly that exports it,
the base at the machine's level: the path, its joint across the two levels, the load on an exported part's port and
the support read as the flat stand's; an unexported path part is refused naming the port to add."""
import sys
import types

import pytest

from aicad import Assembly, Load, N, Support, build, deg, holds, mm
from aicad.profile import Profile
from aicad.structure.help import STRUCTURE_EXAMPLE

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
            yield holds(self.mast.tower, self.base, loads=Load(self.mast.tower.top, (-10 * N, 0 * N, 0 * N),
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
            yield holds(self.mast.tower, self.base, loads=Load(self.base.end, (0 * N, 0 * N, -1 * N)),
                        supports=Support(self.base.end, "fixed"))

    c = _holds(build(Site(), PETG))
    assert c.status == "fail" and c.code == "encapsulation"
    assert 'add self.port("tower", self.tower) in Quiet.build()' in c.message, c.message
