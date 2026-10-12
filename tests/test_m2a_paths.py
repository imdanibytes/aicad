"""The M2a path grammar (Task 11, spec §5.2): pattern and datum instances
(`bookshelf.posts[2]`, `bookshelf.levels[3]`, `case.standoffs[2].top`),
keyed sides (`post.stock.side[+u]`), scoped selectors
(`case.standoffs.face(-z)`) and origins (`bracket.origin`), each resolving
and round-tripping through `str()`; the bracket's meaning comes from what
precedes it. Also the role listings of an unknown role (aliases, then the
canonical names) and the `Holes` rename that frees `face()`."""
from pathlib import Path

import pytest

from aicad import Assembly, Box, Cylinder, Extrude, Holes, Part, Sketch, build, build_file, mm
from aicad.kits import mech
from aicad.core.datums import DatumPattern, DatumRef, Origin
from aicad.core.graph import FeatureInstance, Ref, SelectorRef
from aicad.errors import UnknownRoleError
from aicad.paths import UnknownPathError, resolve, resolve_from_root, role_listing, valid_paths

SCENE = Path(__file__).parent / "fixtures" / "projects" / "m2a_scene"


def _root(name: str):
    result = build_file(f"parts/scene.py:{name}", root=SCENE)
    assert result.ok, str(result)
    return result.built.part


@pytest.fixture(scope="module")
def bookshelf():
    return _root("Bookshelf")


@pytest.fixture(scope="module")
def case():
    return _root("Case")


@pytest.fixture(scope="module")
def post():
    return _root("Post")


@pytest.fixture(scope="module")
def bracket():
    return _root("Bracket")


def _round_trips(root, path: str):
    found = resolve(root, path)
    assert str(found) == path
    again = resolve(root, str(found))
    if isinstance(found, Ref):
        assert again.tag == found.tag and type(again) is type(found)
    else:
        assert again == found or again is found
    return found


def test_a_part_pattern_instance(bookshelf):
    found = _round_trips(bookshelf, "bookshelf.posts[2]")
    assert found is bookshelf.posts[2]
    ref = _round_trips(bookshelf, "bookshelf.posts[2].stock.start")
    assert ref.tag == bookshelf.posts[2].stock.start.tag


def test_a_datum_and_a_datum_instance(bookshelf):
    found = _round_trips(bookshelf, "bookshelf.levels[3]")
    assert found == DatumRef(bookshelf.levels, 3)
    assert isinstance(resolve(bookshelf, "bookshelf.levels"), DatumPattern)
    assert resolve(bookshelf, "bookshelf.back_plane") is bookshelf.back_plane


def test_a_feature_pattern_instance_and_its_roles(case):
    instance = _round_trips(case, "case.standoffs[2]")
    assert instance == FeatureInstance(case.standoffs, 2)
    ref = _round_trips(case, "case.standoffs[2].top")
    assert ref.tag == case.standoffs[2].top.tag and ref.tag.index == 2
    whole = _round_trips(case, "case.standoffs.top")
    assert whole.tag == case.standoffs.top.tag and whole.tag.index is None
    # the canonical name of an instance's role reads back as the alias
    assert str(resolve(case, "case.standoffs[2].end")) == "case.standoffs[2].top"


def test_a_keyed_side(post):
    ref = _round_trips(post, "post.stock.side[+u]")
    assert ref.tag == post.stock.side["+u"].tag
    assert _round_trips(post, "post.stock.side").tag == post.stock.side.tag


def test_a_derived_ref_is_unchanged(case):
    ref = _round_trips(case, "case.cavity.inner[case.body.bottom]")
    assert ref.tag == case.cavity.inner(case.body.bottom).tag


def test_a_selector(case, bracket):
    sel = _round_trips(case, "case.standoffs.face(-z)")
    assert isinstance(sel, SelectorRef) and sel.text == "-z" and sel.node is case.standoffs
    one = _round_trips(case, "case.standoffs[1].face(+z)")
    assert one.index == 1 and one.direction == (0.0, 0.0, 1.0)
    assert _round_trips(bracket, "bracket.post.face(-z)").direction == (0.0, 0.0, -1.0)
    tilted = bracket.post.face((0, 3, 4))
    assert _round_trips(bracket, str(tilted)).direction == pytest.approx(tilted.direction)


