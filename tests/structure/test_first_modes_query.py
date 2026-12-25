"""`structure.kernel.stiffness_report.first_modes` (analysis layer spec §4 P8: the core's public first-mode query a
kit reads): per load direction, the same band its check's "first mode" lines print, and the check's own refusals."""
import re

from aicad import build
from aicad.kernel.units import view
from aicad.profile import Profile
from aicad.kits.structure.kernel.stiffness_measured import LoopRefused, loop_readings
from aicad.kits.structure.kernel.stiffness_report import first_modes
from tests.structure.e6_rigs import bonded_block, cantilever

LINE = re.compile(r"first mode ([0-9.e+]+)Hz \(lumped; Dunkerley ([0-9.e+]+) ≤ f ≤ Rayleigh ([0-9.e+]+)\)")


def _rig():
    built = build(cantilever()(), checks=False).built
    declared = list(built.part.checks())
    [decl] = [d for d in declared if d.label.startswith("stiffness_ok")]
    return built, decl, declared


def test_first_modes_are_the_checks_lines():
    built, decl, declared = _rig()
    rows = first_modes(view(built), decl, Profile(), declared)
    stiff = next(c for c in build(cantilever()(), only=["stiffness_ok"]).checks if c.name.startswith("stiffness_ok"))
    lines = LINE.findall(stiff.message)
    assert [r.way for r in rows] == ["along x", "along y", "along z"]
    assert all(r.kind == "band" and r.pose == "as built" for r in rows)
    assert [(f"{r.band.lumped:.3g}", f"{r.band.dunkerley:.3g}", f"{r.band.rayleigh:.3g}") for r in rows] == \
        [tuple(f"{float(v):.3g}" for v in line) for line in lines]
    assert rows[0].ground  # where the bench holds it, in words


def test_a_loop_nothing_gives_in_is_refused_as_the_check_fails():
    """`bonded_block`: a steel cube bonded to its base, nothing on the loop that gives: the check fails `bad-load`
    before its modes, and the query refuses with the same code."""
    rig = bonded_block()
    built = build(rig(), checks=False).built
    declared = list(built.part.checks())
    [decl] = [d for d in declared if d.label.startswith("stiffness_ok")]
    got = first_modes(view(built), decl, Profile(), declared)
    assert isinstance(got, LoopRefused) and got.code == "bad-load" and "gives" in got.message
    check = next(c for c in build(rig(), only=["stiffness_ok"]).checks if c.name.startswith("stiffness_ok"))
    assert check.status == "fail" and check.code == "bad-load"


def test_loop_readings_gives_the_checks_loop_and_readings():
    built, decl, declared = _rig()
    _, calibrated, readings = loop_readings(view(built), decl, Profile(), declared)
    assert calibrated == {} and {r.direction for r in readings} == {0, 1, 2}
