"""Thread specs (G2a Task 3, spec §2.1): ISO 68-1's basic metric profile and ISO 262's coarse pitches, ISO 2904's
trapezoidal one, the forms a process prints (the FDM clearance applied once, the size floor, the tolerance class
named elsewhere), ISO 4032's hex nut, and [fits] thread."""
import math

import pytest

from aicad import M3, UNC6_32, mm, thread
from aicad.profile import Profile, load_profile
from aicad.settings import ProfileError
from aicad.thread import ThreadError

FDM = Profile(process="fdm")


def test_m10_is_iso_68_1():
    t = thread.metric("M10")
    assert t.designation == "M10x1.5" and t.pitch == 1.5 * mm and t.major_d == 10 * mm
    assert t.pitch_d.value == pytest.approx(9.025721, abs=1e-6)  # spec §7.1: d2 9.026
    assert t.minor_d.value == pytest.approx(8.376202, abs=1e-6)  # spec §7.1: D1 8.376
    assert t.thread_angle.value == 60 and t.flank_angle.value == 30
    assert t.depth.value == pytest.approx(5 / 8 * math.sqrt(3) / 2 * 1.5, abs=1e-12)
    assert "ISO 68-1" in t.source and "ISO 261/262" in t.source


@pytest.mark.parametrize("size, pitch", [(3, 0.5), (4, 0.7), (5, 0.8), (6, 1.0), (8, 1.25), (10, 1.5), (12, 1.75),
                                         (16, 2.0), (20, 2.5)])
def test_the_coarse_pitches_are_iso_262(size, pitch):
    assert thread.metric(f"M{size}").pitch == pitch * mm


def test_a_fine_pitch_is_given_and_a_left_hand_named():
    t = thread.metric("M10x1.25", hand="left")
    assert t.pitch == 1.25 * mm and t.label == "M10x1.25 LH"


def test_tr10x2_is_iso_2904():
    t = thread.trapezoidal("Tr10x2")
    assert t.thread_angle.value == 30 and t.flank_angle.value == 15
    assert t.pitch_d == 9 * mm and t.minor_d == 8 * mm and t.depth == 1 * mm
    assert t.half_width(5.0) == pytest.approx(0.5 - 0.5 * math.tan(math.radians(15)), abs=1e-12)


@pytest.mark.parametrize("make, words", [
    (lambda: thread.metric("M7.5"), "M7.5 has no coarse pitch in ISO 261 (M1, M1.2, "),
    (lambda: thread.metric("M7.5"), 'give it, thread.metric("M7.5x1")'),
    (lambda: thread.metric("X10"), 'a metric thread is named like "M10" or "M10x1.25"'),
    (lambda: thread.metric("M10x0"), "pitch must be more than 0mm"),
    (lambda: thread.trapezoidal("Tr10"), 'a trapezoidal thread is named like "Tr10x2"'),
    (lambda: thread.metric("M10", hand="up"), 'hand is "right" or "left"'),
])
def test_bad_designations_are_bad_thread(make, words):
    with pytest.raises(ThreadError) as exc:
        make()
    assert exc.value.code == "bad-thread" and words in exc.value.message, exc.value.message


def test_on_fdm_the_clearance_is_applied_once_per_side():
    """Spec §7.1: the external thread moves 0.2mm in, the internal 0.2mm out; a tapped bore is D1 + 0.4mm,
    with no [fits] hole on top."""
    t = thread.metric("M10")
    screw, nut = t.form(external=True, process="fdm", profile=FDM), t.form(external=False, process="fdm", profile=FDM)
    assert screw.clearance == nut.clearance == 0.2
    assert screw.crest_r == pytest.approx(4.8) and screw.root_r == pytest.approx(8.376202 / 2 - 0.2, abs=1e-6)
    assert nut.crest_r == pytest.approx(5.2) and 2 * nut.root_r == pytest.approx(8.776202, abs=1e-6)
    assert screw.tolerance is None and nut.tolerance is None and screw.warning is None


def test_elsewhere_the_basic_profile_and_its_tolerance_class():
    t = thread.metric("M10")
    screw, nut = t.form(external=True, process="cnc"), t.form(external=False, process="cnc")
    assert screw.clearance == 0 and screw.crest_r == 5.0 and 2 * nut.root_r == pytest.approx(8.376202, abs=1e-6)
    assert (screw.tolerance, nut.tolerance) == ("6g", "6H")
    assert thread.trapezoidal("Tr10x2").form(external=False, process="none").tolerance == "7H"


