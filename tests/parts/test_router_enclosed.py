"""The enclosed router (`examples/router/parts/enclosed.py`, spec `2026-11-16-aicad-router-enclosure-design.md` §4 to
§6): the router in its cabinet builds with every check passing, its one warning the cabinet body's blank over the
stock sheet, and its summary and its cabinet, brand and stop lines are the golden's
(`tests/parts/golden/router_enclosed.txt`); at its travel's corner nearest the door with the door at its stop it
still clears; seeded faults fail where they should (the inlet's cord through the bare floor fails entries_ok, the
door painted off the palette fails style_ok, a cabinet 60mm narrower runs into the router); the thermal variant
passes with the cabinet's air and the hot gaps; and, fuzzed, the router's box at any pose in its travel lies inside
the cabinet's.

Re-record the golden on a deliberate change: `AICAD_RECORD_GOLDEN=1 uv run pytest tests/parts/test_router_enclosed.py`.

    uv run pytest tests/parts/test_router_enclosed.py --hypothesis-profile=fuzz
"""
import dataclasses
import os
import re
import shutil
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import build_file

REPO = Path(__file__).resolve().parents[2]
EXAMPLE = REPO / "examples" / "router"
GOLDEN = Path(__file__).parent / "golden" / "router_enclosed.txt"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")
LINES = ("shell sealed", "shell entries", "shell vents", "brand.style_ok(enclosed_router, aicad Works Graphite)",
         "estop_ok(station.stop)", "estop_ok(interlock)", "no_interference(shell, router)", "feet_ok")

SEEDS = {
    # the inlet's cord straight from the box to the plinth's back: through the bare floor
    "seed_bare_hole.py": '''
from parts.enclosed import EnclosedRouter


class Seeded(EnclosedRouter):
    def cord_way(self):
        return []


__main_part__ = Seeded
''',
    # the door painted a grey the palette does not have
    "seed_door_colour.py": '''
import dataclasses

from parts.enclosed import SPEC, EnclosedRouter


class Seeded(EnclosedRouter):
    spec = dataclasses.replace(SPEC, door=dataclasses.replace(SPEC.door, colour="#A0A4A8"))


__main_part__ = Seeded
''',
    # the cabinet 60mm narrower: its walls run into the router's sides
    "seed_narrow.py": '''
import dataclasses

from parts.enclosed import SPEC, EnclosedRouter


class Seeded(EnclosedRouter):
    spec = dataclasses.replace(SPEC, size=(SPEC.W - 60, SPEC.D, SPEC.H))


__main_part__ = Seeded
''',
}


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(EXAMPLE, tmp_path_factory.mktemp("enc") / "router", ignore=IGNORE))
    for name, text in SEEDS.items():
        (root / "variants" / name).write_text(text, encoding="utf-8")
    return root


@pytest.fixture(scope="module")
def result(project):
    return build_file("parts/enclosed.py", root=project)


def _summary(result) -> str:
    passed = sum(c.passed for c in result.checks)
    warnings = sorted({d.code for d in result.diagnostics if d.level == "warning" and not _allowed(d)})
    return f"{passed} passed, {len(result.checks) - passed} failed; warnings: {', '.join(warnings) or 'none'}"


def _allowed(d) -> bool:
    return bool(d.suppressed_reason)  # allowed with a reason (the router's own, router.py's allow()s)


def _top(result) -> dict:
    """The checks by name, the enclosure's own over a child's of the same name (the router's own feet_ok)."""
    by_name = {c.name: c for c in result.checks}
    by_name.update({c.name: c for c in result.checks if "." not in c.path})
    return by_name


def _failed(r) -> dict:
    return {c.name: c.message for c in r.checks if not c.passed}


@pytest.mark.slow
def test_it_builds_and_every_check_passes(result):
    assert result.built is not None and result.ok
    assert not _failed(result), _failed(result)
    errors = [(d.code, d.message[:200]) for d in result.diagnostics if d.level == "error"]
    assert not errors, errors
    warned = {d.code for d in result.diagnostics if d.level == "warning" and not _allowed(d)}
    assert warned <= {"sheet-size"}, warned  # the kit's one-blank body over the stock sheet (enclosed.py's docstring)


@pytest.mark.slow
def test_the_summary_and_the_enclosure_lines_are_the_goldens(result):
    by_name = _top(result)
    got = _summary(result) + "\n" + "".join(f"{n} | {by_name[n].status} | {by_name[n].message}\n" for n in LINES)
    if os.environ.get("AICAD_RECORD_GOLDEN"):
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(got, encoding="utf-8")
    assert got == GOLDEN.read_text(encoding="utf-8")


@pytest.mark.slow
def test_the_mains_side_and_the_interlock(result):
    by_name = {c.name: c for c in result.checks}
    names = list(by_name)
    assert any(n.startswith("electrics_ok") for n in names) and any(n.startswith("wiring_ok") for n in names)
    assert "interlock opens positively" in by_name["estop_ok(interlock)"].message
    # the door's interlock cuts all three supplies, as the stop does
    assert by_name["estop_ok(interlock)"].message.count("cut by interlock") == 3
    style = by_name["brand.style_ok(enclosed_router, aicad Works Graphite)"].message
    assert "reveal shell.door.leaf–shell.body 3mm" in style and "63% of shell.door.leaf" in style


