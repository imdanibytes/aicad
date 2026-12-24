"""OCCT-050's guards (batch 10, fuzz B21): OpenCascade segfaults making a face on a small circle 1e200mm out
(`tests/occt/test_occt_050.py`). The kernel refuses any sketch past `parts.bought.SIZE_LIMIT` (a kilometre) before
OpenCascade sees it, and the bought parts refuse their lengths past it at the user's line."""
import math

import pytest

from aicad import Datum, Extrude, Part, Sketch, build, mm
from aicad.core.units import UnitError
from aicad.kits.mech import BallScrew
from aicad.parts import PartError
from aicad.kits.cnc import DragChain, Extrusion
from aicad.parts.bought import SIZE_LIMIT


def _disc_at(x: float):
    class Far(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.place = Datum.frame(at=(x * mm, 0 * mm, 0 * mm), normal="+y")
            self.disc = Extrude(Sketch.circle(34.65 * mm).on(self.place), 18.2 * mm)

    return Far()


@pytest.mark.parametrize("x", [1e200, 5e290, 2e6])
def test_a_sketch_past_a_kilometre_is_refused_not_a_crash(x):
    result = build(_disc_at(x))
    assert not result.ok
    [d] = [d for d in result.diagnostics if d.code == "feature-failed"]
    assert "its circle sketch is" in d.message and f"aicad builds within {SIZE_LIMIT} (a kilometre)" in d.message
    assert "OCCT-050" in d.message, d.message


def test_a_sketch_within_a_kilometre_builds():
    assert build(_disc_at(9e5)).ok


@pytest.mark.parametrize("make, words", [
    (lambda: DragChain("IGUS_08_10_R25", stroke=2.0000000000000005e+291 * mm, pitch=1681218273811815.0 * mm),
     'DragChain("IGUS_08_10_R25") stroke is 2e+291mm: aicad takes a part\'s sizes up to 1e+06mm (a kilometre'),
    (lambda: DragChain("IGUS_08_20_R38", stroke=math.inf * mm),
     'DragChain.stroke: must be a finite length, got infmm'),
    (lambda: DragChain("IGUS_08_20_R38", stroke=300 * mm, pitch=math.nan * mm),
     'DragChain.pitch: must be a finite length, got nanmm'),
    (lambda: DragChain("IGUS_08_20_R38", stroke=300 * mm, pitch=1e-308 * mm),
     'DragChain("IGUS_08_20_R38") pitch is a link\'s length, 1mm or more (0: the spec\'s'),
    (lambda: DragChain("IGUS_08_20_R38", stroke=300 * mm, position=math.nan * mm),
     'DragChain.position: must be a finite length, got nanmm'),
    (lambda: DragChain("IGUS_08_20_R38", stroke=300 * mm).bend(math.nan * mm),
     "DragChain.bend position: must be a finite length, got nanmm"),
])
def test_a_drag_chain_refuses_an_absurd_or_non_finite_size(make, words):
    """Fuzz B17, B18, B21: an infinite stroke or a 1e-308mm pitch raised a bare OverflowError, pitch=nan was replaced
    by the spec's, position=nan built NaN runs, and a 2e291mm stroke segfaulted OpenCascade."""
    with pytest.raises((PartError, UnitError)) as exc:
        make()
    assert words in exc.value.message, exc.value.message


@pytest.mark.parametrize("part, words", [
    (lambda: BallScrew("SFU1204", length=3.631871594719091e+81 * mm), 'BallScrew("SFU1204") length is 3.63187e+81mm'),
    (lambda: Extrusion("HFS5-2020", length=2e6 * mm), 'Extrusion("HFS5-2020") length is 2e+06mm'),
])
def test_a_bought_part_past_a_kilometre_is_refused_at_its_line(part, words):
    """Fuzz B21: a BallScrew 3.6e81mm long recorded, then spun in OpenCascade's fuse past the worker's timeout."""
    result = build(part())
    assert not result.ok
    message = result.diagnostics[0].message
    assert words in message and "up to 1e+06mm (a kilometre" in message, message
