"""R2 fix B2 (fix-B-rereview I1, the controller's amended decision): `tip_ok`'s loop is loaded at the stated load, or
the cut's mean where that is more, because a frame whose modes sit under tooth passing responds to the mean (the R1
research: 22 to 67Hz frames, 200Hz to 1.5kHz teeth); only the cutter, its own mode far above, deflects with the cut's
peak: its spring divided by peak/load (exact for the series spring at the tip). Checked on Z alone (the router's
ZStage, the #201 45.5mm out; in Z's own axes the tool points along x): the frame's terms read the same at the design point with and without the cut, the
cutter's term times peak/load across the tool, nothing along it (the axial peak, 0.3 x, under the load), the first
mode the cutter's own, the load line saying which; a Cut load holds the loop at its means; a mean over the load
raises the loop to it. Fix-B2-rereview: the cutter is read at its peak's resultant with the radial share (1.12x the
tangential, Krc/Ktc 0.5: m1), so a Cut load and a cut= beside a force read the same cutter (I1); the first mode is
the cutter's own on a check whose cutter factor is over 1 along every direction (m2); the record names the runout
that decided the teeth (m7)."""
import math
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
from aicad.kits import cnc, mech
from aicad.kits.cnc import C3D_201, EndMillSpec, cutting_force
from parts.router import ZStage

WOOD = cutting_force("hardwood", C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm)  # one tooth: 81.9N, mean 26.1N


class Z(ZStage):
    end_mill: EndMillSpec = C3D_201

    def checks(self):
        tip = dict(by=[self.slide])
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=30 * N, within=0.1 * mm, name="design", **tip)
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=30 * N, cut=WOOD, within=0.1 * mm, name="peak", **tip)
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=15 * N, cut=WOOD, within=0.1 * mm, name="under", **tip)
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=WOOD, within=0.1 * mm, name="means", **tip)
        r = (WOOD.feed.value ** 2 + WOOD.across.value ** 2) ** 0.5  # its in-plane mean: the drive read at it too
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=r * N, within=0.1 * mm, name="mean_force", **tip)
        sharp = cutting_force("hardwood", C3D_201, fz=0.035 * mm, ap=2.5 * mm, ae=6.35 * mm, runout=0 * mm)
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=30 * N, cut=sharp, within=0.1 * mm, name="sharp", **tip)


