"""`measure` and `query` of the M2a references (Task 11, spec §5.2, §6):
instances, keyed sides, selectors, datums and frame ports. A datum's
`.center` is its origin and `.normal` its n; `distance()` of two parallel
datums is their separation, of a datum and anything else the distance from
the datum's unbounded plane. `x.count` counts faces, as in 1d: a pattern's
instances are shown by `inspect`."""
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.measure_expr import measure
from aicad.kernel.query import query
from aicad.measure_parse import Call, ParseError, PathExpr, Prop, parse

SCENE = Path(__file__).parent / "fixtures" / "projects" / "m2a_scene"


def _result(name: str):
    result = build_file(f"parts/scene.py:{name}", root=SCENE)
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def bookshelf():
    return _result("Bookshelf")


@pytest.fixture(scope="module")
def case():
    return _result("Case")


@pytest.fixture(scope="module")
def post():
    return _result("Post")


@pytest.fixture(scope="module")
def bracket():
    return _result("Bracket")


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, out
    return out["value"]


def error(result, expr):
    out = measure(result, expr)
    assert "value" not in out, out
    return out["error"]


def q(v, unit="mm"):
    return {"value": pytest.approx(v, abs=1e-6), "unit": unit}


# --- the parser --------------------------------------------------------------------------------------------


def test_parse_indices_keys_and_selectors():
    assert parse("case.standoffs[2].top.center") == Prop(PathExpr("case.standoffs[2].top", 1), "center", 23)
    assert parse("post.stock.side[+u].normal") == Prop(PathExpr("post.stock.side[+u]", 1), "normal", 21)
    assert parse("bookshelf.posts[0].stock.face(-z).normal") == Prop(
        PathExpr("bookshelf.posts[0].stock.face(-z)", 1), "normal", 35)
    assert parse("x.p.face( ( 0 , -0.6, 0.8 ) )") == PathExpr("x.p.face((0, -0.6, 0.8))", 1)
    assert parse("hex.nut.side[0]") == PathExpr("hex.nut.side[0]", 1)
    call = parse("distance(a.face(-z), b.top)")
    assert call == Call("distance", (PathExpr("a.face(-z)", 10), PathExpr("b.top", 22)), 1)


@pytest.mark.parametrize("expr, column, fragment", [
    ("case.standoffs.face(-q", 21, "expected a direction (+x, -x, +y, -y, +z, -z or (x, y, z)) at column 21, got '-q'"),
    ("case.standoffs.face(-z", 23, "expected ')'"),
    ("case.standoffs[", 16, "expected a name"),
    ("post.stock.side[+]", 18, "expected a key after the sign"),
    ("x.p.face((1, 2))", 15, "expected ','"),
])
def test_parse_errors_in_the_new_forms_carry_their_column(expr, column, fragment):
    with pytest.raises(ParseError) as err:
        parse(expr)
    assert err.value.column == column, err.value.message
    assert fragment in err.value.message


def test_a_bad_direction_is_a_bad_expression_reply(case):
    err = error(case, "case.standoffs.face(-q")
    assert err["code"] == "bad-expression" and err["column"] == 21


# --- instances, keyed sides and selectors measure as their faces -----------------------------------------------


def test_an_instance_role(case):
    assert value(case, "case.standoffs[2].top.center") == [q(21.5), q(11.5), q(8.0)]
    assert value(case, "case.standoffs.top.count") == 4
    assert value(case, "case.standoffs[2].top.count") == 1


def test_a_keyed_side(post):
    assert value(post, "post.stock.side[+u].normal") == [1.0, 0.0, 0.0]
    assert value(post, "post.stock.side[-v].center") == [q(0.0), q(-15.0), q(150.0)]


def test_a_selector_in_an_instance(bookshelf):
    assert value(bookshelf, "bookshelf.posts[0].stock.face(-z).normal") == [0.0, 0.0, -1.0]
    assert value(bookshelf, "bookshelf.posts[1].stock.face(+x).center") == [q(585.0), q(0.0), q(150.0)]


