"""Review's machine forms (1e Task 8, Decision 25): `[review.<id>]` tables in
a skill's `aicad.toml`, parsed into `ReviewForm`s (`Skill.review`); the
readers ignore what they do not know and the strict check refuses it.
Fixture skills come through `AICAD_SKILL_DIRS`, as `tests/test_skills_lib.py`
does."""
import os
from pathlib import Path

import pytest

from aicad import skills
from aicad.skills import REVIEW_KEYS, ReviewForm, SkillError

FIXTURE = (Path(__file__).parent / "fixtures" / "review_skills").resolve()

GOOD_MD = """---
name: good
description: Use when testing review forms.
---

# Good

## Check

- [ ] reach: Every plug reaches its seat.
- [ ] walls: Every wall is thick enough.
"""

MATCH = "[match]\nalways = true\n"


@pytest.fixture(autouse=True)
def fixture_skills(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [FIXTURE])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv("AICAD_SKILL_DIRS", str(FIXTURE))
    monkeypatch.setenv("AICAD_SKILL_DIRS_ONLY", "1")


def _skill(directory: Path, toml: str, name: str = "good") -> Path:
    folder = directory / name
    (folder / "resources").mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(GOOD_MD.replace("name: good", f"name: {name}"))
    (folder / "aicad.toml").write_text(MATCH + toml)
    (folder / "resources" / "notes.md").write_text("# Notes\n")
    return folder


def _use(monkeypatch, *directories: Path) -> None:
    monkeypatch.setenv("AICAD_SKILL_DIRS", os.pathsep.join([str(FIXTURE), *map(str, directories)]))


def test_the_fixture_forms_parse_into_review_forms():
    reviewed = skills.check_skills()["reviewed"]
    assert reviewed.review == (
        ReviewForm("walls", absent=("thin-wall",), checks=("min_wall",), decides=True),
        ReviewForm("reach", absent=("opening-too-small",), decides=True,
                   look="the plug's tip at its seat: aicad render FILE --section xz"),
        ReviewForm("heavy-enough", measure="mass({root})", at_least="1g", at_most="1000g", decides=True),
    )
    assert reviewed.extra == ()
    assert [c.id for c in reviewed.checks] == ["walls", "reach", "heavy-enough", "free"]  # free: no form


def test_a_form_is_frozen_and_its_keys_are_listed():
    form = ReviewForm("reach")
    assert (form.absent, form.checks, form.clean, form.measure, form.at_least, form.at_most, form.decides,
            form.look, form.webs, form.unloaded) == ((), (), False, None, None, None, False, None, None, False)
    with pytest.raises(AttributeError):
        form.item = "x"
    assert REVIEW_KEYS == ("absent", "checks", "clean", "measure", "at_least", "at_most", "decides", "look",
                           "webs", "unloaded")


def test_a_skill_without_review_tables_has_no_forms(tmp_path, monkeypatch):
    _skill(tmp_path, "")
    _use(monkeypatch, tmp_path)
    assert skills.skill("good").review == ()


def test_forms_follow_the_check_items_order(tmp_path, monkeypatch):
    _skill(tmp_path, '[review.walls]\nabsent = ["thin-wall"]\n\n[review.reach]\nabsent = ["opening-too-small"]\n')
    _use(monkeypatch, tmp_path)
    assert [f.item for f in skills.check_skills()["good"].review] == ["reach", "walls"]


UNKNOWN = {
    "an unknown key": ('[review.reach]\nabsent = ["opening-too-small"]\ncolour = "red"\n',
                       "colour in [review.reach]"),
    "a table for an unknown id": ('[review.nope]\nabsent = ["thin-wall"]\n', "[review.nope]: not a Check item"),
}


