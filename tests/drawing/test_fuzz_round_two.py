"""Fuzz of drawings, round two (2026-10-28): `tolerance.num` at any number of places reads back within half its last
place, keeps a whole number's zeros and has no more decimals than asked; a mortise an assembly cuts at a random place
and size is read from its region as a box whose corners and depth are the tool's, clipped to the blank, and
dimensioned by ordinates and a depth equal to them; a triangular notch at a random place is a prism whose section's
corners are its ordinates."""
import math
from decimal import Decimal

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Cut, Datum, Extrude, Part, Sketch, Tool, build, mm
from aicad.core import iso286 as tolerance
from aicad.drawing.kernel.drawing_auto import auto_dims, cut_items
from aicad.kernel.shop_frame import shop_frame


@given(st.floats(-1e6, 1e6, allow_nan=False), st.integers(0, 4))
def test_num_reads_back_within_half_its_last_place(x, places):
    text = tolerance.num(x, places)
    assert abs(float(text) - x) <= 0.5 * 10 ** -places + 1e-9 * max(1.0, abs(x))
    assert not text.endswith(".") and text != "-0"
    if "." in text:
        assert len(text.split(".")[1]) <= places and not text.endswith("0")


@given(st.integers(-10 ** 6, 10 ** 6))
def test_num_keeps_a_whole_numbers_zeros(n):
    assert tolerance.num(float(n), 0) == str(n)
    assert Decimal(tolerance.num(n * 10.0, 2)) == n * 10


class Beam(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.stock = Box(200 * mm, 40 * mm, 30 * mm)


def _jointed(x, w, depth, y, notch):
    class Chisel(Tool):
        def build(self):
            self.body = Box(w * mm, 8 * mm, (depth + 5) * mm)

    class Wedge(Tool):
        def build(self):
            self.plane = Datum.frame(at=(0 * mm, 30 * mm, 0 * mm), normal="-y")
            a, b, h = notch
            self.body = Extrude(Sketch.polygon(points=[(0 * mm, 0 * mm), (a * mm, 0 * mm), (b * mm, h * mm)])
                                .on(self.plane), 60 * mm)

    class Jointed(Assembly):
        def build(self):
            self.beam = Beam()
            self.chisel = Chisel().at(x * mm, y * mm, (30 - depth) * mm)
            self.mortise = Cut(self.beam, by=self.chisel)
            self.wedge = Wedge().at(40 * mm, 0 * mm, 0 * mm)
            self.notch = Cut(self.beam, by=self.wedge)

    return build(Jointed(), checks=False)


@given(st.integers(-80, 0), st.integers(10, 40), st.integers(3, 25), st.integers(-12, 12),
       st.tuples(st.integers(10, 30), st.integers(1, 9), st.integers(3, 9)))
def test_a_mortise_and_a_notch_are_dimensioned_as_their_regions(x, w, depth, y, notch):
    r = _jointed(x, w, depth, y, notch)  # the mortise ends by x 40, where the notch starts: they never meet
    node = r.built.children["beam"]
    frame = shop_frame(node, r.profile)
    items, notes = cut_items(r, node, frame, r.built)
    assert not notes
    by = {c["feature"]: c for c in items}
    m = by["jointed.mortise"]
    assert m["shape"] == "box"
    assert sorted(m["hi"] - m["lo"]) == pytest.approx(sorted([w, 8, depth]), abs=1e-6)
    assert m["depth"] == pytest.approx(depth, abs=1e-6)
    n = by["jointed.notch"]
    assert n["shape"] == "prism" and len(n["verts"]) == 3
    records, _, _ = auto_dims(r, node, r.built, frame, r.profile, ("front", "top", "right"), cuts=(items, notes))
    ords = {(rec["axis"], round(rec["value"], 6)) for rec in records if rec["kind"] == "ordinate"}
    for corner in (m["lo"], m["hi"]):  # its floor's corners, on its plan axes
        for k in range(3):
            if k != m["k"]:
                assert ("xyz"[k], round(float(corner[k]), 6) + 0.0) in ords
    for v in n["verts"]:
        for k in range(3):
            if k != n["k"]:
                assert ("xyz"[k], round(float(v[k]), 6) + 0.0) in ords
    deep = [rec for rec in records if rec.get("what") == "depth" and "jointed.mortise" in rec["sized"]]
    assert deep and math.isclose(deep[0]["value"], depth, abs_tol=1e-6)
    assert np.all(m["lo"] >= -1e-6) and np.all(m["hi"] <= np.array(frame.size) + 1e-6)
