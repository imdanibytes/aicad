"""#64.2: DIN 835 studs (`fastener.stud`, `parts.Stud`): the metal end 2d, the nut end's b by length band as ISO
4014's, the stock lengths, the nut it takes; a designation read with its length, and the part built on its face."""
import pytest

from aicad import build, fastener, mm
from aicad.fastener import metric
from aicad.parts import PartError, Stud


def test_din_835_m8():
    s = fastener.stud("DIN 835 M8")
    assert (s.d.value, s.pitch.value, s.metal_end.value) == (8, 1.25, 16)
    assert s.b(40) == 22 and s.b(150) == 28
    assert s.lengths[0] == 30 and s.lengths[-1] == 80
    assert s.nut.m.value == pytest.approx(6.8)  # ISO 4032 M8
    assert s.metal_end.source.url.startswith("https://fasten.it/")


def test_a_fine_pitch_and_a_length():
    spec, length = fastener.parse_stud("DIN 835 M10x1.25x60")
    assert spec.pitch.value == 1.25 and spec.name == "M10x1.25" and length.value == 60
    assert spec.designation(60) == "DIN 835 M10x1.25x60"
    assert fastener.stud("M12 stud").standard == "DIN 835"


@pytest.mark.parametrize("bad, said", [("DIN 835 M8x41", "comes in"), ("DIN 835 M30", "lists M4"),
                                       ("DIN 835 M8x0.75", "pitch")])
def test_refused(bad, said):
    with pytest.raises(fastener.FastenerError, match=said):
        fastener.parse_stud(bad)


@pytest.mark.parametrize("size", [s for s in ("M4", "M8", "M10", "M16", "M24")])
def test_b_is_iso_4014s(size):
    """DIN 835's nut end is threaded as ISO 4014's bolts, band for band (a cross-check of the two tables)."""
    s = fastener.stud(f"DIN 835 {size}")
    b1, b2, b3 = (metric.ISO_4014.row(size)[k] for k in ("b1", "b2", "b3"))
    assert s.bands[0][1] == b1 and s.bands[1][1] == b2
    assert s.bands[2][1] in (None, b3)


def test_the_part():
    p = Stud("DIN 835 M8x40")
    assert p.designation == "DIN 835 M8x40"
    assert build(p).ok
    with pytest.raises(PartError, match="comes in"):
        Stud("DIN 835 M8", 41 * mm)
    with pytest.raises(PartError, match="takes a stud"):
        Stud(fastener.screw("M8"), 40 * mm)