def test_the_outline_is_the_basic_trapezoid_with_its_foot():
    form = thread.metric("M10").form(external=True, process="fdm", profile=FDM)
    (u0, v0), (u1, v1), (u2, v2), (u3, v3) = form.points
    assert u1 == u2 == pytest.approx(4.8) and v2 - v1 == pytest.approx(1.5 / 8)  # the crest, P/8
    assert u0 == u3 == pytest.approx(form.root_r - 0.05)
    assert form.v_span == (pytest.approx(v0), pytest.approx(v3)) and v3 == -v0
    sketch = form.sketch
    assert sketch.kind == "path" and sketch.span("v") == pytest.approx((u0, u1))
    area, rc = form.swept(form.root_r)
    wa, wb = 2 * thread.metric("M10").half_width(5.0 - form.spec.depth.value), 1.5 / 8
    assert area == pytest.approx(form.spec.depth.value * (wa + wb) / 2, rel=1e-9)
    assert form.root_r < rc < form.crest_r


def test_below_m5_is_refused_on_fdm_and_m5_warns():
    with pytest.raises(ThreadError) as exc:
        thread.metric("M4").form(external=True, process="fdm", profile=FDM)
    assert "printed threads below M5 do not hold; use hole.insert(...) or a pilot" in exc.value.message
    assert thread.metric("M4").form(external=True, process="cnc").clearance == 0  # machined: fine
    warning = thread.metric("M5").form(external=True, process="fdm", profile=FDM).warning
    assert "M6 and up print reliably" in warning


def test_nut_hex_is_iso_4032():
    n = thread.nut_hex(thread.metric("M10"))
    assert (n.across_flats, n.thickness) == (16 * mm, 8.4 * mm) and "ISO 4032" in n.source
    assert thread.nut_hex(thread.metric("M3")).across_flats == M3.nut_af  # the catalog's own ISO 4032 row
    with pytest.raises(ThreadError):
        thread.nut_hex(thread.trapezoidal("Tr10x2"))


def test_a_catalog_bolt_gives_its_thread_and_an_inch_one_is_refused():
    assert thread.thread_of(M3).designation == "M3x0.5"
    with pytest.raises(ThreadError) as exc:
        thread.thread_of(UNC6_32)
    assert "not a metric thread" in exc.value.message


def test_fits_thread_reads_from_project_toml(tmp_path):
    assert Profile().thread_clearance == 0.2 * mm
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n[fits]\nthread = "0.3mm"\n')
    p = load_profile(tmp_path / "project.toml")
    assert p.thread_clearance == 0.3 * mm
    assert thread.metric("M10").form(external=True, process="fdm", profile=p).crest_r == pytest.approx(4.7)
    (tmp_path / "project.toml").write_text('[fits]\nthread = "-0.1mm"\n')
    with pytest.raises(ProfileError) as exc:
        load_profile(tmp_path / "project.toml")
    assert exc.value.path == "fits.thread"


# --- fix round 1 --------------------------------------------------------------------------------------------


def _refused(make, *words):
    with pytest.raises(ThreadError) as exc:
        make()
    assert exc.value.code == "bad-thread", exc.value.message
    for word in words:
        assert word in exc.value.message, exc.value.message
    return exc.value.message


@pytest.mark.parametrize("name", ["M10x0.2", "M6x0.2", "M3x0.1", "M1x0.05"])
def test_a_pitch_whose_foot_reaches_the_next_turn_is_refused(name):
    """The foot is 0.75P + 0.058mm wide: from P about 0.231mm down it overlaps the next turn of the sweep."""
    message = _refused(lambda: thread.metric(name), "reach the next turn", "use a pitch of 0.24mm or more")
    assert name in message


def test_the_smallest_pitch_that_works_is_accepted_and_its_foot_clears_the_next_turn():
    t = thread.metric("M10x0.24")
    form = t.form(external=True, process="cnc")
    assert form.v_span[1] - form.v_span[0] < 0.24
    assert thread.trapezoidal("Tr10x0.08").form(external=True, process="cnc").v_span[1] < 0.04
    _refused(lambda: thread.trapezoidal("Tr10x0.07"), "reach the next turn", "use a pitch of 0.08mm or more")


def test_a_spec_built_by_hand_is_checked_when_it_forms():
    t = thread.ThreadSpec("M10x0.2", "metric", 10 * mm, 0.2 * mm)
    _refused(lambda: t.form(external=True, process="cnc"), "reach the next turn")


