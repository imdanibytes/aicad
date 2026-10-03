"""The skills library `aicad.skills` (M2d Task 4): a skill folder's
`SKILL.md` (front matter, body, the `## Check` list) and `aicad.toml`, the
loader and its directories, the index, a skill's text, its resources and
its example. Mirrors `tests/test_guides_lib.py`."""
import os
import sys
from pathlib import Path

import pytest

from aicad import skills
from aicad.errors import AicadError
from aicad.skills import CheckItem, Match, Skill, SkillError, UnknownSkillError

FIXTURE = (Path(__file__).parent / "fixtures" / "skills").resolve()
NAMES = ["alpha", "always", "beta", "gamma"]


@pytest.fixture(autouse=True)
def fixture_skills(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [FIXTURE])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv("AICAD_SKILL_DIRS", str(FIXTURE))
    monkeypatch.setenv("AICAD_SKILL_DIRS_ONLY", "1")


GOOD_MD = """---
name: good
description: Use when testing a good skill.
---

# Good

Body. See [the notes](resources/notes.md).

## Check

- [ ] first: The first item.
- [ ] second-item: The second item, with a colon: here.

## After

More text.
"""

GOOD_TOML = """[match]
processes = ["fdm"]
"""


def _skill(directory: Path, name: str = "good", md: str = GOOD_MD, toml: str | None = GOOD_TOML,
           resources: dict | None = None) -> Path:
    folder = directory / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(md)
    if toml is not None:
        (folder / "aicad.toml").write_text(toml)
    (folder / "resources").mkdir(exist_ok=True)
    for file, text in (resources if resources is not None else {"notes.md": "# Notes\n"}).items():
        (folder / "resources" / file).write_text(text)
    return folder


def _use(monkeypatch, *directories: Path) -> None:
    """The fixtures and `directories`, nothing installed."""
    monkeypatch.setenv("AICAD_SKILL_DIRS", os.pathsep.join([str(FIXTURE), *map(str, directories)]))


# --- loading ----------------------------------------------------------------------------------------


def test_load_skills_reads_every_fixture_in_name_order():
    loaded = skills.load_skills()
    assert list(loaded) == NAMES
    alpha = loaded["alpha"]
    assert alpha == Skill(name="alpha", description="Use when a test part is printed (process fdm).",
                          body=alpha.body, checks=alpha.checks, match=alpha.match, path=FIXTURE / "alpha")
    assert alpha.body.startswith("\n# Alpha\n") and "## Check" in alpha.body
    assert alpha.checks == (CheckItem("wall", "Every printed wall is at least 1.2mm thick.", "alpha"),
                            CheckItem("bed-face", "The largest flat face lies on the bed.", "alpha"))
    assert [c.full_id for c in alpha.checks] == ["alpha/wall", "alpha/bed-face"]
    assert alpha.match == Match(always=False, processes=("fdm",), materials=(), kits=(), hardware=(), tools=False,
                                loads=False, lints=())
    assert alpha.uri == "aicad://skills/alpha"
    assert alpha.resources == ("notes.md",)
    beta = loaded["beta"]
    assert beta.description == "Use when a test part is pine or oak, or uses the wood kit."  # the quotes dropped
    assert beta.match.materials == ("pine", "oak") and beta.match.kits == ("wood",)
    assert loaded["gamma"].match.lints == ("port-obstructed",) and loaded["gamma"].match.loads is True
    assert loaded["always"].match.always is True


def test_the_check_items_of_a_parsed_skill(tmp_path, monkeypatch):
    _skill(tmp_path)
    _use(monkeypatch, tmp_path)
    good = skills.skill("good")
    assert [(c.id, c.text, c.full_id) for c in good.checks] == [
        ("first", "The first item.", "good/first"),
        ("second-item", "The second item, with a colon: here.", "good/second-item")]


def test_a_skill_is_frozen():
    with pytest.raises(AttributeError):
        skills.skill("alpha").name = "x"


def test_skill_error_is_a_bad_request():
    assert issubclass(SkillError, AicadError) and SkillError.code == "bad-request"
    assert issubclass(UnknownSkillError, SkillError)


def test_the_license_key_is_allowed(tmp_path, monkeypatch):
    _use(monkeypatch)
    assert skills.check_skills()["beta"].name == "beta"  # beta's front matter has a license


