"""`Box` and `Cylinder` as `Extrude` shorthands, with their role names as
permanent aliases (M2a Task 4; spec §3.4, §5.2, §5.4, §8.8 aliases row).

An alias is a second name for one tag: `Tag(box, "top") == Tag(box, "end")`.
Messages show the alias (display follows the feature class), and
fingerprints name faces canonically, so a `Box` and the `Extrude` it stands
for fingerprint identically."""
import json
import re

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Box, Chamfer, Cylinder, Extrude, Fillet, Holes, Part, Shell, Sketch, deg, mm
from aicad.core.graph import Ref
from aicad.errors import AicadError, UnknownRoleError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import FaceKey
from aicad.kernel.fingerprint import describe, fingerprint
from aicad.refs.tags import Tag
from tests.kernel.golden_examples import NAMES, capture, golden_path

BOX_PAIRS = [
    ("top", ("end", None)), ("bottom", ("start", None)),
    ("right", ("side", "+u")), ("left", ("side", "-u")), ("back", ("side", "+v")), ("front", ("side", "-v")),
]
CYLINDER_PAIRS = [("top", ("end", None)), ("bottom", ("start", None)), ("side", ("side", None))]


def canonical_ref(feature, role, key):
    ref = getattr(feature, role)
    return ref if key is None else ref[key]


def same_frame(a, b, tol=1e-9):
    for x, y in ((a.origin, b.origin), (a.n, b.n), (a.u, b.u), (a.v, b.v)):
        assert x == pytest.approx(y, abs=tol)


def part(build) -> Part:
    """A part named `p` whose build() is `build(self)`: two of them with
    different builds have the same path, so their fingerprints compare."""
    class P(Part):
        def build(self):
            build(self)

    return P()


# --- the class-level declarations ---------------------------------------------------------------------


def test_box_and_cylinder_are_extrudes():
    assert issubclass(Box, Extrude) and issubclass(Cylinder, Extrude)
    assert Box.ALIASES == {
        "top": ("end", None), "bottom": ("start", None), "right": ("side", "+u"), "left": ("side", "-u"),
        "back": ("side", "+v"), "front": ("side", "-v"),
    }
    assert Cylinder.ALIASES == {"top": ("end", None), "bottom": ("start", None)}


def test_roles_keep_the_alias_names():
    assert {"top", "bottom", "front", "back", "left", "right"} <= set(Box.ROLES)
    assert {"side", "top", "bottom"} <= set(Cylinder.ROLES)


def test_box_keeps_its_sizes_and_sketch():
    b = Box(30 * mm, 20 * mm, 10 * mm)
    assert b.size == (30.0, 20.0, 10.0)
    assert b.sketch.kind == "rect" and b.sketch.dims == {"du": 30.0, "dv": 20.0}
    assert b.depth == 10.0 and b.cut is False
    c = Cylinder(5 * mm, 12 * mm)
    assert (c.r, c.h) == (5.0, 12.0)
    assert c.sketch.kind == "circle" and c.sketch.dims == {"r": 5.0} and c.depth == 12.0


def test_aliases_and_role_names():
    class P(Part):
        def build(self):
            self.base = Box(30 * mm, 20 * mm, 10 * mm)
            self.post = Cylinder(2 * mm, 5 * mm).on(self.base.top)

    p = P().record()
    assert p.base.aliases() == {
        "top": "end", "bottom": "start", "right": "side[+u]", "left": "side[-u]", "back": "side[+v]",
        "front": "side[-v]",
    }
    assert p.post.aliases() == {"top": "end", "bottom": "start"}
    assert p.base.role_names() == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]
    assert p.post.role_names() == ["start", "end", "side"]


# --- tags: one tag, two names ------------------------------------------------------------------------


class Plate(Part):
    def build(self):
        self.base = Box(30 * mm, 20 * mm, 10 * mm)
        self.post = Cylinder(3 * mm, 5 * mm).on(self.base.top, offset=(5 * mm, 2 * mm))


def test_an_alias_is_the_same_tag():
    p = Plate().record()
    for alias, (role, key) in BOX_PAIRS:
        assert Tag(p.base, alias) == Tag(p.base, role, key=key)
        assert hash(Tag(p.base, alias)) == hash(Tag(p.base, role, key=key))
        assert getattr(p.base, alias).tag == canonical_ref(p.base, role, key).tag
    for alias, (role, key) in CYLINDER_PAIRS:
        assert getattr(p.post, alias).tag == Tag(p.post, role, key=key)


