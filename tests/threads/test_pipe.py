"""ISO 228-1 pipe threads (the hose valve): `thread.pipe("G3/4")`, the 55deg Whitworth form at its basic depth, its
tap drill from the standard's table, its class on a drawing (G3/4A) and by class in `threads_mate` (no fundamental
deviation)."""
import pytest

from aicad import hole, thread
from aicad.drawing.kernel.drawing_auto import thread_designation
from aicad.thread.kernel.thread_checks import class_clearance


def test_g3_4():
    g = thread.pipe("G3/4")
    assert (g.family, g.designation, g.label) == ("pipe", "G3/4", "G3/4")
    assert g.major_d.value == 26.441 and g.pitch.value == pytest.approx(25.4 / 14)
    assert g.depth.value == pytest.approx(0.640327 * 25.4 / 14)
    assert g.minor_d.value == pytest.approx(24.117, abs=0.001)  # ISO 228-1's D1
    assert g.pitch_d.value == pytest.approx(25.279, abs=0.001)
    assert g.thread_angle.value == 55 and g.tap_drill.value == 24.5
    assert g.form(True, process="turn").tolerance == "A" and g.form(False, process="turn").tolerance is None


@pytest.mark.parametrize("name, tpi, d", [("G1/8", 28, 9.728), ("G1/2", 14, 20.955), ("G1", 11, 33.249),
                                          ("G1 1/2", 11, 47.803), ("G 1/4", 19, 13.157)])
def test_the_table(name, tpi, d):
    t = thread.pipe(name)
    assert t.pitch.value == pytest.approx(25.4 / tpi) and t.major_d.value == d
    assert t.minor_d < t.pitch_d < t.major_d


def test_a_tapped_pipe_thread_takes_the_standards_drill():
    spec = hole.tapped(thread.pipe("G3/4"))
    assert spec.segments[0].d.value == 24.5
    assert 'thread.pipe("G3/4")' in spec.call


def test_class_and_designation():
    assert class_clearance(thread.pipe("G1/2")) == ("A", "ISO 228-1", 0.0)
    assert thread_designation(thread.pipe("G3/4"), "A") == "G3/4A"


@pytest.mark.parametrize("name", ["G3/5", "Rs3/4", "G", "3/4"])
def test_unknown_sizes_are_refused(name):
    with pytest.raises(thread.ThreadError, match='named like "G3/4"'):
        thread.pipe(name)