MALFORMED = {
    "no front matter": ("md", GOOD_MD.replace("---\n", "", 1)),
    "unclosed front matter": ("md", GOOD_MD.replace("---\n\n# Good", "\n# Good")),
    "no name": ("md", GOOD_MD.replace("name: good\n", "")),
    "name not the folder": ("md", GOOD_MD.replace("name: good", "name: other")),
    "description not Use when": ("md", GOOD_MD.replace("Use when testing", "For testing")),
    "description too long": ("md", GOOD_MD.replace("Use when testing a good skill.", "Use when " + "x" * 1016)),
    "description on two lines": ("md", GOOD_MD.replace("Use when testing a good skill.",
                                                       "Use when testing\n  a good skill.")),
    "no check section": ("md", GOOD_MD.replace("## Check", "## Checks")),
    "two check sections": ("md", GOOD_MD + "\n## Check\n\n- [ ] third: Three.\n"),
    "an empty check section": ("md", GOOD_MD.replace("- [ ] first: The first item.\n- [ ] second-item: The second "
                                                     "item, with a colon: here.\n", "")),
    "a bad item line": ("md", GOOD_MD.replace("- [ ] first:", "- [x] first:")),
    "an item id not kebab-case": ("md", GOOD_MD.replace("- [ ] first:", "- [ ] First_one:")),
    "prose in the check section": ("md", GOOD_MD.replace("- [ ] first:", "Answer each.\n- [ ] first:")),
    "a duplicate id": ("md", GOOD_MD.replace("second-item:", "first:")),
    "13 items": ("md", GOOD_MD.replace("- [ ] first: The first item.\n",
                                       "".join(f"- [ ] item-{i}: Item {i}.\n" for i in range(12)))),
    "a wrong match type": ("toml", "[match]\nprocesses = \"fdm\"\n"),
    "a wrong bool type": ("toml", "[match]\nalways = 1\n"),
    "no match table": ("toml", "processes = [\"fdm\"]\n"),
    "bad toml": ("toml", "[match\n"),
    "no aicad.toml": ("toml", None),
    "an empty string in a list": ("toml", "[match]\nmaterials = [\"\"]\n"),
}


@pytest.mark.parametrize("fault", MALFORMED)
def test_a_malformed_skill_is_skipped_by_readers_and_refused_by_the_strict_check(tmp_path, monkeypatch, fault):
    which, text = MALFORMED[fault]
    folder = _skill(tmp_path, md=text if which == "md" else GOOD_MD, toml=text if which == "toml" else GOOD_TOML)
    _use(monkeypatch, tmp_path)
    assert list(skills.load_skills()) == NAMES  # skipped
    _, problems = skills.pointers(None, [])
    assert len(problems) == 1 and str(folder) in str(problems[0]) and problems[0].code == "bad-request"
    with pytest.raises(SkillError) as caught:
        skills.load_skills(strict=True)
    assert str(folder) in str(caught.value)
    with pytest.raises(SkillError) as caught:
        skills.check_skills()
    assert str(folder) in str(caught.value)
    with pytest.raises(SkillError) as caught:  # the reader names the fault, not "unknown"
        skills.skill("good")
    assert not isinstance(caught.value, UnknownSkillError)


def test_the_faults_are_named(tmp_path):
    cases = {
        "no front matter": "a SKILL.md starts with front matter",
        "name not the folder": "name 'other' is not the folder's name 'good'",
        "description not Use when": "description must start 'Use when'",
        "description too long": "description is 1025 characters (at most 1024)",
        "description on two lines": "description must be one line",
        "no check section": "has no '## Check' section",
        "two check sections": "has two '## Check' sections",
        "an empty check section": "has 0 items (1 to 12)",
        "a bad item line": "'- [x] first: The first item.' is not a Check item",
        "a duplicate id": "two Check items 'first'",
        "13 items": "has 13 items (1 to 12)",
        "a wrong match type": "processes must be a list of non-empty strings",
        "a wrong bool type": "always must be true or false",
        "no match table": "a [match] table",
        "no aicad.toml": "has no aicad.toml",
    }
    for fault, words in cases.items():
        which, text = MALFORMED[fault]
        folder = _skill(tmp_path / fault.replace(" ", "_"), md=text if which == "md" else GOOD_MD,
                        toml=text if which == "toml" else GOOD_TOML)
        with pytest.raises(SkillError) as caught:
            skills.read_skill(folder)
        assert words in str(caught.value), (fault, str(caught.value))
        assert str(caught.value).startswith(str(folder)), (fault, str(caught.value))


