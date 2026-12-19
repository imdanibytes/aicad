"""R3 Task 9 (the kernel change, `tip._bracket_corner`): a T-slot bracket whose two legs are both screwed into T-nuts,
one in each of two extrusions' slots (HTMCNC's every corner), reads the joint table's bracket row for the corner, on
one leg (`count` the brackets joining the same two extrusions), the other leg tied rigid. Before, each leg read as a
bounded joint ("the Bracket–TNut joints"), rigid to EC3's nominally pinned limit: the corner was near rigid.

- A two-2040 corner on one BRACKET_2028 reads "the brackets ...: 1 BRACKET_2028 (20-series row ...)", the bounded
  term gone, and its other leg is named rigid.
- Two brackets at the corner read one term, the row for two (`js.bracket(.., 2)`, the whole corner's) split over
  them, so the corner is stiffer than on one and no stiffer than that row: each bracket's spring carries half of it.
- Hypothesis: whichever extrusion's name sorts last, on a post of any height, one or two brackets give exactly
  one bracket term whose count is the brackets', and no bounded Bracket–TNut term. `--hypothesis-profile=fuzz` for
  the long run.

The weak router's and the router's tip_ok figures do not move: none of their brackets has both legs in T-nuts
(checked by diffing their tip_ok messages before and after the change; `tests/examples/test_weak_router.py` pins them)."""
import re

from hypothesis import given
from hypothesis import strategies as st

from aicad import M5, Assembly, Datum, N, build, deg, joint, mm, screw_fits
from aicad.kits import cnc, mech
from aicad.kits.cnc import Bracket, Extrusion, TNut
from aicad.kits.cnc import frame_data as fd


class _Beam(Extrusion):
    def build(self):
        super().build()
        self.end_frame = Datum.frame(at=(0 * mm, 0 * mm, self.length), normal="+z")
        self.port("end", self.end_frame)


def _corner(two=False, names=("post", "beam"), tall=200.0):
    post_name, beam_name = names

    class Corner(Assembly):
        def build(self):
            post = Extrusion("HFS5-2040", length=tall * mm)
            beam = _Beam("HFS5-2040", length=300 * mm).at(10 * mm, 0 * mm, (tall - 10) * mm, axis="+x", turn=90 * deg)
            setattr(self, post_name, post)
            setattr(self, beam_name, beam)
            self.legs = []
            for k, (slot, post_slot) in enumerate([("slot_nx0", "slot_x1"), ("slot_nx1", "slot_x0")][:1 + two]):
                br = Bracket(spec=fd.BRACKET_2028)
                setattr(self, f"bra{k}", br)
                joint(getattr(beam, slot), br.face_a, offset=(0 * mm, -140 * mm, 0 * mm), turn=90 * deg)
                na = TNut("HNTT5-5").on(getattr(beam, slot), offset=(0 * mm, -140 * mm))
                nb = TNut("HNTT5-5").on(getattr(post, post_slot), offset=(0 * mm, (tall / 2 - 30) * mm))
                setattr(self, f"na{k}", na)
                setattr(self, f"nb{k}", nb)
                self.legs.append((br, na, nb))

        def checks(self):
            for br, na, nb in self.legs:
                yield screw_fits(M5, 10 * mm, through=br.holes_a, into=na.thread)
                yield screw_fits(M5, 10 * mm, through=br.holes_b, into=nb.thread)
            yield cnc.tip_ok(getattr(self, beam_name).end, getattr(self, post_name), load=10 * N, within=1 * mm)

    return Corner()


def _tip(result):
    [c] = [c for c in result.checks if c.name.startswith("tip_ok")]
    return c


def _rows(c):
    return {i.name: str(i.value) for i in (c.inputs or ())}


def test_a_two_2040_corner_reads_the_bracket_row():
    c = _tip(build(_corner()))
    assert re.search(r"the brackets \S+: 1 BRACKET_2028 \(20-series row", c.message), c.message
    assert "Bracket–TNut joints" not in c.message, c.message
    assert "a bracket's leg in a T-nut: the corner's row is on its other leg" in _rows(c)["rigid"], _rows(c)["rigid"]


def _centre(c, axis):
    m = re.search(rf"along {axis} at as built: .*?centre ([\d.e+]+)µm", c.message)
    return float(m.group(1))


def _stiff_term(c, axis, key):
    return float(re.match(r"([\d.e+]+)µm", _rows(c)[f"along {axis}: {key}"]).group(1))


