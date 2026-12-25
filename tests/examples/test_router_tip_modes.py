"""R3 Task 7 (spec §3, §10.3 "The router"): `tip_ok`'s first mode as a band on the router. Each direction's block
reads "first mode <f>Hz (lumped; Dunkerley <d> ≤ f ≤ Rayleigh <r>)" at its worst pose, in that order. The mass model:
every loop part but the work, each with its rotary inertia, a plate carried from all its nodes (not the nearest one),
the parts a slide carries off the loop beside them; the machine held where the bench holds it (its review: hung from
the work alone, 99% of the router's 20Hz mode was the base swinging), the work and the base at its nodes nearest its
five feet, so the router's mode, over 30Hz, warns nothing and its allow says nothing of it. On a small stage (no feet:
the work alone): a mass on a part nothing holds reads 0Hz and warns once a check; a shape the mode's stiffness can't
read, and bounds out of order, read "can't tell". And the kernel's rotary inertia on boxes, two apart and one turned."""
import math
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from aicad import build_file
from aicad.kernel import mass
from aicad.kits.structure.kernel import stiffness_measured as tip, stiffness_report as tip_report
from aicad.kits.structure import modes
from aicad.profile import Profile
from tests.mech.test_tip_fixes import FIXES

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
LINE = re.compile(r"\n  first mode ([\d.e+]+)Hz \(lumped; Dunkerley ([\d.e+]+) ≤ f ≤ Rayleigh ([\d.e+]+)\)(?=\n|$)")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The router's two tip_ok checks, with every mass model, ground and band `_first_mode` made recorded."""
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("modes") / "router", ignore=IGNORE))
    seen = {"masses": [], "bands": [], "ground": []}
    points, first, ground = tip_report._mass_points, tip_report._first_mode, tip_report._ground

    def recording(fn, key):
        def call(*args, **kw):
            got = fn(*args, **kw)
            seen[key].append(got)
            return got
        return call

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(tip_report, "_mass_points", recording(points, "masses"))
        mp.setattr(tip_report, "_first_mode", recording(first, "bands"))
        mp.setattr(tip_report, "_ground", recording(ground, "ground"))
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
    """Re-pinned from the build (R2's Rayleigh alone read X ≤ 56.9, Y 71.6, Z 31.8Hz; hung from the work alone, R3
    Task 7 first read 20.1, 20.3 and 19.9Hz lumped)."""
    got = [tuple(map(float, m)) for m in LINE.findall(_check(built[0], "tip_ok wood").message)]
    # W4: six feet (the mains box), the base held at a fourth node. Sheet metal round two: Z's sheet motor bracket.
    # The spindle's nose read from its shaft, its tilt in it, a softer loop, raises Rayleigh's bound along X and Y
    assert got == [(38.8, 24.6, 160.0), (41.5, 25.8, 573.0), (38.8, 24.6, 45.4)], got


@pytest.mark.parametrize("name", ["tip_ok wood", "tip_ok aluminium"])
def test_held_at_its_feet_the_router_warns_no_low_first_mode(built, name):
    result = built[0]
    c = _check(result, name)
    assert c.passed and c.warns == "stiffness-straddles", c.message
    assert "under 30Hz" not in c.message and "low-first-mode" not in c.message, c.message
    reason = {d.code: d.suppressed_reason for d in result.diagnostics if d.suppressed_reason}["stiffness-straddles"]
    assert "first mode" not in reason and "Hz" not in reason, reason
    [ground] = [i for i in c.inputs if i.name == "first mode's ground"]
    assert ground.value == "the work, and base at 4 nodes by its 6 feet", ground  # W4: six feet


def test_the_ground_is_the_base_at_its_feet(built):
    """The six Newport feet (W4; five before) touch the base: each holds the base's node nearest its top (four distinct
    nodes)."""
    nodes, words = built[1]["ground"][0]
    assert len(nodes) == 4 and words == "the work, and base at 4 nodes by its 6 feet", (nodes, words)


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
    bands = [what for kind, what in (g for g in built[1]["bands"] if g is not None) if kind == "band"]
    assert len(bands) == 6
    printed = [tuple(map(float, m)) for name in ("tip_ok wood", "tip_ok aluminium")
               for m in LINE.findall(_check(built[0], name).message)]
    assert printed == [tuple(float(f"{v:.3g}") for v in (b.lumped, b.dunkerley, b.rayleigh)) for b in bands]


# --- the small stage: the paths the router never takes ---------------------------------------------------------------


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("s") / "router", ignore=IGNORE))
    (root / "parts" / "tipfixes.py").write_text(FIXES)
    return root


def _stage(project):
    [c] = [c for c in build_file("parts/tipfixes.py:Placed", root=project, only=["tip_ok"]).checks
           if c.name.startswith("tip_ok")]
    return c


def test_the_stage_held_at_its_work_alone_reads_a_band(project):
    c = _stage(project)
    assert len(LINE.findall(c.message)) == 3, c.message
    [ground] = [i for i in c.inputs if i.name == "first mode's ground"]
    assert ground.value == "the work alone (no aicad.parts.Foot under the machine)", ground


