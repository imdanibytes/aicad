"""R1 batch 9 (probe b, COMPARISON.md §4 "One refusal stops the remaining checks"): `screw_fits(into=[...])`, a
refusal at its line, ended checks() there: 157 passed, 1 failed, and the checks after it never ran. A check refused
at its line is that check's failure, with its code and the fix; the rest run."""
import pytest

from aicad import M3, Assembly, N, build, mm, no_interference, screw_fits
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.structure import Load, Support, holds
from tests.structure.test_holds import Over, Under


class Lap(Assembly):
    def build(self):
        self.a = Under()
        self.b = Over().at(80 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield no_interference(self.a, self.b, name="before")
        yield screw_fits(M3, 10 * mm, through=self.b.clear, into=[self.a.ins])  # a list: refused at its line
        yield holds(self.a, self.b, loads=5, name="bad holds")  # refused too, a different check
        yield mech.turns(self, 5)  # and a kit's
        yield no_interference(self.a, self.b, name="after")


@pytest.fixture(scope="module")
def results():
    return build(Lap()).checks


def test_a_refused_check_fails_alone_and_the_rest_run(results):
    names = [c.name for c in results]
    assert names[:5] == ["before", "screw_fits", "bad holds", "turns", "after"], names
    assert "checks" not in names, [(c.name, c.message) for c in results]
    assert results[0].passed and results[4].passed
    fits, bad, turns = results[1:4]
    assert fits.name == "screw_fits" and fits.status == "fail" and fits.code == "bad-check-args", fits
    assert "screw_fits into= takes a Holes" in fits.message and fits.source.endswith("test_r1_refused_check.py:20")
    assert bad.name == "bad holds" and bad.status == "fail" and bad.code == "bad-load", bad
    assert turns.name == "turns" and turns.status == "fail" and turns.code, turns


def test_outside_checks_a_refusal_still_raises_at_its_line():
    lap = Lap()
    with pytest.raises(AicadError):
        screw_fits(M3, 10 * mm, through=lap.b.clear, into=[lap.a.ins])
    with pytest.raises(AicadError):
        holds(lap.a, loads=Load(lap.a.tip, 1 * N), supports=5)