UNKNOWN_TOML = {
    "a match key": (GOOD_TOML + "colours = [\"red\"]\n", "colours in [match]"),
    "another table": (GOOD_TOML + "[other]\nx = 1\n", "other"),
    "a top-level key": ("printers = [\"x\"]\n" + GOOD_TOML, "printers"),
}


@pytest.mark.parametrize("which", UNKNOWN_TOML)
def test_unknown_aicad_toml_entries_are_ignored_by_readers_and_refused_by_the_strict_check(
        tmp_path, monkeypatch, which):
    text, words = UNKNOWN_TOML[which]
    folder = _skill(tmp_path, toml=text)
    _use(monkeypatch, tmp_path)
    assert list(skills.load_skills()) == sorted(NAMES + ["good"])
    assert skills.skill("good").match.processes == ("fdm",)
    _, problems = skills.pointers(None, [])
    assert problems == []
    with pytest.raises(SkillError) as caught:
        skills.load_skills(strict=True)
    assert "unknown" in str(caught.value) and words in str(caught.value) and str(folder) in str(caught.value)
    with pytest.raises(SkillError) as caught:
        skills.check_skills()
    assert words in str(caught.value)
    with pytest.raises(SkillError) as caught:
        skills.read_skill(folder)
    assert words in str(caught.value) and "aicad.toml" in str(caught.value)


@pytest.mark.parametrize("line, words", [
    ('lints = ["port-obstruct"]', "[match] lints names port-obstruct, not a lint"),
    ('hardware = ["bolts"]', "[match] hardware names bolts, neither a hardware kind"),
])
def test_a_match_value_that_can_never_match_is_refused_by_the_strict_check(tmp_path, monkeypatch, line, words):
    # final review C8: a typo in [match] never matches, so only the strict check can catch it
    folder = _skill(tmp_path, toml=GOOD_TOML + line + "\n")
    _use(monkeypatch, tmp_path)
    assert "good" in skills.load_skills()
    with pytest.raises(SkillError) as caught:
        skills.check_skills()
    assert words in str(caught.value) and str(folder) in str(caught.value)
    with pytest.raises(SkillError, match=words.replace("[", r"\[").replace("]", r"\]")):
        skills.read_skill(folder)


def test_match_values_the_registry_and_catalog_know_pass_the_strict_check(tmp_path):
    toml = GOOD_TOML + 'lints = ["load-on-brace", "internal-void"]\nhardware = ["bolt", "connector", "M3", "USB_C"]\n'
    match = skills.read_skill(_skill(tmp_path, toml=toml)).match
    assert match.lints == ("load-on-brace", "internal-void") and match.hardware == ("bolt", "connector", "M3", "USB_C")


@pytest.mark.parametrize("file", ["SKILL.md", "aicad.toml"])
def test_a_skill_file_that_is_a_directory_is_not_a_file(tmp_path, file):
    folder = _skill(tmp_path)
    (folder / file).unlink()
    (folder / file).mkdir()
    with pytest.raises(SkillError) as caught:
        skills.read_skill(folder)
    assert f"{file} is not a file" in str(caught.value)


def test_an_example_file_that_is_not_text_is_skipped_with_a_note(tmp_path, monkeypatch):
    folder = _skill(tmp_path)
    (folder / "example" / "parts").mkdir(parents=True)
    (folder / "example" / "project.toml").write_text("name = \"x\"\n")
    (folder / "example" / "parts" / "blob.bin").write_bytes(b"\xff\xfe\x00\x80")
    _use(monkeypatch, tmp_path)
    text = skills.example_text("good")
    assert "# file: project.toml\nname = \"x\"" in text
    assert "# file: parts/blob.bin\n# skipped: is not UTF-8 text" in text


