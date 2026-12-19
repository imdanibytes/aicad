"""`aicad help --find WORD [WORD ...]` (probe FINDINGS quick fix 3): one search over every help topic, every exported
name's page, `docs/guide`, the skills and their resources, and the examples' docstrings, printing `source:line` hits
with a short snippet, best first. Five probe runs saved every help topic to files just to grep them; every run
grepped. With no hits it says so plainly and lists the topics. The MCP server has it as the `find` tool."""
import re
import subprocess
import sys
from pathlib import Path

import anyio
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.cli import main
from aicad.help.find import LIMIT, find, find_text
from aicad.help.names import name_text
from aicad.help.pages import TOPICS, topic_text
from aicad.skills import resource_text, skill_text

REPO = Path(__file__).parents[1]
HIT = re.compile(r"^(?P<label>.+?):(?P<line>\d+)  (?P<text>.*)$")


def _find(capsys, *words) -> tuple[int, str, str]:
    code = main(["help", "--find", *words])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _hits(out: str) -> list[re.Match]:
    return [m for m in (HIT.match(line) for line in out.splitlines()[1:]) if m]


def _source_line(label: str, line: int) -> str:
    """The line `label:line` points at, read the way the header says to read it."""
    if label.startswith("help "):
        what = label.removeprefix("help ")
        text = topic_text(what) if what in {n for n, _, _ in TOPICS} else name_text(what)
    elif label.startswith("catalog "):  # line N of aicad catalog --show NAME
        from aicad import library
        from aicad.library.reply_lines import entry_lines

        text = "\n".join(entry_lines(library.find(label.removeprefix("catalog ")).to_dict()))
    elif label.startswith("skill "):
        name, *resource = label.removeprefix("skill ").split(" ")
        text = resource_text(name, resource[0]) if resource else skill_text(name)
    else:
        text = (REPO / label).read_text(encoding="utf-8")
    return text.splitlines()[line - 1]


def test_a_word_finds_its_name_page_first_then_every_kind_of_source(capsys):
    code, out, err = _find(capsys, "Swing")
    assert code == 0 and not err
    lines = out.splitlines()
    assert lines[0].startswith("aicad help --find Swing: ")
    hits = _hits(out)
    assert hits[0].group("label") == "help mech.Swing"
    labels = [m.group("label") for m in hits]
    assert any(label.startswith("help ") and label.split(" ")[1] in {n for n, _, _ in TOPICS} for label in labels)
    every = {h["source"].split("/")[0].split(" ")[0] for h in find(["Swing"], limit=None)["hits"]}
    assert {"help", "skill", "docs", "examples"} <= every, every


@pytest.mark.parametrize("words", [["Swing"], ["tensioner"], ["nut", "trap"], ["drag", "chain"], ["Source"]])
def test_every_hit_points_at_a_line_that_holds_a_word(words, capsys):
    _, out, _ = _find(capsys, *words)
    hits = _hits(out)
    assert hits
    for m in hits:
        line = _source_line(m.group("label"), int(m.group("line"))).lower()
        assert any(w.lower() in line for w in words), (m.group(0), line)


def test_an_examples_docstring_is_found_by_its_file_and_line(capsys):
    result = find(["pen", "lift"], limit=None)
    examples = [h for h in result["hits"] if h["source"].startswith("examples/")]
    assert examples, "no example docstring mentions the pen lift"
    for h in examples:
        line = (REPO / h["source"]).read_text(encoding="utf-8").splitlines()[h["line"] - 1].lower()
        assert "pen" in line or "lift" in line, h


def test_several_words_rank_the_lines_that_hold_them_all_first(capsys):
    _, out, _ = _find(capsys, "tensioner", "slide")
    first = _hits(out)[0]
    near = "\n".join(_source_line(first.group("label"), int(first.group("line")) + d) for d in (-2, -1, 0, 1, 2)
                     if int(first.group("line")) + d >= 1).lower()
    assert "tensioner" in near and "slide" in near


def test_the_hits_are_capped_and_the_rest_counted_by_source(capsys):
    _, out, _ = _find(capsys, "mm")
    assert len(_hits(out)) == LIMIT
    last = out.splitlines()[-1]
    assert re.match(r"^\+ \d+ more: .+ \(add a word to narrow it\)$", last), last


def test_no_line_is_longer_than_a_cut_keeps(capsys):
    _, out, _ = _find(capsys, "allowance")
    assert max(len(line) for line in out.splitlines()) <= 200


def test_no_hits_says_so_and_lists_the_topics(capsys):
    code, out, _ = _find(capsys, "zqxjv")
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == ("no hits for zqxjv: no help page, exported name, guide, skill or example mentions it, so "
                        "aicad may have none yet")
    # the topics line wraps (with a two-space indent) once the list outgrows the 200-character cut
    topics = lines[1:next(i for i, line in enumerate(lines) if line.startswith("hardware:"))]
    assert " ".join(part.strip() for part in topics) == "the topics: " + ", ".join(n for n, _, _ in TOPICS) + " (aicad help TOPIC)"
    assert "aicad catalog zqxjv" in out


def test_a_topic_and_find_together_are_bad_usage(capsys):
    code = main(["help", "gears", "--find", "rack"])
    assert code == 2
    assert "give a topic or --find, not both" in capsys.readouterr().err


def test_the_help_index_says_find_exists():
    from aicad.help.pages import help_index_text

    assert "aicad help --find WORD" in help_index_text()


def test_finding_never_loads_the_kernel():
    code = ("import sys; from aicad.help.find import find, find_text; find_text(find(['swing'])); "
            "print('OCP' in sys.modules, any(m.startswith('aicad.kernel') for m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert out.split() == ["False", "False"]


@given(st.lists(st.text(min_size=1, max_size=12).filter(lambda s: s.strip()), min_size=1, max_size=3))
def test_any_words_give_a_bounded_answer(words):
    """Fuzz: whatever the words, find answers (never raises), every line fits a 200-character cut, and every hit
    holds one of the words."""
    result = find(words)
    text = find_text(result)
    assert max(len(line) for line in text.splitlines()) <= 200
    wanted = [w.strip().lower() for w in words if w.strip()]
    for h in result["hits"]:
        assert any(w in h["line_text"].lower() for w in wanted), h


# --- the MCP tool --------------------------------------------------------------------------------------------------

def test_the_mcp_find_tool_matches_the_cli(capsys):
    pytest.importorskip("mcp")
    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools, create_server

    tools = AicadTools(WorkerClient())
    listed = {t.name: t for t in anyio.run(create_server(tools).list_tools)}
    assert "find" in listed and listed["find"].annotations.read_only_hint
    for words in ("nut trap", ["nut", "trap"]):
        result = anyio.run(lambda: tools.find(words=words))
        _, out, _ = _find(capsys, "nut", "trap")
        assert not result.is_error and result.content[0].text == out.rstrip("\n")
        assert result.structured_content["words"] == ["nut", "trap"]
        assert result.structured_content["hits"][0]["source"]
    assert anyio.run(lambda: tools.find(words=" ")).is_error
