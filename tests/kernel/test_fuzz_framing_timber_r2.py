"""Fuzz wood and timber round two, D: a skew nail's lengths in the two members it joins add up to no more than its
length (whatever the members' sections, the nail and how many), and each is placed on a side face of the member it
goes through; an end cut keeps the member one piece and takes off exactly the wedge beyond its long point;
`framing_rules.convex_parts` tiles a simple polygon with convex pieces. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import Assembly, build, mm
from aicad.processes.timber import framing_rules as rules
from aicad.cards import timber
from aicad.kernel.faces import solids_of, volume
from aicad.processes.timber.kernel.framing_measured import skew_lines
from aicad.kits import framing

SECTIONS = [timber.metric(47, 75), timber.metric(47, 100), timber.metric(38, 89), timber.metric(47, 150)]


def at(*c):
    return tuple(v * mm for v in c)


@given(st.sampled_from(SECTIONS), st.sampled_from(SECTIONS), st.sampled_from(sorted(rules.NAILS)),
       st.integers(1, 4), st.booleans(), st.floats(-40, 40))
def test_a_skew_nails_lengths_in_its_two_members_add_to_no_more_than_its_length(top, under, size, nails, flat, shift):
    """A member on edge across another (on edge, or laid flat), `shift` off its middle: each nail's two lengths."""
    class Toe(Assembly):
        def build(self):
            h = under.thickness.value if flat else under.width.value  # the lower member's height
            self.b = framing.member(at(-600, shift, h / 2), at(600, shift, h / 2), spec=under,
                                    up=(0, 1, 0) if flat else (0, 0, 1))
            w = max(top.width.value, top.thickness.value)
            self.a = framing.member(at(0, -600, h + w / 2), at(0, 600, h + w / 2), spec=top, up=(0, 0, 1))

    r = build(Toe())
    kids = r.built.children
    _, length = rules.nail(size)
    got = skew_lines(kids["a"], kids["b"], r.built.part.a, r.built.part.b, nails, size)
    assert got["problem"] is None
    assert [x["side"] for x in got["lines"]] == [1 if i % 2 == 0 else -1 for i in range(nails)]
    half = min(top.width.value, top.thickness.value) / 2
    for x in got["lines"]:
        assert x["in_a"] >= 0 and x["in_b"] >= 0 and x["in_a"] + x["in_b"] <= length + 1e-6
        assert abs(abs(x["start"][0]) - half) < 1e-6  # on a side face of the member it goes through
        assert x["dir"][2] < 0 and x["dir"][0] * x["start"][0] < 0  # down, leaning in


@given(st.floats(10, 60), st.sampled_from(["plumb", "level"]), st.sampled_from(["a", "b"]),
       st.sampled_from(SECTIONS))
def test_an_end_cut_keeps_the_member_one_piece_and_takes_off_its_wedge(pitch, cut, end, spec):
    w, t = max(spec.width.value, spec.thickness.value), min(spec.width.value, spec.thickness.value)
    off = pitch if cut == "plumb" else 90 - pitch  # the cut's plane off square to the member
    assume(w * math.tan(math.radians(off)) < 900)  # the wedge within the member

    class R(Assembly):
        def build(self):
            p = math.radians(pitch)
            self.raf = framing.member(at(0, 0, 0), at(0, 1000 * math.cos(p), 1000 * math.sin(p)), spec=spec,
                                      up=(0, 0, 1))
            self.tc = framing.end_cut(self.raf, end=end, cut=cut)

        def checks(self):
            yield from framing.checks(self)

    r = build(R())
    c = next(c for c in r.checks if c.name.startswith("framing tc"))
    assert c.passed, c.message
    body = r.built.children["raf"].local_body.shape
    assert len(solids_of(body)) == 1
    wedge = 0.5 * w * w * math.tan(math.radians(off)) * t
    assert abs(volume(body) - (w * t * 1000 - wedge)) < 1e-6 * w * t * 1000


@given(st.lists(st.floats(0.2, 1.0), min_size=3, max_size=12), st.floats(0, 2 * math.pi))
def test_convex_parts_tile_a_star_shaped_polygon(radii, turn):
    n = len(radii)
    poly = [(100 * r * math.cos(turn + 2 * math.pi * i / n), 100 * r * math.sin(turn + 2 * math.pi * i / n))
            for i, r in enumerate(radii)]
    whole = rules.area(poly)
    assume(whole > 1.0)
    parts = rules.convex_parts(poly)
    assert parts and all(rules.convex(p, 1e-6) for p in parts)
    assert abs(sum(rules.area(p) for p in parts) - whole) < 1e-6 * whole + 1e-6