@pytest.mark.parametrize("name", ["Good", "-good", "good-", "good--x", "good_skill", "x" * 65])
def test_a_name_must_be_kebab_case_and_short(tmp_path, name):
    folder = _skill(tmp_path, name, GOOD_MD.replace("name: good", f"name: {name}"))
    with pytest.raises(SkillError, match="name"):
        skills.read_skill(folder)


def test_a_name_of_64_characters_is_fine(tmp_path):
    name = "a" * 64
    assert skills.read_skill(_skill(tmp_path, name, GOOD_MD.replace("name: good", f"name: {name}"))).name == name


def test_twelve_items_are_fine(tmp_path):
    text = GOOD_MD.replace("- [ ] first: The first item.\n",
                           "".join(f"- [ ] item-{i}: Item {i}.\n" for i in range(11)))
    assert len(skills.read_skill(_skill(tmp_path, md=text)).checks) == 12


def test_unknown_front_matter_keys_are_ignored_by_readers_and_refused_by_the_strict_check(tmp_path, monkeypatch):
    folder = _skill(tmp_path, md=GOOD_MD.replace("---\n\n", "author: someone\nmetadata:\n  a: 1\n---\n\n", 1))
    _use(monkeypatch, tmp_path)
    assert skills.skill("good").description == "Use when testing a good skill."
    assert "good" in skills.load_skills()
    assert skills.pointers(None, [])[1] == []
    with pytest.raises(SkillError) as caught:
        skills.load_skills(strict=True)
    assert str(folder) in str(caught.value) and "unknown key author, metadata" in str(caught.value)


def test_a_folder_without_skill_md_is_a_fault_but_private_folders_are_not_skills(tmp_path, monkeypatch):
    (tmp_path / "empty").mkdir()
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / ".hidden").mkdir()
    (tmp_path / "README.md").write_text("# Skills\n")
    _use(monkeypatch, tmp_path)
    assert list(skills.load_skills()) == NAMES
    problems = skills.pointers(None, [])[1]
    assert [str(p) for p in problems] == [f"{tmp_path / 'empty'}: has no SKILL.md"]


def test_a_duplicate_name_in_a_second_directory(tmp_path, monkeypatch):
    second = _skill(tmp_path, "alpha", GOOD_MD.replace("name: good", "name: alpha"))
    _use(monkeypatch, tmp_path)
    assert skills.skill("alpha").path == FIXTURE / "alpha"  # the first wins
    _, problems = skills.pointers(None, [])
    assert [str(p) for p in problems] == [f"{second}: two skills named 'alpha': {FIXTURE / 'alpha'} and {second}"]
    with pytest.raises(SkillError) as caught:
        skills.load_skills(strict=True)
    assert str(FIXTURE / "alpha") in str(caught.value) and str(second) in str(caught.value)


def test_a_byte_order_mark_is_fine(tmp_path):
    folder = _skill(tmp_path)
    (folder / "SKILL.md").write_bytes(b"\xef\xbb\xbf" + GOOD_MD.encode())
    assert skills.read_skill(folder).name == "good"


def test_a_skill_md_that_is_not_utf8_is_a_skill_error_naming_it(tmp_path):
    folder = _skill(tmp_path)
    (folder / "SKILL.md").write_bytes(GOOD_MD.replace("Body.", "Caf\xe9.").encode("latin-1"))
    with pytest.raises(SkillError) as caught:
        skills.read_skill(folder)
    assert str(caught.value).startswith(f"{folder / 'SKILL.md'}: is not UTF-8 text")


# --- directories ------------------------------------------------------------------------------------


def test_register_dir_adds_a_directory_once(tmp_path, monkeypatch):
    monkeypatch.delenv("AICAD_SKILL_DIRS_ONLY")
    monkeypatch.delenv("AICAD_SKILL_DIRS")
    _skill(tmp_path / "addon")
    skills.register_dir(tmp_path / "addon")
    skills.register_dir(tmp_path / "addon" / ".." / "addon")
    skills.register_dir(FIXTURE)  # already a skill directory
    assert skills.REGISTERED == [(tmp_path / "addon").resolve()]
    assert skills.skill_dirs() == [FIXTURE, (tmp_path / "addon").resolve()]
    assert list(skills.load_skills()) == ["alpha", "always", "beta", "gamma", "good"]


def test_register_dir_refuses_a_missing_directory(tmp_path):
    with pytest.raises(SkillError, match="not a directory of skills"):
        skills.register_dir(tmp_path / "nope")


