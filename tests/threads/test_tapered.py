"""Sealing pipe threads and the hose thread (Fluids, round two): ISO 7-1's R (external taper 1:16), Rc (internal
taper) and Rp (internal parallel), each with G's sizes, pitches and gauge-plane diameters; ASME B1.20.1's NPT, 1/16
to 2; ASME B1.20.7's 3/4-11.5 NH. Their tables round-trip; an external taper is drawn as its cone (cosmetic), every
size on a turned part; a tapered tapped hole is cosmetic, its drill the table's; a taper is refused on FDM; a taper
pair mates by its standard, its least engagement the gauge length (R) or L1 (NPT); R with NPT, R into G, and Rc as
a screw are refused; NH mates by class 2A/2B; the drawing callouts."""
import math

import pytest

from aicad import build, hole, mm, thread
from aicad.drawing import callouts
from aicad.drawing.kernel.drawing import part_drawing
from aicad.drawing.kernel.drawing_auto import thread_designation
from aicad.kernel.evaluate import evaluate
from aicad.hole.kernel.fab_holes import hole_rows
from aicad.kernel.faces import is_valid, solids_of, volume
from aicad.kernel.shop_frame import shop_frame
from aicad.thread.kernel.thread_checks import class_clearance
from aicad.profile import Profile
from aicad.thread import ISO7, NPT, Thread, ThreadError, mate_fault
from tests.threads.pipe_parts import G34, NH34, NPT34, R34, RC34, RP34, Joint, Nipple, Socket

CNC = Profile(process="cnc")
INCH = 25.4


class PrintedNipple(Nipple):
    process = "fdm"


# --- the tables -----------------------------------------------------------------------------------------------------


def test_r3_4_is_g3_4s_form_on_a_taper():
    assert (R34.family, R34.designation, R34.label, R34.sides) == ("iso7", "R3/4", "R3/4", "external")
    assert R34.major_d == G34.major_d and R34.pitch == G34.pitch and R34.depth == G34.depth
    assert R34.pitch_d.value == pytest.approx(25.279, abs=0.001) and R34.minor_d.value == pytest.approx(24.117, abs=1e-3)
    assert R34.thread_angle.value == 55 and R34.taper == 1 / 16
    assert R34.gauge_length.value == 9.5 and R34.useful_length.value == 14.5  # ISO 7-1: 9.5 + 2.75 turns
    assert R34.small_d.value == pytest.approx(26.441 - 9.5 / 16)
    assert R34.major_at(9.5) == pytest.approx(26.441)


def test_rc_and_rp_are_its_sockets():
    assert (RC34.sides, RC34.taper, RC34.tap_drill.value) == ("internal", 1 / 16, 23.75)
    assert (RP34.sides, RP34.taper, RP34.tap_drill.value) == ("internal", 0.0, 24.0)
    assert not RP34.tapered and RP34.small_d == RP34.major_d
    assert thread.pipe("R 1 1/2").designation == "R1 1/2" and thread.pipe("R2").useful_length.value == 23.4


def test_npt_3_4():
    t = thread.npt("3/4")
    assert t is not None and t.label == "3/4-14 NPT" and thread.pipe("3/4-14 NPT") == t == thread.npt("3/4-14 NPT")
    assert (t.family, t.thread_angle.value, t.taper) == ("npt", 60, 1 / 16)
    assert t.pitch.value == pytest.approx(25.4 / 14) and t.depth.value == pytest.approx(0.8 * 25.4 / 14)
    assert t.e0.value == pytest.approx(0.96768 * INCH)  # E0
    assert t.pitch_d.value == pytest.approx(0.98887 * INCH, abs=1e-4)  # E1, the hand-tight plane's
    assert t.gauge_length.value == pytest.approx(0.339 * INCH) and t.useful_length.value == pytest.approx(0.5457 * INCH)
    assert t.tap_drill.value == pytest.approx(59 / 64 * INCH, abs=1e-4)
    assert t.major_d.value < 1.050 * INCH  # under the pipe's OD (its crests truncated)
    assert thread.npt("1 1/4").label == "1 1/4-11.5 NPT"


def test_nh_3_4():
    t = thread.nh("3/4-11.5 NH")
    assert t == thread.nh("3/4") == thread.pipe("3/4-11.5 NH")
    assert (t.family, t.thread_angle.value, t.taper, t.label) == ("nh", 60, 0.0, "3/4-11.5 NH")
    assert t.major_d.value == pytest.approx(1.0725 * INCH) and t.pitch.value == pytest.approx(25.4 / 11.5)
    assert t.pitch_d.value == pytest.approx(1.016 * INCH, abs=0.002)  # B1.20.7's 2B least pitch diameter
    assert t.tap_drill.value == pytest.approx(0.9595 * INCH, abs=1e-4)
    assert t.form(True, process="cnc").tolerance == "2A" and t.form(False, process="cnc").tolerance == "2B"
    assert t.form(True, process="fdm").crest_r < t.major_d.value / 2  # printed: like metric, [fits] thread in


