"""R2 fix B2 (fix-B-rereview I1, the controller's amended decision): `tip_ok`'s loop is loaded at the stated load, or
the cut's mean where that is more, because a frame whose modes sit under tooth passing responds to the mean (the R1
research: 22 to 67Hz frames, 200Hz to 1.5kHz teeth); only the cutter, its own mode far above, deflects with the cut's
peak: its spring divided by peak/load (exact for the series spring at the tip). Checked on Z alone (the router's
ZStage, the #201 45.5mm out; in Z's own axes the tool points along x): the frame's terms read the same at the design point with and without the cut, the
cutter's term times peak/load across the tool, nothing along it (the axial peak, 0.3 x, under the load), the first
mode the cutter's own, the load line saying which; a Cut load holds the loop at its means; a mean over the load
raises the loop to it."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import N, build_file, mm
from aicad.core.graph import ModelError

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

PEAKS = '''
from aicad import *
from aicad.kits import mech
from aicad.parts import C3D_201, EndMillSpec, cutting_force
from parts.router import ZStage

WOOD = cutting_force("hardwood", C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm)  # one tooth: 81.9N, mean 26.1N


class Z(ZStage):
    end_mill: EndMillSpec = C3D_201

    def checks(self):
        tip = dict(by=[self.slide])
        yield mech.tip_ok(self.cutter.tip, self.bed, load=30 * N, within=0.1 * mm, name="design", **tip)
        yield mech.tip_ok(self.cutter.tip, self.bed, load=30 * N, cut=WOOD, within=0.1 * mm, name="peak", **tip)
        yield mech.tip_ok(self.cutter.tip, self.bed, load=15 * N, cut=WOOD, within=0.1 * mm, name="under", **tip)
        yield mech.tip_ok(self.cutter.tip, self.bed, load=WOOD, within=0.1 * mm, name="means", **tip)
        sharp = cutting_force("hardwood", C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, runout=0 * mm)
        yield mech.tip_ok(self.cutter.tip, self.bed, load=30 * N, cut=sharp, within=0.1 * mm, name="sharp", **tip)


__main_part__ = Z
'''


@pytest.fixture(scope="module")
def peaks(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("p") / "router", ignore=IGNORE))
    (root / "parts" / "peaks.py").write_text(PEAKS)
    result = build_file("parts/peaks.py", root=root, only=["design", "peak", "under", "means", "sharp"])
    return {c.name: c for c in result.checks}


def _input(c, name):
    [i] = [i for i in c.inputs if i.name == name]
    return i.value


def _ends(c, label):
    """A direction's stiff and soft ends (µm) and its force (N), from its record's head."""
    head = _input(c, f"along {label}")
    got = re.search(r"\(([\d.e+]+)µm–([\d.e+]+)µm at ([\d.]+)N", head)
    return float(got[1]), float(got[2]), float(got[3])


def _term(c, label, key):
    """A term's band (µm) along a direction, from the record."""
    value = _input(c, f"along {label}: {key}")
    got = re.match(r"([-\d.e+]+)µm–([-\d.e+]+)µm", value)
    return float(got[1]), float(got[2])


def _cutter_key(c):
    return next(i.name.split(": ", 1)[1] for i in c.inputs if i.name.startswith("along y: ") and "carbide rod" in
                i.value)


def test_the_cutter_alone_follows_the_peak_and_the_frame_the_load(peaks):
    design, peak = peaks["design"], peaks["peak"]
    key = _cutter_key(design)
    ratio = 273 * 2.5 * 0.12 / 30  # 81.9N over the 30N stated
    for label in ("y", "z"):  # across the tool (Z's own axes: it travels, and the tool points, along x)
        d_lo, d_hi = _term(design, label, key)
        p_lo, p_hi = _term(peak, label, key)
        assert p_lo == pytest.approx(ratio * d_lo, rel=0.01) and p_hi == pytest.approx(ratio * d_hi, rel=0.01)
        for i in design.inputs:  # every other term the same: the frame at the load
            if i.name.startswith(f"along {label}: ") and i.name != f"along {label}: {key}":
                other = i.name.split(": ", 1)[1]
                assert _term(peak, label, other) == pytest.approx(_term(design, label, other), rel=1e-3,
                                                                  abs=1e-3), other
        ds, dw, df = _ends(design, label)
        ps, pw, pf = _ends(peak, label)
        assert df == pf == 30  # the loop at the 30N stated
        assert ps == pytest.approx(ds + (ratio - 1) * d_lo, rel=0.01) and pw > dw
    assert _ends(peak, "x") == _ends(design, "x")  # along the tool: its axial peak, 24.6N, is under the load


