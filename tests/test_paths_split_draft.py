"""The M2b path grammar (Task 7, spec §5.2): a split's pieces
(`post.split.below`, `post.split.below[post.stock.side[+u]]`, the source a
full path from the root, as a shell's `inner[...]`), a draft's `faces`, a
revolve's and a keyed loft's `side[key]`, each resolving and round-tripping
through `str()`. A full revolve's caps and an unkeyed loft's keyed sides are
`unknown-path` saying why; `valid_paths` lists the pieces."""
from pathlib import Path

import pytest

from aicad import Datum, Loft, Part, Revolve, Sketch, build_file, deg, mm
from aicad.core.graph import PieceRef, Ref
from aicad.paths import UnknownPathError, resolve, valid_paths

SCENE = Path(__file__).parent / "fixtures" / "projects" / "m2b_scene"


def _root(name: str):
    result = build_file(f"parts/scene.py:{name}", root=SCENE)
    assert result.ok, str(result)
    return result.built.part


@pytest.fixture(scope="module")
def post():
    return _root("Post")


@pytest.fixture(scope="module")
def knob():
    return _root("Knob")


@pytest.fixture(scope="module")
def tray():
    return _root("Tray")


@pytest.fixture(scope="module")
def bookshelf():
    return _root("Bookshelf")


def _round_trips(root, path: str) -> Ref:
    found = resolve(root, path)
    assert isinstance(found, Ref)
    assert str(found) == path
    again = resolve(root, str(found))
    assert again.tag == found.tag and type(again) is type(found)
    return found


def test_a_splits_pieces(post):
    below = _round_trips(post, "post.split.below")
    assert isinstance(below, PieceRef) and below.tag == post.split.below.tag
    assert _round_trips(post, "post.split.above").tag == post.split.above.tag
    piece = _round_trips(post, "post.split.below[post.stock.side[+u]]")
    assert piece.tag == post.split.below(post.stock.side["+u"]).tag


def test_a_drafts_faces(post):
    assert _round_trips(post, "post.draft.faces").tag == post.draft.faces.tag


def test_a_revolves_keyed_side(knob):
    assert _round_trips(knob, "knob.body.side[2]").tag == knob.body.side[2].tag


def test_a_keyed_lofts_side(tray):
    assert _round_trips(tray, "tray.transition.side[+u]").tag == tray.transition.side["+u"].tag


def test_a_piece_of_a_part_pattern_instance(bookshelf):
    path = "bookshelf.posts[2].split.below[bookshelf.posts[2].stock.side[+v]]"
    post = bookshelf.posts[2]
    assert _round_trips(bookshelf, path).tag == post.split.below(post.stock.side["+v"]).tag


def _unknown(root, path: str) -> str:
    with pytest.raises(UnknownPathError) as err:
        resolve(root, path)
    assert err.value.code == "unknown-path"
    return err.value.message


def test_a_piece_takes_one_face_path(post):
    message = _unknown(post, "post.split.below[post.stock.side[+u], post.stock.end]")
    assert "(post.split.below[...] takes 1 face path)" in message


def test_a_full_revolve_has_no_caps(knob):
    message = _unknown(knob, "knob.body.start")
    assert ("(knob.body has no face 'start': a full (360deg) Revolve has no start or end; name a segment with key= in "
            "the profile and use its side, knob.body.side[key])") in message, message


def test_an_unkeyed_loft_has_no_keyed_side():
    class Tray(Part):
        def build(self):
            self.transition = Loft([Sketch.rect(40 * mm, 40 * mm),
                                    Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm)])

    tray = Tray().record()
    message = _unknown(tray, "tray.transition.side[+u]")
    assert ("(tray.transition.side has no key '+u': its sections have different keys, so its sides are only side)"
            in message)


def test_valid_paths_list_the_pieces_and_drafted_faces(post, knob):
    paths = valid_paths(post)
    for path in ("post.split.below", "post.split.above", "post.split.below[post.stock.side[+u]]",
                 "post.draft.faces"):
        assert path in paths, path
    assert [p for p in paths if p.startswith("post.split.below[")] == ["post.split.below[post.stock.side[+u]]"]
    # each listed path resolves
    for path in paths:
        resolve(post, path)
    assert "knob.body.start" not in valid_paths(knob) and "knob.body.side[3]" in valid_paths(knob)


def test_valid_paths_of_a_partial_revolve_list_its_caps():
    class Arc(Part):
        def build(self):
            self.axial = Datum.frame(normal="-y")
            self.body = Revolve(Sketch.rect(4 * mm, 6 * mm).on(self.axial), angle=90 * deg, offset=-5 * mm)

    paths = valid_paths(Arc().record())
    assert "arc.body.start" in paths and "arc.body.end" in paths