@pytest.mark.parametrize("make, name, match", [
    (thread.pipe, "R5/8", 'named like "R3/4"'), (thread.pipe, "Rc7/8", 'named like "Rc3/4"'),
    (thread.npt, "3/4-18 NPT", "has 14 threads per inch"), (thread.npt, "5/8", 'named like "3/4-14 NPT"'),
    (thread.nh, "1 1/2-9 NH", "fire-hose sizes are not in aicad"), (thread.nh, "3/4-14", "has 11.5 threads"),
    (thread.pipe, "3/4", 'named like "G3/4"')])
def test_unknown_names_are_refused(make, name, match):
    with pytest.raises(ThreadError, match=match):
        make(name)


def test_every_number_carries_its_source():
    for t in (R34, RC34, RP34, NPT34, NH34):
        assert t.source and ("read" in t.source)
    assert "machiningdoctor" in R34.source and "chicagotube" in NPT34.source and "B1.20.7" in NH34.source


# --- an external taper: its cone ------------------------------------------------------------------------------------


def _cone(t, length):
    big, small = t.major_at(length) / 2, t.small_d.value / 2
    return math.pi * length * (big * big + big * small + small * small) / 3


def test_an_r_thread_is_its_cone_on_the_collar():
    built = evaluate(Nipple(R34, 15 * mm))
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert volume(shape) == pytest.approx(math.pi * 400 * 8 + _cone(R34, 15), rel=1e-6)
    roles = {t.role for tags in built.body.table.faces.values() for t in tags if str(t.feature) == "nipple.thread"}
    assert roles == {"side", "end"}  # its start lies on the collar's top, fused


@pytest.mark.parametrize("spec", [thread.pipe(f"R{s}") for s in ISO7] + [thread.npt(s) for s in NPT],
                         ids=lambda t: t.label)
def test_every_size_builds_as_its_cone(spec):
    length = math.ceil(spec.useful_length.value)
    built = evaluate(Nipple(spec, length * mm))
    assert is_valid(built.body.shape)
    assert volume(built.body.shape) == pytest.approx(math.pi * 400 * 8 + _cone(spec, length), rel=1e-6)


def test_a_taper_shorter_than_its_gauge_length_is_refused():
    with pytest.raises(ThreadError, match="does not reach its gauge plane: it needs at least its basic gauge length"):
        Thread(R34, 9 * mm)
    with pytest.raises(ThreadError, match="L1, its hand-tight engagement"):
        Thread(NPT34, 8 * mm)
    with pytest.raises(ThreadError, match="takes no modelled lead-in"):
        Thread(R34, 15 * mm, bevel=True)


def test_an_rc_or_rp_is_no_screw():
    for t in (RC34, RP34):
        with pytest.raises(ThreadError, match=r'internal thread .*thread.pipe\("R3/4"\)'):
            Thread(t, 15 * mm)


def test_a_taper_is_not_printed():
    with pytest.raises(ThreadError, match=r'sealing pipe thread.*thread.pipe\("G3/4"\)'):
        evaluate(PrintedNipple(R34, 15 * mm))
    with pytest.raises(ThreadError, match="sealing pipe thread"):
        hole.tapped(NPT34).resolve("fdm")
    with pytest.raises(ThreadError, match="parallel socket of a sealing R"):
        hole.tapped(RP34).resolve("fdm")


# --- a tapped taper: cosmetic ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", [thread.pipe(f"Rc{s}") for s in ISO7] + [thread.pipe(f"Rp{s}") for s in ISO7]
                         + [thread.npt(s) for s in NPT], ids=lambda t: t.label)
def test_every_size_taps_its_tables_drill(spec):
    h = hole.tapped(spec)
    assert h.segments[0].d == spec.tap_drill and h.thread == spec.label and spec.call in h.call
    resolved = h.resolve("cnc")
    assert resolved.thread is None and resolved.segments[0].d == spec.tap_drill.value
    assert h.sources == (spec.source,)
    if spec.tapered:
        assert "without a taper reamer" in h.segments[0].note


def test_a_tapped_taper_builds_cosmetic():
    built = evaluate(Socket(NPT34))
    assert is_valid(built.body.shape)
    assert volume(built.body.shape) == pytest.approx(50 * 50 * 18 - math.pi * (NPT34.tap_drill.value / 2) ** 2 * 18,
                                                    rel=1e-6)


def test_tapping_an_r_or_modelling_a_taper_is_refused():
    with pytest.raises(ThreadError, match=r'external taper: its socket is an Rc .*thread.pipe\("Rc3/4"\)'):
        hole.tapped(R34)
    with pytest.raises(ThreadError, match="never modelled"):
        hole.tapped(RC34, modelled=True)
    assert hole.tapped(RP34, modelled=True).resolve("cnc").thread is not None  # a parallel Rp may be modelled


