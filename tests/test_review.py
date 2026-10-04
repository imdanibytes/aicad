"""`aicad.review` (1e Task 8): every Check item of every listed skill judged
holds, fails or needs-judgement from its machine form, on hand-made build
results; and `aicad.replies.review_text`. Pure: no build, no kernel."""
from pathlib import Path

import pytest

from aicad.replies import review_text
from aicad.review import (FAILS, HOLDS, JUDGE, NO_FORM, ItemReview, counts, measure_requests, review,
                          webs_request)
from aicad.skills import CheckItem, Match, ReviewForm, Skill, parse_bound


def skill(name: str, items: dict[str, ReviewForm | None]) -> Skill:
    """A skill whose Check items are `items`' keys, each with its form (None: no form)."""
    checks = tuple(CheckItem(i, f"The {i} item.", name) for i in items)
    forms = tuple(f for f in items.values() if f is not None)
    return Skill(name, "Use when testing.", "", checks, Match(always=True), Path("/skills") / name, review=forms)


def diag(code: str, level: str = "warning", path: str = "box", allowed: str | None = None,
         message: str = "found") -> dict:
    return {"level": level, "code": code, "path": path, "source": None, "message": message, "measured": None,
            "expected": None, "location": None, "suppressed_reason": allowed}


def chk(name: str, status: str = "pass", path: str = "box", message: str = "") -> dict:
    return {"status": status, "name": name, "path": path, "source": None, "message": message, "measured": None,
            "expected": None, "code": None, "location": None}


def node(path: str, kind: str = "part", ports=(), children=()) -> dict:
    return {"path": path, "kind": kind, "ports": list(ports), "children": list(children)}


def result(diagnostics=(), checks=(), tree=None, ok=None) -> dict:
    diagnostics, checks = list(diagnostics), list(checks)
    if ok is None:
        ok = not any(d["level"] == "error" and d["suppressed_reason"] is None for d in diagnostics) and \
            all(c["status"] == "pass" for c in checks)
    return {"ok": ok, "diagnostics": diagnostics, "checks": checks, "skills": [],
            "tree": tree if tree is not None else node("box")}


def judge(form: ReviewForm, res: dict | None = None, measured=None, webs=None) -> ItemReview:
    (item,) = review(res or result(), [skill("s", {form.item: form})], measured or {}, webs)
    return item


# --- absent -----------------------------------------------------------------------------------------


def test_an_absent_code_holds_when_it_is_not_there_and_decides():
    item = judge(ReviewForm("reach", absent=("opening-too-small",), decides=True))
    assert (item.status, item.evidence, item.look) == (HOLDS, ("no opening-too-small",), ())


def test_an_absent_code_that_is_there_fails_with_each_diagnostic():
    res = result([diag("thin-wall", path="box", message="wall is 0.6mm"), diag("thin-wall", path="lid",
                                                                                message="wall is 0.4mm")])
    item = judge(ReviewForm("walls", absent=("thin-wall",), decides=True, look="min_wall"), res)
    assert item.status == FAILS
    assert item.evidence == ("thin-wall on box: wall is 0.6mm", "thin-wall on lid: wall is 0.4mm")
    assert item.look == ("min_wall",)


def test_an_allowed_diagnostic_counts_as_absent():
    res = result([diag("thin-wall", allowed="a standard's lip")])
    assert judge(ReviewForm("walls", absent=("thin-wall",), decides=True), res).status == HOLDS


# --- checks -----------------------------------------------------------------------------------------


def test_a_check_prefix_matches_the_name_or_the_name_followed_by_a_space_or_a_bracket():
    res = result(checks=[chk("min_wall"), chk("min_wall on lip"), chk("no_interference(lid, case)"),
                         chk("min_walls"), chk("gap")])
    item = judge(ReviewForm("walls", checks=("min_wall", "no_interference"), decides=True), res)
    assert item.status == HOLDS
    assert item.evidence == ("check min_wall (box) passes", "check min_wall on lip (box) passes",
                             "check no_interference(lid, case) (box) passes")


def test_a_failing_check_fails_the_item():
    res = result(checks=[chk("gap(lid.lip, case.wall)", "fail", message="0.1mm, expected >= 0.2mm")])
    item = judge(ReviewForm("sliding-fit", checks=("gap",)), res)
    assert item.status == FAILS
    assert item.evidence == ("check gap(lid.lip, case.wall) (box) fails: 0.1mm, expected >= 0.2mm",)


