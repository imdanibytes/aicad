"""Kit help fuzz (kit help spec, 2026-11-17): a help file either reads or is refused by name.

- Any TOML table of keys, some the format's and some not, with values of any kind, reads to a `KitHelp` or raises
  `KitHelpError` naming the file: never another exception.
- A file that reads keeps its topics in its order, each with its page, summary and resource (the summary when none),
  and a valid one written back out reads to the same help.

    uv run pytest tests/test_fuzz_kit_help.py --hypothesis-profile=fuzz
"""
import json
from pathlib import Path

from hypothesis import given, strategies as st

from aicad.help.kit_files import KitHelp, KitHelpError, parse

PATH = Path("fz/help.toml")
_names = st.from_regex(r"[a-z][a-z0-9_]{0,8}", fullmatch=True)
_values = st.one_of(st.text(max_size=12), st.integers(-3, 3), st.booleans(), _names)


def _toml(value) -> str:
    """A TOML value: a string as a basic string (JSON's escapes are TOML's; non-ASCII kept as is), else the number."""
    return json.dumps(value, ensure_ascii=False) if isinstance(value, str) else str(value).lower()


@st.composite
def files(draw):
    lines = []
    for key in draw(st.sets(st.sampled_from(["format", "prefix", "imports", "pages", "kit"]), max_size=3)):
        lines.append(f"{key} = {_toml(draw(_values))}")
    for _ in range(draw(st.integers(0, 3))):
        lines.append("[[topic]]")
        for key in draw(st.sets(st.sampled_from(["name", "page", "summary", "resource", "when"]), max_size=5)):
            value = draw(st.one_of(_values, st.builds(lambda m, f: f"{m}:{f}", _names, _names)))
            lines.append(f"{key} = {_toml(value)}")
    return "\n".join(lines) + "\n"


@given(files())
def test_a_help_file_reads_or_is_refused_by_name(text):
    try:
        got = parse(text, "aicad.kits.fz", PATH)
    except KitHelpError as e:
        assert str(PATH) in str(e)
        return
    assert isinstance(got, KitHelp) and got.prefix.isidentifier()
    assert len({t.name for t in got.topics}) == len(got.topics)
    for t in got.topics:
        assert ":" in t.page and t.summary and t.resource and t.kit == "aicad.kits.fz"


@st.composite
def valid(draw):
    words = st.text(st.characters(blacklist_categories=("Cc", "Cs")), min_size=1, max_size=20).filter(str.strip)
    topics = draw(st.lists(st.tuples(_names, _names, _names, words, st.none() | words),
                           max_size=4, unique_by=lambda t: t[0]))
    return draw(_names), topics


@given(valid())
def test_a_valid_file_reads_back_the_same(case):
    prefix, topics = case
    lines = ["format = 1", f"prefix = {_toml(prefix)}"]
    for name, module, function, summary, resource in topics:
        lines += ["[[topic]]", f"name = {_toml(name)}", f"page = {_toml(f'{module}:{function}')}",
                  f"summary = {_toml(summary)}"] + ([f"resource = {_toml(resource)}"] if resource else [])
    got = parse("\n".join(lines), "aicad.kits.fz", PATH)
    assert got.prefix == prefix and got.imports == "from aicad.kits import fz"
    assert [(t.name, t.page, t.summary, t.resource) for t in got.topics] == [
        (n, f"{m}:{f}", s.strip(), (r or s).strip()) for n, m, f, s, r in topics]
