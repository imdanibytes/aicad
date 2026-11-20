"""The hole vocabulary as values (M6a Task 3, spec §1, §2, §3, §7, §9 criterion 1): each constructor's nominal
segments, their resolution for FDM and for any other process, the checks they carry, explain(), and every refusal
at the caller's line. Pure: no geometry here (tests/holes/test_kernel.py builds them)."""
import pytest

from aicad import (BEARING_608, D_SHAFT_6, M3, M3_FLAT, M3_HEATSET, M4_FLAT, M4_HEATSET, PANEL_M8, PANEL_M12,
                   SHAFT_1_4, UNC1_4_20, UNC6_32, Bolt, Insert, deg, hole, inch, mm)
from aicad.catalog import CatalogError
from aicad.hole import CheckSpec, HoleError, HoleSpec
from aicad.profile import Profile

FDM, NONE = Profile(process="fdm"), Profile()


def sizes(spec, process="fdm", profile=None):
    """`(shape, d, length or None, flat or None)` of each resolved segment, rounded to 1e-6mm."""
    p = profile or (FDM if process == "fdm" else NONE)
    return [(s.shape, round(s.d, 6), None if s.length is None else round(s.length, 6),
             None if s.flat is None else round(s.flat, 6)) for s in spec.resolve(process, p).segments]


def test_m3_clearance_is_3_6_printed_and_3_4_drilled():
    spec = hole.clearance(M3)
    assert isinstance(spec, HoleSpec) and spec.purpose == "clearance" and spec.fit == "normal"
    assert sizes(spec, "fdm") == [("circle", 3.6, None, None)]
    assert sizes(spec, "none") == sizes(spec, "cnc") == sizes(spec, "sls") == [("circle", 3.4, None, None)]
    assert spec.depth is None and str(spec) == "hole.clearance(M3)"


def test_m3_flat_countersink_mouth_is_7_32_printed_and_7_12_drilled():
    spec = hole.clearance(M3_FLAT, seat="countersink")
    cone, bore = spec.resolve("fdm", FDM).segments
    assert (cone.shape, cone.role, cone.angle) == ("cone", "seat", 90.0)
    assert (cone.d, cone.d_end, cone.length) == pytest.approx((7.32, 3.6, 1.86))
    assert (bore.shape, bore.d, bore.length) == ("circle", pytest.approx(3.6), None)
    cone, bore = spec.resolve("none", NONE).segments
    assert (cone.d, cone.d_end, cone.length, bore.d) == pytest.approx((7.12, 3.4, 1.86, 3.4))
    assert spec.seat_length.value == pytest.approx(1.86)
    assert str(spec) == "hole.clearance(M3_FLAT, seat='countersink')"


def test_the_recess_widens_the_mouth_by_twice_its_tangent():
    cone = hole.clearance(M4_FLAT, seat="countersink", recess=0.3 * mm).resolve("none", NONE).segments[0]
    assert cone.d == pytest.approx(8.96 + 2 * 0.3)  # tan(45deg) = 1


def test_m3_counterbore_is_6_2_by_3_2_printed_and_6_0_by_3_2_drilled():
    spec = hole.clearance(M3, seat="counterbore")
    assert sizes(spec, "fdm") == [("circle", 6.2, 3.2, None), ("circle", 3.6, None, None)]
    assert sizes(spec, "none") == [("circle", 6.0, 3.2, None), ("circle", 3.4, None, None)]
    assert [s.role for s in spec.segments] == ["seat", "wall"]
    assert hole.clearance(M3, seat="counterbore", recess=0 * mm).seat_length == 3 * mm


def test_m3_heatset_is_4_2_by_6_7_printed_and_4_0_by_6_7_drilled():
    spec = hole.insert(M3_HEATSET)
    assert sizes(spec, "fdm") == [("circle", 4.2, 6.7, None)]
    assert sizes(spec, "none") == [("circle", 4.0, 6.7, None)]
    assert spec.depth.value == pytest.approx(6.7)
    assert spec.checks == (CheckSpec("insert wall", 1.6 * mm, why="M3_HEATSET's min wall"),)


def test_pilots_are_as_printed():
    assert sizes(hole.pilot(M3, kind="forming"), "fdm") == sizes(hole.pilot(M3, kind="forming"), "none") == [
        ("circle", 2.4, None, None)]
    assert sizes(hole.pilot(M3, kind="machine"), "fdm") == [("circle", 2.6, None, None)]  # the tap drill + 0.1mm
    assert hole.pilot(M3, kind="forming").checks[0].kind == "pilot wall"
    assert hole.pilot(M3, kind="forming").checks[0].minimum == 1.5 * mm  # 0.5·d