def test_a_missing_check_needs_judgement_even_when_the_form_decides():
    item = judge(ReviewForm("walls", absent=("thin-wall",), checks=("min_wall",), decides=True))
    assert item.status == JUDGE
    assert item.evidence == ("no thin-wall", "no check named min_wall: add one, or give other evidence")


# --- clean ------------------------------------------------------------------------------------------


def test_clean_holds_on_an_ok_build_with_every_check_passing():
    item = judge(ReviewForm("checks-pass", clean=True, decides=True), result(checks=[chk("a"), chk("b")]))
    assert (item.status, item.evidence) == (HOLDS, ("the build is ok; 2 of 2 checks pass; no unallowed warning",))


def test_clean_holds_with_an_allowed_warning_and_an_info():
    res = result([diag("potential-overhang", allowed="a bridge"), diag("unused-port", level="info")],
                 [chk("a")])
    assert judge(ReviewForm("checks-pass", clean=True, decides=True), res).status == HOLDS


def test_clean_fails_on_a_failed_check_and_on_an_unallowed_warning():
    res = result([diag("port-obstructed", path="bracket.shelf")], [chk("a"), chk("b", "fail", path="lid")])
    item = judge(ReviewForm("checks-pass", clean=True, decides=True), res)
    assert item.status == FAILS
    assert item.evidence == ("warning port-obstructed on bracket.shelf", "check b (lid) fails")


# --- measure ----------------------------------------------------------------------------------------


def q(value: float, unit: str) -> dict:
    return {"value": value, "unit": unit}


FORM = ReviewForm("heavy-enough", measure="mass({root})", at_least="1g", at_most="1000g", decides=True)


def test_a_measure_within_its_bounds_holds():
    item = judge(FORM, measured={"mass(box)": {"expr": "mass(box)", "value": q(12.5, "g")}})
    assert (item.status, item.evidence) == (HOLDS, ("mass(box) = 12.5g (at least 1g, at most 1000g)",))


def test_a_measure_out_of_its_bounds_fails():
    item = judge(FORM, measured={"mass(box)": {"expr": "mass(box)", "value": q(1200, "g")}})
    assert (item.status, item.evidence) == (FAILS, ("mass(box) = 1200g (at least 1g, at most 1000g)",))
    one = ReviewForm("walls", measure="distance({root}.a, {root}.b)", at_least="2mm")
    item = judge(one, measured={"distance(box.a, box.b)": {"expr": "x", "value": q(1.5, "mm")}})
    assert (item.status, item.evidence) == (FAILS, ("distance(box.a, box.b) = 1.5mm (at least 2mm)",))


def test_a_measure_error_or_another_unit_needs_judgement():
    error = {"expr": "mass(box)", "error": {"code": "not-measurable", "message": "the build failed"}}
    item = judge(FORM, measured={"mass(box)": error})
    assert (item.status, item.evidence) == (JUDGE, ("mass(box) = the build failed",))
    item = judge(FORM, measured={"mass(box)": {"expr": "mass(box)", "value": q(3, "mm")}})
    assert (item.status, item.evidence) == (JUDGE, ("mass(box) = unit differs from the bound's",))
    item = judge(FORM, measured={})
    assert item.status == JUDGE and item.evidence[0].startswith("mass(box) = ")


def test_measure_requests_put_the_root_in_once_each():
    a = skill("a", {"x": FORM, "y": ReviewForm("y", measure="volume({root})"), "z": None})
    b = skill("b", {"w": FORM})
    assert measure_requests([a, b], node("box")) == ["mass(box)", "volume(box)"]
    assert measure_requests([a, b], None) == []


# --- decides, no form, errors, order -----------------------------------------------------------------


def test_a_form_that_does_not_decide_needs_judgement_with_its_evidence_and_look():
    item = judge(ReviewForm("reach", absent=("opening-too-small",), look="the plug at its seat"))
    assert (item.status, item.evidence, item.look) == (JUDGE, ("no opening-too-small",), ("the plug at its seat",))


def test_an_item_with_no_form_needs_judgement_and_says_how():
    (item,) = review(result(), [skill("s", {"intake": None})], {})
    assert item == ItemReview("s/intake", "s", "intake", "The intake item.", JUDGE, (), (NO_FORM,))
    assert NO_FORM.startswith("no machine form: answer it from the model:")
    assert "aicad render FILE --views iso,front" in NO_FORM and "aicad measure" in NO_FORM


