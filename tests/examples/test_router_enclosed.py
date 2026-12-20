"""The enclosed router (`examples/router/parts/enclosed.py`, spec `2026-11-16-aicad-router-enclosure-design.md` §4 to
§6): the router in its cabinet builds with every check passing and no warning (the cabinet body's blank over the
stock sheet allowed, with its reason), and its summary and its cabinet, brand and stop lines are the golden's
(`tests/fixtures/golden/router_enclosed.txt`); every stud's bond is earthed; at its travel's corner nearest the door with
the door at its stop it still clears; seeded faults fail where they should (the inlet's cord through the bare floor
fails entries_ok, the door painted off the palette fails style_ok, a cabinet 60mm narrower runs into the router, the
hold-in landed past the door's interlock fails estop_ok on the interlock); the thermal variant passes with the
cabinet's air and the hot gaps; and, built at its travel's eight corners, the router's bounding box lies inside the
cabinet's inside, its feet on the floor, each over a rail of the floor frame.

Re-record the golden on a deliberate change: `AICAD_RECORD_GOLDEN=1 uv run pytest tests/examples/test_router_enclosed.py`.

    uv run pytest tests/examples/test_router_enclosed.py --hypothesis-profile=fuzz
"""
import itertools
import os
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

from aicad import build_file
from tests.examples.golden import golden_test

REPO = Path(__file__).resolve().parents[2]
EXAMPLE = REPO / "examples" / "router"
GOLDEN = REPO / "tests" / "fixtures" / "golden" / "router_enclosed.txt"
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
    # the contactor's hold-in pole landed on the stop's output: the interlock bypassed (opening the door no longer
    # drops the contactor: it holds in through the stop alone)
    "seed_bypass.py": '''
from parts.enclosed import EnclosedRouter


class Seeded(EnclosedRouter):
    def hold_at(self):
        return self.station.stop.load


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
    assert not warned, warned
    # the kit's one-blank body over the stock sheet: allowed on the kit's body from here, with its reason
    size = [d for d in result.diagnostics if d.code == "sheet-size"]
    assert size and all("several blanks welded" in (d.suppressed_reason or "") for d in size), size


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
    assert "reveal shell.door.leaf–shell.body 3mm" in style and "58% of shell.door.leaf" in style


@pytest.mark.slow
def test_every_stud_is_earthed_to_the_inlets_pe(result):
    """The main earth terminal in the plinth, the cabinet's body stud and its door's (strapped across the hinge), and
    the fascia's: each reaches the inlet's PE through green-yellow conductors (electrics_ok's earthed)."""
    earthed = {c.name: c for c in result.checks if c.name.startswith("electrics_ok(earthed, ")}
    for stud in ("pe_stud.pe", "fascia_stud.pe", "shell.earth", "shell.door.earth"):
        line = earthed.get(f"electrics_ok(earthed, {stud})")
        assert line is not None, (stud, sorted(earthed))
        assert line.status == "pass" and "bonded to inlet_plate.inlet.pe" in line.message, line.message
    # the door's way to the PE: its strap across the hinge, the cabinet's bond out through the gland, the inlet's lead
    door = earthed["electrics_ok(earthed, shell.door.earth)"].message
    assert "shell.door_bond" in door and "e_cabinet" in door and "e_inlet" in door, door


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
    ("seed_bypass.py", "estop_ok(interlock)", None),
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
    if seed == "seed_bypass.py":
        # the hold-in no longer passes the interlock: its contact (5/L3) and the start no longer share a node, so the
        # walk reads two sources on the coil's circuit and no supply is cut by (or fed through) the interlock; the
        # sound build's own line passes (test_the_mains_side_and_the_interlock)
        msg = failed[check].message
        assert "with interlock closed and started" in msg, msg
        assert "estop_ok(interlock)" in {c.name for c in result.checks if c.passed}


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


# --- the router inside the cabinet at its travel's corners (built, bounding boxes read) ------------------------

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
CLEAR = 15.0  # mm: the least the router's box keeps from the cabinet's inside, at every corner of its travel


def _box(node) -> np.ndarray:
    """The bounding box ((2, 3): min, max, mm) of every body below the built `node`, as placed."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    from aicad.kernel.units import units

    box = Bnd_Box()
    for b in [node, *units(node).values()]:
        if b.body is not None:
            BRepBndLib.AddOptimal_s(b.body.shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return np.array([[lo.X(), lo.Y(), lo.Z()], [hi.X(), hi.Y(), hi.Z()]])


@pytest.mark.slow
def test_the_routers_box_lies_inside_the_cabinet_at_its_travels_corners(project, result):
    """At each of the travel's eight corners (x, y and z each at its low and high end) the router's bounding box, read
    off its built bodies, lies inside the cabinet's inside (`interior()`) by `CLEAR` on every side but the floor,
    which its feet stand on; and each of its six feet stands over a rail of the floor frame."""
    from aicad.cache import BuildCache

    lift = np.array([0.0, 0.0, E.PH])  # the cabinet stands on the plinth: its axes are the world's raised PH
    i0, i1 = (np.array(c) + lift for c in E.interior())
    cache = BuildCache.for_root(project)
    least = {}
    for k, (x, y, z) in enumerate(itertools.product(*(E.TRAVEL[a] for a in ("x_pos", "y_pos", "z_pos")))):
        r = build_file("parts/enclosed.py", root=project, checks=False, cache=cache,
                       overrides={"x_pos": f"{x:g}mm", "y_pos": f"{y:g}mm", "z_pos": f"{z:g}mm"})
        assert r.built is not None, [d.message for d in r.diagnostics if d.level == "error"]
        router = r.built.children["router"]
        lo, hi = _box(router)
        assert abs(lo[2] - i0[2]) < 0.05, ((x, y, z), lo[2], i0[2])  # its feet on the floor
        for name, gap in (("left", lo[0] - i0[0]), ("front", lo[1] - i0[1]), ("right", i1[0] - hi[0]),
                          ("back", i1[1] - hi[1]), ("roof", i1[2] - hi[2])):
            assert gap >= CLEAR, ((x, y, z), name, gap)
            least[name] = min(least.get(name, np.inf), gap)
        if k == 0:  # the feet stand still: each over a rail, read once
            feet = [b for key, b in sorted(router.children.items()) if key.startswith("feet")]
            feet = feet[0].children.values() if len(feet) == 1 and feet[0].body is None else feet
            centres = []
            for foot in feet:
                (fx0, fy0, _), (fx1, fy1, _) = _box(foot)
                centres.append(((fx0 + fx1) / 2, (fy0 + fy1) / 2))
            assert len(centres) == 6, centres
            for cx, cy in centres:
                assert -E.RAIL_X <= cx <= E.RAIL_X, (cx, cy)
                assert any(abs(cy - ry) <= E.RAIL[0] / 2 for ry in E.RAIL_Y), (cx, cy)
    # the least gap on each side over the eight corners, for the record (the front's is the table's at y_pos -150)
    print("least gaps (mm):", {k: round(v, 2) for k, v in least.items()})


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("router/parts/enclosed.py")