def test_the_environment_entries(tmp_path, monkeypatch):
    missing = tmp_path / "missing"
    monkeypatch.setenv("AICAD_SKILL_DIRS", os.pathsep.join([str(FIXTURE), str(missing), ""]))
    assert skills.skill_dirs() == [FIXTURE]
    assert skills.env_notes() == [f"{missing}: AICAD_SKILL_DIRS names it, but it is not a directory (skipped)"]
    _, problems = skills.pointers(None, [])
    assert [str(p) for p in problems] == skills.env_notes()


def test_skill_dirs_only_replaces_the_directories(tmp_path, monkeypatch):
    _skill(tmp_path / "only")
    skills.register_dir(tmp_path / "only")
    monkeypatch.setenv("AICAD_SKILL_DIRS", str(tmp_path / "only"))
    assert skills.skill_dirs() == [(tmp_path / "only").resolve()]
    assert list(skills.load_skills()) == ["good"]


def test_the_package_directory_comes_first():
    assert skills.PACKAGE_DIR == Path(skills.__file__).resolve().parent
    assert skills.GROUP == "aicad.skills" and skills.URI == "aicad://skills"


def _addon(site: Path, dist: str, package: str, entries: dict[str, str]) -> None:
    """A fake installed distribution in `site` whose `aicad.skills` entry
    points are `entries`, and a package `package` whose `__init__` raises
    (so a test sees it was never imported), with `skills/good/`."""
    info = site / f"{dist}-0.1.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {dist}\nVersion: 0.1\n")
    (info / "entry_points.txt").write_text(
        "[aicad.skills]\n" + "".join(f"{name} = {value}\n" for name, value in entries.items()))
    (site / package).mkdir()
    (site / package / "__init__.py").write_text("raise RuntimeError('an add-on was imported')\n")
    _skill(site / package / "skills")


def test_entry_points_come_after_the_package_and_before_registered_and_the_environment(tmp_path, monkeypatch):
    monkeypatch.delenv("AICAD_SKILL_DIRS_ONLY")
    site = tmp_path / "site"
    _addon(site, "zeta_addon", "zeta_addon", {"zeta": "zeta_addon.skills"})
    monkeypatch.syspath_prepend(str(site))
    _skill(tmp_path / "registered", "other", GOOD_MD.replace("name: good", "name: other"))
    skills.register_dir(tmp_path / "registered")
    _skill(tmp_path / "env", "third", GOOD_MD.replace("name: good", "name: third"))
    monkeypatch.setenv("AICAD_SKILL_DIRS", str(tmp_path / "env"))
    assert skills.skill_dirs() == [FIXTURE, (site / "zeta_addon" / "skills").resolve(),
                                   (tmp_path / "registered").resolve(), (tmp_path / "env").resolve()]
    assert list(skills.load_skills(strict=True)) == ["alpha", "always", "beta", "gamma", "good", "other", "third"]
    assert "zeta_addon" not in sys.modules


def test_an_entry_point_that_names_no_package_is_refused_or_reported(tmp_path, monkeypatch):
    monkeypatch.delenv("AICAD_SKILL_DIRS_ONLY")
    monkeypatch.delenv("AICAD_SKILL_DIRS")
    site = tmp_path / "site"
    _addon(site, "bad_addon", "bad_addon", {"gone": "no_such_package.skills", "attr": "bad_addon:skills"})
    monkeypatch.syspath_prepend(str(site))
    with pytest.raises(SkillError) as caught:
        skills.skill_dirs()
    assert str(caught.value).startswith("entry point attr: the aicad.skills entry point names 'bad_addon:skills'")
    problems = []
    assert skills.skill_dirs(problems) == [FIXTURE]
    assert [p.path for p in problems] == ["entry point attr", "entry point gone"]
    assert list(skills.load_skills()) == NAMES  # the readers carry on
    with pytest.raises(SkillError):
        skills.load_skills(strict=True)