# --- threads_mate -----------------------------------------------------------------------------------------------------


def _mate(joint):
    [check] = [c for c in build(joint, CNC).checks if c.name.startswith("threads_mate")]
    return check


@pytest.mark.parametrize("nut, gauge", [(RC34, "ISO 7-2's plug and ring gauges"), (RP34, "ISO 7-2")])
def test_r_into_rc_or_rp_mates_by_its_standard(nut, gauge):
    check = _mate(Joint(R34, nut))
    assert check.status == "pass", check.message
    assert f"R3/4 into {nut.label}: machined, a sealing pipe thread mating by its standard (no class" in check.message
    assert gauge in check.message and "engaged 12.0mm (>= 9.5mm, ISO 7-1's basic gauge length" in check.message


def test_npt_mates_npt_hand_tight():
    check = _mate(Joint(NPT34, NPT34))
    assert check.status == "pass", check.message
    assert "ASME B1.20.1's L1 plug and ring gauges" in check.message and "(>= 8.6106mm, L1" in check.message


def test_a_taper_engaged_under_its_gauge_length_fails():
    check = _mate(Joint(R34, RC34, engaged=8 * mm))
    assert check.status == "fail" and check.code == "threads-misfit"
    assert "engages 8.0mm of the nut, under 9.5mm (ISO 7-1's basic gauge length" in check.message
    assert "a deeper socket" in check.message
    check = _mate(Joint(R34, RC34, engaged=8 * mm, engagement=6 * mm))
    assert check.status == "pass", check.message


@pytest.mark.parametrize("screw, nut, words", [
    (R34, G34, "R mates an Rc or an Rp"), (R34, NPT34, "55deg Whitworth form, NPT 60deg"),
    (NPT34, RC34, "55deg Whitworth form, NPT 60deg"), (R34, thread.pipe("Rc1/2"), "only on one size")])
def test_mixed_pairs_are_refused(screw, nut, words):
    check = _mate(Joint(screw, nut))
    assert check.status == "fail" and check.code == "threads-misfit" and words in check.message


def test_mate_fault_names_the_sides():
    assert mate_fault(R34, RC34) is None and mate_fault(R34, RP34) is None and mate_fault(NPT34, NPT34) is None
    assert "is an internal thread" in mate_fault(RC34, RC34)
    assert "is an external thread" in mate_fault(G34, R34)
    assert "one size and hand" in mate_fault(R34, thread.pipe("Rc3/4", hand="left"))


def test_class_clearances():
    assert class_clearance(NH34) == ("2A", "2B", pytest.approx(0.254))
    assert class_clearance(R34) == ("", "", 0.0) and class_clearance(NPT34) == ("", "", 0.0)


@pytest.mark.slow
def test_nh_mates_nh_by_class():
    check = _mate(Joint(NH34, NH34, engagement=10 * mm))
    assert check.status == "pass", check.message
    assert "3/4-11.5 NH: machined, mating by class 2A/2B" in check.message and "254µm" in check.message


# --- drawings ---------------------------------------------------------------------------------------------------------


def test_designations():
    assert thread_designation(R34, None) == "R3/4"
    assert thread_designation(thread.pipe("R3/4", hand="left"), None) == "R3/4 LH"
    assert thread_designation(NPT34, None) == "3/4-14 NPT"
    assert thread_designation(NH34, "2A") == "3/4-11.5 NH-2A"
    assert thread_designation(thread.nh("3/4", hand="left"), "2A") == "3/4-11.5 NH-2A-LH"


@pytest.mark.parametrize("spec, text", [(R34, "R3/4"), (NPT34, "3/4-14 NPT")])
def test_a_tapers_callout_and_length_on_its_drawing(spec, text):
    """Its start lies fused in the collar's top: its length is read back from its end along the axis."""
    r = build(Nipple(spec, 15 * mm), CNC, checks=False)
    sheet = part_drawing(r, "nipple", r.profile)[0]
    (c,) = [x for x in sheet.auto if x["kind"] == "callout" and x["feature"] == "nipple.thread"]
    assert c["text"] == text and c["class"] is None and c.get("placed") == "drawn"
    (n,) = [x for x in sheet.auto if x.get("what") == "thread length"]
    assert n["value"] == 15.0
    assert not [f for f in sheet.findings if f.code == "undimensioned-feature"], sheet.findings


@pytest.mark.parametrize("spec, text", [(RC34, "Rc3/4 THRU, tap drill ⌀23.75 THRU"),
                                        (RP34, "Rp3/4 THRU, tap drill ⌀24 THRU"),
                                        (NPT34, "3/4-14 NPT THRU, tap drill ⌀23.416 THRU")])
def test_tapped_taper_hole_callouts(spec, text):
    r = build(Socket(spec), CNC, checks=False)
    rows, _ = hole_rows(r.built, shop_frame(r.built, r.profile), r.profile, {})
    [got] = [c.text for c in callouts.hole_callouts(rows)]
    assert got == text
