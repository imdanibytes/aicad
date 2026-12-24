"""Every bought-in catalogue part builds clean on its own: the call `aicad catalog` gives for it (`item.part`), built
under process "none", has no warning or error that it does not allow with a reason. A bought part gets every lint that
is not about a process (ports, loads, voids, openings, hole-edge), so a catalogue row whose geometry breaks one shows
here, not first in a project (the router's controller board, its holes measured from another board's corner).

A call whose `...` is a size the project gives is built with the size in FILL; a call that only reads in context (a
terminal's port, a clip on a part, a tool's reach, a belt's or a cable's path, an end mill in a collet) is listed in
CONTEXT by kind, so a new kind is never skipped silently; a row whose maker's drawing was not read is listed in UNREAD.
"""
import importlib
import re

import pytest
from hypothesis import given
from hypothesis import strategies as st

import aicad
import aicad.parts
from aicad import build, mm
from aicad.library.catalogue_search import all_items, module_of
from aicad.parts.bought import PartError
from aicad.kits.cnc.board_data import MKS_DLC32, BoardSpec
from aicad.profile import Profile

FILL = {"length": "200*mm", "stroke": "200*mm", "nose": "20*mm", "pitch": "15*mm"}
CONTEXT = {"Terminal", "Socket", "ClipSpec", "TieSpec", "HexKey", "Screwdriver", "HandSocket", "Ratchet", "BeltSpec", "CableSpec", "ColletSpec"}
UNREAD = {"EE-SX670", "E2E-X4MD1"}  # no body or length: the maker's drawing was not read (LimitSwitch says so)
NAMESPACES = {}  # the module a row is imported from (aicad.parts or its kit's, open core O5) -> its call's names


def _namespace(module: str) -> dict:
    if module not in NAMESPACES:
        NAMESPACES[module] = {**vars(aicad), **vars(importlib.import_module(module))}
    return NAMESPACES[module]


def _calls() -> dict[str, tuple[str, str]]:
    out = {}
    for item in all_items():
        if not getattr(item, "bought_in", False):
            continue
        call = re.sub(r"(\w+)=\.\.\.", lambda m: f"{m[1]}={FILL.get(m[1], '...')}", item.part)
        out.setdefault(call, (type(item).__name__, item.name, module_of(item)))
    return out


CALLS = _calls()
BUILT = {c: v for c, v in CALLS.items() if v[0] not in CONTEXT and v[1] not in UNREAD}


def _eval(call: str):
    return eval(call, _namespace(CALLS[call][2]))


def test_only_the_listed_kinds_are_left_to_context():
    """A call still holding `...`, `self.` or a bare call of no part is one of CONTEXT's kinds."""
    unbuilt = {kind for call, (kind, _, _) in CALLS.items() if "..." in call or "self." in call}
    assert unbuilt == CONTEXT, unbuilt ^ CONTEXT


@pytest.mark.parametrize("call", sorted(BUILT))
def test_each_bought_part_builds_clean(call):
    result = build(_eval(call), Profile(process="none"))
    stray = [(d.level, d.code, d.message) for d in result.diagnostics
             if d.level in ("warning", "error") and not d.suppressed_reason]
    assert result.ok and stray == [], stray


@pytest.mark.parametrize("name", sorted(UNREAD))
def test_an_unread_row_says_so(name):
    [call] = [c for c, (_, n, _) in CALLS.items() if n == name]
    result = build(_eval(call), Profile(process="none"))
    assert not result.ok and any("the maker's drawing was not read" in d.message for d in result.diagnostics)


def test_a_board_whose_hole_breaks_out_is_refused_at_its_line():
    """The router's controller was `replace(MKS_DLC32, length=, width=)`: the holes keep the old corner's offsets."""
    with pytest.raises(PartError, match=r"Ø3.2mm hole at \(86\*mm, 4\*mm\) breaks out of the board"):
        BoardSpec("short", 85 * mm, 70 * mm, 1.6 * mm, 3.2 * mm, 20 * mm, holes=MKS_DLC32.holes)


@given(st.floats(0, 100), st.floats(0, 80), st.floats(1, 5))
def test_fuzz_a_board_hole_is_refused_exactly_when_it_leaves_the_outline(x, y, d):
    """`ci` and `fuzz` profiles: a Ø d hole at (x, y) on a 90 x 70 board is refused exactly when its circle leaves
    the outline (1e-6mm either side of the line not judged)."""
    r = d / 2
    margin = min(x - r, 90 - r - x, y - r, 70 - r - y)
    if abs(margin) < 1e-6:
        return
    make = lambda: BoardSpec("b", 90 * mm, 70 * mm, 1.6 * mm, d * mm, 20 * mm, holes=((x * mm, y * mm),))
    if margin < 0:
        with pytest.raises(PartError, match="breaks out of the board"):
            make()
    else:
        assert make().holes