def test_a_build_with_an_error_needs_judgement_except_an_absent_code_that_is_there():
    res = result([diag("invalid-solid", level="error"), diag("thin-wall")], tree=node("box"))
    s = skill("s", {"walls": ReviewForm("walls", absent=("thin-wall",), decides=True),
                    "checks-pass": ReviewForm("checks-pass", clean=True, decides=True),
                    "intake": None})
    walls, clean, intake = review(res, [s], {})
    assert (walls.status, walls.evidence) == (FAILS, ("thin-wall on box: found",))
    assert (clean.status, clean.evidence) == (JUDGE, ("the build has errors: review it once it builds",))
    assert (intake.status, intake.evidence, intake.look) == (
        JUDGE, ("the build has errors: review it once it builds",), (NO_FORM,))
    allowed = result([diag("invalid-solid", level="error", allowed="x")])
    assert review(allowed, [s], {})[1].status == HOLDS  # an allowed error is no error


def test_items_follow_the_listed_skills_and_each_skills_items_in_order():
    a = skill("a", {"one": None, "two": ReviewForm("two", clean=True, decides=True)})
    b = skill("b", {"three": None})
    assert [i.id for i in review(result(), [b, a], {})] == ["b/three", "a/one", "a/two"]


def test_counts_and_to_dict():
    a = skill("a", {"one": None, "two": ReviewForm("two", clean=True, decides=True),
                    "three": ReviewForm("three", absent=("thin-wall",), decides=True)})
    items = review(result([diag("thin-wall")]), [a], {})
    assert counts(items) == {"holds": 0, "fails": 2, "needs-judgement": 1}
    assert counts([]) == {"holds": 0, "fails": 0, "needs-judgement": 0}
    assert items[2].to_dict() == {"id": "a/three", "skill": "a", "item": "three", "text": "The three item.",
                                  "status": "fails", "evidence": ["thin-wall on box: found"], "look": []}


# --- webs and unloaded (Decision 35) ------------------------------------------------------------------


def web(t: float, a: str = "case.holes[0].wall", b: str = "case.holes[1].wall", at=(0.0, 0.0, 1.2),
        part: str = "case") -> dict:
    return {"part": part, "thickness": t, "faces": [a, b], "at": list(at)}


WEBS = ReviewForm("walls", webs="2mm", decides=True, look="measure each hole's wall")


def test_webs_request_is_twice_the_largest_bound_or_none():
    assert webs_request([skill("a", {"walls": WEBS}), skill("b", {"x": ReviewForm("x", webs="1.5mm")})]) == 4.0
    assert webs_request([skill("a", {"walls": None})]) is None


def test_a_web_under_min_wall_fails():
    webs = {"limit": 4.0, "min_wall": 1.2, "found": [web(0.8)]}
    item = judge(WEBS, webs=webs)
    assert item.status == FAILS
    assert item.evidence == ("web 0.8mm between case.holes[0].wall and case.holes[1].wall at (0, 0, 1.2): "
                             "under min_wall 1.2mm",)


def test_a_web_under_the_bound_but_at_least_min_wall_needs_judgement():
    webs = {"limit": 4.0, "min_wall": 1.2, "found": [web(1.4), web(2.0, at=(5, 5, 5)), web(3.1)]}
    item = judge(WEBS, webs=webs)
    assert item.status == JUDGE
    assert item.evidence == ("web 1.4mm between case.holes[0].wall and case.holes[1].wall at (0, 0, 1.2): "
                             "under 2mm: a screw, insert or clamp load through it needs 2mm",)
    assert item.look == ("measure each hole's wall",)


def test_no_web_under_the_bound_is_evidence_of_the_thinnest():
    item = judge(WEBS, webs={"limit": 4.0, "min_wall": 1.2, "found": [web(2.0), web(2.4)]})
    assert (item.status, item.evidence) == (HOLDS, (
        "thinnest web 2mm (between case.holes[0].wall and case.holes[1].wall at (0, 0, 1.2))",))
    item = judge(WEBS, webs={"limit": 4.0, "min_wall": 1.2, "found": []})
    assert (item.status, item.evidence) == (HOLDS, ("no web under 4mm",))