@pytest.mark.parametrize("which", UNKNOWN)
def test_readers_ignore_unknown_review_entries_and_the_strict_check_refuses_them(tmp_path, monkeypatch, which):
    toml, words = UNKNOWN[which]
    folder = _skill(tmp_path, toml)
    _use(monkeypatch, tmp_path)
    good = skills.skill("good")
    assert words in good.extra
    assert [f.item for f in good.review] == (["reach"] if which == "an unknown key" else [])
    _, problems = skills.pointers(None, [])
    assert problems == []
    with pytest.raises(SkillError) as caught:
        skills.check_skills()
    assert str(folder) in str(caught.value) and "aicad.toml" in str(caught.value) and words in str(caught.value)
    with pytest.raises(SkillError) as caught:
        skills.read_skill(folder)
    assert words in str(caught.value)


REFUSED = {
    "an unknown code": ('[review.reach]\nabsent = ["opening-too-smal"]\n', "opening-too-smal"),
    "a bound without a unit": ('[review.walls]\nmeasure = "mass({root})"\nat_least = "2"\n', "at_least"),
    "a bound in an unknown unit": ('[review.walls]\nmeasure = "mass({root})"\nat_most = "2kg"\n', "at_most"),
    "a bound without measure": ('[review.walls]\nat_least = "2mm"\n', "without a measure"),
    "a look-only table that decides": ('[review.walls]\nlook = "the walls"\ndecides = true\n', "no condition"),
    "a placeholder other than root": ('[review.walls]\nmeasure = "mass({part})"\nat_least = "1g"\n', "{part}"),
    "a malformed webs bound": ('[review.walls]\nwebs = "2 mm"\n', "webs"),
}


@pytest.mark.parametrize("which", REFUSED)
def test_the_strict_check_refuses_a_form_that_cannot_hold(tmp_path, monkeypatch, which):
    toml, words = REFUSED[which]
    folder = _skill(tmp_path, toml)
    _use(monkeypatch, tmp_path)
    assert "good" in skills.load_skills()  # the readers still load it
    with pytest.raises(SkillError) as caught:
        skills.check_skills()
    assert str(folder) in str(caught.value) and words in str(caught.value), str(caught.value)
    with pytest.raises(SkillError):
        skills.read_skill(folder)


WRONG_TYPE = {
    "absent not a list": ('[review.reach]\nabsent = "thin-wall"\n', "absent"),
    "decides not a bool": ('[review.reach]\nabsent = ["thin-wall"]\ndecides = 1\n', "decides"),
    "measure not a string": ('[review.reach]\nmeasure = 3\n', "measure"),
    "unloaded not a bool": ('[review.reach]\nunloaded = "yes"\n', "unloaded"),
    "a form not a table": ('[review]\nreach = 1\n', "[review.reach]"),
    "review not a table": ('review = 1\n', "[review"),
}


@pytest.mark.parametrize("which", WRONG_TYPE)
def test_a_value_of_the_wrong_type_is_a_fault(tmp_path, monkeypatch, which):
    toml, words = WRONG_TYPE[which]
    folder = _skill(tmp_path, toml)
    if which == "review not a table":  # a top-level key, so before [match]
        (folder / "aicad.toml").write_text(toml + MATCH)
    _use(monkeypatch, tmp_path)
    assert "good" not in skills.load_skills()  # the skill does not load, as a bad [match] value
    with pytest.raises(SkillError) as caught:
        skills.skill("good")
    assert str(folder) in str(caught.value) and words in str(caught.value), str(caught.value)
    with pytest.raises(SkillError):
        skills.check_skills()


def test_webs_and_unloaded_are_conditions(tmp_path, monkeypatch):
    _skill(tmp_path, '[review.walls]\nwebs = "2mm"\ndecides = true\n\n[review.reach]\nunloaded = true\n'
                     'decides = true\n')
    _use(monkeypatch, tmp_path)
    good = skills.check_skills()["good"]
    assert good.review == (ReviewForm("reach", unloaded=True, decides=True),
                           ReviewForm("walls", webs="2mm", decides=True))