def test_d_shaft_6_snug_is_6_25_with_a_4_75_flat_printed():
    spec = hole.bore(D_SHAFT_6)
    assert spec.fit == "snug"
    assert sizes(spec, "fdm") == [("d", 6.25, None, 4.75)]
    assert sizes(spec, "none") == [("d", 6.0, None, 4.5)]
    assert spec.resolve("cnc", NONE).fit_class == "H7" and spec.resolve("fdm", FDM).fit_class is None


@pytest.mark.parametrize("fit, printed", [("press", 6.1), ("snug", 6.25), ("slide", 6.4)])
def test_a_printed_bore_is_never_smaller_than_its_shaft(fit, printed):
    assert sizes(hole.bore(6 * mm, fit=fit), "fdm") == [("circle", printed, None, None)]
    assert sizes(hole.bore(SHAFT_1_4, fit=fit), "none") == [("circle", 6.35, None, None)]


def test_a_bearing_bore_is_its_outside():
    assert sizes(hole.bore(BEARING_608, fit="press"), "fdm") == [("circle", 22.1, None, None)]
    assert hole.bore(BEARING_608, fit="press").resolve("cnc", NONE).fit_class == \
        "press: give the interference on the drawing"


def test_a_tapped_hole_is_its_tap_drill_with_a_cosmetic_thread():
    spec = hole.tapped(M3)
    assert sizes(spec, "cnc") == [("circle", 2.5, None, None)] and spec.thread == "M3x0.5"
    assert hole.tapped(UNC6_32).thread == "6-32 UNC"
    assert hole.tapped(UNC6_32).resolve("cnc", NONE).segments[0].d == pytest.approx(0.138 * 25.4 - 25.4 / 32)


def test_a_tapped_hole_is_refused_on_fdm():
    """G2a: an FDM tapped hole is modelled; below M5 it is refused as a thread (bad-thread), naming the insert."""
    from aicad.thread import ThreadError

    with pytest.raises(ThreadError) as exc:
        hole.tapped(M3).resolve("fdm", FDM)
    assert exc.value.code == "bad-thread"
    assert exc.value.message == ("M3x0.5: printed threads below M5 do not hold; use hole.insert(M3_HEATSET) or a "
                                 "pilot, hole.pilot(M3, kind='machine')")


def test_the_fdm_tapped_refusal_reads_true_at_every_size():
    """Minor 7: the refusal holds at every size, so it never says threads fail only below M6."""
    from aicad import M6

    assert hole.tapped(M6).resolve("fdm", FDM).thread is not None  # G2a: modelled on FDM
    with pytest.raises(HoleError) as exc:
        hole.tapped(M6, modelled=False).resolve("fdm", FDM)
    message = exc.value.message
    assert exc.value.code == "bad-hole" and "below M6" not in message
    assert "a heat-set insert of your own" in message and "hole.pilot(M6, kind='machine')" in message


def test_a_pilot_on_a_machined_part_says_what_it_is_there():
    """Minor 8: a pilot's sizes are for a print; explain() on another process says so, without refusing."""
    text = hole.pilot(M3, kind="machine").explain(process="cnc", profile=NONE)
    assert "note: a pilot is sized for a print" in text and "hole.tapped(M3)" in text
    assert "note:" not in hole.pilot(M3, kind="machine").explain(process="fdm", profile=FDM)
    assert hole.pilot(M3, kind="forming").resolve("cnc", NONE).segments[0].d == pytest.approx(2.4)


def test_a_panel_hole_is_its_makers_with_the_allowance_on_fdm():
    assert sizes(hole.panel(PANEL_M8), "fdm") == [("d", 8.4, None, 7.3)]
    assert sizes(hole.panel(PANEL_M12), "none") == [("circle", 12.2, None, None)]
    assert hole.panel(PANEL_M8).checks == (CheckSpec("panel", 2 * mm, 4 * mm, why="PANEL_M8's panel"),)


@pytest.mark.parametrize("alias, fit", [("fine", "close"), ("H12", "close"), ("medium", "normal"),
                                        ("free", "normal"), ("h13", "normal"), ("coarse", "loose"),
                                        ("H14", "loose")])
def test_fit_aliases_normalise(alias, fit):
    assert hole.clearance(M3, alias).fit == fit


def test_fits_hole_0mm_leaves_the_slicer_to_compensate():
    assert sizes(hole.clearance(M3), "fdm", Profile(process="fdm", hole_allowance=0 * mm)) == [
        ("circle", 3.4, None, None)]


def test_only_a_plain_round_bore_may_teardrop():
    assert hole.clearance(M3).resolve("fdm", FDM).teardrop is True
    assert hole.clearance(M3).resolve("none", NONE).teardrop is False
    assert hole.clearance(M3, seat="counterbore").resolve("fdm", FDM).teardrop is False
    assert hole.bore(D_SHAFT_6).resolve("fdm", FDM).teardrop is False


