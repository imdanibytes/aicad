"""R2 Task 8 (spec §9, §11.3): the router's tip before the move (the #201: X and Y straddle on the cutter), `holds` no
longer vacuous along X (the gantry with its feet on the path: 13.6µm rigid, as the feasibility study read it), and the
deliberately weak router (`examples/router/variants/weak_router.py`: one 4040 on single brackets, one X rail, one Z
rail) failing even at its stiff end on the beam's torsion; the design moves each lower the band, the strong router's
axial paths the last."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ROUTER = Path(__file__).parent.parent / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

VARIANTS = '''
from aicad import *
from aicad.kits import mech
from aicad.parts import C3D_201, EndMillSpec
from parts.router import Router


class Before(Router):
    """The router with the #201, 45.5mm out (before tip_ok's move)."""

    end_mill: EndMillSpec = C3D_201


class Gantry(Router):
    """holds on the gantry with its feet on the path, the cut at the tip along X."""

    def checks(self):
        yield holds(self.x.bed, self.left, self.x.mplate, self.brackets_l, self.brackets_r, self.base,
                    loads=Load(self.x.cutter.tip, (30 * N, 0 * N, 0 * N), kind="short"))
'''


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("w") / "router", ignore=IGNORE))
    (root / "parts" / "variants.py").write_text(VARIANTS)
    return root


def _tip(result, name="tip_ok"):
    [c] = [c for c in result.checks if c.name.startswith(name)]
    return c


def _stiff(c, label: str) -> float:
    """A direction's stiff end (µm) from its head line."""
    head = c.message[c.message.index(f"along {label} at "):]
    return float(head.split(" N/µm (")[1].split("µm–")[0])


@pytest.fixture(scope="module")
def before(project):
    return _tip(build_file("parts/variants.py:Before", root=project, only=["tip_ok wood"]), "tip_ok wood")


@pytest.fixture(scope="module")
def after(project):
    return _tip(build_file("parts/router.py", root=project, only=["tip_ok wood"]), "tip_ok wood")


@pytest.fixture(scope="module")
def weak(project):
    return _tip(build_file("variants/weak_router.py", root=project, only=["tip_ok"]))


@pytest.fixture(scope="module")
def two_z(project):
    return _tip(build_file("variants/weak_router.py:TwoZRails", root=project, only=["tip_ok"]))


def test_before_the_move_x_and_y_straddle_on_the_cutter(before):
    """The hand budget's expectation (the feasibility study §4): the #201's band decides both."""
    assert before.warns == "stiffness-straddles", before.message
    assert before.message.startswith("tip_ok straddles: along x at ") and "straddles: along y at " in before.message
    assert "x.z.cutter: carbide rod 45.5mm out of its nut" in before.message
    y = before.message[before.message.index("along y at "):]
    assert "decides: x.z.cutter (" in y, y


def test_the_shorter_cutter_lowers_the_band_at_the_routers_feed(before, after):
    """R2 fix B2 (fix-B-rereview I1): at the router's feed (0.12mm a turn) both cutters cut on one effective tooth
    (the #201's 0.04mm a tooth under twice the research's 30µm of runout) and peak at 81.9N; the loop is held at the
    30N design point (a frame responds to the mean) and only the cutter at its peak, so the Onsrud's 32.8mm, x0.375
    the #201's term, lowers the stiff ends again (measured X 93.1 to 50.2µm, Y 89.3 to 46.2µm at R2 fix D). (Was
    `test_the_shorter_cutter_no_longer_lowers_the_band_at_the_routers_feed`, after > before, with the whole loop at
    the Onsrud's peak and the #201's three flutes at 27.3N; before that `test_the_move_lowers_the_band`.)"""
    for label in ("x", "y"):
        assert _stiff(after, label) < _stiff(before, label)
    # each cutter at the same peak, 91.6N with the radial share (R2 fix D, fix-B2-rereview m1: was x2.73, at 81.9N)
    assert "x3.05" in before.message and "x3.05" in after.message


def test_holds_is_no_longer_vacuous_along_x(project):
    """E1 read 0mm along X (6.3e-32mm): the gantry grounded at its spares where the cut entered. With its feet on the
    path, guides and drives as springs, it reads the frame (the feasibility study §1.1: 13.6µm rigid)."""
    c = _tip(build_file("parts/variants.py:Gantry", root=project, only=["holds"]), "holds")
    assert c.passed and c.warns != "holds-vacuous", c.message
    assert 0.010 < c.measured.value < 0.030, c.measured


def test_the_weak_router_fails_even_at_its_stiff_end_on_the_beams_torsion(weak):
    assert not weak.passed, weak.message
    assert "along y even the stiff end moves " in weak.message and "the top term is x.bed: twin beams, or a closed " \
        "section" in weak.message, weak.message
    assert _stiff(weak, "y") > 400  # the research's 400-600µm of beam torsion alone
    assert "x.bed: extrusion_hfs5_4040, It 0.10 to 0.15·I (typical)" in weak.message
    brackets = [i for i in weak.inputs if i.name.startswith("along y: the brackets ")]
    assert len(brackets) == 2 and all("(placeholder)" in i.value and "a friction pivot about its leg's screw" in i.value
                                      for i in brackets), [i.name for i in weak.inputs]
    assert "even the upper bound of its first mode is " in weak.message  # low-first-mode: under 30Hz


def test_each_design_move_lowers_the_band(weak, two_z, after):
    """Z on two rails first, then the strong router's axial paths (a closed U beam on two rails, plate uprights):
    the stiff end along Y falls each time, and the last no longer fails."""
    assert _stiff(weak, "y") > _stiff(two_z, "y") > _stiff(after, "y")
    assert after.passed


def test_the_help_pages_worked_example_is_these_builds(weak, two_z, after):
    """`aicad help stiffness` works this example through (R2 Task 12): its figures are these, within 5%."""
    from aicad.structure.stiffness_help import WORKED

    for key, built in (("weak", weak), ("two_z", two_z), ("router", after)):
        assert _stiff(built, "y") == pytest.approx(WORKED[key], rel=0.05), (key, _stiff(built, "y"))


def test_the_weak_routers_screws_carry_no_allow_of_the_routers(project):
    """R2 fix F2 (fix-F-rereview I3): the router's short-engagement allows sit in its own builds (Router, XStage,
    YStage), never on a shared part's taps, so none covers a variant's screw with a reason false for it, and none is
    left unused in it. The weak router's M5x12 into X's plate (1.1·d), which XPlate's allow silenced as "Z's bed's four
    M5x16 engage 9.5mm", now warns, as its other screws kept from before fix F do; it reuses YStage whole, the
    spoilboard's M5x20 and their allow with it; it drives nothing into the base, so the base carries no allow."""
    from aicad.core.part import allow_covers

    result = build_file("variants/weak_router.py", root=project, only=["screw_fits"])
    short = [d for d in result.diagnostics if d.code == "short-engagement"]
    allowed = [(d.path, d.message.split(":")[0]) for d in short if d.suppressed_reason]
    assert allowed == [("weak_router.y", "screw_fits(M5x20)")], allowed
    [z_bed] = [d for d in short if d.path == "weak_router.x" and d.message.startswith("screw_fits(M5x12): M5x12 "
                                                                                      "engages 5.5mm")]
    assert z_bed.level == "warning" and z_bed.suppressed_reason is None, z_bed
    root = result.built.part
    allows = [(part, a) for part in (root, root.base, root.x, root.x.plate, root.y, root.y.plate)
              for a in part.scoped_allows if a.code == "short-engagement"]
    assert [(part.path, a.on.path) for part, a in allows] == [("weak_router.y", "weak_router.y.plate")], allows
    assert all(any(all(allow_covers(a.on, f) for f in d.flags) for d in short) for _, a in allows)  # none unused
