"""ASME B1.1's Unified fine threads (`thread.unified`, the engine's oil filter, 2026-11-22): the UNF rows 1/4-28 to 1-12,
the 60deg Unified form, classes 2A/2B (2A's allowance), the 75% tap drill; a machined pair mates by class; refused
names say what aicad has; the drawing's callout."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import build, mm, thread
from aicad.drawing.kernel.drawing_auto import thread_designation
from aicad.profile import Profile
from aicad.thread import UNF, ThreadError
from aicad.thread.kernel.thread_checks import class_clearance
from tests.threads.pipe_parts import Joint

CNC = Profile(process="cnc")
INCH = 25.4
UNF34 = thread.unified("3/4-16 UNF")


def test_the_oil_filters_thread():
    t = UNF34
    assert t == thread.unified("3/4") == thread.unified("3/4-16")
    assert (t.family, t.thread_angle.value, t.taper, t.label) == ("unified", 60, 0.0, "3/4-16 UNF")
    assert t.major_d.value == pytest.approx(19.05) and t.pitch.value == pytest.approx(1.5875)
    assert t.pitch_d.value == pytest.approx(0.709405 * INCH, abs=1e-4)  # d - 0.6495P (ASME B1.1's basic)
    assert t.tap_drill.value == pytest.approx(11 / 16 * INCH) and "B1.1" in t.source
    assert class_clearance(t) == ("2A", "2B", pytest.approx(0.0014 * INCH))
    assert thread_designation(t, "2A") == "3/4-16 UNF-2A"


@pytest.mark.parametrize("name, words", [("3/4-14 UNF", "has 16 threads per inch"), ("3/4-10 UNC", "UNC and the "
                                         "other series are not in aicad"), ("1 1/4-12", "1/4-28")])
def test_unknown_names_are_refused(name, words):
    with pytest.raises(ThreadError, match=words):
        thread.unified(name)


@pytest.mark.slow
def test_unf_mates_unf_by_class():
    [check] = [c for c in build(Joint(UNF34, UNF34, engagement=10 * mm), CNC).checks
               if c.name.startswith("threads_mate")]
    assert check.status == "pass", check.message
    assert "3/4-16 UNF: machined, mating by class 2A/2B" in check.message


@given(st.sampled_from(sorted(UNF)), st.sampled_from(["right", "left"]))
def test_every_row_is_a_sixty_degree_thread_with_its_drill_inside_the_basic_minor_and_major(size, hand):
    """Every UNF row: its basic depth 5H/8, its pitch diameter d - 0.6495P, its tap drill between the basic minor
    (D1) and the pitch diameter (a 75% thread drills over D1), its class 2A allowance a small share of the pitch."""
    t = thread.unified(size, hand=hand)
    tpi = UNF[size][0]
    p = INCH / tpi
    assert t.pitch.value == pytest.approx(p) and t.hand == hand
    assert t.depth.value == pytest.approx(5 / 8 * 0.8660254 * p, rel=1e-6)
    assert t.pitch_d.value == pytest.approx(t.major_d.value - 0.6495191 * p, rel=1e-6)
    assert t.minor_d.value - 1e-6 <= t.tap_drill.value < t.pitch_d.value
    assert 0 < class_clearance(t)[2] < 0.03 * p
    assert thread.unified(t.designation, hand=hand) == t