def _refused(error, make, words):
    with pytest.raises(error) as exc:
        make()
    assert words in exc.value.message, exc.value.message
    assert exc.value.source is not None and exc.value.source.startswith(__file__)
    return exc.value


@pytest.mark.parametrize("make, words", [
    (lambda: hole.clearance(M3, seat="countersink"), "M3 is a socket head: seat='counterbore', or M3_FLAT for a "
                                                     "countersink"),
    (lambda: hole.clearance(M3_FLAT, seat="counterbore"), "M3_FLAT is a flat head: seat='countersink', or M3 for a "
                                                          "counterbore"),
    (lambda: hole.clearance(M3, seat="spotface"), "seat is None, 'counterbore' or 'countersink'"),
    (lambda: hole.clearance(M3, recess=-0.1 * mm), "0mm or more"),
    (lambda: hole.pilot(M3, kind="wood"), "kind is 'forming'"),
    (lambda: hole.bore(D_SHAFT_6, fit="tight"), "fit is 'press', 'snug' or 'slide'"),
    (lambda: hole.bore(D_SHAFT_6, fit=["snug"]), "fit is 'press', 'snug' or 'slide'"),
])
def test_a_misused_spec_is_bad_hole_at_its_line(make, words):
    assert _refused(HoleError, make, words).code == "bad-hole"


@pytest.mark.parametrize("make, words", [
    (lambda: hole.clearance(M3, "snug"), "unknown fit 'snug' (fits: close|fine|H12, normal|medium|free|H13, "
                                         "loose|coarse|H14)"),
    (lambda: hole.clearance(UNC1_4_20, seat="counterbore"), "no counterbore data for UNC1_4_20"),
    (lambda: hole.clearance(Bolt(name="M7", d=7 * mm, head_d=11 * mm, head_h=7 * mm, nut_af=11 * mm, nut_h=5.5 * mm)),
     "no ISO 273 data for M7"),
    (lambda: hole.tapped(Bolt(name="M2", d=2 * mm, head_d=3.8 * mm, head_h=2 * mm, nut_af=4 * mm, nut_h=1.6 * mm,
                              clearances={"normal": 2.4 * mm})), "M2 has no pitch: give it, Bolt(..., pitch="),
    (lambda: hole.insert(M3), "expected an insert like M3_HEATSET"),
    (lambda: hole.clearance(M3_HEATSET), "expected a screw like M3 or M3_FLAT"),
])
def test_missing_table_data_is_unknown_hardware_at_its_line(make, words):
    assert _refused(CatalogError, make, words).code == "unknown-hardware"


def test_an_insert_of_your_own_without_a_wall_brings_no_wall_check():
    mine = Insert(name="M2_HEATSET", bolt=M3, hole_d=3.2 * mm, depth=4 * mm)
    assert hole.insert(mine).checks == ()


def test_a_seated_hole_checks_what_is_left_under_its_seat():
    assert [c.kind for c in hole.clearance(M3_FLAT, seat="countersink").checks] == ["under seat"]
    assert hole.clearance(M3).checks == ()


def test_explain_gives_each_number_its_derivation_and_source():
    text = hole.clearance(M3_FLAT, seat="countersink").explain(process="fdm")
    assert text.splitlines()[0] == "hole.clearance(M3_FLAT, seat='countersink') under fdm:"
    assert ("countersink mouth (M3_FLAT, ISO 10642, 90deg): head 6.72mm + recess 2 x 0.2mm x tan(45deg) = 7.12mm, "
            "+ FDM hole allowance ([fits] hole) 0.2mm = 7.32mm") in text
    assert "bore: ISO 273 normal (medium, H13) = 3.4mm, + FDM hole allowance ([fits] hole) 0.2mm = 3.6mm" in text
    assert "engineersedge.com/hardware/bs_en_iso_10642_14583.htm" in text and "optimas.com" in text
    assert "check under seat: the profile's min_wall" in text
    drilled = hole.clearance(M3).explain(process="none", profile=NONE)
    assert "bore: ISO 273 normal (medium, H13) = 3.4mm (none: nominal, no allowance)" in drilled


def test_explain_says_a_refusal_instead_of_raising():
    assert "refused (bad-thread): M3x0.5: printed threads below M5 do not hold" in hole.tapped(M3).explain(process="fdm")


def test_from_aicad_import_hole():
    import aicad

    assert "hole" in aicad.__all__ and "hole" in dir(aicad) and aicad.hole.clearance is hole.clearance


# Fix round 1 (review of Task 3, Minor 1 to 6)

def _screw(name, d, pitch, **kw):
    return Bolt(name=name, d=d, head_d=d * 1.8, head_h=d, nut_af=d * 1.8, nut_h=d * 0.8, pitch=pitch, **kw)