def test_distance_of_a_selector_and_a_face(bookshelf):
    out = measure(bookshelf, "distance(bookshelf.posts[0].stock.face(+x), bookshelf.posts[1].stock.face(-x))")
    assert out["value"] == q(540.0)


def test_a_consumed_selector_is_not_measurable_with_its_cause(bracket):
    """The cap stands on the base's top, so its bottom (`start`, what -z
    selects) was merged away: the same answer a plain role gives."""
    err = error(bracket, "bracket.cap.face(-z).area")
    assert err["code"] == "not-measurable"
    assert err["message"] == ("bracket.cap.face(-z): selects bracket.cap.bottom, which has no face in the result: "
                              "it was merged into bracket.base when the feature was placed; did you mean "
                              "bracket.cap.top?")
    plain = error(bracket, "bracket.cap.bottom.area")
    assert plain["code"] == "not-measurable"


def test_count_counts_faces_and_a_pattern_says_so(case):
    err = error(case, "case.standoffs.count")
    assert err["code"] == "not-measurable"
    assert err["message"] == ("case.standoffs is a feature, a pattern of 4 instances (inspect case.standoffs lists "
                              "them); count counts faces: measure one of its faces, as in case.standoffs.top.count")


# --- datums and frame ports ------------------------------------------------------------------------------------


def test_a_datum_center_and_normal(bookshelf):
    assert value(bookshelf, "bookshelf.levels[3].center") == [q(0.0), q(0.0), q(612.0)]
    assert value(bookshelf, "bookshelf.levels[3].normal") == [0.0, 0.0, 1.0]
    assert value(bookshelf, "bookshelf.back_plane.normal") == [0.0, 1.0, 0.0]
    assert value(bookshelf, "bookshelf.levels[1]") == {"center": [q(0.0), q(0.0), q(204.0)], "normal": [0.0, 0.0, 1.0]}
    assert value(bookshelf, "bookshelf.origin.normal") == [0.0, 0.0, 1.0]


def test_a_whole_datum_pattern_is_not_measurable(bookshelf):
    err = error(bookshelf, "bookshelf.levels.center")
    assert err["code"] == "not-measurable" and "bookshelf.levels[i]" in err["message"]


def test_the_distance_between_parallel_datums_is_their_separation(bookshelf):
    out = measure(bookshelf, "distance(bookshelf.levels[0], bookshelf.levels[1])")
    assert out["value"] == q(204.0)
    assert out["location"] == [[0.0, 0.0, 0.0], [0.0, 0.0, 204.0]]


def test_non_parallel_datums_are_not_measurable(bookshelf):
    err = error(bookshelf, "distance(bookshelf.levels[0], bookshelf.back_plane)")
    assert err["code"] == "not-measurable"
    assert err["message"] == "bookshelf.levels[0] and bookshelf.back_plane are not parallel; they meet"


def test_the_distance_from_a_datum_is_from_its_unbounded_plane(bookshelf):
    assert measure(bookshelf, "distance(bookshelf.levels[1], bookshelf.shelf)")["value"] == q(204.0)
    assert measure(bookshelf, "distance(bookshelf.shelf.board.top, bookshelf.levels[3])")["value"] == q(186.0)
    # a post 300mm tall crosses the level at 204mm
    assert measure(bookshelf, "distance(bookshelf.levels[1], bookshelf.posts[3])")["value"] == q(0.0)


def test_the_angle_of_datums_and_faces(bookshelf):
    assert measure(bookshelf, "angle(bookshelf.levels[0], bookshelf.back_plane)")["value"] == q(90.0, "deg")
    assert measure(bookshelf, "angle(bookshelf.levels[2], bookshelf.shelf.board.top)")["value"] == q(0.0, "deg")


def test_frame_ports(bookshelf):
    assert value(bookshelf, "bookshelf.mid.center") == [q(0.0), q(0.0), q(408.0)]
    assert value(bookshelf, "bookshelf.back.normal") == [0.0, 1.0, 0.0]
    # a hole-pattern port: its frame at the centroid of the hole centres
    assert value(bookshelf, "bookshelf.case.board.center") == [q(0.0), q(0.0), q(8.0)]
    assert value(bookshelf, "bookshelf.case.board.normal") == [0.0, 0.0, 1.0]


