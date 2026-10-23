"""R3 Task 7 (spec §3, §10.3 "The router"): `tip_ok`'s first mode as a band on the router. Each direction's block
reads "first mode <f>Hz (lumped; Dunkerley <d> ≤ f ≤ Rayleigh <r>)" at its worst pose, in that order; the lumped mode
under 30Hz warns `low-first-mode` once a check, saying what the model leaves out, covered by the router's straddle
allow (a check warns with one code), whose reason says why 20Hz is no defect there (Decision 3). The mass model:
every loop part but the work, each with its rotary inertia, a plate carried from all its nodes (not the nearest
one), the parts a slide carries off the loop beside them. And the kernel's rotary inertia on two boxes."""
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from aicad import build_file
from aicad.kernel import mass, tip_report

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
LINE = re.compile(r"\n  first mode ([\d.]+)Hz \(lumped; Dunkerley ([\d.]+) ≤ f ≤ Rayleigh ([\d.]+)\)(?=\n|$)")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The router's two tip_ok checks, with every mass model and band `_first_mode` made recorded."""
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("modes") / "router", ignore=IGNORE))
    seen = {"masses": [], "bands": []}
    points, first = tip_report._mass_points, tip_report._first_mode

    def recording_points(*args, **kw):
        got = points(*args, **kw)
        seen["masses"].append(got)
        return got

    def recording_first(*args, **kw):
        got = first(*args, **kw)
        seen["bands"].append(got)
        return got

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(tip_report, "_mass_points", recording_points)
        mp.setattr(tip_report, "_first_mode", recording_first)
        result = build_file("parts/router.py", root=root, only=["tip_ok"])
    return result, seen


def _check(result, name):
    [c] = [c for c in result.checks if c.name == name]
    return c


@pytest.mark.parametrize("name", ["tip_ok wood", "tip_ok aluminium"])
def test_each_direction_prints_its_first_mode_as_an_ordered_band(built, name):
    c = _check(built[0], name)
    got = [tuple(map(float, m)) for m in LINE.findall(c.message)]
    assert len(got) == 3, c.message  # one a direction, at its worst pose
    for lumped, dunkerley, rayleigh in got:
        assert dunkerley <= lumped <= rayleigh, got
    assert "Rayleigh, an upper bound" not in c.message and "first mode along" not in c.message


def test_the_wood_checks_figures_are_the_builds(built):
    """Re-pinned from the build (R3 Task 7; R2's Rayleigh alone read X ≤ 56.9, Y 71.6, Z 31.8Hz)."""
    got = [tuple(map(float, m)) for m in LINE.findall(_check(built[0], "tip_ok wood").message)]
    assert got == [(20.1, 12.6, 43.7), (20.3, 12.9, 52.9), (19.9, 12.8, 25.6)], got


@pytest.mark.parametrize("name", ["tip_ok wood", "tip_ok aluminium"])
def test_the_lumped_mode_under_30hz_warns_once_covered_by_the_straddle_allow(built, name):
    result = built[0]
    c = _check(result, name)
    assert c.passed and c.warns == "stiffness-straddles", c.message
    lines = [line for line in c.message.splitlines() if "under 30Hz" in line]
    assert len(lines) == 1, lines
    [line] = lines
    assert re.match(r"  the first mode is 19\.\d to 20\.\dHz \(lumped, at each direction's worst pose\), under 30Hz: "
                    r"stiffen the loop or lighten what moves; the model leaves out the compliances the report omits, "
                    r"the work's own ground \(held rigid here\) and each part's give between its nodes \(its mass "
                    r"carried rigidly from them\), each of which lowers it \(also low-first-mode: "
                    r"allow\('stiffness-straddles', \.\.\.\) covers it with this check\)$", line), line
    reason = {d.code: d.suppressed_reason for d in result.diagnostics if d.suppressed_reason}["stiffness-straddles"]
    assert "The first mode, about 20Hz lumped, is under 30Hz (low-first-mode): static stiffness governs where the " \
           "wall is cut, and the research's measured industrial gantries sit at 22 to 47Hz" in reason, reason


def test_the_mass_model_is_every_loop_part_but_the_work_each_from_its_own_nodes(built):
    masses = built[1]["masses"][0]
    names = {m.name for m in masses}
    assert "y.spoil" not in names  # the work
    assert {"base", "y.bed", "left", "x.mplate", "x.plate", "y.plate", "x.z.spindle"} <= names, names
    assert len(names) == len(masses)  # each part once
    by = {m.name: m for m in masses}
    for plate in ("base", "left", "x.mplate", "x.plate", "y.plate"):  # superelements: carried from every attach node
        assert len(by[plate].nodes) >= 3, (plate, by[plate].nodes)
    assert sum(m.kg for m in masses) == pytest.approx(43.7, abs=0.1)
    for m in masses:  # a solid's own rotary inertia: symmetric, positive definite
        inertia = np.asarray(m.inertia)
        assert inertia == pytest.approx(inertia.T) and np.linalg.eigvalsh(inertia).min() > 0, m.name


def test_each_band_printed_is_the_one_computed(built):
    bands = [b for b, _ in (g for g in built[1]["bands"] if g is not None) if b is not None]
    assert len(bands) == 6
    printed = [tuple(map(float, m)) for name in ("tip_ok wood", "tip_ok aluminium")
               for m in LINE.findall(_check(built[0], name).message)]
    assert printed == [tuple(float(f"{v:.3g}") for v in (b.lumped, b.dunkerley, b.rayleigh)) for b in bands]


def _box(dx, dy, dz, at):
    from build123d import Box, Pos

    return SimpleNamespace(body=SimpleNamespace(shape=(Pos(*at) * Box(dx, dy, dz)).wrapped),
                           part=SimpleNamespace(kind="part"), children={})


def test_rotary_inertia_is_each_bodys_own_moved_to_the_common_centre(monkeypatch):
    """Two 20 x 40 x 60mm boxes 100mm apart along x, 2.7g/cm³: each m(b² + c²)/12 about its own centre, plus m·d² about
    the common one off its axis (the parallel axis theorem)."""
    monkeypatch.setattr(mass, "material_of", lambda part, profile: SimpleNamespace(density=SimpleNamespace(value=2.7)))
    top = SimpleNamespace(body=None, part=SimpleNamespace(kind="assembly"),
                          children={"a": _box(20, 40, 60, (-50, 0, 0)), "b": _box(20, 40, 60, (50, 0, 0))})
    grams, centre, inertia = mass.mass_inertia([top], None)
    m = 20 * 40 * 60 * 2.7e-3
    assert grams == pytest.approx(2 * m) and centre == pytest.approx((0, 0, 0), abs=1e-9)
    own = np.diag([40**2 + 60**2, 20**2 + 60**2, 20**2 + 40**2]) * m / 12
    expected = 2 * own + 2 * m * np.diag([0, 50**2, 50**2])
    assert np.asarray(inertia) == pytest.approx(expected, rel=1e-9, abs=1e-6)