def test_str_shows_the_alias_and_canonical_the_canonical_name():
    p = Plate().record()
    assert str(Ref(p.base, "end").tag) == "plate.base.top"
    assert Ref(p.base, "end").tag.canonical() == "plate.base.end"
    assert str(p.base.side["+u"]) == "plate.base.right"
    assert p.base.right.tag.canonical() == "plate.base.side[+u]"
    assert str(p.base.side) == "plate.base.side"
    assert str(p.post.end) == "plate.post.top" and p.post.top.tag.canonical() == "plate.post.end"
    assert str(p.post.side) == "plate.post.side"
    inner = Tag("shell", "inner", source=Tag(p.base, "start"))
    assert str(inner) == "shell.inner[plate.base.bottom]"
    assert inner.canonical() == "shell.inner[plate.base.start]"


def test_string_features_have_no_aliases():
    assert str(Tag("box", "top")) == "box.top" and Tag("box", "top") != Tag("box", "end")


def test_a_circle_side_has_no_key():
    p = Plate().record()
    with pytest.raises(UnknownRoleError, match="a circle has one side"):
        p.post.side["+u"]


def test_every_alias_resolves_to_its_canonical_faces_and_frame():
    p = Plate()
    built = evaluate(p)
    for feature, pairs in ((p.base, BOX_PAIRS), (p.post, CYLINDER_PAIRS[:2])):
        for alias, (role, key) in pairs:
            a, c = getattr(feature, alias), canonical_ref(feature, role, key)
            fa, fc = built.faces(a), built.faces(c)
            assert {FaceKey(f.face) for f in fa} == {FaceKey(f.face) for f in fc}, alias
            if alias != "bottom":  # a placed feature's bottom is fused away
                same_frame(built.frame_of(a), built.frame_of(c))
    assert len(built.faces(p.base.side)) == 4


# --- Box vs Extrude(Sketch.rect), Cylinder vs Extrude(Sketch.circle) ----------------------------------


def _pair_builds(as_box: bool, *, holes: bool = False):
    def build(self):
        if as_box:
            self.base = Box(30 * mm, 20 * mm, 10 * mm)
            self.post = Cylinder(3 * mm, 6 * mm).on(self.base.top, offset=(4 * mm, -2 * mm))
        else:
            self.base = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.post = Extrude(Sketch.circle(3 * mm).on(self.base.end, offset=(4 * mm, -2 * mm)), 6 * mm)
        if holes:
            self.drill = Holes(2 * mm, at=[(-8 * mm, 3 * mm), (-8 * mm, -3 * mm)]).through(
                self.base.top if as_box else self.base.end)

    return part(build)


@pytest.mark.parametrize("holes", [False, True])
def test_box_and_extrude_rect_fingerprint_alike(holes):
    box, ext = _pair_builds(True, holes=holes), _pair_builds(False, holes=holes)
    bb, be = evaluate(box), evaluate(ext)
    assert describe(bb) == describe(be)
    assert fingerprint(bb) == fingerprint(be)
    for (feature_b, feature_e), pairs in (((box.base, ext.base), BOX_PAIRS), ((box.post, ext.post), CYLINDER_PAIRS)):
        for alias, (role, key) in pairs:
            if alias == "bottom":
                continue
            ref_b, ref_e = getattr(feature_b, alias), canonical_ref(feature_e, role, key)
            assert len(bb.faces(ref_b)) == len(be.faces(ref_e)), alias
            if alias != "side" or feature_b is box.base:
                same_frame(bb.frame_of(ref_b), be.frame_of(ref_e))


def test_a_shell_of_a_box_fingerprints_like_one_of_an_extrude():
    def build(as_box):
        def b(self):
            self.body = Box(30 * mm, 20 * mm, 10 * mm) if as_box else Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.cavity = Shell(self.body.top if as_box else self.body.end, 2 * mm)
        return b

    assert fingerprint(evaluate(part(build(True)))) == fingerprint(evaluate(part(build(False))))


def test_a_box_placed_by_its_alias_or_canonical_name_is_the_same():
    def build(alias):
        def b(self):
            self.base = Box(30 * mm, 20 * mm, 10 * mm)
            face = self.base.front if alias else self.base.side["-v"]
            self.tab = Box(6 * mm, 4 * mm, 3 * mm).on(face, offset=(2 * mm, 1 * mm), turn=30 * deg)
        return b

    assert fingerprint(evaluate(part(build(True)))) == fingerprint(evaluate(part(build(False))))