def test_a_datum_has_no_area(bookshelf):
    err = error(bookshelf, "bookshelf.levels[0].area")
    assert err["code"] == "not-measurable"
    assert "bookshelf.levels[0] is a datum (a frame): measure its center or normal" in err["message"]


# --- query ---------------------------------------------------------------------------------------------------


def test_query_of_an_instance_a_keyed_side_and_a_selector(case, post, bracket):
    one = query(case, "case.standoffs[2].top")
    assert [f["tags"] for f in one["faces"]] == [["case.standoffs[2].top"]]
    instance = query(case, "case.standoffs[2]")
    assert instance["faces"] and all(any(t.startswith("case.standoffs[2].") for t in f["tags"])
                                     for f in instance["faces"])
    assert [f["normal"] for f in query(post, "post.stock.side[+u]")["faces"]] == [[1.0, 0.0, 0.0]]
    assert [f["tags"] for f in query(bracket, "bracket.post.face(-z)")["faces"]] == [["bracket.post.start"]]


def test_query_tags_print_aliases_and_glob_literally(case, post):
    tops = query(case, "faces(case, tag=case.standoffs[*].top)")
    assert len(tops["faces"]) == 4
    sides = query(post, "faces(post, tag=*.side[+u])")
    assert [f["tags"] for f in sides["faces"]] == [["post.stock.side[+u]"]]


def test_query_of_a_consumed_selector_is_empty_with_a_note(bracket):
    out = query(bracket, "bracket.cap.face(-z)")
    assert out["faces"] == [] and "which has no face in the result" in out["note"]


def test_query_of_a_datum_is_a_bad_query(bookshelf):
    out = query(bookshelf, "bookshelf.levels[2]")
    assert out["error"]["code"] == "bad-query"
    assert out["error"]["message"] == ("bookshelf.levels[2] is a datum (a frame, no faces): inspect or measure it, "
                                       "or render it with highlight")


def test_over_mcp_a_consumed_selector_is_a_normal_result(tmp_path, monkeypatch):
    """`not-measurable` is the model's answer, not a bad request: isError is
    false (spec §6's allowlist), as for a plain role with no face; an
    unknown path stays a request error."""
    pytest.importorskip("mcp")
    import shutil

    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import REQUEST_ERRORS, AicadTools

    assert "not-measurable" not in REQUEST_ERRORS and "reference-cardinality" not in REQUEST_ERRORS
    root = Path(shutil.copytree(SCENE, tmp_path / "scene"))
    monkeypatch.chdir(root)
    client = WorkerClient(timeout=120)
    try:
        tools = AicadTools(client)
        result = anyio.run(lambda: tools.measure(file="parts/scene.py:Bracket", expr="bracket.cap.face(-z).area"))
        assert not result.is_error
        assert result.structured_content["error"]["code"] == "not-measurable"
        bad = anyio.run(lambda: tools.measure(file="parts/scene.py:Bracket", expr="bracket.cap.face(-z).are"))
        assert bad.is_error and bad.structured_content["error"]["code"] == "unknown-path"
    finally:
        client.close()


def test_the_full_paths_hint_is_only_for_derived_sources(case):
    """`[...]` after `inner`/`face` holds full paths; after an index or key it does not."""
    for expr in ("case.standoffs[9].top.area", "case.body.side[+w].area"):
        assert "full paths from the root" not in error(case, expr)["message"], expr
    err = error(case, "case.cavity.inner[body.bottom].area")
    assert err["code"] == "unknown-path" and "paths inside [...] must be full paths from the root" in err["message"]


def test_selector_error_declares_no_face():
    from aicad.refs.faceset import SelectorError

    assert SelectorError("x").no_face is False


def test_a_whole_part_pattern_in_measure_and_query(bookshelf):
    err = error(bookshelf, "bookshelf.posts.volume")
    assert err["code"] == "not-measurable" and "bookshelf.posts[0]" in err["message"]
    faces = query(bookshelf, "bookshelf.posts")["faces"]
    assert len(faces) == 4 * 6 and {f["part"] for f in faces} == {f"bookshelf.posts[{i}]" for i in range(4)}


