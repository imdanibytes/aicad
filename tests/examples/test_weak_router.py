"""R2 Task 8 (spec §9, §11.3): the router's tip before the move (the #201: X and Y straddle on the cutter), `holds` no
longer vacuous along X (the gantry with its feet on the path: 13.6µm rigid, as the feasibility study read it), and the
deliberately weak router (`examples/router/variants/weak_router.py`: one 4040 on single brackets, one X rail, one Z
rail) failing even at its stiff end, its single brackets' friction pivots first (R2 fix G1: its beam hangs on them
alone); the design moves each lower the band, the strong router's axial paths the last. R2 fix G1: the router's
cutter comparison (its docstring's "The cutter"), each row built here."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

VARIANTS = '''
from aicad import *
from aicad.kits import cnc, mech
from aicad.kits.cnc import C3D_201, EndMillSpec
from parts.router import CUT, Router, tip_cut


class Before(Router):
    """The router with the #201, 45.5mm out (before tip_ok's move)."""

    end_mill: EndMillSpec = C3D_201


class LowRunout(Before):
    """The #201 under 20µm of runout (a better collet than the DC52's listed 0.05mm): every flute cuts at 0.04mm."""

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        cut = tip_cut(self.end_mill, "hardwood", self.fz, self.x.spindle, runout=0.015 * mm)
        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=CUT, cut=cut, within=0.1 * mm, by=[x, y, z],
                          name="tip_ok wood")