def test_parsed_skills_are_cached_until_a_file_changes(tmp_path, monkeypatch):
    folder = _skill(tmp_path)
    _use(monkeypatch, tmp_path)
    reads = []
    real = skills._read
    monkeypatch.setattr(skills, "_read", lambda p: reads.append(p.name) or real(p))
    skills._CACHE.clear()
    skills.load_skills()
    skills.load_skills()
    skills.matching(None, [])
    assert sorted(reads) == ["alpha", "always", "beta", "gamma", "good"]
    original = (folder / "aicad.toml").stat()
    (folder / "aicad.toml").write_text("[match]\nprocesses = [\"sla\"]\n")
    assert (folder / "aicad.toml").stat().st_size == original.st_size  # same size,
    os.utime(folder / "aicad.toml", ns=(original.st_atime_ns, original.st_mtime_ns))  # same mtime: only ctime differs
    assert skills.skill("good").match.processes == ("sla",)
    assert len(reads) == 10


def test_a_faulty_skill_is_not_cached_so_a_fix_is_seen(tmp_path, monkeypatch):
    folder = _skill(tmp_path, md=MALFORMED["a bad item line"][1])
    _use(monkeypatch, tmp_path)
    with pytest.raises(SkillError):
        skills.skill("good")
    (folder / "SKILL.md").write_text(GOOD_MD)
    assert skills.skill("good").name == "good"


# --- the index, a skill's text, resources, the example ----------------------------------------------------


INDEX = """aicad skills: aicad skill NAME prints one (MCP: aicad://skills/NAME)

alpha
  matches process fdm
  Use when a test part is printed (process fdm).
always
  matches every build
  Use when designing anything with aicad.
beta
  matches material pine, oak; kit wood
  Use when a test part is pine or oak, or uses the wood kit.
gamma
  matches a port with a load; lint port-obstructed
  Use when a port carries a load or a face port is obstructed."""


def test_index_text():
    assert skills.index_text() == INDEX


def test_the_index_describes_every_rule(tmp_path, monkeypatch):
    toml = ('[match]\nprocesses = ["none", "cnc"]\nmaterials = ["oak"]\nkits = ["wood"]\nhardware = ["connector"]\n'
            'tools = true\nloads = true\nlints = ["a", "b"]\n')
    _skill(tmp_path, toml=toml)
    _skill(tmp_path, "zed", GOOD_MD.replace("name: good", "name: zed"), toml="[match]\n")
    _use(monkeypatch, tmp_path)
    lines = skills.index_text().split("\n")
    assert lines[lines.index("good") + 1] == ("  matches process none, cnc with material oak; kit wood; hardware "
                                              "connector; a tool; a port with a load; lint a, b")
    assert lines[lines.index("zed") + 1] == "  matches nothing: read it by name"


def test_the_index_ends_with_a_skipped_line_per_problem(tmp_path, monkeypatch):
    _skill(tmp_path, md=MALFORMED["a bad item line"][1])
    _use(monkeypatch, tmp_path)
    lines = skills.index_text().split("\n")
    assert lines[-2] == ""
    assert lines[-1].startswith(f"skipped: {tmp_path / 'good'}: ")
    assert "\n".join(lines[:-2]) == INDEX


def test_no_skills_installed(tmp_path, monkeypatch):
    monkeypatch.setenv("AICAD_SKILL_DIRS", str(tmp_path))
    assert skills.index_text() == ("aicad skills: aicad skill NAME prints one (MCP: aicad://skills/NAME)\n\n"
                                   "no skills installed")


def test_skill_text_is_the_whole_skill_md():
    assert skills.skill_text("alpha") == (FIXTURE / "alpha" / "SKILL.md").read_text().rstrip()
    assert skills.skill_text("alpha").startswith("---\nname: alpha\n")


def test_an_unknown_skill_lists_the_skills():
    with pytest.raises(UnknownSkillError) as caught:
        skills.skill("nope")
    assert str(caught.value) == "no skill named 'nope' (skills: alpha, always, beta, gamma)"
    for call in (lambda: skills.skill_text("nope"), lambda: skills.resource_text("nope", "notes.md"),
                 lambda: skills.example_text("nope")):
        with pytest.raises(UnknownSkillError):
            call()


def test_resource_text():
    assert skills.resource_text("alpha", "notes.md") == (FIXTURE / "alpha" / "resources" / "notes.md").read_text(
    ).rstrip()
    assert skills.resource_text("alpha", "resources/notes.md") == skills.resource_text("alpha", "notes.md")


