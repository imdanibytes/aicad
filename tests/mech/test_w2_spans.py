"""cables_ok's span rules (W2 spec §7, §8): each still span against the IET table for its smallest member and its
orientation, capped at FAA's 610mm; a span too long proposes clips, each checked, as lines to paste; a cable's first
clip at least NASA's 25mm from its terminal.

The rig: the spindle's 9mm CF10_4G15C along a 12mm 6061 base from a junction to a ferrule's terminal, `run`mm apart,
nothing between them, each at an HT_MB4A's axis height over the base (so a clip there keeps it straight); optionally a
clip `clip_at` mm from the terminal."""
import re

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm, xyz
from aicad.parts import FERRULE_15, JST_XH, Cable, CableError, Clip, cables_ok

AXIS = 4.7 + 4.5  # the CF10_4G15C's axis on an HT_MB4A over the base: H + d/2


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"
    run: Length = 450 * mm

    def build(self):
        self.body = Box(900 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.j_frame = Datum.frame(at=(self.run - 150 * mm, 0 * mm, AXIS * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_XH)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, AXIS * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)


class Run(Assembly):
    run = 450.0  # mm
    span = None
    clip_at = None  # mm from the terminal to the clip's near edge

    def build(self):
        self.base = Base(run=self.run * mm)
        via = []
        if self.clip_at is not None:
            self.c = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=(-150 + self.clip_at + 14) * mm, y=0 * mm),
                          along="x", fix="screw")
            via = [self.c]
        self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=via,
                        span=None if self.span is None else self.span * mm)

    def checks(self):
        yield from cables_ok(self, by=[])


def _rules(**attrs) -> dict:
    result = build(type("Run", (Run,), attrs)())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(sp): "): c for c in result.checks if c.name.startswith("cables_ok(sp)")}


def test_a_long_still_span_fails_at_the_iet_row_with_a_checked_proposal():
    """W2 spec §13: a 450mm horizontal still span of 9mm cable fails at 250mm (1.8 times), its fix first: one clip near
    its middle on the base's top (no clip of its own: aluminium's default, an HT_MB4A screwed into M3), checked."""
    span = _rules()["span"]
    assert not span.passed, span.message
    assert span.message.startswith("fix: add a clip on base's +z face: self.sp_c1 = Clip(\"HT_MB4A\", on=self.base, "
                                   "face=\"+z\", at=xyz(x="), span.message
    assert "along=\"x\", fix=\"screw\"), then self.sp_c1 in sp's via after self.base.j (checked: its mount, the spans " \
        "it makes, clear)." in span.message, span.message
    assert span.message.endswith("Its span 0 (base.j to base.t) is 450mm, over 250mm (IET, horizontal, d ≤ 9mm: "
                                 "typical, extrapolated from flat cable).")
    x = float(re.search(r"at=xyz\(x=([-\d.]+)\*mm", span.message)[1])
    assert x == pytest.approx(75, abs=2)  # near its middle


def test_the_proposal_passes_when_pasted():
    span = _rules()["span"]
    x = float(re.search(r"at=xyz\(x=([-\d.]+)\*mm", span.message)[1])

    class Pasted(Run):
        def build(self):
            self.base = Base(run=self.run * mm)
            self.sp_c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=x * mm, y=0 * mm), along="x", fix="screw")
            self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=[self.sp_c1])

    rules = {c.name: c for c in build(Pasted()).checks}
    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items() if not c.passed}
    assert "every still span within its spacing" in rules["cables_ok(sp): span"].message


def test_a_stated_span_is_never_past_faas_610mm():
    """W2 spec §13: span=450*mm passes; a 611mm span fails whatever is stated: span= past 610mm is refused."""
    assert _rules(span=450.0)["span"].passed
    assert "of 450mm (span= 450mm (stated; never past 610mm" in _rules(span=450.0)["span"].message
    over = _rules(run=611.0, span=610.0)["span"]
    assert not over.passed and "is 611mm, over 610mm (span= 610mm" in over.message, over.message
    with pytest.raises(CableError, match=r"span is the most a still span may run between its supports, over 0mm and "
                                         r"never past 610mm \(FAA AC 43.13-1B, 11-146\), got 611mm"):
        Cable("CF10_4G15C", ends=(Base().j, Base().t), span=611 * mm)


def test_a_first_clip_too_near_its_terminal_warns():
    """W2 spec §13: a clip 24mm from a terminal on a 9mm cable warns (NASA's 25mm); at 25mm it passes."""
    near = _rules(run=300.0, clip_at=24.0)["lead_in"]
    assert near.passed and near.warns == "cable-lead-in" and "its first clip c is 24mm from t, under 25mm for a " \
        "9mm bundle" in near.message, near.message
    far = _rules(run=300.0, clip_at=25.0)["lead_in"]
    assert far.passed and far.warns is None and "c 25mm from t (at least 25mm)" in far.message, far.message