def test_a_relative_path_out_of_range_keeps_the_reason_it_failed(bookshelf):
    """`posts[4]` is tried as written, then under the root: the error says why the second try failed."""
    reason = "bookshelf.posts has 4 instances (0-3)"
    err = error(bookshelf, "bbox(posts[4])")
    assert err["code"] == "unknown-path" and reason in err["message"], err
    assert err["message"].startswith("posts[4]: ")  # the path as written
    assert reason in error(bookshelf, "posts[4].stock.face(+x).area")["message"]
    out = query(bookshelf, "posts[4]")
    assert out["error"]["code"] == "unknown-path" and reason in out["error"]["message"], out
    # a relative path that names nothing has no reason beyond that
    assert "instances" not in error(bookshelf, "bbox(nope)")["message"]


@pytest.mark.parametrize("path, reason", [
    ("stock.side[+w]", "post.stock.side has no key '+w' (keys: +u, -u, +v, -v)"),
    ("stock[0].top", "post.stock is not a pattern, so it takes no [0]"),
])
def test_a_relative_path_with_a_bad_key_or_bracket_keeps_the_reason_it_failed(post, path, reason):
    err = error(post, f"{path}.area")
    assert err["code"] == "unknown-path" and reason in err["message"], err
    assert err["message"].startswith(f"{path}: ") and err["column"] == 1, err  # as written, where written
    out = query(post, path)
    assert out["error"]["code"] == "unknown-path" and reason in out["error"]["message"], out


def test_a_misspelt_relative_path_suggests_from_under_the_root(bookshelf):
    """A relative path with no reason (a name that is not there) is matched against the paths under the root
    with the root's name left out, so `postz[1]` finds `posts[1]`, and `nope` finds nothing rather than every
    sibling that shares the root's prefix."""
    assert "did you mean bookshelf.posts[1]," in error(bookshelf, "bbox(postz[1])")["message"]
    assert error(bookshelf, "bbox(shelff)")["message"].endswith("; did you mean bookshelf.shelf?")
    assert error(bookshelf, "bbox(nope)")["message"].endswith("; paths start with 'bookshelf'")
    assert "did you mean bookshelf.posts[1]," in query(bookshelf, "postz[1]")["error"]["message"]


def _render(result, **params) -> dict:
    from aicad.actions import ACTIONS, run, validate

    action = ACTIONS["render"]
    request = {"target": "parts/scene.py", "views": ["top"], "size": [32, 32], **params}
    return run(action, result, validate("render", action, request))


@pytest.mark.parametrize("root, part, reason", [
    ("bookshelf", "posts[4]", "(bookshelf.posts has 4 instances (0-3)); did you mean bookshelf.posts[3],"),
    ("bookshelf", "bookshelf.posts[4]", "(bookshelf.posts has 4 instances (0-3)); did you mean bookshelf.posts[3],"),
    ("post", "stock.side[+w]", "(post.stock.side has no key '+w' (keys: +u, -u, +v, -v))"),
    ("bookshelf", "postz[1]", "; did you mean bookshelf.posts[1],"),
])
def test_render_of_a_bad_part_path_says_why(request, root, part, reason):
    """`render --part`, full or relative to the root: an unknown path is `bad-target` with why and the close
    matches, as `measure`, `query` and `export` give them."""
    out = _render(request.getfixturevalue(root), part=part)["error"]
    assert out["code"] == "bad-target" and out["message"].startswith(f"{part}: no such part in this build"), out
    assert reason in out["message"], out


@pytest.mark.parametrize("part, what", [
    ("back_plane", "bookshelf.back_plane: is a datum, not a part of this build; give a part's path"),
    ("posts", "bookshelf.posts: is a part pattern, not a part of this build; give a part's path "
              "(one instance, as in bookshelf.posts[0])"),
])
def test_render_of_a_path_that_is_not_a_part_says_what_it_is(bookshelf, part, what):
    out = _render(bookshelf, part=part)["error"]
    assert out == {"code": "bad-target", "message": what}, out


