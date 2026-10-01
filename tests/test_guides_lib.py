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
    monkeypatch.delenv("AICAD_GUIDE_DIRS", raising=False)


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
        "processes not a list": "processes must be a list of strings",
        "body not the title": "# Good guide",
    }
    for fault, words in cases.items():
        with pytest.raises(GuideError, match=None) as caught:
            guides.parse_guide(MALFORMED[fault], path)
        assert words in str(caught.value), (fault, str(caught.value))


def test_a_malformed_guide_in_a_directory_stops_the_load(tmp_path):
    path = _write(tmp_path / "extra", "good", MALFORMED["extra key"])
    guides.register_dir(tmp_path / "extra")
    with pytest.raises(GuideError, match=str(path)):
        guides.load_guides()


def test_two_guides_of_one_name_are_a_guide_error_naming_both(tmp_path):
    second = _write(tmp_path / "second", "alpha", GOOD.replace("good", "alpha").replace("Good guide", "Alpha 2"))
    guides.register_dir(tmp_path / "second")
    with pytest.raises(GuideError) as caught:
        guides.load_guides()
    assert str(FIXTURE.resolve() / "alpha.md") in str(caught.value) and str(second) in str(caught.value)


# --- directories ------------------------------------------------------------------------------------


def test_register_dir_adds_a_directory_once(tmp_path):
    _write(tmp_path / "addon", "good", GOOD)
    guides.register_dir(tmp_path / "addon")
    guides.register_dir(tmp_path / "addon")
    guides.register_dir(str(tmp_path / "addon" / ".." / "addon"))
    assert guides.GUIDE_DIRS == [FIXTURE.resolve(), (tmp_path / "addon").resolve()]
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