def test_webs_not_measured_need_judgement():
    item = judge(WEBS, webs=None)
    assert item.status == JUDGE and item.evidence == ("webs not measured: the build has no geometry",)


def test_webs_that_could_not_be_measured_need_judgement():
    item = judge(WEBS, webs={"error": "BRepExtrema failed"})
    assert item.status == JUDGE
    assert item.evidence == ("webs could not be measured: BRepExtrema failed",)


def test_one_web_per_face_pair_at_its_thinnest():
    found = [web(1.5, at=(0, 0, 2)), web(1.4, at=(0, 0, 1)),
             web(1.45, a="case.holes[1].wall", b="case.holes[0].wall", at=(0, 0, 3)),  # the same pair
             web(1.6, a="case.boss.side", b="case.insert.wall", at=(9, 9, 9))]
    item = judge(WEBS, webs={"limit": 4.0, "min_wall": 1.2, "found": found})
    assert item.evidence == (
        "web 1.4mm between case.holes[0].wall and case.holes[1].wall at (0, 0, 1): under 2mm: "
        "a screw, insert or clamp load through it needs 2mm",
        "web 1.6mm between case.boss.side and case.insert.wall at (9, 9, 9): under 2mm: "
        "a screw, insert or clamp load through it needs 2mm")


def test_a_face_that_shares_its_name_carries_its_number():
    found = [{**web(1.4, a="case.holes.wall", b="case.holes.wall"), "numbers": [10, 11]},
             {**web(1.5, a="case.boss.side", b="case.holes.wall", at=(5, 0, 1)), "numbers": [None, 11]}]
    item = judge(WEBS, webs={"limit": 4.0, "min_wall": 1.2, "found": found})
    assert [e.split(" at ")[0] for e in item.evidence] == [
        "web 1.4mm between case.holes.wall (#10) and case.holes.wall (#11)",
        "web 1.5mm between case.boss.side and case.holes.wall (#11)"]


def test_a_failing_web_lists_the_webs_under_the_bound_after_it():
    found = [web(1.75, a="case.boss.side", b="case.insert.wall", at=(5, 0, 2)),
             web(0.8, a="case.cbore.wall", b="case.floor")]
    item = judge(WEBS, webs={"limit": 4.0, "min_wall": 1.2, "found": found})
    assert item.status == FAILS
    assert item.evidence == (
        "web 0.8mm between case.cbore.wall and case.floor at (0, 0, 1.2): under min_wall 1.2mm",
        "web 1.75mm between case.boss.side and case.insert.wall at (5, 0, 2): under 2mm: "
        "a screw, insert or clamp load through it needs 2mm")


def test_a_webs_list_stops_at_ten_thinnest_first():
    def many(n: int, failing: int = 0) -> list[dict]:
        return [web((0.5 if i < failing else 1.3) + i / 100, a=f"case.a{i}.wall", b=f"case.b{i}.wall")
                for i in reversed(range(n))]

    item = judge(WEBS, webs={"limit": 4.0, "min_wall": 1.2, "found": many(13)})
    assert item.status == JUDGE and len(item.evidence) == 11
    assert [e.split(" between")[0] for e in item.evidence[:10]] == [f"web {1.3 + i / 100:g}mm" for i in range(10)]
    assert item.evidence[10] == "and 3 more webs under 2mm"
    item = judge(WEBS, webs={"limit": 4.0, "min_wall": 1.2, "found": many(11)})
    assert item.evidence[10] == "and 1 more web under 2mm"
    item = judge(WEBS, webs={"limit": 4.0, "min_wall": 1.2, "found": many(13, failing=3)})
    assert item.status == FAILS and len(item.evidence) == 11
    assert [e.endswith("under min_wall 1.2mm") for e in item.evidence[:10]] == [True] * 3 + [False] * 7
    assert item.evidence[10] == "and 3 more webs under 2mm"
    assert judge(WEBS, webs={"limit": 4.0, "min_wall": 1.2, "found": many(10)}).evidence[-1].startswith("web ")


# --- a malformed bound (a leniently loaded skill) ----------------------------------------------------


def test_the_bound_parser_is_the_skills_own():
    import aicad.review

    assert parse_bound("2mm") == (2.0, "mm") and parse_bound("45.5deg") == (45.5, "deg")
    assert parse_bound("2") is None and parse_bound("2 mm") is None and parse_bound("mm") is None
    assert not hasattr(aicad.review, "_BOUND")  # one parser, in aicad.skills


