"""R1 batch 9 (probe b, COMPARISON.md §4 "One refusal stops the remaining checks"): `screw_fits(into=[...])`, a
refusal at its line, ended checks() there: 157 passed, 1 failed, and the checks after it never ran. A check refused
at its line is that check's failure, with its code and the fix; the rest run."""
import pytest

from aicad import M3, Assembly, N, build, mm, no_interference, screw_fits
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.kits.structure import Load, holds_ok
from tests.structure.test_holds import Over, Under


class Lap(Assembly):
    def build(self):
        self.a = Under()
        self.b = Over().at(80 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield no_interference(self.a, self.b, name="before")
        yield screw_fits(M3, 10 * mm, through=self.b.clear, into=self.b.clear)  # a clearance hole: refused at its line
        yield holds_ok(self.a, self.b, loads=5, name="bad holds")  # refused too, a different check
        yield mech.turns_ok(self, 5)  # and a kit's
        yield no_interference(self.a, self.b, name="after")


@pytest.fixture(scope="module")
def results():
    return build(Lap()).checks


def test_a_refused_check_fails_alone_and_the_rest_run(results):
    names = [c.name for c in results]
    assert names[:5] == ["before", "screw_fits", "bad holds", "turns_ok", "after"], names
    assert "checks" not in names, [(c.name, c.message) for c in results]
    assert results[0].passed and results[4].passed
    fits, bad, turns = results[1:4]
    assert fits.name == "screw_fits" and fits.status == "fail" and fits.code == "bad-check-args", fits
    assert "screw_fits into= takes a Holes" in fits.message and fits.source.endswith("test_refused_check.py:20")
    assert bad.name == "bad holds" and bad.status == "fail" and bad.code == "bad-load", bad
    assert turns.name == "turns_ok" and turns.status == "fail" and turns.code, turns


def test_outside_checks_a_refusal_still_raises_at_its_line():
    lap = Lap()
    with pytest.raises(AicadError):
        screw_fits(M3, 10 * mm, through=lap.b.clear, into=lap.b.clear)
    with pytest.raises(AicadError):
        holds_ok(lap.a, loads=Load(lap.a.tip, 1 * N), supports=5)


class BadBelt(Assembly):
    """belt_ok given a part, not a mech.Belt: refused at its line (review: belt_ok, a generator, raised inside the
    user's `yield from`, past the decorator, and still ended checks())."""

    def build(self):
        self.a = Under()

    def checks(self):
        yield from mech.belt_ok(self.a)
        yield no_interference(self.a, self.a, name="after")


def test_a_belt_ok_refusal_fails_as_belt_ok_and_the_rest_run():
    results = build(BadBelt()).checks
    names = [c.name for c in results]
    assert names[:2] == ["belt_ok", "after"] and "checks" not in names, [(c.name, c.message) for c in results]
    refused = results[0]
    assert refused.status == "fail" and refused.code == "bad-check-args", refused
    assert "belt_ok takes a child mech.Belt" in refused.message
    assert refused.source.endswith("test_refused_check.py:59"), refused.source


def test_belt_ok_outside_checks_refuses_at_its_call():
    with pytest.raises(AicadError):
        mech.belt_ok(Under())  # eagerly: no iteration needed


def test_no_declared_check_is_a_generator():
    """A generator's refusal is raised in the caller's `yield from`, past `declares`: each declared check returns."""
    import importlib
    import inspect

    mods = [importlib.import_module(m) for m in (
        "aicad.access", "aicad.checks", "aicad.kits.mech.belt_checks", "aicad.kits.mech.checks",
        "aicad.kits.mech.covers", "aicad.kits.mech.sizing", "aicad.kits.structure.feet", "aicad.kits.structure.holds",
        "aicad.thread.mate")]
    declared = {id(f): f for m in mods for f in vars(m).values() if callable(f) and getattr(f, "__declares__", False)}
    declared = list(declared.values())
    assert len(declared) >= 18, [f.__name__ for f in declared]
    assert not [f.__name__ for f in declared if inspect.isgeneratorfunction(f.__wrapped__)]


def test_a_gear_specs_refusal_fails_its_checks_only_and_the_rest_run(monkeypatch):
    """Batch 10 (a batch 9 leftover): a gear spec's `.checks()` (`yield from spec.checks()`) is declared too: its
    refusal is that check's failure, named by the method, and the checks after it run."""
    from aicad.kits.mech.spec import GearError, GearSpec

    def refuse(self):
        raise GearError("a refusal inside GearSpec.checks: the fix it names")

    monkeypatch.setattr(GearSpec, "top_land", property(refuse))

    class Gears(Assembly):
        def build(self):
            self.a = Under()

        def checks(self):
            yield from GearSpec(20, 1 * mm).checks(part=self.a)
            yield no_interference(self.a, self.a, name="after")

    results = build(Gears()).checks
    names = [c.name for c in results]
    assert names[:2] == ["GearSpec.checks", "after"], [(c.name, c.message) for c in results]
    assert results[0].status == "fail" and results[0].code == "bad-gear", results[0]
    assert "the fix it names" in results[0].message
    for module in ("spec", "mesh", "rack", "worm", "planetary"):  # each gear spec's checks() is declared `many`
        import importlib

        mod = importlib.import_module(f"aicad.kits.mech.{module}")
        made = [c for c in vars(mod).values() if isinstance(c, type) and c.__module__ == mod.__name__
                and getattr(vars(c).get("checks"), "__declares__", False)]
        assert made, module