def test_a_clearance_that_reaches_the_axis_is_refused():
    big = Profile(process="fdm", thread_clearance=3 * mm)
    _refused(lambda: thread.metric("M6").form(external=True, process="fdm", profile=big),
             "[fits] thread", "3mm", "axis")
    assert thread.metric("M6").form(external=False, process="fdm", profile=big).crest_r == pytest.approx(6.0)


def test_small_sizes_give_a_valid_hint_and_agree_with_the_catalog():
    from aicad import M2, M2_5
    assert thread.metric("M2").designation == thread.thread_of(M2).designation == "M2x0.4"
    assert thread.metric("M2.5").designation == thread.thread_of(M2_5).designation == "M2.5x0.45"
    assert thread.metric("M1.6").designation == "M1.6x0.35"  # ISO 261's whole table, M1 to M64
    message = _refused(lambda: thread.metric("M1.7"), "M1.7 has no coarse pitch", 'thread.metric("M1.7x')
    hint = message.split('thread.metric("')[1].split('")')[0]
    assert thread.metric(hint).pitch.value > 0  # the suggestion is itself accepted


@pytest.mark.parametrize("name, words", [
    ("M10 LH", 'hand="left"'), ("M10x1.5 RH", "hand="), ("Tr10x2 LH", 'hand="left"'),
    ("M10x1.5-6g", "tolerance"), ("Tr10x2-7e", "tolerance"),
])
def test_a_hand_or_tolerance_suffix_points_at_what_to_use_instead(name, words):
    make = thread.trapezoidal if name.startswith("Tr") else thread.metric
    _refused(lambda: make(name), words)


def test_the_designation_keeps_the_pitch_in_full():
    t = thread.metric("M10x1.2345678")
    assert t.designation == "M10x1.2345678" and t.pitch.value == 1.2345678


def test_swept_beyond_the_crest_is_refused_not_a_zero_division():
    form = thread.metric("M10").form(external=True, process="cnc")
    _refused(lambda: form.swept(form.crest_r), "no part of the outline")
    _refused(lambda: form.swept(form.crest_r + 1), "no part of the outline")


def test_an_unknown_process_is_refused_like_a_hole_does():
    _refused(lambda: thread.metric("M10").form(process="fmd"), "unknown process 'fmd'", "fdm")
    _refused(lambda: thread.metric("M10").clearance(process="fmd"), "unknown process")


def test_thread_of_refuses_what_is_not_a_threaded_bolt():
    from aicad import WOOD_6
    _refused(lambda: thread.thread_of(WOOD_6), "not a metric thread")
    _refused(lambda: thread.thread_of("M3"), "not a metric thread")


def test_the_trapezoidal_tolerance_classes_and_fdm_forms():
    t = thread.trapezoidal("Tr10x2")
    assert t.form(external=True, process="cnc").tolerance == "7e"
    screw = t.form(external=True, process="fdm", profile=FDM)
    nut = t.form(external=False, process="fdm", profile=FDM)
    assert screw.crest_r == pytest.approx(4.8) and screw.root_r == pytest.approx(3.8)
    assert nut.crest_r == pytest.approx(5.2) and nut.root_r == pytest.approx(4.2)
    assert screw.tolerance is None and screw.warning is None


def test_a_left_hand_thread_has_the_same_outline_and_keeps_its_hand():
    right, left = thread.metric("M10"), thread.metric("M10", hand="left")
    assert left.hand == "left" and left.form(process="cnc").points == right.form(process="cnc").points
    assert left.to_plain()["hand"] == "left" and left.profile(process="cnc").kind == "path"


def test_the_sketch_carries_its_four_keys():
    sketch = thread.metric("M10").profile(external=True, process="cnc")
    assert tuple(sketch.keys) == ("flank_lo", "crest", "flank_hi", "foot")


def test_the_thread_clearance_is_a_recorded_profile_read():
    from aicad.profile import recording_reads
    with recording_reads() as reads:
        thread.metric("M10").form(external=True, process="fdm", profile=FDM)
    assert "thread_clearance" in reads
    with recording_reads() as reads:
        thread.metric("M10").form(external=True, process="cnc")  # machined: the clearance is not read
    assert "thread_clearance" not in reads


def test_a_non_length_fits_thread_is_bad_profile(tmp_path):
    for raw in ('"0.3"', "0.3", '"30deg"'):
        (tmp_path / "project.toml").write_text(f"[fits]\nthread = {raw}\n")
        with pytest.raises(ProfileError) as exc:
            load_profile(tmp_path / "project.toml")
        assert exc.value.path == "fits.thread" and "length" in exc.value.message
    with pytest.raises(ProfileError):
        Profile(thread_clearance=0.3)