class Gantry(Router):
    """holds on the gantry with its feet on the path, the cut at the tip along X."""

    def checks(self):
        yield holds_ok(self.x.bed, self.left, self.x.mplate, self.brackets_l, self.brackets_r, self.base,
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
def fast(project):
    """The Onsrud at three times the router's feed rate, 0.12mm a tooth (`Router.fz`, a setting)."""
    return _tip(build_file("parts/router.py", root=project, only=["tip_ok wood"], overrides={"fz": "0.12mm"}),
                "tip_ok wood")


@pytest.fixture(scope="module")
def low_runout(project):
    return _tip(build_file("parts/variants.py:LowRunout", root=project, only=["tip_ok wood"]), "tip_ok wood")


@pytest.fixture(scope="module")
def weak(project):
    return _tip(build_file("variants/weak_router.py", root=project, only=["tip_ok"]))


@pytest.fixture(scope="module")
def two_z(project):
    return _tip(build_file("variants/weak_router.py:TwoZRails", root=project, only=["tip_ok"]))


def test_before_the_move_x_and_y_fail_on_the_cutter(before):
    """The hand budget's expectation (the feasibility study §4): the #201's band decides both. R3 Task 4 (the router's
    plates superelements, their stiff ends where they are screwed, not R2's x0.284 plate band): X's stiff end reads
    103µm (104µm with Z's sheet motor bracket, sheet metal round two), over the 0.1mm, so X fails on the cutter even
    at its stiff end. Fab gaps 2026-11-08: the spindle's nose read from its shaft (30.4 to 301µm of each), X's stiff
end reads 134µm and Y's 118µm, so both fail even at the stiff end, the cutter still the top term. (Was
`test_before_the_move_x_fails_and_y_straddles_on_the_cutter`, the nose rigid: X 104µm, Y a straddle the cutter decided;
before that `test_before_the_move_x_and_y_straddle_on_the_cutter`: X 88.4 to 591µm, a straddle.)"""
    assert not before.passed, before.message
    assert "along x even the stiff end moves 134µm, over 100µm: the top term is x.z.cutter" in before.message, \
        before.message
    assert "along y even the stiff end moves 118µm, over 100µm: the top term is x.z.cutter" in before.message, \
        before.message
    assert "fails even at the stiff end: along x at " in before.message
    assert "fails even at the stiff end: along y at " in before.message
    assert "x.z.cutter: carbide rod 45.5mm out of its nut" in before.message


def test_the_shorter_cutter_lowers_the_band_at_the_routers_feed(before, after):
    """R2 fix G1: at the router's feed, 0.04mm a tooth on the DC52's listed 0.05mm of runout, the #201's three flutes
    cut on one effective tooth and peak at 81.9N (91.6N with the radial share, x3.05 on its term), the Onsrud's one
    flute at 27.3N (30.5N, x1.02); the loop is held at the 30N design point (a frame responds to the mean) and only the
    cutter at its peak, so the Onsrud's 32.8mm lowers the stiff ends (measured X 93.1 to 34.7µm, Y 89.4 to 30.7µm).
    (R2 fix B2: at 0.12mm a turn both peaked at 81.9N, x3.05 each. Was
    `test_the_shorter_cutter_no_longer_lowers_the_band_at_the_routers_feed`, after > before, with the whole loop at
    the Onsrud's peak and the #201's three flutes at 27.3N; before that `test_the_move_lowers_the_band`.)"""
    for label in ("x", "y"):
        assert _stiff(after, label) < _stiff(before, label)
    assert "x3.05 (one effective tooth;" in before.message and "x1.02 (1 flute;" in after.message


def test_holds_is_no_longer_vacuous_along_x(project):
    """E1 read 0mm along X (6.3e-32mm): the gantry grounded at its spares where the cut entered. With its feet on the
    path, guides and drives as springs, it reads the frame (the feasibility study §1.1: 13.6µm rigid)."""
    c = _tip(build_file("parts/variants.py:Gantry", root=project, only=["holds"]), "holds")
    assert c.passed and c.warns != "holds-vacuous", c.message
    assert 0.010 < c.measured.value < 0.030, c.measured


def test_the_weak_router_fails_even_at_its_stiff_end_on_its_single_brackets(weak):
    """R2 fix G1: with its beam on its two single brackets alone, they come first along Y (each a friction pivot about
    its leg's screw), the beam's torsion behind them. (Was `..._on_the_beams_torsion`: "the top term is x.bed", the
    right end screwed rigid to X's motor plate besides; T8 I4 foresaw the flip.)"""
    assert not weak.passed, weak.message
    assert "along y even the stiff end moves " in weak.message, weak.message
    assert "the top term is the brackets x.br_r–x.mplate: a second bracket, a joining plate, or a brace" in \
        weak.message, weak.message
    assert _stiff(weak, "y") > 400  # the research's 400-600µm of beam torsion alone
    # R3 Task 6: the 4040's It is its traced outline's solve, banded to 0.1·I (was "It 0.10 to 0.15·I (typical)")
    assert "x.bed: extrusion_hfs5_4040, It solved to 0.1·I (typical)" in weak.message
    brackets = [i for i in weak.inputs if i.name.startswith("along y: the brackets ")]
    assert len(brackets) == 2 and all("(placeholder)" in i.value and "a friction pivot about its leg's screw" in i.value
                                      for i in brackets), [i.name for i in weak.inputs]
    # low-first-mode: R3 Task 7, the lumped mode under 30Hz (was "even the upper bound of its first mode is ")
    # W4: 6.99 (6.98 on five feet: the router's sixth foot, the mains box's mass). Sheet metal round two: 6.98 (Z's
    # sheet motor bracket, lighter than its 12mm plate)
    assert "the first mode is 6.28 to 6.98Hz (lumped, at each direction's worst pose), under 30Hz" in weak.message
    assert "x3.05" not in weak.message and "x1.02 (1 flute;" in weak.message  # the router's wood check, its cut


def test_the_weak_routers_beam_hangs_on_one_bracket_at_each_end(weak):
    """R2 fix G1 (T8 I1): the beam's right end is a single-bracket friction pivot, as its left is. It was screwed end-on
    to X's motor plate too: WeakMotorPlate inherited MotorPlate's four M5 into the bed's end, two of which line up with
    the 4040's end taps, and that joint read rigid at the stiff end, so the right bracket carried 0.19µm along Y to
    the left's 257µm. Now no screw joins the beam to the plate, and each bracket carries its share."""
    assert not [i.name for i in weak.inputs if "Extrusion–WeakMotorPlate" in i.name or "x.mplate–x.bed" in i.value], \
        [i.name for i in weak.inputs]
    ends = {}
    for side in ("left–x.br_l", "x.br_r–x.mplate"):
        [term] = [i for i in weak.inputs if i.name == f"along y: the brackets {side}"]
        ends[side] = float(term.value.split("µm")[0])
    assert all(end > 100 for end in ends.values()), ends  # each a pivot: hundreds of µm at its stiff end
    assert 0.5 < ends["x.br_r–x.mplate"] / ends["left–x.br_l"] < 2, ends
    # T8 m7: X's rail on its T-nuts resolves to the 4040 they sit in (`kernel.tip._holder_of`, on a built rail)
    assert "along y: x.plate on x.bed's rails" in {i.name for i in weak.inputs}, [i.name for i in weak.inputs]


def test_a_term_at_a_soft_end_that_is_a_mechanism_reads_so_never_0um(weak):
    """R2 fix G1: with both single brackets pinned at the soft end, the beam rolls freely on them, so along Y the soft
    end is a mechanism; each term's band read "...–0µm" there (the unsolved end's shares taken as none)."""
    y = weak.message[weak.message.index("along y at "):weak.message.index("along z at ")]
    assert "µm–a mechanism at " in y.split("\n")[0], y.split("\n")[0]
    terms = [line for line in y.split("\n") if line[:5].strip().rstrip(".").isdigit()]
    assert terms and all(line.split("  ")[-2].endswith("–a mechanism") for line in terms), terms
    assert "–0µm" not in y


def test_each_design_move_lowers_the_band(weak, two_z, after):
    """Z on two rails first, then the strong router's axial paths (a closed U beam on two rails, plate uprights):
    the stiff end along Y falls each time, and the last no longer fails."""
    assert _stiff(weak, "y") > _stiff(two_z, "y") > _stiff(after, "y")
    assert after.passed


def test_the_help_pages_worked_example_is_these_builds(weak, two_z, after):
    """`aicad help tip` works this example through (R2 Task 12): its figures are these, within 5%."""
    from aicad.kits.cnc.help import WORKED

    for key, built in (("weak", weak), ("two_z", two_z), ("router", after)):
        assert _stiff(built, "y") == pytest.approx(WORKED[key], rel=0.05), (key, _stiff(built, "y"))


def test_the_help_pages_report_is_the_routers(after):
    """R2 fix G2 (T12 I2): `aicad help tip` quotes the router's wood report: its lines along X (`SAMPLE`), in
    order, each a whole line of the report (final review m6: three were cut, though the page said whole) or, ending
    in "…", the start of one; its cross line along Y (`CROSS`), and the pass's soft end along Y
    (`WORKED["router_soft"]`)."""
    from aicad.kits.cnc.help import SAMPLE, WORKED

    flat = " ".join(after.message.split())
    x, y = flat[:flat.index("along y at ")], flat[flat.index("along y at "):flat.index("along z at ")]
    lines = [" ".join(line.split()) for line in after.message[:after.message.index("along y at ")].splitlines()]
    assert "cross:" not in y  # R3 Task 4: under 10% on the router; `CROSS` is the weak router's (below)
    at = 0
    for run in (" ".join(r.split()) for r in SAMPLE):
        cut = run.endswith("…")
        found = next((i for i in range(at, len(lines))
                      if (lines[i].startswith(run[:-1].rstrip()) if cut else lines[i] == run)), None)
        assert found is not None, run
        at = found + 1
    soft = float(y.split(" N/µm (")[1].split("µm–")[1].split("µm")[0])
    assert soft == pytest.approx(WORKED["router_soft"], rel=0.05), soft
    assert y.startswith("along y at ") and "straddles: along y at " in flat  # fab gaps 2026-11-08: the nose read


def test_the_help_pages_weak_router_story_is_these_builds(weak, two_z):
    """R2 fix G2: `aicad help tip`'s worked example: Z on two rails still fails on the brackets, and the weak
    router's first modes are about 6 to 7Hz, lumped (it warns low-first-mode), as the page says (R3 Task 7: was "at
    most 7 to 12Hz", Rayleigh's). R3 Task 4: its cross line
    (`CROSS`) is the weak router's along Y (the router's are each under 10%)."""
    import re

    from aicad.kits.cnc.help import CROSS

    flat = " ".join(weak.message.split())
    assert CROSS in flat[flat.index("along y at "):flat.index("along z at ")], flat

    assert "the top term is the brackets x.br_r–x.mplate" in two_z.message, two_z.message
    modes = [float(v) for v in re.findall(r"first mode ([\d.]+)Hz \(lumped; ", weak.message)]
    assert len(modes) == 3 and all(6 < hz < 7.5 for hz in modes), modes  # R3 Task 7: 6.28 to 6.98 (was 7.8 to 12)


def test_the_weak_routers_screws_carry_no_allow_of_the_routers(project):
    """R2 fix F2 (fix-F-rereview I3): the router's short-engagement allows sit in its own builds (Router, XStage,
    YStage), never on a shared part's taps, so none covers a variant's screw with a reason false for it, and none is
    left unused in it. It reuses YStage whole, the spoilboard's M5x20 and their allow with it; it drives nothing into
    the base, so the base carries no allow. R2 fix G1: weak in stiffness, not in its fasteners: its Z bed's screws are
    the router's M5x16, allowed in WeakX on its own plate with its own reason (no chain riser here), and no other
    screw warns (its stages' screws were kept from before fix F: 9 short-engagement and 6 cnc-tap-depth warnings).
    (Was: the M5x12 into X's plate, 5.5mm, warned unallowed.)"""
    from aicad.core.part_joints import allow_covers

    result = build_file("variants/weak_router.py", root=project, only=["screw_fits"])
    short = [d for d in result.diagnostics if d.code == "short-engagement"]
    allowed = sorted((d.path, d.message.split(":")[0]) for d in short if d.suppressed_reason)
    assert allowed == [("weak_router.x", "screw_fits(M5x16)"), ("weak_router.y", "screw_fits(M5x20)")], allowed
    assert len(short) == 2, [d.message for d in short]
    [z_bed] = [d for d in short if d.path == "weak_router.x"]
    assert z_bed.message.startswith("screw_fits(M5x16): M5x16 engages 9.5mm") and "riser" not in \
        z_bed.suppressed_reason and "Z's bed's four M5x16 engage 9.5mm (1.9·d)" in z_bed.suppressed_reason, z_bed
    root = result.built.part
    allows = [(part, a) for part in (root, root.base, root.x, root.x.plate, root.y, root.y.plate)
              for a in part.scoped_allows if a.code == "short-engagement"]
    assert sorted((part.path, *(t.path for t in a.on)) for part, a in allows) == [("weak_router.x", "weak_router.x.plate"),
                                                                    ("weak_router.y", "weak_router.y.plate")], allows
    assert all(any(all(allow_covers(a.on[0], f) for f in d.flags) for d in short) for _, a in allows)  # none unused
    lints = [d for d in result.diagnostics if d.code.startswith("cnc-") and d.level in ("warning", "error")]
    assert not lints, [d.message for d in lints]


def test_the_routers_cutter_comparison_is_these_builds(before, after, fast, low_runout, weak, two_z):
    """R2 fix G1: the router's docstring's "The cutter" compares, at the 30N wood check, the Onsrud at the router's
    0.04mm a tooth (after), the Onsrud at 0.12mm (fast), the #201 at 0.04mm on the DC52's 0.05mm of runout (before:
    one effective tooth) and under 20µm (low_runout: every flute), each row its build's; and the weak router's
    docstring quotes its own and TwoZRails' stiff ends and first modes."""
    import ast

    from tests.examples.test_router import _flat, _heads

    doc = _flat(ast.get_docstring(ast.parse((ROUTER / "parts" / "router.py").read_text(encoding="utf-8"))))
    h = {name: _heads(c) for name, c in (("after", after), ("fast", fast), ("before", before), ("low", low_runout))}

    def xy(name):
        x, y = h[name]["x"], h[name]["y"]
        return f"X {x['stiff']} to {x['soft']}, Y {y['stiff']} to {y['soft']}"

    said = [f"(x3.05) and reads {xy('fast')};", f"peaks at 81.9N too: {xy('before')};", f"27.3N: {xy('low')}, level",
            f"Z reads {h['before']['z']['stiff']} to {h['before']['z']['soft']} with the #201:",
            f"Z {h['after']['z']['stiff']} to {h['after']['z']['soft']} (fab gaps"]
    assert not [text for text in said if text not in doc], [text for text in said if text not in doc]
    assert "x3.05 (one effective tooth;" in before.message and "x3.05 (1 flute;" in fast.message
    assert "x1.02 (3 flutes;" in low_runout.message
    # the tie: the #201 under 20µm against the Onsrud at the same feed rate, within 10% at each end
    for axis in "xy":
        for end in ("stiff", "soft"):
            assert float(h["low"][axis][end]) == pytest.approx(float(h["fast"][axis][end]), rel=0.1)
    source = (ROUTER / "variants" / "weak_router.py").read_text(encoding="utf-8")
    weak_doc = _flat(ast.get_docstring(ast.parse(source)))
    w, t = _heads(weak), _heads(two_z)
    def mode(axis, its=""):  # R3 Task 7: the lumped mode between its bounds (was "its first mode at most 12Hz")
        m = w[axis]
        return (f"{its}{m['mode']}Hz, Dunkerley {m['dunkerley']} to Rayleigh {m['rayleigh']}" if its else
                f"{m['mode']}Hz, {m['dunkerley']} to {m['rayleigh']}")

    said = [f"X {w['x']['stiff']}µm ({mode('x', 'its first mode ')}), Y {w['y']['stiff']}µm "
            f"({mode('y')}), Z {w['z']['stiff']}µm ({mode('z')})",
            f"lowers the band a little (X {t['x']['stiff']}µm, Y {t['y']['stiff']}µm)",
            f"is the move that counts (Y {h['after']['y']['stiff']} to {h['after']['y']['soft']}µm, a straddle"]
    assert not [text for text in said if text not in weak_doc], [text for text in said if text not in weak_doc]
    assert all(w[axis]["soft"].startswith("a mechanism at ") for axis in "yz"), (w["y"], w["z"])


def test_the_weak_routers_docstring_says_whole_designs_are_compared():
    """Final review m19: its docstring said its design moves are "tried one at a time"; the test above swaps whole
    designs (TwoZRails, the strong router), as its own later sentences and the help say."""
    text = " ".join((Path(__file__).parents[2] / "examples" / "router" / "variants" / "weak_router.py")
                    .read_text(encoding="utf-8").split('"""')[1].split())
    assert "tried one at a time" not in text and "not one move at a time" in text, text[:300]
    assert "compared, whole designs against it" in text


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("router/variants/weak_router.py")