def test_a_look_only_form_that_does_not_decide_passes(tmp_path, monkeypatch):
    _skill(tmp_path, '[review.walls]\nlook = "measure each hole\'s wall"\n')
    _use(monkeypatch, tmp_path)
    assert skills.check_skills()["good"].review == (ReviewForm("walls", look="measure each hole's wall"),)


def test_every_package_skill_passes_the_strict_check_with_forms_on_its_own_items(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.delenv("AICAD_SKILL_DIRS")
    monkeypatch.delenv("AICAD_SKILL_DIRS_ONLY")
    loaded = skills.check_skills()
    assert sum(len(s.review) for s in loaded.values()) >= 16
    for s in loaded.values():
        ids = [c.id for c in s.checks]
        assert all(f.item in ids for f in s.review), s.name
        assert [f.item for f in s.review] == [i for i in ids if i in {f.item for f in s.review}], s.name


# the forms the plan's table and Decision 35 give the package's items (1e Task 8)
PACKAGE_FORMS = {
    "designing-an-object/checks-pass": dict(clean=True, decides=True),
    "designing-an-object/loads": dict(absent=("load-unsupported", "load-unstated"), unloaded=True),
    "fitting-parts/reach": dict(absent=("opening-too-small",), decides=True),
    "fitting-parts/sliding-fit": dict(checks=("gap", "no_interference")),
    "housing-electronics/connector-flush": dict(absent=("opening-too-small",), checks=("gap",)),
    "housing-electronics/board-clearance": dict(checks=("no_interference",)),
    "housing-electronics/walls": dict(absent=("thin-wall",), checks=("min_wall",), webs="2mm"),
    "making-joints/depth-limit": dict(absent=("bad-joinery",), decides=True),
    "mounting-and-bracing/load-stated": dict(absent=("load-unsupported",), unloaded=True),
    "mounting-and-bracing/arm-under-shelf": dict(absent=("port-obstructed", "load-on-brace")),
    "mounting-and-bracing/print-orientation": dict(absent=("load-across-layers",)),
    "designing-for-fdm/layers": dict(absent=("load-across-layers",)),
    "designing-for-fdm/overhangs": dict(absent=("potential-overhang",)),
    "designing-for-fdm/walls": dict(absent=("thin-wall",), checks=("min_wall",), webs="2mm"),
    "machining-parts/walls": dict(absent=("thin-wall",), checks=("min_wall",), webs="2mm"),
    "working-to-a-standard/thin-feature": dict(absent=("thin-wall",)),
    # look only (Decision 35)
    "designing-for-fdm/corners": dict(),
    "fitting-parts/from-mating-part": dict(),
    "designing-for-fdm/standard": dict(),
    "designing-an-object/explained": dict(),
}


def test_the_package_forms_are_the_plans(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.delenv("AICAD_SKILL_DIRS")
    monkeypatch.delenv("AICAD_SKILL_DIRS_ONLY")
    found = {f"{s.name}/{f.item}": f for s in skills.check_skills().values() for f in s.review}
    assert set(found) == set(PACKAGE_FORMS)
    for full_id, want in PACKAGE_FORMS.items():
        form = found[full_id]
        assert ReviewForm(form.item, look=form.look, **want) == form, full_id
    for full_id in ("designing-for-fdm/walls", "housing-electronics/walls", "machining-parts/walls"):
        assert found[full_id].look.startswith("measure each hole's, insert's and boss's wall"), full_id
    assert "min_wall's expected value is 2mm or more" in found["housing-electronics/walls"].look
    assert "inspect shows each port's load" in found["designing-an-object/loads"].look
    assert "list every piece that carries or is carried" in found["designing-an-object/loads"].look
    assert found["designing-for-fdm/corners"].look.startswith("the root of every standoff or boss")
    assert found["fitting-parts/from-mating-part"].look.startswith("every hole, opening, recess")
    assert found["fitting-parts/sliding-fit"].look.startswith("a board lowered into a case is a sliding fit")
    assert found["designing-for-fdm/standard"].look.startswith("a fan's frame and hole square")
    assert found["designing-an-object/explained"].look.startswith("every screw: its length")