@pytest.mark.parametrize("kind", ["fillet", "chamfer"])
@pytest.mark.parametrize("pair", [("top", "front"), ("right", "top"), ("front", "right"), ("left", "bottom")])
def test_an_edge_between_two_box_faces_fingerprints_like_the_extrude(kind, pair):
    """A between-pair is sorted by `str()` (the alias) in the tag, and by
    the canonical names in a fingerprint (`Tag.canonical()`)."""
    def build(as_box):
        def b(self):
            self.base = Box(30 * mm, 20 * mm, 10 * mm) if as_box else Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            a, c = (getattr(self.base, n) if as_box else canonical_ref(self.base, *Box.ALIASES[n]) for n in pair)
            self.edge = (Fillet if kind == "fillet" else Chamfer)(2 * mm, edges_between=(a, c))
        return b

    one, two = evaluate(part(build(True))), evaluate(part(build(False)))
    assert describe(one) == describe(two)


def test_describe_names_box_faces_canonically():
    [entry] = describe(evaluate(Plate()))
    tags = {t for face in entry["faces"] for t in face["tags"]}
    assert "plate.base.end" in tags and "plate.base.side[-v]" in tags and "plate.post.end" in tags
    assert not tags & {"plate.base.top", "plate.base.front", "plate.post.top"}


# --- the 1d examples keep their geometry --------------------------------------------------------------


def _canonical_names(golden: dict) -> list[dict]:
    """The golden's describe() with every Box and Cylinder role renamed
    through `ALIASES`; the recorded `features` say which are which."""
    aliases = {"Box": Box.ALIASES, "Cylinder": Cylinder.ALIASES}
    renames = []
    for path, kind in golden["features"].items():
        for alias, (role, key) in aliases.get(kind, {}).items():
            canonical = role if key is None else f"{role}[{key}]"
            renames.append((re.compile(re.escape(f"{path}.{alias}") + r"(?=$|[\[\],])"), f"{path}.{canonical}"))

    def rename(tag: str) -> str:
        for pattern, canonical in renames:
            tag = pattern.sub(canonical, tag)
        return tag

    out = json.loads(json.dumps(golden["describe"]))
    for solid in out:
        for face in solid["faces"]:
            face["tags"] = sorted(_resorted_pair(rename(t)) for t in face["tags"])
    return out


def _top_level_split(text: str) -> list[str]:
    """`text` split at its `, ` separators outside brackets."""
    parts, depth, start = [], 0, 0
    for i, c in enumerate(text):
        depth += (c == "[") - (c == "]")
        if depth == 0 and text.startswith(", ", i):
            parts.append(text[start:i])
            start = i + 2
    return parts + [text[start:]]


def _resorted_pair(tag: str) -> str:
    """A renamed `x.face[a, b]` with its pair re-sorted by the new names,
    as `Tag.canonical()` sorts a between-pair (by canonical strings)."""
    if not tag.endswith("]"):
        return tag
    depth = 0
    for i in range(len(tag) - 1, -1, -1):
        depth += (tag[i] == "]") - (tag[i] == "[")
        if depth == 0:
            break
    pair = _top_level_split(tag[i + 1:-1])
    if len(pair) != 2:
        return tag
    return f"{tag[:i]}[{', '.join(sorted(_resorted_pair(p) for p in pair))}]"


def test_resorting_a_renamed_pair():
    assert _resorted_pair("p.f.face[p.b.side[-v], p.b.end]") == "p.f.face[p.b.end, p.b.side[-v]]"
    assert _resorted_pair("p.b.side[+u]") == "p.b.side[+u]"
    assert _resorted_pair("p.s.inner[p.b.end]") == "p.s.inner[p.b.end]"


def _faces_sorted(entries: list[dict]) -> list[dict]:
    for solid in entries:
        solid["faces"].sort(key=lambda f: (f["surface"], f["area"], f["centroid"], f["tags"]))
    return entries


@pytest.mark.parametrize("name", NAMES)
def test_1d_examples_keep_their_geometry(name):
    golden = json.loads(golden_path(name).read_text())
    now = capture(name)
    assert now["features"] == golden["features"]
    assert _faces_sorted(now["describe"]) == _faces_sorted(_canonical_names(golden))


def test_the_golden_mapping_renames_only_box_and_cylinder_roles():
    golden = json.loads(golden_path("enclosure").read_text())
    tags = {t for solid in _canonical_names(golden) for face in solid["faces"] for t in face["tags"]}
    assert "enclosure.case.cavity.inner[enclosure.case.body.start]" in tags
    assert "enclosure.case.insert1.bottom" in tags  # a Holes role, not a Box's
    assert "enclosure.case.standoff1.end" in tags and "enclosure.lid.lip.side[-v]" in tags


