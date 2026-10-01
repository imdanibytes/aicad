"""The design-guide library `aicad.guides` (M2c Task 3): TOML front matter,
the loader and its directories, the index, a guide's text, and the code
blocks of a guide or the README."""
from pathlib import Path

import pytest

from aicad import guides
from aicad.errors import AicadError
from aicad.guides import CodeBlock, Guide, GuideError, code_blocks, project_blocks

FIXTURE = Path(__file__).parent / "fixtures" / "guides"


@pytest.fixture(autouse=True)
def fixture_guides(monkeypatch):
    monkeypatch.setattr(guides, "GUIDE_DIRS", [FIXTURE.resolve()])
    monkeypatch.setattr(guides, "REGISTERED", [])
    monkeypatch.delenv("AICAD_GUIDE_DIRS", raising=False)
    monkeypatch.delenv("AICAD_GUIDE_DIRS_ONLY", raising=False)


GOOD = """+++
name = "good"
title = "Good guide"
summary = "One sentence."
processes = ["fdm"]
materials = []
+++
# Good guide

Body.
"""


def _write(directory: Path, name: str, text: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.md"
    path.write_text(text)
    return path


# --- loading ----------------------------------------------------------------------------------------


def test_load_guides_reads_every_fixture_in_name_order():
    loaded = guides.load_guides()
    assert list(loaded) == ["alpha", "beta", "topic"]
    alpha, beta, topic = loaded.values()
    assert alpha == Guide(name="alpha", title="Alpha prints",
                          summary="A test guide for printed parts in any material.", processes=("fdm",),
                          materials=(), body=alpha.body, path=FIXTURE.resolve() / "alpha.md")
    assert alpha.body.startswith("# Alpha prints\n")
    assert beta.processes == ("none", "cnc") and beta.materials == ("pine", "oak")
    assert alpha.materials == () and topic.processes == ()
    assert beta.uri == "aicad://guides/beta"


def test_a_guide_is_frozen():
    with pytest.raises(AttributeError):
        guides.guide("alpha").name = "x"


def test_guide_error_is_a_bad_request():
    assert issubclass(GuideError, AicadError) and GuideError.code == "bad-request"


def test_parse_guide_reads_good_front_matter(tmp_path):
    path = _write(tmp_path, "good", GOOD)
    g = guides.parse_guide(GOOD, path)
    assert (g.name, g.title, g.summary, g.processes, g.materials) == (
        "good", "Good guide", "One sentence.", ("fdm",), ())
    assert g.body == "# Good guide\n\nBody.\n" and g.path == path


MALFORMED = {
    "no front matter": GOOD.replace("+++\n", "", 1),
    "unclosed front matter": GOOD.replace("+++\n# Good", "# Good"),
    "missing key": GOOD.replace('summary = "One sentence."\n', ""),
    "extra key": GOOD.replace("materials = []\n", 'materials = []\nauthor = "x"\n'),
    "name not the stem": GOOD.replace('name = "good"', 'name = "other"'),
    "processes not a list": GOOD.replace('processes = ["fdm"]', 'processes = "fdm"'),
    "materials not strings": GOOD.replace("materials = []", "materials = [1]"),
    "body not the title": GOOD.replace("# Good guide", "# Another title"),
    "bad toml": GOOD.replace('title = "Good guide"', "title = "),
    "title not a string": GOOD.replace('title = "Good guide"', "title = 3"),
}


@pytest.mark.parametrize("fault", MALFORMED)
def test_a_malformed_guide_is_a_guide_error_naming_its_file(tmp_path, fault):
    path = _write(tmp_path, "good", MALFORMED[fault])
    with pytest.raises(GuideError) as caught:
        guides.parse_guide(MALFORMED[fault], path)
    assert str(path) in str(caught.value)
    assert caught.value.code == "bad-request"


def test_the_fault_is_named(tmp_path):
    path = tmp_path / "good.md"
    cases = {
        "missing key": "missing summary",
        "extra key": "unknown key author",
        "name not the stem": "'other'",
        "processes not a list": "processes must be a list of non-empty strings",
        "body not the title": "# Good guide",
    }
    for fault, words in cases.items():
        with pytest.raises(GuideError, match=None) as caught:
            guides.parse_guide(MALFORMED[fault], path)
        assert words in str(caught.value), (fault, str(caught.value))


def test_a_malformed_guide_in_a_directory_stops_the_strict_load_only(tmp_path):
    path = _write(tmp_path / "extra", "good", MALFORMED["extra key"].replace("author", "name2"))
    path.write_text(MALFORMED["missing key"])
    guides.register_dir(tmp_path / "extra")
    with pytest.raises(GuideError, match=str(path)):
        guides.load_guides(strict=True)
    with pytest.raises(GuideError, match=str(path)):
        guides.check_guides()
    assert list(guides.load_guides()) == ["alpha", "beta", "topic"]


def test_two_guides_of_one_name_are_a_guide_error_naming_both(tmp_path):
    second = _write(tmp_path / "second", "alpha", GOOD.replace("good", "alpha").replace("Good guide", "Alpha 2"))
    guides.register_dir(tmp_path / "second")
    with pytest.raises(GuideError) as caught:
        guides.load_guides(strict=True)
    assert str(FIXTURE.resolve() / "alpha.md") in str(caught.value) and str(second) in str(caught.value)
    assert guides.load_guides()["alpha"].path == FIXTURE.resolve() / "alpha.md"  # tolerant: the first wins


# --- directories ------------------------------------------------------------------------------------


def test_register_dir_adds_a_directory_once(tmp_path):
    _write(tmp_path / "addon", "good", GOOD)
    guides.register_dir(tmp_path / "addon")
    guides.register_dir(tmp_path / "addon")
    guides.register_dir(str(tmp_path / "addon" / ".." / "addon"))
    guides.register_dir(FIXTURE)  # already a guide directory
    assert guides.REGISTERED == [(tmp_path / "addon").resolve()]
    assert guides.guide_dirs() == [FIXTURE.resolve(), (tmp_path / "addon").resolve()]
    assert list(guides.load_guides()) == ["alpha", "beta", "good", "topic"]


def test_register_dir_refuses_a_missing_directory(tmp_path):
    with pytest.raises(GuideError, match="not a directory"):
        guides.register_dir(tmp_path / "nope")


def test_the_environment_adds_directories_after_guide_dirs(tmp_path, monkeypatch):
    _write(tmp_path / "one", "good", GOOD)
    _write(tmp_path / "two", "other", GOOD.replace('"good"', '"other"'))
    monkeypatch.setenv("AICAD_GUIDE_DIRS", f"{tmp_path / 'one'}{__import__('os').pathsep}{tmp_path / 'two'}")
    assert guides.guide_dirs() == [FIXTURE.resolve(), (tmp_path / "one").resolve(), (tmp_path / "two").resolve()]
    assert list(guides.load_guides()) == ["alpha", "beta", "good", "other", "topic"]


def test_the_environment_skips_empty_entries_and_directories_already_listed(monkeypatch):
    monkeypatch.setenv("AICAD_GUIDE_DIRS", f"{FIXTURE}{__import__('os').pathsep}")
    assert guides.guide_dirs() == [FIXTURE.resolve()]


# --- the index and a guide's text ---------------------------------------------------------------------


INDEX = """aicad design guides: aicad guide NAME prints one (MCP: aicad://guides/NAME)

alpha  Alpha prints
  processes fdm  materials any
  A test guide for printed parts in any material.
beta   Beta woodwork
  processes none, cnc  materials pine, oak
  A test guide for pine and oak, hand-made or cut by CNC.
topic  A topic
  processes none listed: a topic guide  materials any
  A test topic guide that no build points to."""


def test_index_text():
    assert guides.index_text() == INDEX


def test_guide_text_is_the_body_without_front_matter():
    assert guides.guide_text("beta") == (
        "# Beta woodwork\n\nA fixture guide: it matches a pine or oak part with process none or cnc.")


def test_an_unknown_guide_lists_the_guides():
    with pytest.raises(GuideError) as caught:
        guides.guide("nope")
    assert str(caught.value) == "no guide named 'nope' (guides: alpha, beta, topic)"
    with pytest.raises(GuideError):
        guides.guide_text("nope")


# --- code blocks ------------------------------------------------------------------------------------


SAMPLE = """# Sample

```python
from aicad import Box
```

```python fragment
self.body = Box(1 * mm, 1 * mm, 1 * mm)
```

```toml project.toml
[project]
process = "none"
```

Text.

```text
plain
lines
```
"""


def test_code_blocks_reads_each_fence():
    assert code_blocks(SAMPLE) == [
        CodeBlock("python", "", "from aicad import Box\n", 3),
        CodeBlock("python", "fragment", "self.body = Box(1 * mm, 1 * mm, 1 * mm)\n", 7),
        CodeBlock("toml", "project.toml", '[project]\nprocess = "none"\n', 11),
        CodeBlock("text", "", "plain\nlines\n", 18),
    ]


def test_an_unclosed_fence_after_the_sample_is_a_guide_error():
    with pytest.raises(GuideError, match="unclosed code fence at line 23"):
        code_blocks(SAMPLE + "\n```python\nx = 1\n")


def test_an_unclosed_fence_names_its_line():
    with pytest.raises(GuideError, match="unclosed code fence at line 3"):
        code_blocks("a\n\n```python\nx = 1\n")


def test_a_longer_fence_holds_a_shorter_one():
    blocks = code_blocks("````text\n```python\nx\n```\n````\n")
    assert blocks == [CodeBlock("text", "", "```python\nx\n```\n", 1)]


PROJECT = """```python
first = 1
```

```toml project.toml
[project]
process = "fdm"
```

```python
second = 2
```

```python fragment
skipped = 3
```

```toml project.toml
[project]
process = "none"
```

```python
third = 3
```
"""


def test_project_blocks_pairs_each_building_block_with_its_project():
    pairs = [(block.code, project) for block, project in project_blocks(PROJECT)]
    assert pairs == [
        ("first = 1\n", None),
        ("second = 2\n", '[project]\nprocess = "fdm"\n'),
        ("third = 3\n", '[project]\nprocess = "none"\n'),
    ]


# --- fix round 1: reading, names, the matching path, discovery, the cache, fences ---------------------


def test_a_byte_order_mark_is_fine(tmp_path):
    path = tmp_path / "good.md"
    path.write_bytes(b"\xef\xbb\xbf" + GOOD.encode())
    assert guides.read_guide(path).name == "good"


def test_a_file_that_is_not_utf8_is_a_guide_error_naming_it(tmp_path):
    path = tmp_path / "good.md"
    path.write_bytes(GOOD.replace("Body.", "Caf\xe9.").encode("latin-1"))
    with pytest.raises(GuideError) as caught:
        guides.read_guide(path)
    assert str(caught.value).startswith(f"{path}: is not UTF-8 text")


def test_a_file_that_cannot_be_read_is_a_guide_error_naming_it(tmp_path):
    path = tmp_path / "good.md"
    with pytest.raises(GuideError) as caught:
        guides.read_guide(path)
    assert str(caught.value).startswith(f"{path}: cannot be read")


def test_only_files_are_read(tmp_path):
    (tmp_path / "extra" / "x.md").mkdir(parents=True)
    _write(tmp_path / "extra", "good", GOOD)
    guides.register_dir(tmp_path / "extra")
    assert list(guides.load_guides()) == ["alpha", "beta", "good", "topic"]


@pytest.mark.parametrize("name", ["Good", "-good", "good_guide", "go od", "gööd"])
def test_a_name_must_be_a_slug(tmp_path, name):
    text = GOOD.replace('name = "good"', f'name = "{name}"')
    with pytest.raises(GuideError, match="must be a slug"):
        guides.parse_guide(text, tmp_path / f"{name}.md")


@pytest.mark.parametrize("key", ["processes", "materials"])
def test_an_empty_string_in_a_list_is_refused(tmp_path, key):
    text = GOOD.replace(f"{key} = ", f'{key} = [""] #')
    with pytest.raises(GuideError, match=f"{key} must be a list of non-empty strings"):
        guides.parse_guide(text, tmp_path / "good.md")


def _broken(directory: Path) -> Path:
    """A guide directory with a README without front matter, a Latin-1
    file, a directory named `x.md` and one good guide `good`."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "README.md").write_text("# Guides\n\nThese are guides.\n")
    (directory / "latin.md").write_bytes(GOOD.replace("good", "latin").replace("Body.", "Caf\xe9.")
                                         .encode("latin-1"))
    (directory / "x.md").mkdir()
    _write(directory, "good", GOOD)
    return directory


def test_the_matching_path_skips_a_bad_guide_and_reports_it(tmp_path, monkeypatch):
    monkeypatch.setenv("AICAD_GUIDE_DIRS", str(_broken(tmp_path / "broken")))
    tree = {"kind": "part", "process": {"value": "fdm"}, "material": {"value": "pla"}, "children": []}
    uris, problems = guides.pointers(tree)
    assert uris == ["aicad://guides/alpha", "aicad://guides/good"]
    assert [(Path(p.path).name, p.code) for p in problems] == [("README.md", "bad-request"),
                                                                ("latin.md", "bad-request")]
    assert "a guide starts with front matter" in problems[0].message
    assert "is not UTF-8 text" in problems[1].message
    assert guides.matching(tree) == uris
    with pytest.raises(GuideError, match="README.md"):  # the strict check still refuses
        guides.load_guides(strict=True)
    assert list(guides.load_guides()) == ["alpha", "beta", "good", "topic"]


def test_the_matching_path_ignores_unknown_keys(tmp_path):
    _write(tmp_path / "newer", "good", MALFORMED["extra key"])
    guides.register_dir(tmp_path / "newer")
    tree = {"kind": "part", "process": {"value": "fdm"}, "material": {"value": None}, "children": []}
    assert guides.pointers(tree) == (["aicad://guides/alpha", "aicad://guides/good"], [])
    with pytest.raises(GuideError) as caught:
        guides.load_guides(strict=True)
    assert "unknown key author" in str(caught.value) and str(tmp_path / "newer" / "good.md") in str(caught.value)
    assert guides.guide("good").title == "Good guide"  # the reader serves what matching names


def test_on_a_duplicate_name_the_first_directory_wins(tmp_path):
    second = _write(tmp_path / "second", "alpha",
                    GOOD.replace('"good"', '"alpha"').replace("Good guide", "Alpha 2").replace('["fdm"]', '["sls"]'))
    guides.register_dir(tmp_path / "second")
    tree = {"kind": "part", "process": {"value": "sls"}, "material": {"value": None}, "children": []}
    uris, problems = guides.pointers(tree)
    assert uris == []  # the second alpha (sls) is skipped
    first = FIXTURE.resolve() / "alpha.md"
    assert [str(p) for p in problems] == [
        f"{second}: two guides named 'alpha': {first} and {second}"]
    assert guides.guide("alpha").path == first and guides.guide("alpha").title != "Alpha 2"


def test_a_none_tree_reads_no_guide(tmp_path, monkeypatch):
    monkeypatch.setenv("AICAD_GUIDE_DIRS", str(_broken(tmp_path / "broken")))
    assert guides.pointers(None) == ([], [])


def test_guide_loads_the_named_guide_alone(tmp_path):
    guides.register_dir(_broken(tmp_path / "broken"))
    assert guides.guide("good").title == "Good guide"
    assert guides.guide("alpha").name == "alpha"
    with pytest.raises(GuideError) as caught:
        guides.guide("latin")
    assert not isinstance(caught.value, guides.UnknownGuideError) and "not UTF-8" in str(caught.value)
    with pytest.raises(guides.UnknownGuideError) as caught:
        guides.guide("nope")
    assert str(caught.value) == "no guide named 'nope' (guides: alpha, beta, good, topic)"


def test_an_environment_entry_that_is_not_a_directory_is_reported(tmp_path, monkeypatch):
    missing, a_file = tmp_path / "missing", tmp_path / "file.md"
    a_file.write_text(GOOD)
    monkeypatch.setenv("AICAD_GUIDE_DIRS", f"{missing}{__import__('os').pathsep}{a_file}")
    assert guides.guide_dirs() == [FIXTURE.resolve()]
    assert guides.env_notes() == [
        f"{missing}: AICAD_GUIDE_DIRS names it, but it is not a directory (skipped)",
        f"{a_file}: AICAD_GUIDE_DIRS names it, but it is not a directory (skipped)"]
    problems = []
    guides.guide_dirs(problems)
    assert [str(p) for p in problems] == guides.env_notes()


def test_guide_dirs_only_replaces_the_directories(tmp_path, monkeypatch):
    _write(tmp_path / "only", "good", GOOD)
    guides.register_dir(tmp_path / "only")
    monkeypatch.setenv("AICAD_GUIDE_DIRS", str(tmp_path / "only"))
    monkeypatch.setenv("AICAD_GUIDE_DIRS_ONLY", "1")
    assert guides.guide_dirs() == [(tmp_path / "only").resolve()]
    assert list(guides.load_guides()) == ["good"]


def _addon(site: Path, dist: str, package: str, entries: dict[str, str]) -> None:
    """A fake installed distribution in `site` whose `aicad.guides` entry
    points are `entries`, and a package `package` whose `__init__` raises
    (so a test sees it was never imported), with `guides/good.md`."""
    info = site / f"{dist}-0.1.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {dist}\nVersion: 0.1\n")
    (info / "entry_points.txt").write_text(
        "[aicad.guides]\n" + "".join(f"{name} = {value}\n" for name, value in entries.items()))
    (site / package).mkdir()
    (site / package / "__init__.py").write_text("raise RuntimeError('an add-on was imported')\n")
    _write(site / package / "guides", "good", GOOD)


def test_entry_points_come_after_the_package_and_before_registered_and_the_environment(tmp_path, monkeypatch):
    import sys

    site = tmp_path / "site"
    _addon(site, "zeta_addon", "zeta_addon", {"zeta": "zeta_addon.guides", "aaa": "zeta_addon"})
    monkeypatch.syspath_prepend(str(site))
    _write(tmp_path / "registered", "other", GOOD.replace('"good"', '"other"'))
    guides.register_dir(tmp_path / "registered")
    _write(tmp_path / "env", "third", GOOD.replace('"good"', '"third"'))
    monkeypatch.setenv("AICAD_GUIDE_DIRS", str(tmp_path / "env"))
    assert guides.guide_dirs() == [FIXTURE.resolve(), (site / "zeta_addon").resolve(),  # "aaa" sorts first
                                   (site / "zeta_addon" / "guides").resolve(), (tmp_path / "registered").resolve(),
                                   (tmp_path / "env").resolve()]
    assert list(guides.load_guides(strict=True)) == ["alpha", "beta", "good", "other", "third", "topic"]
    assert "zeta_addon" not in sys.modules


def test_an_entry_point_that_names_no_package_is_refused_or_reported(tmp_path, monkeypatch):
    site = tmp_path / "site"
    _addon(site, "bad_addon", "bad_addon", {"gone": "no_such_package.guides", "attr": "bad_addon:guides"})
    monkeypatch.syspath_prepend(str(site))
    with pytest.raises(GuideError) as caught:
        guides.guide_dirs()
    assert str(caught.value).startswith("entry point attr: the aicad.guides entry point names 'bad_addon:guides'")
    problems = []
    assert guides.guide_dirs(problems) == [FIXTURE.resolve()]
    assert [p.path for p in problems] == ["entry point attr", "entry point gone"]
    assert "'no_such_package' is not an installed package" in str(problems[1])


def test_parsed_guides_are_cached_until_a_file_changes(tmp_path, monkeypatch):
    path = _write(tmp_path / "cached", "good", GOOD)
    guides.register_dir(tmp_path / "cached")
    reads = []
    real = guides._read
    monkeypatch.setattr(guides, "_read", lambda p: reads.append(p.name) or real(p))
    guides._CACHE.clear()
    guides.load_guides()
    guides.load_guides()
    tree = {"kind": "part", "process": {"value": "fdm"}, "material": {"value": None}, "children": []}
    guides.matching(tree)
    assert sorted(reads) == ["alpha.md", "beta.md", "good.md", "topic.md"]
    path.write_text(GOOD.replace("Good guide", "Better guide"))
    __import__("os").utime(path, ns=(1, 1))  # a different mtime, whatever the clock's resolution
    assert guides.guide("good").title == "Better guide"
    assert sorted(reads) == ["alpha.md", "alpha.md", "beta.md", "beta.md", "good.md", "good.md", "topic.md",
                             "topic.md"]


def test_tilde_fences_and_what_is_not_a_fence():
    text = ("~~~python\nx = 1\n```\n~~~\n"
            "```inline``` code at line start\n"
            "    ```python\n    indented code\n"
            "   ```text\n   three spaces\n   ```\n")
    assert code_blocks(text) == [CodeBlock("python", "", "x = 1\n```\n", 1),
                                 CodeBlock("text", "", "three spaces\n", 8)]


def test_an_info_string_with_a_backtick_opens_no_fence():
    assert code_blocks("``` a`b\nx\n") == []


def test_an_unclosed_fence_names_its_file(tmp_path):
    with pytest.raises(GuideError) as caught:
        code_blocks("~~~python\nx = 1\n```\n", tmp_path / "g.md")
    assert str(caught.value) == f"{tmp_path / 'g.md'}: unclosed code fence at line 1"
    with pytest.raises(GuideError, match="g.md: unclosed"):
        project_blocks("```python\n", "g.md")


# --- fix round 2: pointers resolve, entry points, cache ---------------------------------------------------


def test_the_index_ends_with_a_skipped_line_per_problem(tmp_path):
    guides.register_dir(_broken(tmp_path / "broken"))
    lines = guides.index_text().split("\n")
    skipped = [line for line in lines if line.startswith("skipped: ")]
    assert [line.split(": ")[1] for line in skipped] == [str(tmp_path / "broken" / "README.md"),
                                                         str(tmp_path / "broken" / "latin.md")]
    assert "a guide starts with front matter" in skipped[0] and "is not UTF-8 text" in skipped[1]
    assert lines[-2:] == skipped and lines[-3] == ""  # at the end, after a blank line
    assert any(line.startswith("good") and "Good guide" in line for line in lines)
    assert guides.guide_text("good") == "# Good guide\n\nBody."


def test_every_pointer_resolves_whatever_is_broken(tmp_path):
    """The invariant: for each URI `pointers` can return, `guide(name)` serves it."""
    _write(tmp_path / "newer", "good", MALFORMED["extra key"])  # an unknown key
    _write(tmp_path / "second", "alpha", GOOD.replace('"good"', '"alpha"'))  # a duplicate
    guides.register_dir(tmp_path / "newer")
    guides.register_dir(tmp_path / "second")
    guides.register_dir(_broken(tmp_path / "broken"))
    seen = set()
    for process in ("fdm", "none", "cnc", "sls"):
        for material in (None, "pla", "oak", "pine"):
            tree = {"kind": "part", "process": {"value": process}, "material": {"value": material}, "children": []}
            for uri in guides.pointers(tree)[0]:
                name = uri.rsplit("/", 1)[1]
                assert guides.guide(name).uri == uri
                assert guides.guide_text(name)
                seen.add(name)
    assert {"alpha", "beta", "good"} <= seen


def test_guide_raises_fresh_errors_each_time(tmp_path):
    guides.register_dir(_broken(tmp_path / "broken"))
    errors = []
    for _ in range(2):
        with pytest.raises(GuideError) as caught:
            guides.guide("latin")
        errors.append(caught.value)
    assert errors[0] is not errors[1] and str(errors[0]) == str(errors[1])


def _malformed_entry_points(tmp_path, monkeypatch):
    site = tmp_path / "site"
    info = site / "broken_addon-0.1.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text("Metadata-Version: 2.1\nName: broken_addon\nVersion: 0.1\n")
    (info / "entry_points.txt").write_text("this is not = [valid\n[aicad.guides\n= = =\n")
    monkeypatch.syspath_prepend(str(site))


def test_entry_points_that_cannot_be_read_are_a_problem_or_an_error(tmp_path, monkeypatch):
    _malformed_entry_points(tmp_path, monkeypatch)

    def boom(**kwargs):
        raise ValueError("bad entry_points.txt")

    # a malformed file may be tolerated by importlib.metadata itself; make the failure certain
    monkeypatch.setattr(guides.importlib.metadata, "entry_points", boom)
    problems = []
    assert guides.guide_dirs(problems) == [FIXTURE.resolve()]
    assert [str(p) for p in problems] == [
        "the installed distributions' entry points cannot be read: bad entry_points.txt"]
    with pytest.raises(GuideError, match="entry points cannot be read: bad entry_points.txt"):
        guides.load_guides(strict=True)
    # the readers carry on with the guides they have
    tree = {"kind": "part", "process": {"value": "fdm"}, "material": {"value": None}, "children": []}
    uris, problems = guides.pointers(tree)
    assert uris == ["aicad://guides/alpha"] and len(problems) == 1
    assert guides.guide("alpha").name == "alpha"
    assert "skipped: the installed distributions' entry points cannot be read" in guides.index_text()


def test_a_malformed_dist_info_never_breaks_the_readers(tmp_path, monkeypatch):
    _malformed_entry_points(tmp_path, monkeypatch)
    assert guides.guide("alpha").name == "alpha"  # whatever importlib.metadata makes of the file
    guides.pointers(None)
    guides.pointers({"kind": "part", "process": {"value": "fdm"}, "material": {"value": None}, "children": []})
    guides.index_text()


def test_a_finder_that_fails_is_a_fault_not_a_crash(monkeypatch):
    def boom(name):
        raise RuntimeError("a finder broke")

    monkeypatch.setattr(guides.importlib.util, "find_spec", boom)
    assert "a finder broke" in guides._package_dir("some.package")


def test_a_faulty_file_is_not_cached_so_a_fix_is_seen(tmp_path, monkeypatch):
    path = _write(tmp_path / "fixme", "good", GOOD)
    guides.register_dir(tmp_path / "fixme")
    path.chmod(0)
    try:
        if path.read_text(encoding="utf-8", errors="replace") is not None:
            pytest.skip("cannot make a file unreadable here (running as root?)")
    except OSError:
        pass
    try:
        with pytest.raises(GuideError, match="cannot be read"):
            guides.guide("good")
    finally:
        path.chmod(0o644)
    assert guides.guide("good").title == "Good guide"


def test_a_cache_key_has_the_change_time(tmp_path):
    _write(tmp_path / "keyed", "good", GOOD)
    guides.register_dir(tmp_path / "keyed")
    guides._CACHE.clear()
    guides.load_guides()
    (key,) = guides._CACHE
    assert all(len(stamp) == 4 and isinstance(stamp[2], int) for stamp in key[1])