def test_a_malformed_measure_bound_needs_judgement():
    form = ReviewForm("heavy-enough", measure="mass({root})", at_least="2", decides=True)
    item = judge(form, measured={"mass(box)": {"expr": "mass(box)", "value": q(12.5, "g")}})
    assert (item.status, item.evidence) == (JUDGE, ("bound not a number and a unit: 2",))


def test_a_malformed_webs_bound_needs_judgement_and_is_not_searched():
    bad = ReviewForm("walls", webs="2 mm", decides=True)
    assert webs_request([skill("a", {"walls": bad})]) is None
    assert webs_request([skill("a", {"walls": bad}), skill("b", {"walls": WEBS})]) == 4.0
    item = judge(bad, webs={"limit": 4.0, "min_wall": 1.2, "found": [web(0.8)]})
    assert (item.status, item.evidence) == (JUDGE, ("bound not a number and a unit: 2 mm",))
    assert judge(bad, webs=None).evidence == ("bound not a number and a unit: 2 mm",)


def port(path: str, load=None) -> dict:
    return {"name": path.rsplit(".", 1)[1], "path": path, "kind": "face", "load": load}


TREE = node("rack", "assembly", children=[
    node("rack.post", ports=[port("rack.post.seat", [0, 0, -1])]),
    node("rack.arm", ports=[port("rack.arm.end")]),
    node("rack.plug", "tool"),
    node("rack.frame", "assembly", children=[node("rack.frame.rail")]),
])


def test_unloaded_lists_every_placed_part_with_no_loaded_port():
    item = judge(ReviewForm("loads", unloaded=True, decides=True), result(tree=TREE))
    assert item.status == JUDGE
    assert item.evidence == ("rack.arm: no port states a load (it carries or is carried?)",
                             "rack.frame.rail: no port states a load (it carries or is carried?)")


def test_unloaded_holds_when_every_placed_part_states_a_load():
    one = node("box", ports=[port("box.top")])  # the root alone: nothing placed
    item = judge(ReviewForm("loads", unloaded=True, decides=True), result(tree=one))
    assert (item.status, item.evidence) == (HOLDS, ("every placed part states a load on a port",))


# --- the text ---------------------------------------------------------------------------------------


def test_review_text():
    a = skill("designing-an-object", {"checks-pass": ReviewForm("checks-pass", clean=True, decides=True),
                                      "intake": None})
    b = skill("fitting-parts", {"reach": ReviewForm("reach", absent=("opening-too-small",), decides=True),
                                "sliding-fit": ReviewForm("sliding-fit", checks=("gap",), look="the clearance")})
    res = result([diag("opening-too-small", path="box.plug", message="it cannot reach its seat")],
                 [chk("gap(lid.lip, case.wall)")])
    items = review(res, [a, b], {})
    out = {"schema": 1, "items": [i.to_dict() for i in items], "counts": counts(items), "skipped": []}
    assert review_text(out) == [
        "review: 0 hold, 2 fail, 2 need judgement (4 items from 2 skills)",
        "designing-an-object:",
        "  fails  checks-pass: warning opening-too-small on box.plug",
        f"  needs-judgement  intake: {NO_FORM}",
        "fitting-parts:",
        "  fails  reach: opening-too-small on box.plug: it cannot reach its seat",
        "  needs-judgement  sliding-fit: check gap(lid.lip, case.wall) (box) passes",
        "    look: the clearance",
    ]


def test_review_text_counts_in_the_singular_and_names_skipped_skills():
    out = {"schema": 1, "counts": {"holds": 1, "fails": 1, "needs-judgement": 1}, "skipped": ["broken"],
           "items": [{"id": "a/x", "skill": "a", "item": "x", "text": "X.", "status": s, "evidence": ["e"],
                      "look": []} for s in (HOLDS, FAILS, JUDGE)]}
    lines = review_text(out)
    assert lines[0] == "review: 1 holds, 1 fails, 1 needs judgement (3 items from 1 skill)"
    assert lines[-1] == "skipped: broken (did not load: aicad skill NAME says why)"
    empty = {"schema": 1, "items": [], "counts": counts([]), "skipped": []}
    assert review_text(empty) == ["review: 0 hold, 0 fail, 0 need judgement (0 items from 0 skills)"]