# --- fuzz: both spellings drawn at random -------------------------------------------------------------

sizes = st.integers(2, 40).map(lambda n: n * 0.5)
offsets = st.integers(-8, 8).map(lambda n: n * 0.5)
turns = st.sampled_from([0, 15, 30, 45, 90, 135])
ADJACENT = [("top", "front"), ("right", "top"), ("front", "right"), ("left", "bottom"), ("back", "left")]


@given(
    base=st.tuples(sizes, sizes, sizes), tab=st.tuples(sizes, sizes, sizes),
    offset=st.tuples(offsets, offsets), turn=turns, lift=st.sampled_from([0, 1, -0.5]),
    on=st.sampled_from(["top", "bottom", "right", "left", "back", "front", "at"]),
    tab_box_first=st.booleans(), cylinder=st.booleans(), edge=st.sampled_from([None, "fillet", "chamfer"]),
    pair=st.sampled_from(ADJACENT),
)
def test_box_and_extrude_rect_fingerprint_alike_at_random(base, tab, offset, turn, lift, on, tab_box_first,
                                                        cylinder, edge, pair):
    def build(as_box):
        def b(self):
            dx, dy, dz = (v * mm for v in base)
            self.base = Box(dx, dy, dz) if as_box else Extrude(Sketch.rect(dx, dy), dz)
            if edge is not None:
                a, c = (getattr(self.base, n) if as_box else canonical_ref(self.base, *Box.ALIASES[n]) for n in pair)
                self.edge = (Fillet if edge == "fillet" else Chamfer)(0.2 * mm, edges_between=(a, c))
            u, v = (x * mm for x in offset)
            if on == "at":
                place = lambda s: s.at(u, v, lift * mm, turn=turn * deg)  # noqa: E731
            else:
                role, key = Box.ALIASES[on]
                face = getattr(self.base, on) if as_box else canonical_ref(self.base, role, key)
                place = lambda s: s.on(face, offset=(u, v), lift=lift * mm, turn=turn * deg)  # noqa: E731
            tx, ty, tz = (x * mm for x in tab)
            box_tab = as_box == tab_box_first
            if cylinder:
                self.tab = place(Cylinder(tx / 2, tz)) if box_tab else Extrude(place(Sketch.circle(tx / 2)), tz)
            else:
                self.tab = place(Box(tx, ty, tz)) if box_tab else Extrude(place(Sketch.rect(tx, ty)), tz)
        return b

    def outcome(as_box):
        try:
            return describe(evaluate(part(build(as_box))))
        except AicadError as err:  # a tab off the base: both spellings fail alike
            return err.code  # messages name faces by alias or canonical name

    assert outcome(True) == outcome(False)


def test_a_path_names_a_box_face_by_either_name():
    from aicad.paths import resolve

    p = Plate().record()
    assert resolve(p, "plate.base.top").tag == resolve(p, "plate.base.end").tag == p.base.end.tag
    assert resolve(p, "plate.post.start").tag == p.post.bottom.tag
    assert resolve(p, "plate.base.side").tag == p.base.side.tag


def test_box_and_cylinder_get_every_field_an_extrude_sets():
    """`Placed` goes through `Extrude.__init__`, so a field a later task
    adds to `Extrude` (`taper`, ...) reaches `Box` and `Cylinder` too."""
    extrude_fields = set(vars(Extrude(Sketch.rect(1 * mm, 1 * mm), 1 * mm)))
    assert extrude_fields <= set(vars(Box(1 * mm, 1 * mm, 1 * mm)))
    assert extrude_fields <= set(vars(Cylinder(1 * mm, 1 * mm)))


def test_ref_of_keeps_the_keys_of_an_extrude_chamfers_faces():
    from aicad.kernel.query import _derived_refs, _ref_of

    class P(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.bevel = Chamfer(1 * mm, edges_between=(self.base.end, self.base.side["+u"]))

    p = P()
    built = evaluate(p)
    [ref] = _derived_refs(built, p.bevel)
    a, b = ref.source
    assert {(a.role, a.key), (b.role, b.key)} == {("end", None), ("side", "+u")}
    assert ref.tag == p.bevel.between(p.base.end, p.base.side["+u"]).tag
    assert len(built.faces(ref)) == 1
    plain = _ref_of(Tag(p.base, "side", key="-v", index=None))
    assert (plain.role, plain.key) == ("side", "-v") and str(plain) == "p.base.side[-v]"
