"""What a kit says of a hole, published by the kit and never named by the core: a bearing of its own gives the lip that
keeps it in (`housing_lip`), a call in an assembly the holes it bored (`Kit.bored_holes`), and a turned groove the
limits its drawing gives (`Sketch.limits`)."""
from dataclasses import dataclass, replace

import pytest

from aicad import Assembly, Box, Datum, Part, Revolve, Sketch, build, hole, mm
from aicad.core.sketch import TurnedLimits
from aicad.core.units import Quantity
from aicad.drawing.kernel.drawing import part_drawing
from aicad.fab.tables import HoleCall
from aicad.hole import HoleError
from aicad.hole.kernel import fab_holes
from aicad.kernel.shop_frame import shop_frame


@dataclass(frozen=True)
class Bush:
    name: str
    bore: Quantity
    od: Quantity
    width: Quantity
    lip: Quantity | None = None

    def housing_lip(self):
        return None if self.lip is None else (self.lip, "the bush's own shoulder")


def test_a_kits_bearing_gives_the_lip_that_keeps_it_in():
    seat, lip = hole.bore(Bush("B1", 6 * mm, 10 * mm, 4 * mm, lip=8 * mm), fit="press", shoulder=True).segments
    assert (seat.d, seat.length, lip.d) == (10 * mm, 4 * mm, 8 * mm) and "the bush's own shoulder" in lip.note


def test_one_with_no_figure_asks_for_it():
    with pytest.raises(HoleError, match="B2 has no sourced housing shoulder"):
        hole.bore(Bush("B2", 6 * mm, 10 * mm, 4 * mm), shoulder=True)


class Block(Part):
    process = "cnc"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)


class Held(Assembly):
    def build(self):
        self.block = Block()


def test_a_hole_a_kits_call_bored_is_in_the_parts_table(monkeypatch):
    r = build(Held())
    call = HoleCall("bore", "reamed", 5.0, None, fit="H7", feature="held.pinned", nominal=5.0, shared="reamed with the lid on")
    monkeypatch.setattr(fab_holes, "each", lambda field: [lambda node, assembly: [
        ("pinned", call, (3.0, 4.0, 10.0), (0.0, 0.0, 1.0))]] if field == "bored_holes" else [])
    [node] = [n for n in r.built.children.values()]
    [row], _ = fab_holes.hole_rows(node, shop_frame(node, r.profile), r.profile, {}, assembly=r.built)
    assert row.feature == "pinned" and row.for_.startswith("H7") and row.for_.endswith("reamed with the lid on"), row


class Collar(Part):
    """A turned bar with a groove for a snap ring of a kit's own."""

    process = "cnc"

    def build(self):
        self.axial = Datum.axial("+z")
        self.blank = Revolve(Sketch.polygon(points=[(0 * mm, 0 * mm), (15 * mm, 0 * mm), (15 * mm, 40 * mm),
                                                    (0 * mm, 40 * mm)]).on(self.axial))
        cut = Sketch.polygon(points=[(12 * mm, 20 * mm), (16 * mm, 20 * mm), (16 * mm, 23 * mm), (12 * mm, 23 * mm)])
        self.groove = Revolve(replace(cut, limits=TurnedLimits(((12.0, "h11"),), (0.14, 0.0))).on(self.axial), cut=True)


def test_a_grooves_drawing_gives_the_limits_its_sketch_says():
    r = build(Collar(), checks=False)
    sheet = part_drawing(r, "collar", r.profile)[0]
    texts = {rec["what"]: rec["text"] for rec in sheet.auto if rec.get("what") in ("diameter", "groove width")
             and "collar.groove" in rec.get("sized", ())}
    assert texts["diameter"].startswith("⌀24 h11") and texts["groove width"] == "3 +0.14/0", texts
