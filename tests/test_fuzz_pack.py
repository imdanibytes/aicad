"""F1 Task 10's properties (spec §6), pure: GAPS.md lists every gap and every allowed warning once, refuses a gap with
no fill, and writes the same text for any order of its input."""
import re
from dataclasses import dataclass

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from aicad.fab.gaps import FabGap, gaps_md


@dataclass(frozen=True)
class Allowed:
    code: str
    path: str
    suppressed_reason: str


words = st.text(alphabet="abcdefghij ._-", min_size=1, max_size=12).map(lambda t: " ".join(t.split())).filter(bool)
gap_lists = st.lists(st.builds(FabGap, words, words, words), max_size=8, unique_by=lambda g: g.what)
allow_lists = st.lists(st.builds(Allowed, words, words, words), max_size=6, unique_by=lambda a: a.suppressed_reason)


def _tag(gaps, allowed):
    """Distinctive texts, so a count of one text is a count of one entry."""
    return ([FabGap(g.where, f"G{i}:{g.what}:G{i}", f"F{i}:{g.fill}:F{i}") for i, g in enumerate(gaps)],
            [Allowed(a.code, a.path, f"R{i}:{a.suppressed_reason}:R{i}") for i, a in enumerate(allowed)])


@given(gap_lists, allow_lists)
def test_every_gap_and_every_allow_appears_once(gaps, allowed):
    gaps, allowed = _tag(gaps, allowed)
    text = gaps_md(gaps, allowed)
    for g in gaps:
        assert text.count(g.what) == 1 and text.count(g.fill) == 1, g
    for a in allowed:
        assert text.count(a.suppressed_reason) == 1 and a.code in text, a
    assert f"## Gaps ({len(gaps)})" in text and f"## Allowed warnings ({len(allowed)})" in text


@given(gap_lists, allow_lists)
def test_the_text_is_the_same_for_any_order_of_the_input(gaps, allowed):
    gaps, allowed = _tag(gaps, allowed)
    assert gaps_md(gaps, allowed) == gaps_md(gaps[::-1], allowed[::-1])
    assert gaps_md(gaps + gaps, allowed + allowed) == gaps_md(gaps, allowed)  # an identical gap is listed once


@given(words, words, st.sampled_from(["", " ", "\n\t"]))
def test_a_gap_with_no_fill_is_refused(where, what, fill):
    with pytest.raises(ValueError) as err:
        gaps_md([FabGap(where, what, fill)], [])
    assert "Gap(fill=" in str(err.value)


@given(words, words)
@example("_", "---")  # the fuzz run's falsifying example: a cell of dashes is a row, not the header rule
def test_a_pipe_or_a_newline_cannot_split_a_cell(a, b):
    text = gaps_md([FabGap(a + "|x", b + "\ny", "fill|it")], [])
    rule = re.compile(r"^\|[\s|:-]+\|$")  # a table's header rule, not a row whose text holds "---"
    rows = [x for x in text.splitlines() if x.startswith("|") and not rule.match(x)][1:]
    assert len(rows) == 1 and rows[0].count(" | ") == 2, rows