def test_an_origin(bracket):
    found = _round_trips(bracket, "bracket.origin")
    assert isinstance(found, Origin) and found is bracket.origin


def test_an_instance_out_of_range_is_unknown_path_suggesting_the_first(case):
    with pytest.raises(UnknownPathError) as err:
        resolve(case, "case.standoffs[9].top")
    assert "case.standoffs has 4 instances (0-3)" in err.value.message
    assert "case.standoffs[0].top" in err.value.message


def test_an_unknown_key_lists_the_keys(post):
    with pytest.raises(UnknownPathError) as err:
        resolve(post, "post.stock.side[+w]")
    assert "post.stock.side has no key '+w' (keys: +u, -u, +v, -v)" in err.value.message


@pytest.mark.parametrize("text, reason", [
    ("stock.side[+w]", "post.stock.side has no key '+w' (keys: +u, -u, +v, -v)"),
    ("stock[0]", "post.stock is not a pattern, so it takes no [0]"),
])
def test_a_relative_path_keeps_the_full_paths_reason(post, text, reason):
    with pytest.raises(UnknownPathError) as err:
        resolve_from_root(post, text)
    assert err.value.path == text and err.value.why == reason and f"({reason})" in err.value.message


def test_a_relative_path_suggests_paths_under_the_root(bookshelf):
    """Close matches for a relative path compare it with the paths under the root, the root's name left out."""
    with pytest.raises(UnknownPathError) as err:
        resolve_from_root(bookshelf, "postz[1]")
    assert err.value.path == "postz[1]" and err.value.why is None
    assert "; did you mean bookshelf.posts[1]," in err.value.message
    with pytest.raises(UnknownPathError) as err:
        resolve_from_root(bookshelf, "nope")
    assert err.value.message.endswith("; paths start with 'bookshelf'")


def test_a_malformed_relative_path_says_where_in_the_text_as_written(bookshelf):
    with pytest.raises(UnknownPathError) as err:
        resolve_from_root(bookshelf, "posts[1")
    assert "(expected ']' at character 8)" in err.value.message


def test_a_bracket_where_none_belongs(post, bookshelf):
    for path in ("post.stock[0]", "post.stock.start[+u]", "bookshelf.shelf[0]", "bookshelf.back_plane[0]"):
        with pytest.raises(UnknownPathError):
            resolve(post if path.startswith("post") else bookshelf, path)


def test_valid_paths_list_keyed_sides_instances_and_datums(case, post, bookshelf):
    assert "post.stock.side[+u]" in valid_paths(post)
    listed = valid_paths(case)
    assert "case.standoffs[0].top" in listed and "case.standoffs[0].end" in listed
    assert "case.standoffs[1].top" not in listed  # only the first instance of each pattern
    assert "case.body.start" in listed  # a Box's canonical names too, after its aliases
    assert listed.index("case.body.right") < listed.index("case.body.start")
    shelf = valid_paths(bookshelf)
    assert "bookshelf.levels" in shelf and "bookshelf.levels[0]" in shelf and "bookshelf.back_plane" in shelf
    assert "bookshelf.posts[0]" in shelf and "bookshelf.posts[0].stock.start" in shelf


# --- the role listing of an unknown role (controller decision on the Task 4 carry-over) ----------------------


class Plate(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 2 * mm)
        self.pin = Cylinder(1 * mm, 3 * mm).on(self.base.top)
        self.rib = Extrude(Sketch.rect(2 * mm, 8 * mm).on(self.base.top), 2 * mm)


def test_an_unknown_role_lists_aliases_then_canonical_names():
    plate = Plate().record()
    with pytest.raises(UnknownRoleError) as err:
        plate.base.tpo
    assert str(err.value) == ("plate.base: Box has no face 'tpo' (faces: top, bottom, front, back, left, right; "
                              "also start, end, side[±u], side[±v])")
    with pytest.raises(UnknownRoleError) as err:
        plate.pin.tpo
    assert "Cylinder has no face 'tpo' (faces: side, top, bottom; also start, end)" in str(err.value)
    with pytest.raises(UnknownRoleError) as err:
        plate.rib.tpo
    assert "Extrude has no face 'tpo' (faces: start, end, side; also side[±u], side[±v])" in str(err.value)
    assert role_listing(plate.rib) == "start, end, side; also side[±u], side[±v]"


# --- Holes.face is the selector method now (carry-over from Task 6) ------------------------------------------


