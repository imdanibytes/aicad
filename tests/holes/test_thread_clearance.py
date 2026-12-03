"""#37: `hole.clearance` takes a thread (`thread.metric("M14x1.5")`): ISO 273's bore by its major diameter, as the
screw of that thread takes; a unified thread ASME B18.2.8's; a pipe thread, a seat or an unlisted size refused."""
import pytest

from aicad import fastener, hole, thread
from aicad.catalog import CatalogError
from aicad.hole.spec import HoleError


@pytest.mark.parametrize("name, normal", [("M14x1.5", 15.5), ("M10x1", 11.0), ("M10x1.25", 11.0), ("M18x1.5", 20.0),
                                          ("M3", 3.4)])
def test_a_metric_thread_takes_iso_273(name, normal):
    spec = hole.clearance(thread.metric(name))
    assert spec.segments[0].d.value == pytest.approx(normal)
    assert spec.segments[0].note == "ISO 273 normal (medium, H13)"
    assert spec.item.pitch.value == pytest.approx(thread.metric(name).pitch.value)


def test_a_unified_thread_takes_asme_b18_2_8():
    assert hole.clearance(thread.unified("1/4-20 UNC"), "close").segments[0].d.value == pytest.approx(
        hole.clearance(fastener.screw("1/4-20 SHCS"), "close").segments[0].d.value)


def test_refusals():
    with pytest.raises(CatalogError, match="pipe thread"):
        hole.clearance(thread.pipe("G3/4"))
    with pytest.raises(HoleError, match="pass the screw"):
        hole.clearance(thread.metric("M8"), seat="counterbore")
    with pytest.raises(CatalogError, match="ISO 273 lists no M9"):
        hole.clearance(thread.metric("M9x1"))
