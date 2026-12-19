"""Freeform round two (2026-10-28): `Wrap`, a flat sketch laid on a curved face by lengths along it
(`kernel.wrap`), raised or sunk, tapered, and its refusals.

Expected values come from the shapes: a w x h rectangle laid on a cylinder of radius R (its lengths along the
circle at R) and raised t is the annular sector of angle w/R between R and R + t, h long: (w/R)/2·((R+t)² - R²)·h;
sunk, between R - t and R. Tapered `a`, its section at height s above the face is the rectangle inset s·tan(a), at
radius R + s: V = ∫ (w - 2ks)(h - 2ks)(R + s)/R ds over 0..t (k = tan a)."""
import math

import pytest

from aicad import Extrude, Part, Revolve, Sketch, Wrap, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kernel.faces import exact_volume as volume, is_valid
from aicad.profile import Profile

R, LENGTH = 20.0, 40.0
DRUM = math.pi * R * R * LENGTH


def _built(part):
    return build(part, Profile(process="none"))


def _errors(result):
    return [d for d in result.diagnostics if d.level == "error"]


class Drum(Part):
    """A cylinder with a w x h band wrapped on its side."""

    w, h, t, cut, taper = 30.0, 10.0, 1.0, False, 0.0
    anchor = (0.0, 0.0)

    def build(self):
        self.body = Extrude(Sketch.circle(R * mm), LENGTH * mm)
        self.band = Wrap(Sketch.rect(self.w * mm, self.h * mm), onto=self.body.side, depth=self.t * mm, cut=self.cut,
                         taper=self.taper * deg, at=(self.anchor[0] * mm, self.anchor[1] * mm))


def _drum(**kw) -> Drum:
    part = Drum()
    for k, v in kw.items():
        setattr(part, k, v)
    return part


def _sector(w, h, t, cut) -> float:
    lo, hi = (R - t, R) if cut else (R, R + t)
    return (w / R) / 2 * (hi * hi - lo * lo) * h


def _tapered(w, h, t, a, n=2000) -> float:
    k, ds = math.tan(math.radians(a)), t / n
    return sum((w - 2 * k * s) * (h - 2 * k * s) * (R + s) / R * ds for s in ((i + 0.5) * ds for i in range(n)))


@pytest.mark.parametrize("w, h, t, cut", [(30, 10, 1, False), (30, 10, 1, True), (80, 6, 2, False),
                                          (12, 30, 0.5, True)])
def test_a_band_on_a_cylinder_is_its_unrolled_sector(w, h, t, cut):
    part = _drum(w=w, h=h, t=t, cut=cut)
    result = _built(part)
    assert not _errors(result), [d.message for d in _errors(result)]
    shape = result.built.body.shape
    assert is_valid(shape)
    sign = -1 if cut else 1
    assert volume(shape) - DRUM == pytest.approx(sign * _sector(w, h, t, cut), rel=1e-4)
    assert len(result.built.faces(part.band.top)) == 1 and len(result.built.faces(part.band.side)) == 4
    assert not [d for d in result.diagnostics if d.code == "wrap-stretch"]  # a cylinder unrolls


def test_a_tapered_band_leans_in_by_its_draft():
    part = _drum(taper=10.0)
    result = _built(part)
    assert not _errors(result), [d.message for d in _errors(result)]
    # a side's rulings are straight chords from the outline behind the face to the inset one off it, where the
    # formula's walls turn with the radius: 1e-4 apart here
    assert volume(result.built.body.shape) - DRUM == pytest.approx(_tapered(30, 10, 1, 10.0), rel=5e-4)


def test_the_anchor_moves_the_band_along_the_face():
    """Moved 20mm round and 10mm along the axis the band takes the same room (a cylinder is the same everywhere)."""
    moved = _built(_drum(anchor=(20.0, 10.0)))
    assert not _errors(moved)
    assert volume(moved.built.body.shape) - DRUM == pytest.approx(_sector(30, 10, 1, False), rel=1e-4)


def test_lettering_wraps_raised_and_tapered():
    class Label(Part):
        def build(self):
            self.body = Extrude(Sketch.circle(R * mm), LENGTH * mm)
            self.text = Wrap(Sketch.text("AICAD 8", 6 * mm), onto=self.body.side, depth=0.5 * mm, taper=3 * deg)

    part = Label()
    result = _built(part)
    assert not _errors(result), [d.message for d in _errors(result)]
    assert is_valid(result.built.body.shape)
    assert len(result.built.faces(part.text.top)) >= 6  # a top for every glyph
    assert volume(result.built.body.shape) > DRUM


def test_a_wrap_on_a_sphere_says_how_far_it_stretches():
    class Ball(Part):
        def build(self):
            self.body = Revolve(Sketch.path(start=(0 * mm, -20 * mm)).arc_to((0 * mm, 20 * mm), center=(0 * mm, 0 * mm),
                                                                             key="round").close())
            self.badge = Wrap(Sketch.rect(10 * mm, 10 * mm), onto=self.body.side["round"], depth=0.5 * mm)

    result = _built(Ball())
    assert not _errors(result), [d.message for d in _errors(result)]
    [note] = [d for d in result.diagnostics if d.code == "wrap-stretch"]
    assert note.level == "info" and "%" in note.message


def test_a_sketch_off_the_face_is_refused():
    [err] = _errors(_built(_drum(h=60.0)))  # 60mm along a 40mm drum
    assert err.code == "off-face" and "off the face" in err.message


def test_a_placed_sketch_is_refused():
    with pytest.raises(ModelError, match="unplaced"):
        Wrap(Sketch.rect(4 * mm, 4 * mm).at(0 * mm, 0 * mm, 5 * mm), onto=None, depth=1 * mm)


def test_wrap_onto_two_faces_is_refused():
    class Two(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(20 * mm, 20 * mm), 10 * mm)
            self.badge = Wrap(Sketch.rect(4 * mm, 4 * mm), onto=self.body.side, depth=1 * mm)

    [err] = _errors(_built(Two()))
    assert err.code == "reference-cardinality"


class HalfDrum(Part):
    """A half cylinder (its round side a trimmed half turn, 62.8mm round) with a band wrapped on it."""

    w = 30.0

    def build(self):
        self.body = Extrude(Sketch.path(start=(-R * mm, 0 * mm)).arc_to((R * mm, 0 * mm), center=(0 * mm, 0 * mm),
                                                                        key="round").close(), LENGTH * mm)
        self.band = Wrap(Sketch.rect(self.w * mm, 10 * mm), onto=self.body.side["round"], depth=1 * mm)


def test_a_band_past_a_trimmed_faces_edge_is_refused():
    """Round a periodic surface the lengths run on past the face's own edges: a 100mm band on the 62.8mm half
    turn is off the face, not wrapped on round into the air."""
    fits = _built(HalfDrum())
    assert not _errors(fits)
    part = HalfDrum()
    part.w = 100.0
    [err] = _errors(_built(part))
    assert err.code == "off-face" and "off the face" in err.message