class Drilled(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.holes = Holes(3 * mm, 2 * mm).through(self.base.top)


def test_holes_face_is_the_selector():
    built = build(Drilled()).built
    part = built.part
    assert part.holes.target.tag == part.base.top.tag  # as given to .through()
    sel = part.holes.face("+z")  # a blind hole's bottom faces up, out of the material
    assert isinstance(sel, SelectorRef) and str(sel) == "drilled.holes.face(+z)"
    assert built.selected(sel).tag == part.holes.bottom.tag


def test_a_whole_part_pattern(bookshelf):
    from aicad.core.part import PartPattern

    found = _round_trips(bookshelf, "bookshelf.posts")
    assert isinstance(found, PartPattern) and found.count == 4


# --- R1 batch 7 (audit m17, m18): render and export through exports ------------------------------------------------


class Blk(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)


class Pin(Part):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 30 * mm)


class Sub(Assembly):
    """A block and two pins, exported as `block` and `pinset`; the block on a slide exported as `travel`."""

    def build(self):
        self.blk = Blk()
        self.pins = Pin().at_each([(30 * mm, 0 * mm), (40 * mm, 0 * mm)])
        self.port("block", self.blk)
        self.port("pinset", self.pins)
        self.port("travel", mech.Slide(self.blk, along="+x", range=(0 * mm, 20 * mm)))


class Rig(Assembly):
    def build(self):
        self.sub = Sub()
        self.port("tool", self.sub.block)
        self.port("pegs", self.sub.pinset)


@pytest.fixture(scope="module")
def rig():
    result = build(Rig())
    assert result.ok, str(result)
    return result


def _draw(result, **params) -> dict:
    from aicad.actions import _render

    return _render(result, {"views": ["top"], "size": [64, 48], "highlight": None, "labels": False, "section": None,
                            "print_pose": False, "part": None, **params})


@pytest.mark.parametrize("path, same", [("tool", "sub.blk"), ("pegs[1]", "sub.pins[1]"), ("pegs", "sub.pins"),
                                        ("sub.pinset", "sub.pins"), ("sub.block", "sub.blk")])
def test_highlight_of_an_exported_part_or_pattern_is_the_part_it_exports(rig, path, same):
    """Audit m17: `--highlight` on a part port (an exported part, pattern or pattern instance) failed with
    bad-feature-args and a raw repr ("got a Blk"): it highlights the part it exports, as its own path does."""
    assert _draw(rig, highlight=[path]) == _draw(rig, highlight=[same])
    assert _draw(rig, highlight=[path]) != _draw(rig)


def test_highlight_of_a_motion_names_the_part_it_moves(rig):
    """A motion port is no geometry: bad-render-args naming the part the slide moves, whose highlight works."""
    from aicad.errors import AicadError

    with pytest.raises(AicadError) as exc:
        _draw(rig, highlight=["sub.travel"])
    assert exc.value.code == "bad-render-args", exc.value.code
    message = exc.value.message
    assert "highlight 'sub.travel'" in message and "a motion" in message and "--highlight rig.sub.blk" in message, \
        message
    assert "<" not in message, message
    assert _draw(rig, highlight=["rig.sub.blk"]) != _draw(rig)


@pytest.mark.parametrize("call", ["render", "export"])
def test_part_suggests_only_paths_part_takes(rig, call, tmp_path):
    """Audit m18: `render --part` and `export --part` suggested features and faces that `--part` then refuses
    (`x.carriag` -> `plotter.x.carriage.ear`): their close matches are parts, part ports and pattern instances."""
    from aicad.actions import _export
    from aicad.errors import AicadError

    if call == "render":
        with pytest.raises(AicadError) as exc:
            _draw(rig, part="sub.blk.bod")
        message = exc.value.message
    else:  # export answers with its error rather than raising
        error = _export(rig, {"format": "step", "part": "sub.blk.bod", "out_dir": str(tmp_path), "each": False})["error"]
        assert error["code"] == "unknown-path", error
        message = error["message"]
        assert message.startswith("sub.blk.bod: no part, feature, face or port under rig at this path"), message
    assert "did you mean rig.sub.blk, rig.sub.block?" in message and ".body" not in message, message
    with pytest.raises(AicadError) as exc:
        _draw(rig, part="tol")
    assert "did you mean rig.tool?" in exc.value.message, exc.value.message
