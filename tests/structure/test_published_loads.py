"""What loads and stiffens a frame is published by its part or its check (`aicad.strength.loading`,
`aicad.strength.frame_springs`), never named by `holds_ok`: a rope, a hoist and a spring strut the core has never heard
of, as a kit would add them, load and hold a frame as a belt, a drive and a carriage do."""
from dataclasses import dataclass

import numpy as np
import pytest

from aicad import Assembly, Box, Datum, N, Part, build, mm
from aicad.checks import PASS, Declaration, Measured
from aicad.core.graph import ModelError
from aicad.kernel.evaluate import port_frame
from aicad.kernel.loads import child_of
from aicad.kernel.measure import check_result
from aicad.kit import Kit, KitError
from aicad.profile import Profile
from aicad.strength import frame_springs
from aicad.kits.structure import Load, Support, holds_ok
from aicad.strength.frame_springs import FrameSpring, FrameSprings, Rated
from aicad.strength.loading import Acting, Loading, PointLoad
from aicad.strength.springs import Band

SOLID = Profile(process="fdm", material="petg", sections={"fdm": {"infill": 1.0}})
E = 1500.0  # MPa, PETG's
PULL = 2.0  # N


def pull(node, rope, reader) -> Acting:
    """The rope's pull on what each of its ends is tied to, toward the other end."""
    a, b = (np.asarray(port_frame(node.whole or node, p).origin, float) for p in rope.ends)
    along = (b - a) / np.linalg.norm(b - a)
    name = child_of(node, rope)
    forces = [PointLoad(child_of(node, p.owner), at, way * PULL * along, np.zeros(3), "sustained", name,
                        f"{name}'s end at {p}") for p, at, way in zip(rope.ends, (a, b), (1.0, -1.0))]
    return Acting(f"{name}'s pull", "sustained", forces, name, PULL)


def snatch(node, hoist, reader) -> Acting:
    at = np.asarray(port_frame(node.whole or node, hoist.at).origin, float)
    return Acting("the hoist's snatch", "short", [PointLoad(child_of(node, hoist.at.owner), at,
                                                            np.array((0.0, 0.0, -3 * PULL)), np.zeros(3), "short",
                                                            "hoist", "the hoist's hook")])


class Rope(Part):
    process = "none"
    material = "petg"
    loading = Loading(f"{__name__}:pull", line=True)
    ends = ()

    def build(self):
        self.body = Box(2 * mm, 2 * mm, 60 * mm)


@dataclass(frozen=True, eq=False)
class Hoist(Declaration):
    measured_by = Measured(f"{__name__}:run_hoist")
    loading = Loading(f"{__name__}:snatch")

    at: object = None

    def default_name(self) -> str:
        return "hoist"


def run_hoist(node, decl, call):
    return check_result(node, decl, PASS, "lifts")


class Bar(Part):
    """A PETG bar along x, 100 x 10 x 10, a port at each end."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(100 * mm, 10 * mm, 10 * mm)
        self.root_at = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
        self.tip_at = Datum.frame(at=(50 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("root", self.root_at)
        self.port("tip", self.tip_at)


class Hung(Assembly):
    """A bar held at its root, a rope from its tip down to an eye under it, a hoist's hook on the tip."""

    loads = None

    def build(self):
        self.bar = Bar()
        self.eye = Bar().at(0 * mm, 0 * mm, -100 * mm)
        self.rope = Rope().at(50 * mm, 20 * mm, -80 * mm)
        self.rope.ends = (self.bar.tip, self.eye.tip)

    def checks(self):
        hoist = Hoist(at=self.bar.tip)
        yield hoist
        yield holds_ok(self.bar, loads={"rope": self.rope, "hoist": hoist, None: None}[self.loads],
                       supports=Support(self.bar.root))


def _held(assembly):
    [found] = [c for c in build(assembly, SOLID).checks if c.name.startswith("holds")]
    return found


def _cases(c) -> set:
    return {i.name.split(" (")[1].split(", ")[0] for i in c.inputs if i.name.startswith("bar (")}


@pytest.mark.parametrize("loads, force", [("rope", PULL), ("hoist", 3 * PULL)])
def test_a_part_and_a_check_the_core_does_not_know_load_the_frame(loads, force):
    c = _held(type("Hung", (Hung,), {"loads": loads})())
    inertia, shear = 10 * 10 ** 3 / 12, 5 / 6 * E / 2.6 * 100
    assert c.passed, c.message
    assert c.measured.value == pytest.approx(force * 100 ** 3 / (3 * E * inertia) + force * 100 / shear, rel=0.01)
    assert _cases(c) == {{"rope": "rope's pull", "hoist": "the hoist's snatch"}[loads]}


def test_every_published_load_is_read_beside_the_weight_by_default():
    c = _held(Hung())
    assert c.passed and _cases(c) == {"rope's pull", "the weight", "the hoist's snatch"}, c.message
    assert "rope slack (rigid)" in {i.name for i in c.inputs}


def test_what_loads_nothing_is_refused_as_a_load():
    with pytest.raises(ModelError, match="a child that loads the frame") as err:
        holds_ok(Bar(), loads=Bar())
    assert err.value.code == "bad-load"


@dataclass(eq=False, kw_only=True)
class Strut(FrameSpring):
    kind = "strut"
    replaces = True

    def band(self, force: float = 1.0) -> Band:
        k = (1e3, 1e3, 1e3, 1e7, 1e7, 1e7)
        return Band(k, k, k, "typical", "a strut")

    def rated(self, force, case: str) -> Rated:
        across = float(abs(force[1]))
        return Rated(across / 10.0, f"{self.what} carries {across:.3g}N of its 10N", "a stiffer strut")


class Struts(FrameSprings):
    def on(self, node, graph, path: list, links: dict) -> list:
        x = np.eye(3)
        return [Strut(a=a, b=b, point=np.asarray(graph.link(a, b).contacts[0].centre, float),
                      rows=tuple(map(tuple, x)), what=f"the strut {a} to {b}") for a, b in links]


@pytest.mark.parametrize("force, holds", [(5, True), (20, False)])
def test_a_kits_spring_holds_two_parts_that_only_touch_and_is_rated_by_its_kit(monkeypatch, force, holds):
    class Struck(Assembly):
        def build(self):
            self.a = Bar()
            self.b = Bar().at(100 * mm, 0 * mm, 0 * mm)

        def checks(self):
            yield holds_ok(self.a, self.b, loads=Load(self.b.root, (0 * N, force * N, 0 * N), kind="short"),
                           supports=Support(self.a.root))

    assert _held(Struck()).code == "structure-unsolved"  # the contact alone holds nothing across it
    monkeypatch.setattr(frame_springs, "finders", lambda: (Struts(),))
    c = _held(Struck())
    assert "1 struts" in c.message and c.passed == holds, c.message
    assert holds or "the strut a to b carries 20N of its 10N" in c.message and "a stiffer strut" in c.message


def test_a_kits_frame_springs_are_names():
    assert Kit(name="struts", module=__name__, frame_springs=(f"{__name__}:Struts",)).frame_springs
    for bad in ((Struts,), ["a.b:c"], ("no colon",)):
        with pytest.raises(KitError, match="frame_springs"):
            Kit(name="struts", module=__name__, frame_springs=bad)