@pytest.mark.slow
def test_at_the_corner_nearest_the_door_with_the_door_at_its_stop_it_clears(project, result):
    r = build_file("parts/enclosed.py", root=project,
                   overrides={"door_angle": "100deg", "x_pos": "150mm", "y_pos": "-150mm", "z_pos": "40mm"})
    assert not _failed(r), _failed(r)
    names = {c.name for c in r.checks}
    assert "no_interference(shell.door, router)" in names and "no_interference(shell, router)" in names
    # the look is judged shut only; the seal is read shut whatever the pose
    assert not any(n.startswith("brand.style_ok") for n in names)
    sealed = next(c for c in r.checks if c.name == "shell sealed")
    assert "compressed 37.5% to 37.5%" in sealed.message


@pytest.mark.slow
@pytest.mark.parametrize("seed, check, code", [
    ("seed_bare_hole.py", "shell entries", "cabinet-entry"),
    ("seed_door_colour.py", "brand.style_ok(seeded, aicad Works Graphite)", "brand-colour"),
    ("seed_narrow.py", "no_interference(shell, router)", None),
])
def test_seeded_faults_fail_where_they_should(project, result, seed, check, code):
    r = build_file(f"variants/{seed}", root=project)
    failed = {c.name: c for c in r.checks if not c.passed}
    assert check in failed, sorted(failed)
    if code is not None:
        assert failed[check].code == code, failed[check].message
    if seed == "seed_bare_hole.py":
        assert "c_inlet" in failed[check].message
    if seed == "seed_door_colour.py":
        msg = failed[check].message  # the leaf named, its grey off the palette, the nearest of it offered
        assert "shell.door.leaf is visible in #A0A4A8" in msg and "1 fault" in msg and "palette's nearest" in msg


@pytest.mark.slow
def test_the_thermal_variant_passes_with_the_cabinet_air_and_the_hot_gaps(project, result):
    from aicad.analyse import analyse
    from aicad.cache import BuildCache

    out = analyse("variants/thermal_enclosed.py", project, cache=BuildCache.for_root(project))
    assert not out.errors, out.errors
    bad = [(x.name, x.message) for x in out.results if x.status != "pass"]
    assert not bad, bad
    by_name = {x.name: x.message for x in out.results}
    gasket = by_name["door gasket gap hot, at least"]
    hot = float(re.search(r"hot ([\d.]+)mm", gasket).group(1))
    assert 5.0 <= hot <= 7.5, gasket  # in the gasket's working range, 25 to 50% of its 10mm
    assert "from 6.250mm cold" in gasket
    roof = by_name["spindle to roof hot"]
    assert float(re.search(r"hot ([\d.]+)mm", roof).group(1)) > 200, roof
    network = next(x for x in out.results if x.name == "thermal.network")
    air = next(i for i in network.inputs if i.name == "inside air cabinet air")
    t = float(air.value.split("°C")[0])
    assert 25.0 < t < 40.0, air.value  # over the 25°C room, under the spec's stated 40°C


# --- the fuzzed invariant (no build): the router's box inside the cabinet's at every pose in its travel -------------

def _enclosed():
    sys.path.insert(0, str(EXAMPLE))
    try:
        from tests.helpers import example_lib
        with example_lib(EXAMPLE):
            import importlib

            return importlib.import_module("parts.enclosed")
    finally:
        sys.path.remove(str(EXAMPLE))


E = _enclosed()
CLEAR = 15.0  # mm: the least the router's box keeps from the cabinet's inside, any pose


def _pose(name):
    lo, hi = E.TRAVEL[name]
    return st.floats(min_value=lo, max_value=hi, allow_nan=False)


@given(_pose("x_pos"), _pose("y_pos"), _pose("z_pos"))
def test_the_routers_box_lies_inside_the_cabinet_at_any_pose(x, y, z):
    (a0, a1), (b0, b1) = E.envelope(x, y, z), E.interior()
    assert abs(a0[2] - b0[2]) < 1e-9  # its feet on the floor
    for i in range(3):
        if i != 2:
            assert a0[i] - b0[i] >= CLEAR - 1e-9, (i, a0, b0)
        assert b1[i] - a1[i] >= CLEAR - 1e-9, (i, a1, b1)


@given(_pose("x_pos"), _pose("y_pos"), _pose("z_pos"), st.floats(min_value=2.0, max_value=200.0, allow_nan=False))
def test_a_cabinet_narrower_than_the_routers_box_has_no_room_for_it(x, y, z, cut):
    """The invariant's other side: narrow the cabinet's inside to the router's box and past it, and the box is out."""
    (a0, a1), (b0, b1) = E.envelope(x, y, z), E.interior()
    W = 2 * (max(-a0[0], a1[0]) + E.T) - cut
    spec = dataclasses.replace(E.SPEC, size=(W, E.D, E.H))
    assert max(-a0[0], a1[0]) > spec.W / 2 - E.T


def test_the_stated_box_is_the_travels_corners():
    """The envelope's sources: the table's half-length is Y's plate's, and the travel is the router's own."""
    assert E.TABLE_HALF == 170.0 and E.TRAVEL["y_pos"] == (-150.0, 150.0)
    lo, hi = E.envelope(0, -150, 0)
    assert lo[1] == -320.0 and hi[1] == 318.2
    lo, hi = E.envelope(0, 150, 0)
    assert hi[1] == 320.0
