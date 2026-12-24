"""`Solver(declared=True)` (analysis layer spec §2.8; the vibration kit's contract gap): a solver's plugin maker given
the declarations of the same checks() as a fifth argument, so a solve can read another check's arguments; a solver
without it is made with four, as ever. A kit of this file's own, registered for a block."""
from dataclasses import dataclass
from typing import ClassVar

import pytest

from aicad import Assembly, Box, Part, build, mm
from aicad import kit as registry
from aicad.analysis.entity_keys import PartKey
from aicad.analysis.facets import Facet
from aicad.analysis.kits import Solver
from aicad.kit import Kit
from aicad.analysis.plugin import FacetValue
from aicad.checks import PASS, Declaration, Measured
from aicad.errors import caller_source

SEEN: list = []


@dataclass(frozen=True)
class Count:
    scope: str
    n: int
    source: str | None = None
    name: ClassVar[str] = "sd.count"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("sd_count",)
    views: ClassVar[tuple] = ()

    def solve(self, view) -> dict:
        return {"sd_count": FacetValue({PartKey(self.scope): float(self.n)}, self.name)}


@dataclass(frozen=True, eq=False)
class CountAnalysis(Declaration):
    measured_by = Measured(f"{__name__}:measure")
    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "sd.count"


@dataclass(frozen=True, eq=False)
class Other(Declaration):
    measured_by = Measured(f"{__name__}:measure_other")

    def default_name(self) -> str:
        return "sd.other_ok"


def make(node, decl, profile, backbone, declared) -> Count:
    SEEN.append(tuple(type(d).__name__ for d in declared))
    return Count(node.part.path, sum(isinstance(d, Other) for d in declared), decl.source)


def measure(node, decl, call):
    from aicad.analysis.kernel.compose import solved
    from aicad.kernel.measure.base import check_result

    n = solved(node, decl, call)["sd_count"].of(PartKey(node.part.path))
    return check_result(node, decl, PASS, f"{n:g} others", n)


def measure_other(node, decl, call):
    from aicad.kernel.measure.base import check_result

    return check_result(node, decl, PASS, "fine")


KIT = Kit(
    name="sd", module=__name__, summary="a solver whose maker reads its checks()",
    facets=(Facet("sd_count", ("part",), "1", means="how many sd.other_ok its checks() yield"),),
    plugins=(Count,),
    solvers=(Solver(CountAnalysis, f"{__name__}:make", writes=("sd_count",), plugins=("sd.count",), declared=True),),
)


class Block(Part):
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Rig(Assembly):
    def build(self):
        self.a = Block()

    def checks(self):
        yield Other(source=caller_source(), function="sd.other_ok")
        yield Other(source=caller_source(), function="sd.other_ok", name="second")
        yield CountAnalysis(source=caller_source(), function="sd.count")


@pytest.fixture
def kit():
    SEEN.clear()
    with registry.registered(KIT):
        yield


def test_a_declared_solvers_maker_gets_its_checks(kit):
    got = build(Rig(), only=["sd.count"])
    [count] = [c for c in got.checks if c.name == "sd.count"]
    assert count.status == "pass" and count.measured == 2.0
    assert SEEN and SEEN[0] == ("Other", "Other", "CountAnalysis")


def test_a_plain_solver_is_made_with_four_arguments():
    assert Solver(CountAnalysis, "m:f", writes=("x",)).declared is False