@pytest.mark.parametrize("relative", ["posts[0]", "posts[0].stock.side[+u]", "posts", "back", "levels[1]"])
def test_a_relative_highlight_renders_as_its_full_path(bookshelf, relative):
    """`render --highlight`, like `--part`, takes a path relative to the root: the same picture, markers and
    legend as the full path's (a triad's legend line names the full path either way)."""
    picture = {"views": ["iso"], "size": [200, 150], "labels": True}
    full = _render(bookshelf, highlight=[f"bookshelf.{relative}"], **picture)
    assert "error" not in full, full
    assert _render(bookshelf, highlight=[relative], **picture) == full
    assert full != _render(bookshelf, **picture)  # the highlight shows


def test_a_relative_highlight_triad_is_labelled_with_its_full_path(bookshelf):
    (view,) = _render(bookshelf, highlight=["levels[1]"], views=["iso"], size=[200, 150], labels=True)["views"]
    assert any(line.endswith("  bookshelf.levels[1]  triad: u red, v green, n blue") for line in view["legend"])


@pytest.mark.parametrize("path, reason", [
    ("posts[4]", "(bookshelf.posts has 4 instances (0-3)); did you mean bookshelf.posts[3],"),
    ("bookshelf.posts[4]", "(bookshelf.posts has 4 instances (0-3)); did you mean bookshelf.posts[3],"),
    ("postz[1]", "; did you mean bookshelf.posts[1],"),
    ("posts[1", "(expected ']' at character 8)"),  # where in the text as written
    ("nope", "; paths start with 'bookshelf'"),
])
def test_render_of_a_bad_highlight_path_says_why(bookshelf, path, reason):
    """`render --highlight`, full or relative to the root: an unknown path is `bad-render-args` with why and
    the close matches from under the root, as `--part` gives them."""
    out = _render(bookshelf, highlight=[path])["error"]
    assert out["code"] == "bad-render-args", out
    assert out["message"].startswith(f"highlight {path!r}: no part, feature, face or port under bookshelf"), out
    assert reason in out["message"], out


# --- faces() of a whole part pattern, and plain words for what a path is (Task 12, Task 11 carry-over) -------


def test_faces_of_a_whole_part_pattern_filters_every_instance(bookshelf):
    out = query(bookshelf, "faces(bookshelf.posts, normal=+z)")
    assert "error" not in out, out
    assert sorted(f["part"] for f in out["faces"]) == [f"bookshelf.posts[{i}]" for i in range(4)]
    assert all(f["normal"] == [0.0, 0.0, 1.0] for f in out["faces"])


@pytest.mark.parametrize(("path", "what"), [
    ("bookshelf.levels[0]", "a datum"),
    ("bookshelf.levels", "a datum pattern"),
    ("bookshelf.origin", "a datum (the origin)"),
    ("bookshelf.case.standoffs", "a feature"),
    ("bookshelf.case.standoffs[0]", "one instance of a feature pattern"),
    ("bookshelf.back", "a port"),
    ("bookshelf.case.body.top", "a face reference"),
])
def test_faces_of_something_other_than_a_part_says_what_it_is_in_plain_words(bookshelf, path, what):
    err = query(bookshelf, f"faces({path})")["error"]
    assert err["code"] == "bad-query"
    assert err["message"] == f"{path}: is {what}, not a part of this build; give a part's path"
    for name in ("datumref", "datumpattern", "featureinstance", "partpattern", "cylinder", " ref,", " origin,"):
        assert name not in err["message"]


def test_a_single_part_action_on_a_whole_part_pattern_names_it_in_plain_words(bookshelf):
    from aicad.errors import AicadError
    from aicad.kernel.query import part_node

    with pytest.raises(AicadError) as err:
        part_node(bookshelf.built, "bookshelf.posts")
    assert str(err.value).endswith(
        "bookshelf.posts: is a part pattern, not a part of this build; give a part's path (one instance, "
        "as in bookshelf.posts[0])")