def test_a_mass_on_a_part_nothing_holds_reads_0hz_and_warns_once(project, monkeypatch):
    """A unit load at a mass point that drives a free motion: each direction reads 0Hz, one warning a check."""
    real = tip.mode_solve

    def freed(node, loop, decl, k, loads):
        sol = real(node, loop, decl, k, loads)
        sol.modes = list(sol.modes) or [None] * len(loads)
        sol.modes[len(decl.loads)] = np.ones((len(loop.frame.nodes), 6))  # the first mass's first dof
        return sol

    monkeypatch.setattr(tip, "mode_solve", freed)
    c = _stage(project)
    assert c.message.count("\n  first mode 0Hz: a mass on a part nothing holds that way (") == 3, c.message
    warned = [line for line in c.message.splitlines() if line.startswith("  the first mode is 0Hz: ")]
    # the stage warns play-exceeds first (its nut's 50µm over the 10 allowed), so this line names its own code
    assert len(warned) == 1 and ": hold it, or take it off the loop (also low-first-mode: " in warned[0], warned
    assert not LINE.findall(c.message)


def test_a_shape_the_modes_stiffness_cant_read_says_so(project, monkeypatch):
    """The direction's own load driving a free motion on the mode's stiffness: "can't tell", never nothing."""
    real = tip.mode_solve

    def freed(node, loop, decl, k, loads):
        sol = real(node, loop, decl, k, loads)
        sol.modes = list(sol.modes) or [None] * len(loads)
        sol.modes[0] = np.ones((len(loop.frame.nodes), 6))  # along x
        return sol

    monkeypatch.setattr(tip, "mode_solve", freed)
    c = _stage(project)
    assert "\n  first mode along x: can't tell (its shape on the mode's stiffness (every term at its centre) is " \
        in c.message, c.message
    assert len(LINE.findall(c.message)) == 2  # y and z still read


def test_bounds_out_of_order_say_cant_tell_rather_than_abort(project, monkeypatch):
    def broken(F, M, work, q):
        raise ArithmeticError("the first mode's bounds are out of order: Dunkerley 2, lumped 1, Rayleigh 3Hz")

    monkeypatch.setattr(modes, "band", broken)
    c = _stage(project)
    assert c.message.count("first mode along ") == 3 and \
        "  first mode along x: can't tell (the first mode's bounds are out of order: " in c.message, c.message
    assert c.status in ("pass", "fail") and not LINE.findall(c.message)


# --- the kernel's rotary inertia ---------------------------------------------------------------------------------------


def _box(dx, dy, dz, at, turn=0.0):
    from build123d import Box, Pos, Rot

    return SimpleNamespace(body=SimpleNamespace(shape=(Pos(*at) * Rot(0, 0, turn) * Box(dx, dy, dz)).wrapped),
                           part=SimpleNamespace(kind="part"), children={})


def _density(monkeypatch):
    monkeypatch.setattr(mass, "material_of", lambda part, profile: SimpleNamespace(density=SimpleNamespace(value=2.7)))


def test_rotary_inertia_is_each_bodys_own_moved_to_the_common_centre(monkeypatch):
    """Two 20 x 40 x 60mm boxes 100mm apart along x, 2.7g/cm³: each m(b² + c²)/12 about its own centre, plus m·d² about
    the common one off its axis (the parallel axis theorem)."""
    _density(monkeypatch)
    top = SimpleNamespace(body=None, part=SimpleNamespace(kind="assembly"),
                          children={"a": _box(20, 40, 60, (-50, 0, 0)), "b": _box(20, 40, 60, (50, 0, 0))})
    grams, centre, inertia = mass.mass_inertia([top], Profile(process="cnc"))
    m = 20 * 40 * 60 * 2.7e-3
    assert grams == pytest.approx(2 * m) and centre == pytest.approx((0, 0, 0), abs=1e-9)
    own = np.diag([40**2 + 60**2, 20**2 + 60**2, 20**2 + 40**2]) * m / 12
    expected = 2 * own + 2 * m * np.diag([0, 50**2, 50**2])
    assert np.asarray(inertia) == pytest.approx(expected, rel=1e-9, abs=1e-6)


def test_a_turned_offset_box_reads_its_off_diagonal_with_its_sign(monkeypatch):
    """One 20 x 80 x 30mm box turned 30° about z, its centre at (40, -25, 10): about its own centre the inertia is
    R·diag·Rᵀ, its xy entry (I_x' - I_y')·sin θ·cos θ: the matrix's off-diagonal is -∫xy dm, positive here, the long
    side leaning toward -x +y. The centre is the box's (one body, no transfer)."""
    _density(monkeypatch)
    top = SimpleNamespace(body=None, part=SimpleNamespace(kind="assembly"),
                          children={"a": _box(20, 80, 30, (40, -25, 10), turn=30.0)})
    grams, centre, inertia = mass.mass_inertia([top], Profile(process="cnc"))
    m = 20 * 80 * 30 * 2.7e-3
    own = np.diag([80**2 + 30**2, 20**2 + 30**2, 20**2 + 80**2]) * m / 12
    t = math.radians(30.0)
    R = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]])
    expected = R @ own @ R.T
    assert centre == pytest.approx((40, -25, 10), abs=1e-9)
    assert np.asarray(inertia) == pytest.approx(expected, rel=1e-9, abs=1e-6)
    assert np.asarray(inertia)[0, 1] > 0  # -∫xy dm, the sign OCCT's MatrixOfInertia gives