__main_part__ = Z
'''


@pytest.fixture(scope="module")
def peaks(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("p") / "router", ignore=IGNORE))
    (root / "parts" / "peaks.py").write_text(PEAKS)
    result = build_file("parts/peaks.py", root=root, only=["design", "peak", "under", "means", "sharp",
                                                         "mean_force"])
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
    ratio = 273 * 2.5 * 0.12 * math.hypot(1, 0.5) / 30  # 81.9N, 91.6N with its radial share, over the 30N stated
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
    """R2 fix H1 (the after-probe's stuck point #2): the cutter's peak first, then the loop's load (it was last, at the
    end of a long line, and the head showed only the loop's force)."""
    message = peaks["peak"].message
    line = "  load: the cutter across the tool at the cut's peak, 91.6N with its radial share (1.12x " \
           "the tangential 81.9N: Krc/Ktc 0.5, the slot's mean forces, 6061's ratio applied to this cut: in wood the " \
           "radial force can turn negative for a sharp tool), x3.05 (one effective tooth; its own mode far " \
           "above tooth passing), along it at the load (its 24.6N axial peak (0.3 x, the slot's mean forces) is " \
           "under it); the loop at the 30N stated (the cut's mean 26.1N: a frame whose modes sit under tooth passing " \
           "responds to the mean)"
    assert line in message, message
    assert "at 30N, the cutter at its cut's 91.6N peak, centre " in message, message  # the head says it too
    assert "read at the cut's peak, x3.05 across the tool" in message
    assert "  load: " not in peaks["design"].message


def test_the_first_mode_is_the_cutters_own(peaks):
    """Rayleigh's quotient is the shape's, not the force's: a check with a cut reads the first modes of the same force
    without one (the drive's band follows the force). "means" reads its cutter x3.14 along the tool too (its axial
    peak over its axial mean), so it discriminates there: at its peak the first mode read 390Hz against 362
    (fix-B2-rereview m2)."""
    def hz(c):
        # R3 Task 7: the band's three figures (lumped, Dunkerley, Rayleigh), each direction's (was Rayleigh's alone)
        got = re.findall(r"first mode ([\d.]+)Hz \(lumped; Dunkerley ([\d.]+) ≤ f ≤ Rayleigh ([\d.]+)\)", c.message)
        return [float(h) for row in got for h in row]

    assert hz(peaks["design"]) and hz(peaks["mean_force"])
    assert hz(peaks["peak"]) == pytest.approx(hz(peaks["design"]), rel=1e-6)
    assert hz(peaks["means"]) == pytest.approx(hz(peaks["mean_force"]), rel=1e-6)


def test_a_mean_over_the_stated_load_raises_the_loop_to_it(peaks):
    """15N stated against the cut's 26.1N mean: the frame sees the mean, so the loop is held there (and the target
    is that force over within=); the cutter at its peak's resultant, 91.6 / 26.07 = x3.51 (x3.14 the tangential's)."""
    under = peaks["under"]
    assert _ends(under, "y")[2] == pytest.approx(26.1, abs=0.05)
    assert "the loop at the cut's 26.1N mean, over the 15N stated" in under.message, under.message
    assert "x3.51" in under.message


def test_a_cut_load_holds_the_loop_at_its_means_and_the_cutter_at_its_peak_over_its_mean(peaks):
    """Across the tool the cutter at its peak's resultant over the loop's in-plane mean, 91.6N over 22.9N (the feed
    and across means' resultant, 0.878 x F̄t): x4; along it its axial peak over its axial mean, x3.14 (I1: it read
    81.9 / 26.1 = x3.14 across too, 0.878 x the peak its line named)."""
    means = peaks["means"]
    assert "the loop at the cut's mean forces" in means.message and "x3.14 its mean" in means.message, \
        means.message
    assert "across the tool 91.6N with its radial share" in means.message and "x4 the loop's 22.9N" in \
        means.message, means.message
    assert "read at the cut's peak, x4 across the tool, x3.14 along it" in means.message


def test_a_cut_load_and_a_cut_beside_its_force_read_the_cutter_alike(peaks):
    """The two ways of giving one cut: the cutter's own part of the tip's motion across the tool is the same (its peak
    resultant over its stiffness), whatever force holds the loop (I1: the Cut load read it at 0.878x). Along y, across
    the tool, where the Cut load puts its in-plane mean (Z's tool points along its own x, so the Cut's z, its axial
    load, lies across the tool here and its x along it: only y compares)."""
    means, peak = peaks["means"], peaks["peak"]
    key = _cutter_key(peak)
    assert _term(means, "y", key) == pytest.approx(_term(peak, "y", key), rel=1e-2)


def test_the_record_names_the_runout_that_decided_the_teeth(peaks):
    """m7: the #201's one tooth rests on the research's assumed 30µm: the record says so, with its source."""
    teeth = [i for i in peaks["peak"].inputs if i.name == "the cut's teeth"]
    assert len(teeth) == 1 and teeth[0].provenance == "typical", teeth
    assert "one effective tooth: fz 0.04mm under twice the runout 0.03mm (assumed: " in teeth[0].value
    assert "Rubeo and Schmitz" in teeth[0].value
    [sharp] = [i for i in peaks["sharp"].inputs if i.name == "the cut's teeth"]
    assert sharp.provenance == "declared" and "runout 0mm (stated)" in sharp.value, sharp
    assert not [i for i in peaks["design"].inputs if i.name == "the cut's teeth"]


def test_with_every_flute_cutting_the_cutter_reads_at_the_load(peaks):
    """With no runout the #201's three flutes at 0.035mm a tooth peak at 23.9N, 26.7N with the radial share, under the
    30N: the cutter is read at the load, the larger (the design point a floor, as the aluminium decision has it).
    (Was 0.04mm, 27.3N: with m1's radial share 30.5N, over the 30N.)"""
    sharp, design = peaks["sharp"], peaks["design"]
    assert "the cutter across the tool at the load too (the cut's peak, 26.7N with its radial share" in \
        sharp.message, sharp.message
    for label in ("x", "y", "z"):
        assert _ends(sharp, label) == _ends(design, label)


def test_a_cut_is_given_once_and_is_a_cut():
    from aicad.kits import cnc, mech
    from aicad.kits.cnc import C3D_201, EndMill
    from aicad.kits.cnc import cutting_force

    tool = EndMill(spec=C3D_201)
    cut = cutting_force("hardwood", C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm)
    with pytest.raises(ModelError, match="tip_ok cut is a Cut from cutting_force") as exc:
        cnc.tip_ok(tool.tip, tool, load=30 * N, cut=82 * N, within=0.1 * mm)
    assert exc.value.code == "bad-check-args"
    with pytest.raises(ModelError, match="tip_ok takes the cut once"):
        cnc.tip_ok(tool.tip, tool, load=cut, cut=cut, within=0.1 * mm)


def test_the_check_cache_keys_the_cut(tmp_path):
    """The factors are the declaration's own fields, which the check cache keys whole (`_canon(decl)`)."""
    from aicad.kits import cnc, mech
    from aicad.kits.cnc import C3D_201, EndMill
    from aicad.kits.cnc import cutting_force

    tool = EndMill(spec=C3D_201)
    slot = dict(ap=2.5 * mm, ae=6.35 * mm)
    one = cnc.tip_ok(tool.tip, tool, load=30 * N, cut=cutting_force("hardwood", C3D_201, fz=0.04 * mm, **slot),
                      within=0.1 * mm)
    three = cnc.tip_ok(tool.tip, tool, load=30 * N, cut=cutting_force("hardwood", C3D_201, fz=0.04 * mm,
                                                                       runout=0 * mm, **slot), within=0.1 * mm)
    plain = cnc.tip_ok(tool.tip, tool, load=30 * N, within=0.1 * mm)
    # 81.9N and 27.3N tangential peaks, x1.12 with the radial share, over the 30N
    assert one.peak == pytest.approx((1.0, 3.05), rel=1e-3) and three.peak == pytest.approx((1.0, 1.017), rel=1e-3)
    assert plain.peak == ()
    import dataclasses

    assert {"peak", "peak_text"} <= {f.name for f in dataclasses.fields(one)}