def test_two_brackets_read_one_row_of_two():
    one, two = _tip(build(_corner())), _tip(build(_corner(two=True)))
    assert len(re.findall(r"the brackets bra0, bra1: 2 BRACKET_2028 \(20-series row", two.message)) == 3, two.message
    assert ": 1 BRACKET_2028" not in two.message, two.message
    assert _centre(two, "y") < _centre(one, "y"), (one.message, two.message)
    # along z (the corner in its plane), its stiff end: the row for two is 2.5x one's (`js.TWO_BRACKETS`), its term so
    # about 1/2.5 of one's; each bracket carrying the whole row would read it about 1/5
    ratio = _stiff_term(one, "z", "the brackets bra0–nb0") / _stiff_term(two, "z", "the brackets bra0, bra1")
    assert 2.0 <= ratio <= 3.2, ratio


@given(two=st.booleans(), flip=st.booleans(), tall=st.floats(160.0, 400.0))
def test_fuzz_one_bracket_term_a_corner(two, flip, tall):
    names = ("zpost", "abeam") if flip else ("post", "beam")
    c = _tip(build(_corner(two=two, names=names, tall=tall)))
    terms = set(re.findall(r"(the brackets [^:]+): (\d) BRACKET_2028", c.message))
    assert len(terms) == 1, c.message
    assert int(next(iter(terms))[1]) == 1 + two, c.message
    assert "Bracket–TNut joints" not in c.message, c.message


# R3 Task 9 review fix: which brackets make one corner (`tip._bracket_corner`), on a stand-in graph: a corner's
# brackets join the same two members (a screwed leg's: the same part on its other leg too) within CORNER_SPAN
def _graph(brackets):
    """`brackets`: {name: (origin, (leg, leg))}, each leg `("nut", extrusion)` (its T-nut in that extrusion's slot)
    or `("part", name)` (screwed to it): the stand-in node, screw groups, graph and kinds."""
    from types import SimpleNamespace as NS

    children, groups, holder = {}, [], {}
    for name, (origin, legs) in brackets.items():
        children[name] = NS(part=Bracket(spec=fd.BRACKET_2028), to_world=lambda p, o=origin: o)
        for k, (kind, what) in enumerate(legs):
            if kind == "nut":
                nut = f"{name}_n{k}"
                children[nut] = NS(part=TNut("HNTT5-5"), to_world=lambda p, o=origin: o)
                holder[nut] = what
                groups.append(NS(a=name, b=nut))
            else:
                children.setdefault(what, NS(part=object(), to_world=lambda p: (0.0, 0.0, 0.0)))
                groups.append(NS(a=name, b=what))
    for e in set(holder.values()):
        children[e] = NS(part=object(), to_world=lambda p: (0.0, 0.0, 0.0))
    g = NS(neighbours=lambda n: [holder[n]] if n in holder else [],
           link=lambda a, b: NS(jointed=True))
    return NS(children=children), groups, g, {e: "member" for e in holder.values()}


def _counts(brackets):
    from aicad.structure.kernel.stiffness_loops import _bracket_corner

    node, groups, g, kinds = _graph(brackets)
    out = {}
    for j in groups:
        got = _bracket_corner(node, j, groups, g, kinds)
        if got is not None and got[1]:
            out[(j.a, j.b)] = (got[1], tuple(got[2]))
    return out


def test_two_single_brackets_on_one_plate_from_different_extrusions_are_two_corners():
    """Each screwed to the same plate, their other legs in different extrusions: two corners of one (they merged)."""
    got = _counts({"b1": ((0.0, 0.0, 0.0), (("part", "plate"), ("nut", "post_a"))),
                   "b2": ((0.0, 30.0, 0.0), (("part", "plate"), ("nut", "post_b")))})
    assert got == {("b1", "plate"): (1, ("b1",)), ("b2", "plate"): (1, ("b2",))}, got


def test_the_same_two_members_joined_far_apart_are_two_corners():
    """A beam's two ends on one post (T-nuts both legs), 300mm apart: two corners of one; 20mm apart: one of two."""
    apart = _counts({"b1": ((0.0, 0.0, 0.0), (("nut", "beam"), ("nut", "post"))),
                     "b2": ((0.0, 0.0, 300.0), (("nut", "beam"), ("nut", "post")))})
    assert sorted(apart.values()) == [(1, ("b1",)), (1, ("b2",))], apart
    pair = _counts({"b1": ((0.0, 0.0, 0.0), (("nut", "beam"), ("nut", "post"))),
                    "b2": ((0.0, 20.0, 0.0), (("nut", "beam"), ("nut", "post")))})
    assert sorted(pair.values()) == [(2, ("b1", "b2"))] * 2, pair
    screwed = _counts({"b1": ((0.0, 0.0, 0.0), (("part", "plate"), ("nut", "post"))),
                       "b2": ((0.0, 0.0, 300.0), (("part", "plate"), ("nut", "post")))})
    assert sorted(screwed.values()) == [(1, ("b1",)), (1, ("b2",))], screwed