def test_the_load_line_says_what_the_loop_and_the_cutter_are_held_at(peaks):
    message = peaks["peak"].message
    line = "  load: the loop at the 30N stated (the cut's mean 26.1N: a frame whose modes sit under tooth passing " \
           "responds to the mean); the cutter across the tool at the cut's 81.9N peak, x2.73 (one effective tooth; " \
           "its own mode far above tooth passing), along it at the load (its 24.6N axial peak (0.3 x, the slot's " \
           "mean forces) is under it)"
    assert line in message, message
    assert "read at the cut's peak, x2.73 across the tool" in message
    assert "  load: " not in peaks["design"].message


def test_the_first_mode_is_the_cutters_own(peaks):
    def hz(c):
        return [float(h) for h in re.findall(r"first mode along \w ≤ ([\d.]+)Hz", c.message)]

    assert hz(peaks["peak"]) == pytest.approx(hz(peaks["design"]), rel=1e-6) and hz(peaks["design"])


def test_a_mean_over_the_stated_load_raises_the_loop_to_it(peaks):
    """15N stated against the cut's 26.1N mean: the frame sees the mean, so the loop is held there (and the target
    is that force over within=); the cutter at its peak, 81.9 / 26.07 = x3.14."""
    under = peaks["under"]
    assert _ends(under, "y")[2] == pytest.approx(26.1, abs=0.05)
    assert "the loop at the cut's 26.1N mean, over the 15N stated" in under.message, under.message
    assert "x3.14" in under.message


def test_a_cut_load_holds_the_loop_at_its_means_and_the_cutter_at_its_peak_over_its_mean(peaks):
    means = peaks["means"]
    assert "the loop at the cut's mean forces" in means.message and "x3.14 its mean" in means.message, \
        means.message
    assert "read at the cut's peak, x3.14 across the tool, x3.14 along it" in means.message


def test_with_every_flute_cutting_the_cutter_reads_at_the_load(peaks):
    """With no runout the #201's three flutes peak at 27.3N, under the 30N: the cutter is read at the load, the
    larger (the design point a floor, as the aluminium decision has it)."""
    sharp, design = peaks["sharp"], peaks["design"]
    assert "the cutter across the tool at the load too (the cut's 27.3N peak is under it)" in sharp.message, \
        sharp.message
    for label in ("x", "y", "z"):
        assert _ends(sharp, label) == _ends(design, label)


def test_a_cut_is_given_once_and_is_a_cut():
    from aicad.kits import mech
    from aicad.parts import C3D_201, EndMill, cutting_force

    tool = EndMill(spec=C3D_201)
    cut = cutting_force("hardwood", C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm)
    with pytest.raises(ModelError, match="tip_ok cut is a Cut from cutting_force") as exc:
        mech.tip_ok(tool.tip, tool, load=30 * N, cut=82 * N, within=0.1 * mm)
    assert exc.value.code == "bad-check-args"
    with pytest.raises(ModelError, match="tip_ok takes the cut once"):
        mech.tip_ok(tool.tip, tool, load=cut, cut=cut, within=0.1 * mm)


def test_the_check_cache_keys_the_cut(tmp_path):
    """The factors are the declaration's own fields, which the check cache keys whole (`_canon(decl)`)."""
    from aicad.kits import mech
    from aicad.parts import C3D_201, EndMill, cutting_force

    tool = EndMill(spec=C3D_201)
    slot = dict(ap=2.5 * mm, ae=6.35 * mm)
    one = mech.tip_ok(tool.tip, tool, load=30 * N, cut=cutting_force("hardwood", C3D_201, fz=0.04 * mm, **slot),
                      within=0.1 * mm)
    three = mech.tip_ok(tool.tip, tool, load=30 * N, cut=cutting_force("hardwood", C3D_201, fz=0.04 * mm,
                                                                       runout=0 * mm, **slot), within=0.1 * mm)
    plain = mech.tip_ok(tool.tip, tool, load=30 * N, within=0.1 * mm)
    assert one.peak == pytest.approx((1.0, 2.73), rel=1e-3) and three.peak == (1.0, 1.0) and plain.peak == ()
    import dataclasses

    assert {"peak", "peak_text"} <= {f.name for f in dataclasses.fields(one)}
