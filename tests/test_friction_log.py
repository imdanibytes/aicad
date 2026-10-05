"""M2d criterion 4 (Task 8): every friction item from 22 on in
`docs/superpowers/friction-log.md` is fixed or deferred, none left open.
Each item's status line starts with its outcome: a fix names where it was
made (a milestone or task, or a commit); a deferral names a target (a
milestone such as M3a or M7a, or "Later") and a reason."""
import re
from pathlib import Path

import pytest

LOG = Path(__file__).parent.parent / "docs" / "superpowers" / "friction-log.md"
FIRST = 22
ITEM = re.compile(r"^(\d+)\. \*\*", re.MULTILINE)
STATUS = re.compile(r"\*\*Status:\*\*\s*(.*)", re.IGNORECASE)
MILESTONE = re.compile(r"\bM\d+[a-z]?\b|\bLater\b|\"Later\"")
WHERE = re.compile(r"\bM\d+[a-z]?\b|harden-m2|\b[0-9a-f]{7}\b")


def _items() -> dict[int, str]:
    """Item number -> its text, up to the next item or section heading."""
    text = LOG.read_text(encoding="utf-8")
    starts = [(int(m.group(1)), m.start()) for m in ITEM.finditer(text)]
    out = {}
    for i, (number, start) in enumerate(starts):
        end = starts[i + 1][1] if i + 1 < len(starts) else len(text)
        block = text[start:end]
        heading = re.search(r"^## ", block, re.MULTILINE)
        out[number] = block[:heading.start()] if heading else block
    return out


ITEMS = _items()


def _status(number: int) -> str:
    found = STATUS.search(ITEMS[number])
    assert found, f"friction item {number} has no **Status:** line"
    return found.group(1).replace("**", "").strip()


def test_the_items_from_22_on_are_numbered_without_gaps():
    numbers = sorted(n for n in ITEMS if n >= FIRST)
    assert numbers == list(range(FIRST, numbers[-1] + 1))
    assert numbers[-1] >= 127


@pytest.mark.parametrize("number", sorted(n for n in ITEMS if n >= FIRST))
def test_each_item_is_fixed_or_deferred_with_a_reason(number):
    status = _status(number)
    word = status.split()[0].lower().rstrip(":,;.")
    assert word in ("fixed", "deferred"), f"{number}: {status[:80]}"
    if word == "fixed":
        assert WHERE.search(status), f"{number}: a fix names where it was made: {status[:80]}"
    else:
        assert MILESTONE.search(status), f"{number}: a deferral names a milestone or Later: {status[:80]}"
        assert len(status.split()) >= 8, f"{number}: a deferral gives its reason: {status[:80]}"


# milestones already done: a deferral to one has no live home (1e's close-out re-targeted its own)
DONE = re.compile(r"^Deferred\s+to\s+(?:M1e|1e)\b", re.IGNORECASE)


@pytest.mark.parametrize("number", sorted(n for n in ITEMS if n >= FIRST))
def test_no_deferral_targets_a_milestone_already_done(number):
    status = _status(number)
    assert not DONE.match(status), f"{number}: deferred to a milestone that is done: {status[:80]}"


def test_no_item_is_left_open():
    assert [n for n in ITEMS if n >= FIRST and _status(n).lower().startswith("open")] == []