@pytest.mark.parametrize("file", ["missing.md", "../x", "../SKILL.md", "../../alpha/SKILL.md", "/etc/hosts",
                                  "sub/notes.md", "", ".", ".."])
def test_a_resource_is_a_file_directly_in_resources(file):
    with pytest.raises(UnknownSkillError) as caught:
        skills.resource_text("alpha", file)
    assert "resources: notes.md" in str(caught.value)


def test_a_missing_resource_names_the_skill():
    with pytest.raises(UnknownSkillError) as caught:
        skills.resource_text("alpha", "missing.md")
    assert str(caught.value) == "skill 'alpha' has no resource 'missing.md' (resources: notes.md)"


def test_a_resource_that_is_not_utf8(tmp_path, monkeypatch):
    folder = _skill(tmp_path)
    (folder / "resources" / "latin.md").write_bytes("Caf\xe9".encode("latin-1"))
    _use(monkeypatch, tmp_path)
    with pytest.raises(SkillError) as caught:
        skills.resource_text("good", "latin.md")
    assert not isinstance(caught.value, UnknownSkillError) and "is not UTF-8 text" in str(caught.value)


def test_example_text():
    assert skills.example_text("alpha") == (
        "# file: parts/plate.py\n" + (FIXTURE / "alpha" / "example" / "parts" / "plate.py").read_text().rstrip()
        + "\n\n# file: project.toml\n" + (FIXTURE / "alpha" / "example" / "project.toml").read_text().rstrip())


def test_example_text_leaves_out_caches_and_output(tmp_path, monkeypatch):
    folder = _skill(tmp_path)
    (folder / "example" / "parts" / "__pycache__").mkdir(parents=True)
    (folder / "example" / "parts" / "__pycache__" / "x.pyc").write_bytes(b"\0")
    (folder / "example" / ".aicad").mkdir()
    (folder / "example" / ".aicad" / "c").write_text("x")
    (folder / "example" / "out").mkdir()
    (folder / "example" / "out" / "a.stl").write_text("x")
    (folder / "example" / "project.toml").write_text("[project]\n")
    _use(monkeypatch, tmp_path)
    assert skills.example_text("good") == "# file: project.toml\n[project]"


def test_a_skill_without_an_example(tmp_path):
    with pytest.raises(UnknownSkillError, match="skill 'beta' has no example"):
        skills.example_text("beta")


def test_every_pointer_resolves_whatever_is_broken(tmp_path, monkeypatch):
    """The invariant: every skill `pointers` returns is served by `skill(name)` and its texts."""
    _skill(tmp_path / "a", md=GOOD_MD.replace("---\n\n", "author: x\n---\n\n", 1))  # an unknown key
    _skill(tmp_path / "b", "alpha", GOOD_MD.replace("name: good", "name: alpha"))  # a duplicate
    _skill(tmp_path / "c", "broken", MALFORMED["13 items"][1].replace("name: good", "name: broken"))
    _use(monkeypatch, tmp_path / "a", tmp_path / "b", tmp_path / "c")
    tree = {"kind": "part", "path": "p", "process": {"value": "fdm"}, "material": {"value": "oak"}, "ports": [],
            "children": []}
    found, problems = skills.pointers(tree, ["port-obstructed"])
    assert [m.skill.name for m in found] == ["alpha", "always", "beta", "gamma", "good"]
    assert len(problems) == 2
    for m in found:
        assert skills.skill(m.skill.name) == m.skill
        assert skills.skill_text(m.skill.name)
        for file in m.skill.resources:
            assert skills.resource_text(m.skill.name, file) is not None


def test_entry_points_that_cannot_be_read_are_a_problem(tmp_path, monkeypatch):
    monkeypatch.delenv("AICAD_SKILL_DIRS_ONLY")

    def boom(**kwargs):
        raise ValueError("bad entry_points.txt")

    monkeypatch.setattr(skills._dirs.importlib.metadata, "entry_points", boom)
    _, problems = skills.pointers(None, [])
    assert [str(p) for p in problems] == ["the installed distributions' entry points cannot be read: "
                                          "bad entry_points.txt"]
    assert skills.skill("alpha").name == "alpha"
    assert "skipped: the installed distributions' entry points cannot be read" in skills.index_text()