def test_a_users_metric_bolt_is_metric_whatever_its_name():
    screw = _screw("screw3", 3 * mm, 0.5 * mm)
    assert hole.designation(screw) == "M3x0.5" and hole.tapped(screw).thread == "M3x0.5"
    text = hole.clearance(screw).explain(process="none", profile=NONE)
    assert "ISO 273" in text and "ASME" not in text


def test_a_users_inch_bolt_is_inch_whatever_its_name():
    mine = _screw("Mini", UNC6_32.d, UNC6_32.pitch)
    assert hole.designation(mine) == "6-32 UNC"
    text = hole.clearance(mine).explain(process="none", profile=NONE)
    assert "M3.5" in text and "ASME" not in text and "ISO 273" in text  # 6-32 takes ISO 273's M3.5 row


def test_a_users_bolt_of_a_size_that_is_neither_gets_a_neutral_designation():
    odd = _screw("Odd", 3.17 * mm, 0.93 * mm)
    assert hole.designation(odd) == "d 3.17mm x P 0.93mm"
    assert hole.tapped(odd).thread == "d 3.17mm x P 0.93mm"
    inch_odd = _screw("Q", 0.3 * inch, 0.9 * mm, clearances={"normal": 8 * mm})
    assert hole.designation(inch_odd) == "d 7.62mm x P 0.9mm"


def test_a_bolts_own_clearances_cite_themselves_and_inch_bolts_cite_asme():
    own = _screw("screw3", 3 * mm, 0.5 * mm, clearances={"normal": 3.3 * mm})
    assert "screw3's own clearances" in hole.clearance(own).explain(process="none", profile=NONE)
    assert "ASME" in hole.clearance(UNC1_4_20).explain(process="none", profile=NONE)


@pytest.mark.parametrize("process", ["FDM", "fmd", "", None, 3])
def test_an_unknown_process_is_refused_listing_the_processes(process):
    spec = hole.clearance(M3)
    with pytest.raises(HoleError) as exc:
        spec.resolve(process, NONE)
    assert exc.value.code == "bad-hole"
    assert "fdm, sls, cnc, turn, gear, cast, wound, mould, sheet, cut, tube, sewn, wood, timber, board, none" in exc.value.message
    assert "refused (bad-hole)" in spec.explain(process=process, profile=NONE)


def test_the_known_processes_resolve():
    for process in ("fdm", "sls", "cnc", "none"):
        assert hole.clearance(M3).resolve(process, FDM)


def test_a_zero_hole_allowance_reads_as_none_added():
    text = hole.clearance(M3).explain(process="fdm", profile=Profile(process="fdm", hole_allowance=0 * mm))
    assert "bore: ISO 273 normal (medium, H13) = 3.4mm (no FDM hole allowance ([fits] hole = 0))" in text
    assert "+ FDM" not in text


def test_an_unknown_shape_allowance_or_check_kind_fails_loudly():
    from aicad.hole import Segment

    with pytest.raises(HoleError, match="shape is one of circle, d, cone"):
        Segment("square", 3 * mm, None)
    with pytest.raises(HoleError, match="allowance is one of hole, none, press, snug, slide"):
        Segment("circle", 3 * mm, None, allowance="snugg")
    with pytest.raises(HoleError, match="check kind is one of insert wall, pilot wall, under seat, panel"):
        CheckSpec("wal", 1 * mm)


def test_a_calls_quantities_are_valid_python():
    assert str(hole.bore(6 * mm)) == "hole.bore(6*mm)"
    assert str(hole.bore(6.5 * mm, fit="slide")) == "hole.bore(6.5*mm, fit='slide')"
    assert str(hole.clearance(M3_FLAT, seat="countersink", recess=0.3 * mm)) == \
        "hole.clearance(M3_FLAT, seat='countersink', recess=0.3*mm)"
    for spec in (hole.bore(6 * mm), hole.clearance(M3, seat="counterbore", recess=0.5 * mm)):
        assert eval(str(spec), {"hole": hole, "M3": M3, "mm": mm}) == spec


def test_a_recess_without_a_seat_is_refused_naming_the_fix():
    err = _refused(HoleError, lambda: hole.clearance(M3, recess=0.5 * mm),
                   "recess needs a seat: pass seat='counterbore' (a socket head) or seat='countersink' (a flat "
                   "head), or drop recess")
    assert err.code == "bad-hole"
    _refused(HoleError, lambda: hole.clearance(M3, recess=0.2 * mm), "recess needs a seat")  # even the default's value
    assert hole.clearance(M3, seat="counterbore", recess=0.2 * mm).recess == 0.2 * mm
    assert hole.clearance(M3).recess == hole.DEFAULT_RECESS
